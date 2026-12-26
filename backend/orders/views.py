from django.db import transaction
from django.db.models import Count, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from accounts.activity import ViewLoggingMixin
from accounts.models import User
from accounts.permissions import IsAdminOrManager, IsAdminOrManagerOrStaffReadOnly
from fms.actor import ActorMixin, role_fields
from fms.dates import filter_days
from fms.numbers import unique_number
from fms.search import PrefixSearchFilter
from sales.models import Sale
from sales.serializers import SaleSerializer

from .models import Order
from .serializers import OrderSerializer


class OrderViewSet(ActorMixin, ViewLoggingMixin, viewsets.ModelViewSet):
    """Customer orders. Admin and Manager manage them; Staff may only view."""

    queryset = Order.objects.prefetch_related("items__product").select_related(
        "sale", "created_by_admin__user", "created_by_manager__user"
    )
    view_log_target = "order"
    view_log_roles = (User.Role.STAFF,)
    serializer_class = OrderSerializer
    permission_classes = [IsAdminOrManagerOrStaffReadOnly]
    filter_backends = [PrefixSearchFilter]
    search_fields = ["order_number", "customer_name", "status"]

    def get_queryset(self):
        queryset = super().get_queryset()
        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param.upper())
        return filter_days(queryset, self.request.query_params, "order_date")

    def perform_create(self, serializer):
        serializer.save(**role_fields(self.request.user, "created_by_"))

    def perform_destroy(self, instance):
        if instance.status == Order.Status.FULFILLED:
            raise ValidationError(
                "A fulfilled order cannot be deleted. Delete its invoice first "
                "if the sale was recorded in error."
            )
        instance.delete()

    @action(detail=False, methods=["get"])
    def summary(self, request):
        return Response(
            Order.objects.aggregate(
                total_orders=Count("id"),
                pending_orders=Count("id", filter=Q(status=Order.Status.PENDING)),
                fulfilled_orders=Count("id", filter=Q(status=Order.Status.FULFILLED)),
            )
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAdminOrManager])
    def fulfil(self, request, pk=None):
        order = self.get_object()

        if order.status == Order.Status.FULFILLED:
            return Response(
                {"detail": "This order has already been fulfilled."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if order.status == Order.Status.CANCELLED:
            return Response(
                {"detail": "A cancelled order cannot be fulfilled."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        items = list(order.items.select_related("product"))
        if not items:
            return Response(
                {"detail": "This order has no line items to invoice."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                sale = Sale.objects.create(
                    invoice_number=unique_number(Sale, "invoice_number", "INV"),
                    sold_to=order.customer_name,
                    order=order,
                    **role_fields(request.user, "created_by_"),
                )
                # Deducts stock; raises ValueError on a shortfall.
                sale.add_items((i.product, i.quantity, i.unit_price) for i in items)
                order.status = Order.Status.FULFILLED
                order.save(update_fields=["status"])
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(SaleSerializer(sale).data, status=status.HTTP_201_CREATED)
