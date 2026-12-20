from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Customer, InventoryMovement, Order, OrderItem, Product
from .permissions import IsReadOnlyOrAdminUser
from .serializers import (
    CustomerSerializer,
    HealthSerializer,
    InventoryMovementSerializer,
    OrderCreateSerializer,
    OrderSerializer,
    ProductSerializer,
    StockAdjustmentResponseSerializer,
    StockAdjustmentSerializer,
)


@extend_schema(responses=HealthSerializer)
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    from django.db import connection

    connection.ensure_connection()
    return Response({"status": "ok", "service": "inventory-orders-api", "database": "connected"})


class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    search_fields = ["name", "email", "company"]
    ordering_fields = ["name", "created_at"]


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [IsReadOnlyOrAdminUser]
    filterset_fields = ["is_active"]
    search_fields = ["sku", "name", "description"]
    ordering_fields = ["sku", "name", "unit_price", "stock_quantity", "created_at"]

    @action(detail=True, methods=["post"], url_path="adjust-stock")
    @extend_schema(
        request=StockAdjustmentSerializer, responses={200: StockAdjustmentResponseSerializer}
    )
    def adjust_stock(self, request, pk=None):
        product = self.get_object()
        serializer = StockAdjustmentSerializer(
            data=request.data,
            context={"product": product, "request": request},
        )
        serializer.is_valid(raise_exception=True)
        updated_product, movement = serializer.save()
        return Response(
            {
                "product": ProductSerializer(updated_product).data,
                "movement": InventoryMovementSerializer(movement).data,
            }
        )


class OrderViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Order.objects.select_related("customer").prefetch_related(
        Prefetch("items", queryset=OrderItem.objects.select_related("product"))
    )
    serializer_class = OrderSerializer
    filterset_fields = ["status", "customer"]
    search_fields = ["id", "customer__name", "customer__email", "items__product_sku"]
    ordering_fields = ["created_at", "total_amount", "status"]

    def get_serializer_class(self):
        if self.action == "create":
            return OrderCreateSerializer
        return super().get_serializer_class()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        output = OrderSerializer(order, context=self.get_serializer_context())
        return Response(output.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="cancel")
    @transaction.atomic
    def cancel(self, request, pk=None):
        visible_order = self.get_object()
        order = Order.objects.select_for_update().get(pk=visible_order.pk)
        if order.status != Order.Status.CONFIRMED:
            return Response(
                {"detail": "Only a confirmed order can be cancelled."},
                status=status.HTTP_409_CONFLICT,
            )
        items = list(order.items.select_related("product").order_by("product_id"))
        products = {
            product.pk: product
            for product in Product.objects.select_for_update()
            .filter(pk__in=[item.product_id for item in items])
            .order_by("pk")
        }
        now = timezone.now()
        for item in items:
            product = products[item.product_id]
            product.stock_quantity += item.quantity
            product.save(update_fields=["stock_quantity", "updated_at"])
            InventoryMovement.objects.create(
                product=product,
                order=order,
                kind=InventoryMovement.Kind.ORDER_CANCELLED,
                quantity_change=item.quantity,
                reason=f"Restored after cancellation of order {order.pk}.",
                actor=request.user,
            )
        order.status = Order.Status.CANCELLED
        order.cancelled_at = now
        order.save(update_fields=["status", "cancelled_at"])
        return Response(OrderSerializer(order, context=self.get_serializer_context()).data)


class InventoryMovementViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = InventoryMovement.objects.select_related("product", "actor", "order").all()
    serializer_class = InventoryMovementSerializer
    filterset_fields = ["product", "order", "kind"]
    ordering_fields = ["created_at", "quantity_change", "kind"]
