from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from catalog.models import Customer, InventoryMovement, Order, Product

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff_client():
    user = get_user_model().objects.create_user(
        "staff", password="test-only-password", is_staff=True
    )
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def customer():
    return Customer.objects.create(
        name="Demo Buyer", email="buyer@example.test", company="Test Org"
    )


@pytest.fixture
def product():
    return Product.objects.create(
        sku="DEMO-001",
        name="Demo Product",
        unit_price=Decimal("12.50"),
        stock_quantity=8,
    )


def test_create_order_reserves_stock_and_snapshots_price(staff_client, customer, product):
    response = staff_client.post(
        "/api/v1/orders/",
        {"customer": customer.pk, "items": [{"product": product.pk, "quantity": 3}]},
        format="json",
    )

    assert response.status_code == 201
    assert response.data["total_amount"] == "37.50"
    product.refresh_from_db()
    assert product.stock_quantity == 5
    item = response.data["items"][0]
    assert item["unit_price"] == "12.50"
    assert item["line_total"] == "37.50"
    assert InventoryMovement.objects.filter(
        kind=InventoryMovement.Kind.ORDER_RESERVED, quantity_change=-3
    ).exists()


def test_insufficient_stock_rejects_entire_order(staff_client, customer, product):
    response = staff_client.post(
        "/api/v1/orders/",
        {"customer": customer.pk, "items": [{"product": product.pk, "quantity": 9}]},
        format="json",
    )

    assert response.status_code == 400
    assert Order.objects.count() == 0
    product.refresh_from_db()
    assert product.stock_quantity == 8
    assert InventoryMovement.objects.count() == 0


def test_duplicate_product_lines_are_rejected(staff_client, customer, product):
    response = staff_client.post(
        "/api/v1/orders/",
        {
            "customer": customer.pk,
            "items": [
                {"product": product.pk, "quantity": 1},
                {"product": product.pk, "quantity": 2},
            ],
        },
        format="json",
    )

    assert response.status_code == 400
    assert Order.objects.count() == 0


def test_cancelling_order_restores_stock_once(staff_client, customer, product):
    created = staff_client.post(
        "/api/v1/orders/",
        {"customer": customer.pk, "items": [{"product": product.pk, "quantity": 2}]},
        format="json",
    )
    order_id = created.data["id"]

    cancelled = staff_client.post(f"/api/v1/orders/{order_id}/cancel/")
    repeated = staff_client.post(f"/api/v1/orders/{order_id}/cancel/")

    assert cancelled.status_code == 200
    assert cancelled.data["status"] == Order.Status.CANCELLED
    assert repeated.status_code == 409
    product.refresh_from_db()
    assert product.stock_quantity == 8
    assert (
        InventoryMovement.objects.filter(
            kind=InventoryMovement.Kind.ORDER_CANCELLED, quantity_change=2
        ).count()
        == 1
    )


def test_manual_stock_adjustment_is_audited(staff_client, product):
    response = staff_client.post(
        f"/api/v1/products/{product.pk}/adjust-stock/",
        {"quantity_change": 4, "reason": "Received a supplier delivery"},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["product"]["stock_quantity"] == 12
    assert response.data["movement"]["quantity_change"] == 4


def test_stock_adjustment_cannot_make_stock_negative(staff_client, product):
    response = staff_client.post(
        f"/api/v1/products/{product.pk}/adjust-stock/",
        {"quantity_change": -9, "reason": "Correction"},
        format="json",
    )

    assert response.status_code == 400
    product.refresh_from_db()
    assert product.stock_quantity == 8
    assert InventoryMovement.objects.count() == 0


def test_demo_catalog_is_public_but_writes_require_staff(product):
    client = APIClient()

    listed = client.get("/api/v1/products/")
    created = client.post(
        "/api/v1/products/",
        {"sku": "DEMO-002", "name": "Another Product", "unit_price": "9.00"},
        format="json",
    )

    assert listed.status_code == 200
    assert listed.data["count"] == 1
    assert listed.data["results"][0]["sku"] == "DEMO-001"
    assert created.status_code == 401


def test_customers_and_orders_remain_staff_only(customer):
    client = APIClient()

    assert client.get("/api/v1/customers/").status_code == 401
    assert client.get("/api/v1/orders/").status_code == 401
