from decimal import Decimal

from django.db import models, transaction
from django.db.models.signals import post_delete, pre_delete
from django.dispatch import receiver
from django.utils import timezone

from fms.actor import get_current_actor, role_name
from fms.constraints import at_most_one_role


class Sale(models.Model):
    invoice_number = models.CharField(
        max_length=50,
        unique=True,
        verbose_name="Invoice Number",
        help_text="Unique identifier for this sale/invoice.",
    )
    sold_to = models.CharField(
        max_length=255,
        verbose_name="Sold To",
        help_text="The customer or company this invoice was issued to.",
    )
    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0"),
        verbose_name="Total Amount",
        help_text="Grand total of all line items in this invoice.",
    )
    sale_date = models.DateTimeField(
        default=timezone.now,
        verbose_name="Sale Date",
    )
    order = models.OneToOneField(
        "orders.Order",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="sale",
        verbose_name="Order",
        help_text=(
            "The customer order this invoice was raised from, if any. Walk-in "
            "sales recorded directly have no order behind them, so this is "
            "optional; if the order is later removed the invoice survives "
            "without it."
        ),
    )
    # Admins and Managers both record and change sales; at most one of each
    # admin / manager pair is set.
    created_by_admin = models.ForeignKey(
        "accounts.AdminProfile",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="sales_created",
        verbose_name="Recorded By (Admin)",
        help_text=(
            "The Admin who recorded this sale, if an Admin did. Empty for sales "
            "recorded before this was tracked, or if that Admin was later deleted."
        ),
    )
    created_by_manager = models.ForeignKey(
        "accounts.ManagerProfile",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="sales_created",
        verbose_name="Recorded By (Manager)",
        help_text="The Manager who recorded this sale, if a Manager did.",
    )
    updated_by_admin = models.ForeignKey(
        "accounts.AdminProfile",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="sales_updated",
        verbose_name="Last Updated By (Admin)",
        help_text="The Admin who last edited this sale, if an Admin did.",
    )
    updated_by_manager = models.ForeignKey(
        "accounts.ManagerProfile",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="sales_updated",
        verbose_name="Last Updated By (Manager)",
        help_text="The Manager who last edited this sale, if a Manager did.",
    )

    items: "models.Manager[SaleItem]"
    created_by_admin_id: int | None
    created_by_manager_id: int | None
    updated_by_admin_id: int | None
    updated_by_manager_id: int | None

    class Meta:
        db_table = "sale"
        verbose_name = "Sale"
        verbose_name_plural = "Sales"
        ordering = ["-sale_date"]
        constraints = [
            at_most_one_role("created_by_admin", "created_by_manager", "sale_created_by_one_role"),
            at_most_one_role("updated_by_admin", "updated_by_manager", "sale_updated_by_one_role"),
        ]

    def __str__(self):
        return (
            f"Invoice #{self.invoice_number} — {self.sold_to} — "
            f"{self.total_amount} on {self.sale_date.strftime('%Y-%m-%d')}"
        )

    @property
    def created_by_name(self):
        return role_name(self.created_by_admin, self.created_by_manager)

    @property
    def updated_by_name(self):
        return role_name(self.updated_by_admin, self.updated_by_manager)

    def add_items(self, lines):
        """
        Save a SaleItem per (product, quantity, unit_price), deducting stock,
        and set total_amount. Raises ValueError on a stock shortfall; call it
        inside a transaction so a failed sale leaves nothing behind.
        """
        total = Decimal("0")
        for product, quantity, unit_price in lines:
            item = SaleItem(sale=self, product=product, quantity=quantity, unit_price=unit_price)
            item.save()
            total += item.subtotal
        self.total_amount = total
        self.save(update_fields=["total_amount"])


class SaleItem(models.Model):
    sale = models.ForeignKey(
        Sale,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Sale",
    )
    product = models.ForeignKey(
        "inventory.Product",
        on_delete=models.PROTECT,
        related_name="sale_items",
        verbose_name="Product",
    )
    quantity = models.PositiveIntegerField(
        verbose_name="Quantity Sold",
    )
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Unit Price",
        help_text=(
            "Price per unit at the time of sale. Stored explicitly so "
            "historical records remain accurate if the product price changes later."
        ),
    )
    subtotal = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        verbose_name="Subtotal",
        help_text="quantity × unit_price — computed and stored on save.",
    )

    product_id: int

    class Meta:
        db_table = "sale_item"
        verbose_name = "Sale Item"
        verbose_name_plural = "Sale Items"
        ordering = ["id"]

    def __str__(self):
        return (
            f"{self.quantity} × {self.product.product_name} "
            f"@ {self.unit_price} = {self.subtotal}"
        )

    def _stock_actor(self):
        """The request user, else the login of the Admin or Manager who recorded the sale."""
        recorder = self.sale.created_by_admin or self.sale.created_by_manager
        return get_current_actor() or (recorder.user if recorder else None)

    def _move_stock(self, product_id, change, requested):
        """
        Lock the product, apply change (negative = units sold) and log it.
        Raises ValueError, labelling the shortfall with `requested`, when
        stock would go negative.
        """
        from inventory.models import Product, StockMovement

        product = Product.objects.select_for_update().get(pk=product_id)
        if -change > product.quantity_in_stock:
            raise ValueError(
                f"Insufficient stock for '{product.product_name}'. "
                f"{requested}: {-change}, "
                f"Available: {product.quantity_in_stock}."
            )
        product.quantity_in_stock += change
        product.save(update_fields=["quantity_in_stock", "updated_at"])
        StockMovement.record(
            product,
            change,
            StockMovement.MovementType.SALE if change < 0 else StockMovement.MovementType.SALE_RETURN,
            self._stock_actor(),
            f"Invoice {self.sale.invoice_number}",
            self.sale,
        )

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.pk is None:
                self._move_stock(self.product_id, -self.quantity, "Requested")
            else:
                previous = SaleItem.objects.get(pk=self.pk)
                if previous.product_id == self.product_id:
                    self._move_stock(
                        self.product_id,
                        previous.quantity - self.quantity,
                        "Additional units requested",
                    )
                else:
                    self._move_stock(previous.product_id, previous.quantity, "Requested")
                    self._move_stock(self.product_id, -self.quantity, "Requested")

            self.subtotal = self.quantity * self.unit_price
            super().save(*args, **kwargs)


@receiver(pre_delete, sender=SaleItem)
def restore_stock_on_saleitem_delete(sender, instance, **kwargs):
    from inventory.models import Product, StockMovement

    with transaction.atomic():
        product = Product.objects.select_for_update().get(pk=instance.product_id)
        product.quantity_in_stock += instance.quantity
        product.save(update_fields=["quantity_in_stock", "updated_at"])
        # The sale may be deleted in this same cascade, so the movement is not
        # linked to it; the invoice number in the reason keeps it traceable.
        StockMovement.record(
            product,
            instance.quantity,
            StockMovement.MovementType.SALE_RETURN,
            instance._stock_actor(),
            f"Invoice {instance.sale.invoice_number}: line removed",
        )


@receiver(post_delete, sender=Sale)
def reopen_order_on_sale_delete(sender, instance, **kwargs):
    if instance.order_id is None:
        return

    from orders.models import Order

    Order.objects.filter(pk=instance.order_id, status=Order.Status.FULFILLED).update(
        status=Order.Status.CONFIRMED
    )
