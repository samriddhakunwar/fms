from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.permissions import IsAdminOrManagerNoDelete
from accounts.activity import ViewLoggingMixin
from accounts.models import User
from fms.actor import ActorMixin, role_fields
from fms.dates import day_range_filter, filter_days, parse_day_param
from fms.search import PrefixSearchFilter

from .models import Sale
from .serializers import SaleSerializer


class SaleViewSet(ActorMixin, ViewLoggingMixin, viewsets.ModelViewSet):
    queryset = Sale.objects.prefetch_related("items__product").select_related(
        "order",
        "created_by_admin__user",
        "created_by_manager__user",
        "updated_by_admin__user",
        "updated_by_manager__user",
    )
    view_log_target = "sale"
    view_log_roles = (User.Role.MANAGER,)
    serializer_class = SaleSerializer
    permission_classes = [IsAdminOrManagerNoDelete]
    filter_backends = [PrefixSearchFilter]
    search_fields = ["invoice_number", "sold_to", "order__order_number"]

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params
        date = parse_day_param(params, "date")
        if date:
            queryset = queryset.filter(**day_range_filter("sale_date", date, date))
        return filter_days(queryset, params, "sale_date")

    def perform_create(self, serializer):
        serializer.save(**role_fields(self.request.user, "created_by_"))

    def perform_update(self, serializer):
        serializer.save(**role_fields(self.request.user, "updated_by_"))

    @action(detail=False, methods=["get"])
    def summary(self, request):
        today = timezone.localdate()
        totals = Sale.objects.filter(**day_range_filter("sale_date", today, today)).aggregate(
            count=Count("id"), revenue=Sum("total_amount")
        )
        return Response(
            {"todays_sales": totals["count"], "todays_revenue": totals["revenue"] or 0}
        )
