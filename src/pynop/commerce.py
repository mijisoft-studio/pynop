"""Restricted projections and explicit operations for SQL Server stores."""
from pynop.catalog_schema import _columns, _report
from pynop.config import ConfigurationError
from pynop._product_profiles import PROFILES


def _positive(number):
    if type(number) is not int or not 0 < number <= 2147483647:
        raise ValueError("Expected a positive SQL Server integer ID")
    return number


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected non-empty text")
    return value


class Commerce:
    """Use a dedicated AutoDao connection. Read methods select named fields only."""

    def __init__(self, dao, version="auto"):
        if version != "auto" and version not in PROFILES:
            raise ConfigurationError("Unknown nopCommerce series")
        self.dao = dao
        self.version = version

    def customer(self, customer_id):
        return self.dao.get_one_row_dict(
            "SELECT Id, Active, Deleted, RegisteredInStoreId, CreatedOnUtc "
            "FROM [Customer] WHERE Id = ?", [_positive(customer_id)])

    def roles(self, customer_id):
        return self.dao.get_list(
            "SELECT r.Id, r.Name, r.Active FROM [CustomerRole] r "
            "JOIN [Customer_CustomerRole_Mapping] m ON r.Id = m.CustomerRole_Id "
            "WHERE m.Customer_Id = ? ORDER BY r.Id", [_positive(customer_id)])

    def order(self, order_id):
        return self.dao.get_one_row_dict(
            "SELECT Id, StoreId, CustomerId, CustomOrderNumber, OrderStatusId, "
            "PaymentStatusId, ShippingStatusId, OrderTotal, CreatedOnUtc, Deleted "
            "FROM [Order] WHERE Id = ?", [_positive(order_id)])

    def items(self, order_id):
        return self.dao.get_list(
            "SELECT Id, ProductId, Quantity, UnitPriceInclTax, PriceInclTax "
            "FROM [OrderItem] WHERE OrderId = ? ORDER BY Id", [_positive(order_id)])

    def shipments(self, order_id):
        return self.dao.get_list(
            "SELECT s.Id, s.ShippedDateUtc, s.DeliveryDateUtc, i.OrderItemId, "
            "i.WarehouseId, i.Quantity FROM [Shipment] s LEFT JOIN [ShipmentItem] i "
            "ON i.ShipmentId = s.Id WHERE s.OrderId = ? ORDER BY s.Id, i.Id",
            [_positive(order_id)])

    def inventory(self, product_id):
        return self.dao.get_list(
            "SELECT i.Id, i.ProductId, i.WarehouseId, w.Name, i.StockQuantity, "
            "i.ReservedQuantity, i.StockQuantity - i.ReservedQuantity AS AvailableQuantity "
            "FROM [ProductWarehouseInventory] i JOIN [Warehouse] w ON w.Id = i.WarehouseId "
            "WHERE i.ProductId = ? ORDER BY i.WarehouseId, i.Id", [_positive(product_id)])

    def _check(self, *tables):
        candidates = set(PROFILES) if self.version == "auto" else {self.version}
        for table in tables:
            columns = _columns(self.dao, table)
            candidates.intersection_update(_report(table, columns)["candidates"])
            if not candidates or not columns["Id"]["is_identity"]:
                raise ConfigurationError(f"Incompatible {table} schema")
            if any(c["is_computed"] or c["generated_always_type"] for c in columns.values()):
                raise ConfigurationError(f"Unexpected generated columns in {table}")

    def set_customer_comment(self, customer_id, comment):
        """Replace the internal comment of an existing non-system customer."""
        params = [_text(comment), _positive(customer_id)]
        self._check("Customer")
        return self.dao.update_r_dict(
            "UPDATE [Customer] SET AdminComment = ? OUTPUT INSERTED.Id "
            "WHERE Id = ? AND IsSystemAccount = 0 AND Deleted = 0", params)

    def add_order_note(self, order_id, note):
        """Append a private note without changing order or payment status."""
        params = [_text(note), _positive(order_id)]
        self._check("Order", "OrderNote")
        return self.dao.update_r_dict(
            "INSERT INTO [OrderNote] (OrderId, Note, DownloadId, DisplayToCustomer, CreatedOnUtc) "
            "OUTPUT INSERTED.Id SELECT Id, ?, 0, 0, GETUTCDATE() FROM [Order] "
            "WHERE Id = ? AND Deleted = 0", params)

    def set_stock(self, inventory_id, *, expected, quantity, reason):
        """Compare and set one warehouse row. Return None on conflict or reservation floor."""
        _positive(inventory_id)
        _text(reason)
        if any(type(n) is not int or not 0 <= n <= 2147483647 for n in (expected, quantity)):
            raise ValueError("Expected nonnegative SQL Server integer quantities")
        if expected == quantity:
            raise ValueError("Stock change must be nonzero")
        self._check("ProductWarehouseInventory", "StockQuantityHistory")
        return self.dao.update_with_history(
            "UPDATE [ProductWarehouseInventory] SET StockQuantity = ? "
            "OUTPUT INSERTED.Id, INSERTED.ProductId, INSERTED.WarehouseId, INSERTED.StockQuantity "
            "WHERE Id = ? AND StockQuantity = ? AND ReservedQuantity <= ?",
            [quantity, inventory_id, expected, quantity],
            "INSERT INTO [StockQuantityHistory] (ProductId, WarehouseId, QuantityAdjustment, "
            "StockQuantity, Message, CreatedOnUtc) VALUES (?, ?, ?, ?, ?, GETUTCDATE())",
            lambda row: [row["ProductId"], row["WarehouseId"], quantity - expected, quantity, reason])
