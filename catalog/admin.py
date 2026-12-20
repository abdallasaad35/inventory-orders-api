from django.contrib import admin

from .models import Customer, InventoryMovement, Order, OrderItem, Product


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "company", "created_at"]
    search_fields = ["name", "email", "company"]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["sku", "name", "unit_price", "stock_quantity", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["sku", "name"]
    readonly_fields = ["stock_quantity", "created_at", "updated_at"]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ["product", "product_sku", "product_name", "quantity", "unit_price"]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["id", "customer", "status", "total_amount", "created_at"]
    list_filter = ["status", "created_at"]
    search_fields = ["id", "customer__name", "customer__email"]
    readonly_fields = [
        "customer",
        "status",
        "created_by",
        "created_at",
        "cancelled_at",
        "total_amount",
    ]
    inlines = [OrderItemInline]


@admin.register(InventoryMovement)
class InventoryMovementAdmin(admin.ModelAdmin):
    list_display = ["product", "kind", "quantity_change", "actor", "created_at"]
    list_filter = ["kind", "created_at"]
    search_fields = ["product__sku", "product__name", "reason"]
    readonly_fields = [field.name for field in InventoryMovement._meta.fields]
