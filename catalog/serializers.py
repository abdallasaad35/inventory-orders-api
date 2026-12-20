from django.db import transaction
from django.db.models import F
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from .models import Customer, InventoryMovement, Order, OrderItem, Product


class HealthSerializer(serializers.Serializer):
    status = serializers.CharField()
    service = serializers.CharField()
    database = serializers.CharField()


class ApiRootSerializer(serializers.Serializer):
    service = serializers.CharField()
    health = serializers.URLField()
    api = serializers.URLField()
    documentation = serializers.URLField()
    authentication = serializers.URLField()


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "name", "email", "company", "created_at"]
        read_only_fields = ["id", "created_at"]


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = [
            "id",
            "sku",
            "name",
            "description",
            "unit_price",
            "stock_quantity",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "stock_quantity", "created_at", "updated_at"]


class InventoryMovementSerializer(serializers.ModelSerializer):
    actor = serializers.CharField(source="actor.username", read_only=True, allow_null=True)
    product_sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = InventoryMovement
        fields = [
            "id",
            "product",
            "product_sku",
            "kind",
            "quantity_change",
            "reason",
            "actor",
            "created_at",
        ]
        read_only_fields = fields


class OrderItemSerializer(serializers.ModelSerializer):
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product",
            "product_sku",
            "product_name",
            "quantity",
            "unit_price",
            "line_total",
        ]
        read_only_fields = fields


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "customer",
            "customer_name",
            "status",
            "items",
            "total_amount",
            "created_at",
            "cancelled_at",
        ]
        read_only_fields = fields


class RequestedOrderItemSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.filter(is_active=True))
    quantity = serializers.IntegerField(min_value=1, max_value=10000)


class OrderCreateSerializer(serializers.Serializer):
    customer = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.all())
    items = RequestedOrderItemSerializer(many=True, allow_empty=False)

    def validate_items(self, items):
        product_ids = [item["product"].pk for item in items]
        if len(product_ids) != len(set(product_ids)):
            raise ValidationError("Include each product once and combine its quantities.")
        return items

    @transaction.atomic
    def create(self, validated_data):
        customer = validated_data["customer"]
        requested_items = validated_data["items"]
        quantities = {item["product"].pk: item["quantity"] for item in requested_items}
        # Lock products by primary key so concurrent orders use a stable lock order.
        products = list(
            Product.objects.select_for_update()
            .filter(pk__in=quantities, is_active=True)
            .order_by("pk")
        )
        product_by_id = {product.pk: product for product in products}
        if len(product_by_id) != len(quantities):
            raise ValidationError({"items": "One or more products are unavailable."})
        shortages = {
            product.sku: {"available": product.stock_quantity, "requested": quantities[product.pk]}
            for product in products
            if product.stock_quantity < quantities[product.pk]
        }
        if shortages:
            raise ValidationError({"stock": shortages})

        order = Order.objects.create(customer=customer, created_by=self.context["request"].user)
        total = 0
        for product in products:
            quantity = quantities[product.pk]
            OrderItem.objects.create(
                order=order,
                product=product,
                product_sku=product.sku,
                product_name=product.name,
                quantity=quantity,
                unit_price=product.unit_price,
            )
            product.stock_quantity -= quantity
            product.save(update_fields=["stock_quantity", "updated_at"])
            InventoryMovement.objects.create(
                product=product,
                order=order,
                kind=InventoryMovement.Kind.ORDER_RESERVED,
                quantity_change=-quantity,
                reason=f"Reserved for order {order.pk}.",
                actor=self.context["request"].user,
            )
            total += product.unit_price * quantity
        order.total_amount = total
        order.save(update_fields=["total_amount"])
        return order


class StockAdjustmentSerializer(serializers.Serializer):
    quantity_change = serializers.IntegerField(min_value=-1000000, max_value=1000000)
    reason = serializers.CharField(max_length=240, trim_whitespace=True)

    def validate_quantity_change(self, value):
        if value == 0:
            raise ValidationError("Quantity change must not be zero.")
        return value

    @transaction.atomic
    def save(self, **kwargs):
        product = Product.objects.select_for_update().get(pk=self.context["product"].pk)
        change = self.validated_data["quantity_change"]
        new_quantity = product.stock_quantity + change
        if new_quantity < 0:
            raise ValidationError({"stock": "Adjustment would make stock negative."})
        Product.objects.filter(pk=product.pk).update(stock_quantity=F("stock_quantity") + change)
        product.refresh_from_db()
        movement = InventoryMovement.objects.create(
            product=product,
            kind=InventoryMovement.Kind.STOCK_ADJUSTMENT,
            quantity_change=change,
            reason=self.validated_data["reason"],
            actor=self.context["request"].user,
        )
        return product, movement


class StockAdjustmentResponseSerializer(serializers.Serializer):
    product = ProductSerializer()
    movement = InventoryMovementSerializer()
