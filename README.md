# Inventory and Orders API

[![CI](https://github.com/abdallasaad35/inventory-orders-api/actions/workflows/ci.yml/badge.svg)](https://github.com/abdallasaad35/inventory-orders-api/actions/workflows/ci.yml)

A backend portfolio project for product inventory and order workflows. Built with Django REST Framework and PostgreSQL, with SQLite available for a quick local setup.

## What it demonstrates

- Versioned REST endpoints for customers, products, orders, and inventory history.
- Atomic order creation that locks products, checks all requested stock, stores price snapshots, and records stock movements.
- Order cancellation that restores stock once and rejects repeated cancellation.
- Audited manual stock adjustments with a reason and actor.
- Search, filters, ordering, pagination, OpenAPI documentation, and staff-only access.
- PostgreSQL Docker Compose, pytest API coverage, Ruff linting, and GitHub Actions CI.

## Business rules

1. A product SKU is unique. Product prices cannot be negative.
2. Order lines require a positive quantity and cannot repeat the same product.
3. An order is confirmed only when every product is active and has enough stock.
4. Stock checks, order items, price snapshots, quantity changes, and movement records commit in one database transaction.
5. Products are locked in primary-key order during stock-changing operations to keep multi-product locks consistent.
6. Cancelling a confirmed order restores its stock and records compensating movements. A cancelled order cannot be cancelled again.
7. Customer and product history is retained. Referenced customers or products cannot be deleted while orders or movements use them.
8. Payment processing is outside this project's scope.

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health/` | Check API and database connectivity |
| `POST` | `/api/v1/auth/token/` | Obtain a staff token |
| `GET, POST` | `/api/v1/customers/` | List or create customers |
| `GET, POST` | `/api/v1/products/` | List or create products |
| `GET, PATCH, DELETE` | `/api/v1/products/{id}/` | Read or update product details |
| `POST` | `/api/v1/products/{id}/adjust-stock/` | Record a manual stock adjustment |
| `GET, POST` | `/api/v1/orders/` | List orders or place an order |
| `GET` | `/api/v1/orders/{uuid}/` | Read an order and its price snapshots |
| `POST` | `/api/v1/orders/{uuid}/cancel/` | Cancel an order and restore its stock |
| `GET` | `/api/v1/inventory-movements/` | Read the stock movement ledger |
| `GET` | `/api/schema/` | Download the OpenAPI schema |
| `GET` | `/api/docs/` | Explore the API in Swagger UI |

List endpoints support pagination. Customers, products, and orders also support their configured filters and search fields.

## Run locally on Windows

Install Git and [uv](https://docs.astral.sh/uv/). Python 3.14 is managed by the project environment.

```powershell
uv sync
Copy-Item .env.example .env
uv run python manage.py migrate
uv run python manage.py seed_demo
uv run python manage.py createsuperuser
uv run python manage.py runserver 8001
```

Open `http://127.0.0.1:8001/api/docs/` to explore the API. The default local database is SQLite.

## Live demo

This repository includes a Render Blueprint (`render.yaml`) for a free Docker web service. In Render, create a Blueprint from this repository and apply the `free` plan. The service runs database migrations and seeds fictional sample products when it starts.

The free service can sleep after 15 minutes without traffic and may take about a minute to wake. Its SQLite demo data is ephemeral and is recreated when the service restarts. Customer and order routes remain staff-only; the product catalog is public read-only. Do not use this demo for real customer or order data.

### Use PostgreSQL with Docker

Start Docker Desktop, then run:

```powershell
docker compose up --build
```

Compose reads `.env`, starts PostgreSQL, and serves the API at `http://127.0.0.1:8001/`. The included password is for local development only.

## Place an order

Create a staff account with `createsuperuser`, then request a token:

```powershell
$tokenResponse = Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8001/api/v1/auth/token/ `
  -ContentType 'application/json' `
  -Body '{"username":"YOUR_USERNAME","password":"YOUR_PASSWORD"}'

$headers = @{ Authorization = "Token $($tokenResponse.token)" }
$order = @{
  customer = 1
  items = @(
    @{ product = 1; quantity = 2 }
    @{ product = 2; quantity = 1 }
  )
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8001/api/v1/orders/ `
  -Headers $headers -ContentType 'application/json' -Body $order
```

## Quality checks

```powershell
uv run python manage.py check
uv run ruff check .
uv run pytest
```

## Repository map

- `config/` — Django settings and API routes.
- `catalog/` — customer, product, order, and movement models, serializers, and views.
- `catalog/tests/` — API tests for stock, order, cancellation, and access rules.
- `docs/` — generated OpenAPI schema and design notes.
- `docker-compose.yml` and `Dockerfile` — local PostgreSQL and container setup.
- `LEARNING_GUIDE_AR.md` — Arabic project walkthrough.

Seeded customers use reserved `.test` email addresses. No real customer data or credentials are included.
