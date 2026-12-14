# Design Note: UPI Payment API

One-page design note covering the domain, models, roles and rules of the project.

## Domain

A simulated UPI system for families. Parents fund child accounts, children pay each other, and the bank can block or restore accounts. It runs as a single FastAPI app with JSON files as storage.

## Models

| Model | Key fields |
| --- | --- |
| Parent | `parent_id`, name, email, phone, `account_number`, `upi_id`, PIN, balance, `is_active` |
| Child | `child_id`, `parent_id`, name, email, phone, `upi_id`, PIN, balance, `monthly_allowance`, `monthly_spent`, `allowance_month`, `is_active` |
| Bank employee | `employee_id`, password, name, `is_active` (6 seeded) |
| Transaction | `transaction_id`, sender and receiver UPI IDs and names, amount, timestamp, status |

Each child belongs to one parent through `parent_id`. Money is stored as `Decimal` strings to avoid rounding errors.

## Roles

| Role | Identified by | Allowed actions |
| --- | --- | --- |
| Parent | account number + PIN | manage own account and children, block or whitelist a child, delete accounts |
| Child | UPI ID + PIN | view balance and details, send money, view history |
| Bank employee | employee ID + password, `X-Role: bank` | block or whitelist parents, credit pocket money |

## Rules

1. A UPI ID is always `<phone>@upi`. Phone numbers must be 10 digits and unique across all parents and children.
2. PINs are 4 digits (1000–9999). Parent account numbers are 12–14 characters and unique. Balances can't go negative.
3. Creating a child deducts the opening balance from the parent, and that amount becomes the child's monthly allowance. The parent must be active and have enough funds.
4. Payments are child to child only. They need a positive amount, a correct sender PIN, two different accounts, and enough balance. Both children and both parents must be active.
5. Each payment updates both balances, adds to the sender's `monthly_spent`, and is logged with a sequential ID.
6. When a new month starts, the allowance is moved from the parent to the child and `monthly_spent` resets. This happens automatically on the child's next payment, or when the bank credits pocket money manually. It fails if the parent can't cover it.
7. A blocked parent freezes all of their children's payments. A parent can only whitelist their own child, and a bank employee can only whitelist a parent.
8. Deleting a parent also deletes all of their children.
