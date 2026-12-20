# Design decisions

## Stock changes stay inside a database transaction

Creating an order checks every requested product before writing any order data. It locks matching product rows with `select_for_update()`, uses a stable primary-key lock order, then saves order items, stock changes, and ledger entries in one `transaction.atomic()` block. A shortage raises a validation error before the transaction can commit partial stock changes.

## Order items keep a price and product snapshot

Each item stores SKU, product name, and unit price at the time the order is created. Product catalog edits therefore do not rewrite historical order details.

## Cancellation records compensating movements

The original stock reservation remains in the movement ledger. Cancelling a confirmed order adds a positive movement and changes the order state in the same transaction. The status check prevents repeated cancellation from restoring the same stock twice.

## Manual inventory adjustments require an explanation

The adjustment endpoint requires a non-empty reason and records the signed quantity change and staff actor. It rejects zero changes and any result below zero.

## Payments are out of scope

An order is confirmed when inventory is successfully reserved. The API does not claim payment authorization, capture, refunds, or external checkout integration.
