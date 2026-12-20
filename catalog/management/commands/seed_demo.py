from decimal import Decimal

from django.core.management.base import BaseCommand

from catalog.models import Customer, Product


class Command(BaseCommand):
    help = "Create fictional customers and products for a local demo."

    def handle(self, *args, **options):
        customers = [
            ("Demo Buyer", "buyer@example.test", "Example Studio"),
            ("Sample Retailer", "retailer@example.test", "Sample Shop"),
        ]
        for name, email, company in customers:
            Customer.objects.get_or_create(
                email=email,
                defaults={"name": name, "company": company},
            )
        products = [
            ("DEMO-001", "Wireless keyboard", Decimal("24.90"), 20),
            ("DEMO-002", "USB-C hub", Decimal("39.00"), 12),
            ("DEMO-003", "Laptop stand", Decimal("18.50"), 15),
        ]
        for sku, name, price, quantity in products:
            Product.objects.get_or_create(
                sku=sku,
                defaults={"name": name, "unit_price": price, "stock_quantity": quantity},
            )
        self.stdout.write(self.style.SUCCESS("Demo customers and products are ready."))
