# Commerce API

Use a dedicated AutoDao per connection and a read-only SQL account for inspection.
The commerce API uses parameterized SQL and explicit projections. Its version setting
guards writes. Reads select fields shared by the audited releases.

| Method | Result |
| --- | --- |
| customer(customer_id) | Status, store and creation time. Excludes contact details. |
| roles(customer_id) | Assigned role IDs, names and active flags |
| order(order_id) | Store, customer ID, status IDs, custom number, order total, date and deletion flag. Excludes card and transaction fields. |
| items(order_id) | Line IDs, product IDs, quantities and tax-inclusive amounts |
| shipments(order_id) | One row per shipment line, including empty shipments |
| inventory(product_id) | Warehouse rows and stock less reservations. This does not calculate storefront availability or single-warehouse Product stock. |

Missing single records return None. Collections return lists. OrderTotal is the
stored amount in primary store currency. No currency conversion is performed.

## Opt-in writes

Call only after a staging schema check. Each successful call commits on its
own connection. Do not mix these methods with unrelated pending transactions.

```python
from pynop.commerce import Commerce

store = Commerce(dao, version="4.80")
# store.set_customer_comment(12, "Reviewed by support")
# store.add_order_note(25, "Warehouse confirmed the allocation")
# changed = store.set_stock(17, expected=12, quantity=10, reason="Cycle count")
```

The comment replaces AdminComment on an existing non-system, non-deleted
customer. Order notes are private and skip deleted orders. Both return the
affected Id as a dictionary or None when no row qualifies.

Stock changes take the **inventory row ID**. The update checks the previous
stock in the same SQL statement and rejects new quantities below reserved
stock. A missing row, stale count or reservation conflict returns None.
Read the row again before deciding whether to retry. A successful update
returns the changed row and inserts one StockQuantityHistory entry in the
same transaction. A history failure rolls back the update. Use the default
AutoDao transaction settings with autocommit disabled.

These are low-level operations. They do not grant roles, modify passwords,
place orders, charge cards, change order status, send notifications or
refresh application caches. Use nopCommerce services for those workflows.

## Release evidence

The eight tags are linked in [the Product audit](product-compatibility.md).
The additional model snapshots in tests/commerce_models.json cover
Nop.Core/Domain/Customers, Orders, Shipping and Catalog. The physical customer
address names are BillingAddress_Id and ShippingAddress_Id. The role mapping
uses Customer_Id and CustomerRole_Id as a composite key. See the
[4.20 mapping](https://github.com/nopSolutions/nopCommerce/blob/release-4.20/src/Libraries/Nop.Data/Mapping/Customers/CustomerCustomerRoleMap.cs)
and [4.90 compatibility names](https://github.com/nopSolutions/nopCommerce/blob/release-4.90.0/src/Libraries/Nop.Data/Mapping/BaseNameCompatibility.cs).

The 4.20 Order profile permits a shadow RedeemedRewardPointsEntryId for its
navigation property. This can also match 4.30. Shipment adds ReadyForPickupDateUtc
in 4.50. Customer adds profile fields in 4.60 and MustChangePassword in 4.80.
The full report lists all matching profiles instead of guessing a release.
