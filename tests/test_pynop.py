"""Exercise the installed package without contacting a database."""
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal
from unittest.mock import Mock, patch

from pynop import AutoDao, DB, NopTool, __version__
from pynop.cli import main
from pynop.config import ConfigurationError, get_connection_dict_from_env, get_connection_string


class SettingsTests(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_no_implicit_server(self):
        with self.assertRaises(ConfigurationError):
            get_connection_string(get_connection_dict_from_env())

    @patch.dict(os.environ, {"TEST_SERVER": "host", "TEST_NAME": "store",
                             "TEST_USERNAME": "reader", "TEST_PASSWORD": " x};y ",
                             "TEST_DRIVER": "Driver 18"}, clear=True)
    def test_escaping(self):
        self.assertEqual(get_connection_string(get_connection_dict_from_env("TEST")),
                         "DRIVER={Driver 18};SERVER={host};DATABASE={store};UID={reader};PWD={ x}};y }")

    def test_odbc_string(self):
        value = "DSN=Store;Trusted_Connection=yes"
        self.assertEqual(get_connection_string({"db_engine": "dsn", "db_server": value}), value)

    def test_unsupported_engine(self):
        with self.assertRaises(ConfigurationError):
            get_connection_string({"db_engine": "unknown"})


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.driver = Mock(Error=RuntimeError)
        self.conn = self.driver.connect.return_value
        self.cursor = self.conn.cursor.return_value
        for context in (patch.dict(sys.modules, pyodbc=self.driver),
                        patch.dict(os.environ, {"NOP_DB_DSN": "Store"}, clear=True)):
            context.start()
            self.addCleanup(context.stop)

    def invoke(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            result = main(args)
        return result, out.getvalue(), err.getvalue()

    def test_version(self):
        with self.assertRaises(SystemExit) as exit_code, redirect_stdout(io.StringIO()) as out:
            main(["--version"])
        self.assertEqual(exit_code.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), f"pynop {__version__}")
        self.driver.connect.assert_not_called()

    def test_ping(self):
        self.cursor.fetchone.return_value = (1,)
        self.assertEqual(self.invoke("ping"), (0, "OK\n", ""))
        self.driver.connect.assert_called_once_with("DSN={Store}")
        self.conn.close.assert_called_once()

    def test_unexpected_ping(self):
        self.cursor.fetchone.return_value = (0,)
        self.assertEqual(self.invoke("ping")[0], 1)

    def test_no_credentials_on_failure(self):
        os.environ["NOP_DB_DSN"] = "DSN=Store;PWD=secret"
        self.cursor.execute.side_effect = RuntimeError("PWD=secret")
        code, out, err = self.invoke("ping")
        self.assertEqual(code, 1)
        self.assertNotIn("secret", out + err)
        self.cursor.close.assert_called_once()
        self.conn.close.assert_called_once()

    def test_missing_config(self):
        del os.environ["NOP_DB_DSN"]
        self.assertEqual(self.invoke("ping")[0], 1)
        self.driver.connect.assert_not_called()

    def test_cursor_failure(self):
        self.conn.cursor.side_effect = RuntimeError()
        with self.assertRaises(RuntimeError):
            DB(get_connection_dict_from_env())
        self.conn.close.assert_called_once()

    def test_close_twice(self):
        with AutoDao(db_engine="DSN", db_server="Store") as dao:
            pass
        dao.close()
        self.conn.close.assert_called_once()

    def test_lookup(self):
        self.cursor.description = [("Price",)]
        self.cursor.fetchone.return_value = (Decimal("39.90"),)
        code, out, err = self.invoke("product", "get-by-sku", "A'B", "--json")
        self.assertEqual((code, json.loads(out), err), (0, {"Price": "39.90"}, ""))
        sql, params = self.cursor.execute.call_args.args
        self.assertIn("Sku = ?", sql)
        self.assertEqual(params, ["A'B"])

    def test_missing_sku(self):
        self.cursor.fetchone.return_value = None
        self.assertEqual(self.invoke("product", "get-by-sku", "X"), (1, "", "Not found\n"))

    def test_listing(self):
        self.cursor.description = [("Id",), ("Sku",), ("Name",)]
        self.cursor.fetchall.return_value = [(1, "ABC", None)]
        for args, params in [((), [50]), (("--limit", "2"), [2]), (("--limit", "0"), [])]:
            with self.subTest(args=args):
                code, out, _ = self.invoke("product", "list", "--json", *args)
                self.assertEqual(code, 0)
                self.assertEqual(json.loads(out), [{"Id": 1, "Sku": "ABC", "Name": None}])
                sql, values = self.cursor.execute.call_args.args
                self.assertEqual("TOP (?)" in sql, bool(params))
                self.assertEqual(values, params)

    def test_negative_limit(self):
        with self.assertRaises(SystemExit) as exc:
            self.invoke("product", "list", "--limit", "-1")
        self.assertEqual(exc.exception.code, 2)
        self.driver.connect.assert_not_called()

    def test_documented_dao_hook(self):
        dao = Mock()
        dao.get_hashmap.return_value = {"ABC": 42}
        from pynop import nop_tools
        with patch.object(nop_tools, "_nop_dao"), patch.object(nop_tools, "NopData"):
            NopTool.set_dao(dao)
            self.assertEqual(NopTool.get_pid_from_sku("ABC"), 42)
