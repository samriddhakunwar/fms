from collections import Counter

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from fms.numbers import unique_number
from inventory.models import Product

from .models import Order, OrderItem


class OrderItemInputSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(is_active=True)
    )
    quantity = serializers.IntegerField(min_value=1)


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.product_name", read_only=True)
    sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product",
            "product_name",
            "sku",
            "quantity",
            "unit_price",
            "subtotal",
        ]
        read_only_fields = ["id", "unit_price", "subtotal"]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    items_input = OrderItemInputSerializer(many=True, write_only=True, required=False)
    invoice_number = serializers.SerializerMethodField()
    # created_by / created_by_username predate the role columns; kept so
    # existing clients still get the creator's login id and username.
    created_by = serializers.ReadOnlyField(source="created_by_user.pk", default=None)
    created_by_username = serializers.ReadOnlyField(
        source="created_by_user.username", default=None
    )
    created_by_name = serializers.CharField(read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "customer_name",
            "status",
            "total_amount",
            "order_date",
            "expected_delivery_date",
            "notes",
            "items",
            "items_input",
            "invoice_number",
            "created_by",
            "created_by_username",
            "created_by_admin",
            "created_by_manager",
            "created_by_name",
        ]
        read_only_fields = [
            "id",
            "order_number",
            "total_amount",
            "order_date",
            "items",
            "created_by_admin",
            "created_by_manager",
        ]

    def get_invoice_number(self, obj):
        sale = getattr(obj, "sale", None)
        return sale.invoice_number if sale else None

    def validate_customer_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Customer name is required.")
        return value

    def validate_expected_delivery_date(self, value):
        if value is None:
            return value
        if self.instance is None:
            if value < timezone.localdate():
                raise serializers.ValidationError(
                    "Expected delivery date cannot be in the past."
                )
        # An existing order is checked against its own date, so orders whose
        # delivery date has since passed can still be edited.
        elif value < timezone.localtime(self.instance.order_date).date():
            raise serializers.ValidationError(
                "Expected delivery date cannot be before the order date."
            )
        return value

    def validate_status(self, value):
        if value == Order.Status.FULFILLED and getattr(self.instance, "status", None) != value:
            raise serializers.ValidationError(
                "An order becomes Fulfilled only through the fulfil action."
            )
        return value

    def validate_items_input(self, value):
        if not value:
            raise serializers.ValidationError("An order must include at least one item.")

        # Lines may repeat a product, so compare its total with the stock.
        ordered = Counter()
        for item in value:
            ordered[item["product"]] += item["quantity"]
        errors = [
            f"Only {product.quantity_in_stock} "
            f"unit{'' if product.quantity_in_stock == 1 else 's'} of "
            f"'{product.product_name}' in stock; you ordered {quantity}."
            for product, quantity in ordered.items()
            if quantity > product.quantity_in_stock
        ]
        if errors:
            raise serializers.ValidationError(errors)
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get("items_input"):
            raise serializers.ValidationError(
                {"items_input": "An order must include at least one item."}
            )
        return attrs

    def _write_items(self, order, items_data):
        order.items.all().delete()
        for item in items_data:
            product = item["product"]
            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=item["quantity"],
                unit_price=product.selling_price,
            )
        order.recalculate_total()

    def create(self, validated_data):
        items_data = validated_data.pop("items_input")

        with transaction.atomic():
            order = Order.objects.create(
                order_number=unique_number(Order, "order_number", "ORD"),
                **validated_data,
            )
            self._write_items(order, items_data)

        return order

    def update(self, instance, validated_data):
        items_data = validated_data.pop("items_input", None)

        if not instance.is_open:
            raise serializers.ValidationError(
                f"A {instance.get_status_display().lower()} order can no longer "
                "be edited."
            )

        with transaction.atomic():
            for field, value in validated_data.items():
                setattr(instance, field, value)
            instance.save()

            if items_data is not None:
                self._write_items(instance, items_data)

        instance.refresh_from_db()
        return instance
