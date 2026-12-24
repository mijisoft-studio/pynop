"""Database round trips with synthetic schemas. LocalDB mode uses native T-SQL."""
import io
import json
import os
import re
import sqlite3
import sys
import unittest
import uuid
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from pynop import AutoDao
from pynop.catalog_schema import CatalogWriter, inspect_store
from pynop.cli import _parser, _run
from pynop.commerce import Commerce
from pynop.config import ConfigurationError
from pynop.product_schema import PROFILES
from test_catalog_schema import detail_fixture

MODELS = json.loads(Path(__file__).with_name("commerce_models.json").read_text())
NATIVE = os.getenv("PYNOP_TEST_LOCALDB") == "1"


def models(version):
    tables = {table: [c["name"] for c in fields]
              for table, fields in detail_fixture(version).items()}
    for table, groups in MODELS.items():
        tables[table] = next(g["names"].split() for g in groups if version in g["versions"])
    return tables


class SQLiteCursor:
    """Translate only SQL Server syntax used by these tests."""
    def __init__(self, conn):
        self.conn = conn
        self.cursor = conn.cursor()

    def __getattr__(self, key):
        return getattr(self.cursor, key)

    def commit(self):
        self.conn.commit()

    def execute(self, sql, params=()):
        if "FROM sys.columns" in sql:
            sql = ('SELECT name, 1 AS is_nullable, pk AS is_identity, 0 AS is_computed, '
                   '0 AS default_object_id, 0 AS generated_always_type FROM pragma_table_info(?)')
        sql = sql.replace("GETUTCDATE()", "CURRENT_TIMESTAMP")
        output = re.search(r" OUTPUT (INSERTED\.[\w*]+(?:, INSERTED\.\w+)*)", sql)
        if output:
            sql = sql.replace(output.group(), "") + " RETURNING " + output[1].replace("INSERTED.", "")
        self.cursor.execute(sql, params)


@contextmanager
def database():
    if not NATIVE:
        conn = sqlite3.connect(":memory:")
        driver = Mock()
        driver.connect.return_value = Mock(wraps=conn)
        driver.connect.return_value.cursor.return_value = SQLiteCursor(conn)
        with patch.dict(sys.modules, pyodbc=driver):
            with AutoDao(db_engine="DSN", db_server="test") as dao:
                yield dao
        return
    import pyodbc
    driver = next(d for d in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server")
                  if d in pyodbc.drivers())
    server = (f"DRIVER={{{driver}}};SERVER=(localdb)\\MSSQLLocalDB;"
              "Trusted_Connection=yes;Encrypt=no;")
    name = "pynop_test_" + uuid.uuid4().hex
    admin = pyodbc.connect(server + "DATABASE=master", autocommit=True)
    try:
        admin.execute(f"CREATE DATABASE [{name}]")
        try:
            with AutoDao(db_engine="DSN", db_server=server + "DATABASE=" + name) as dao:
                yield dao
        finally:
            admin.execute(f"ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
            admin.execute(f"DROP DATABASE [{name}]")
    finally:
        admin.close()


def create_tables(dao, version):
    for table, names in models(version).items():
        definitions = []
        for name in names:
            kind = "INT"
            if name == "Id":
                kind = "INT IDENTITY PRIMARY KEY" if NATIVE else "INTEGER PRIMARY KEY"
            elif name == "BinaryData":
                kind = "VARBINARY(MAX)" if NATIVE else "BLOB"
            elif name.endswith("Utc"):
                kind = "DATETIME2"
            elif name in {"Name", "Note", "Message", "AdminComment", "Sku", "Email", "CardNumber"}:
                kind = "NVARCHAR(250)"
            if table == "StockQuantityHistory" and name == "Message":
                kind += " CHECK ([Message] <> 'reject')"
            if name != "Id" and "CHECK" not in kind:
                kind += " NULL"
            definitions.append(f"[{name}] {kind}")
        dao.update(f"CREATE TABLE [{table}] ({', '.join(definitions)})")
    for sql in (
        "INSERT INTO Customer (Active, Deleted, IsSystemAccount, Email) VALUES (1,0,0,'private')",
        "INSERT INTO CustomerRole (Name, Active) VALUES ('Buyer',1)",
        "INSERT INTO Customer_CustomerRole_Mapping (Customer_Id, CustomerRole_Id) VALUES (1,1)",
        "INSERT INTO [Order] (CustomerId, Deleted, CardNumber) VALUES (1,0,'hidden')",
        "INSERT INTO OrderItem (OrderId, ProductId, Quantity) VALUES (1,1,2)",
        "INSERT INTO Shipment (OrderId) VALUES (1)",
        "INSERT INTO ShipmentItem (ShipmentId, OrderItemId, WarehouseId, Quantity) VALUES (1,1,1,2)",
        "INSERT INTO Warehouse (Name) VALUES ('Main')",
        "INSERT INTO ProductWarehouseInventory (ProductId,WarehouseId,StockQuantity,ReservedQuantity) "
        "VALUES (1,1,10,3)",
    ):
        dao.update(sql)


class StoreTests(unittest.TestCase):
    def test_round_trips(self):
        for version in PROFILES:
            with self.subTest(version=version), database() as dao:
                create_tables(dao, version)
                with redirect_stdout(io.StringIO()) as out:
                    code = _run(_parser().parse_args(["schema", "--all", "--json"]), dao)
                report = json.loads(out.getvalue())
                self.assertEqual(code, 0, report)
                possible = ["4.20", "4.30"] if version == "4.30" else [version]
                self.assertEqual(report["candidates"], possible)
                self.assertEqual(len(report["tables"]), 32)
                writer = CatalogWriter(dao, version)
                values = {"Name": "O'Brien", "Sku": "ABC"}
                if version == "4.90":
                    values.update(AgeVerification=False, MinimumAgeToPurchase=0)
                product = writer.insert("Product", values)
                self.assertEqual(writer.update("Product", product["Id"], {"Name": "Test"})["Sku"], "ABC")
                self.assertEqual(writer.insert("Category", {"Name": "Demo"})["Name"], "Demo")
                self.assertEqual(writer.insert("PictureBinary", {"BinaryData": b"\x00\xff",
                                                                "PictureId": 1})["BinaryData"], b"\x00\xff")
                api = Commerce(dao, version)
                self.assertEqual(api.customer(1)["Active"], 1)
                self.assertNotIn("Email", api.customer(1))
                self.assertNotIn("CardNumber", api.order(1))
                self.assertEqual(api.order(1)["CustomerId"], 1)
                self.assertIsNone(api.order(999))
                self.assertEqual(api.roles(1)[0]["Name"], "Buyer")
                self.assertEqual(api.shipments(1)[0]["WarehouseId"], 1)
                self.assertEqual(api.items(1)[0]["Quantity"], 2)
                self.assertEqual(api.set_customer_comment(1, "O'Brien"), {"Id": 1})
                self.assertEqual(dao.get_one_value("SELECT AdminComment FROM Customer"), "O'Brien")
                self.assertEqual(api.add_order_note(1, "Team only"), {"Id": 1})
                self.assertEqual(dao.get_one_value("SELECT DisplayToCustomer FROM OrderNote"), 0)
                self.assertEqual(api.inventory(1)[0]["AvailableQuantity"], 7)
                result = api.set_stock(1, expected=10, quantity=8, reason="recount")
                self.assertEqual(result["StockQuantity"], 8)
                self.assertIsNone(api.set_stock(1, expected=10, quantity=7, reason="stale"))
                self.assertIsNone(api.set_stock(1, expected=8, quantity=2, reason="reserved"))
                self.assertEqual(dao.get_one_value("SELECT QuantityAdjustment FROM StockQuantityHistory"), -2)
                if NATIVE:
                    import pyodbc
                    failure = pyodbc.IntegrityError
                else:
                    failure = sqlite3.IntegrityError
                with self.assertRaises(failure):
                    api.set_stock(1, expected=8, quantity=9, reason="reject")
                self.assertEqual(api.inventory(1)[0]["StockQuantity"], 8)
                self.assertEqual(dao.get_one_value("SELECT COUNT(*) FROM StockQuantityHistory"), 1)

    def test_rejected_writes(self):
        with database() as dao:
            create_tables(dao, "4.90")
            dao.update("UPDATE Customer SET IsSystemAccount = 1")
            dao.update("UPDATE [Order] SET Deleted = 1")
            api = Commerce(dao)
            self.assertIsNone(api.set_customer_comment(1, "ignored"))
            self.assertIsNone(api.add_order_note(1, "ignored"))
            with self.assertRaises(ConfigurationError):
                Commerce(dao, "4.20").set_customer_comment(1, "ignored")
            with self.assertRaises(ValueError):
                CatalogWriter(dao).update("Order", 1, {"OrderStatusId": 20})
            dao.update("ALTER TABLE ProductWarehouseInventory ADD Unexpected INT")
            self.assertFalse(inspect_store(dao)["candidates"])
            with self.assertRaises(ConfigurationError):
                api.set_stock(1, expected=10, quantity=9, reason="bad schema")
            self.assertEqual(api.inventory(1)[0]["StockQuantity"], 10)

    def test_staging_check(self):
        with database() as dao, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            create_tables(dao, "4.80")
            for expected, code in (("4.80", 0), ("4.90", 1)):
                args = _parser().parse_args(["schema", "--all", "--expect", expected])
                self.assertEqual(_run(args, dao), code)

    def test_invalid_input(self):
        dao = Mock()
        for bad in (True, 0, -2, "1", 2 ** 31):
            with self.assertRaises(ValueError):
                Commerce(dao).customer(bad)
        for bad in (True, -1, 10, 2 ** 31):
            with self.assertRaises(ValueError):
                Commerce(dao).set_stock(1, expected=10, quantity=bad, reason="change")
        dao.get_list.assert_not_called()
