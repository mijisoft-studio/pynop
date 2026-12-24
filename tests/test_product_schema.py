import hashlib
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock

from pynop.cli import _parser, _run
from pynop.config import ConfigurationError
from pynop.product_schema import PROFILES, ProductWriter, inspect_product


def catalog(version="4.80", extra=()):
    dao = Mock()
    dao.get_list.return_value = [
        dict(name=name, is_identity=name == "Id", is_nullable=name == "Sku",
             is_computed=False, default_object_id=0, generated_always_type=0)
        for name in sorted(PROFILES[version].union(extra))
    ]
    return dao


class ProductTests(unittest.TestCase):
    def test_release_models(self):
        # Sorted scalar property names and Id from the tags in docs/product-compatibility.md.
        early = "e22061740b219b721b629f399431df7c0b97637866aef76205f223fe9b94e584"
        expected = {
            **{v: early for v in ("4.20", "4.30", "4.40", "4.50", "4.60")},
            "4.70": "514cf5c4de67b5ea52edbe3b41bfe0ef982cd94b85041d06c4eff7a94b5ca957",
            "4.80": "ebbb460be00801e1d860857a37ff5a55e78052bcbad2a93f33a5f685886390c4",
            "4.90": "40a2ace78e22b4a5ece37bc9134f3068b37908087f9bba76136a4b6370b75345",
        }
        self.assertEqual(expected, {
            v: hashlib.sha256(" ".join(sorted(names)).encode()).hexdigest()
            for v, names in PROFILES.items()
        })

    def test_schema_cli_read_only(self):
        dao = catalog("4.20", ["CartPrice"])
        args = _parser().parse_args(["schema", "--json"])
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(_run(args, dao), 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report["candidates"], ["4.20", "4.30", "4.40", "4.50", "4.60"])
        self.assertTrue(report["cart_price"])
        self.assertEqual(len(dao.method_calls), 1)
        self.assertTrue(dao.get_list.call_args.args[0].strip().startswith("SELECT"))

    def test_unknown_schema(self):
        dao = catalog(extra=["Custom"])
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(_run(_parser().parse_args(["schema"]), dao), 1)
        self.assertIn("Custom", out.getvalue())
        with self.assertRaises(ConfigurationError):
            ProductWriter(dao).update(1, {"Name": "x"})
        dao.update_r_dict.assert_not_called()

    def test_insert_each_profile(self):
        for version, columns in PROFILES.items():
            with self.subTest(version=version):
                dao = catalog(version)
                values = {key: 0 for key in columns - {"Id", "CreatedOnUtc", "UpdatedOnUtc", "Sku"}}
                values["Name"] = "O'Connor"
                ProductWriter(dao, version).insert(values)
                sql, args = dao.update_r_dict.call_args.args
                self.assertNotIn("CartPrice", sql)
                self.assertNotIn(values["Name"], sql)
                self.assertEqual(sql.count("?"), len(values))
                self.assertEqual(args, [values[key] for key in sorted(values)])
                self.assertEqual(sql.count("GETUTCDATE()"), 2)

    def test_partial_update(self):
        dao = catalog(extra=["CartPrice"])
        writer = ProductWriter(dao)
        writer.update(91, {"Sku": None, "CartPrice": 12})
        sql, params = dao.update_r_dict.call_args.args
        self.assertIn("[CartPrice] = ?, [Sku] = ?", sql)
        self.assertTrue(sql.endswith("WHERE Id = ?"))
        self.assertEqual(params, [12, None, 91])
        dao.get_list.return_value.clear()
        with self.assertRaises(ConfigurationError):
            writer.update(91, {"Name": "x"})
        dao.update_r_dict.assert_called_once()

    def test_rejected_values(self):
        dao = catalog()
        for values in ({}, {"Id": 5}, {"Name": None}, {"CartPrice": 1}, {"Name] = ?": 1}):
            with self.assertRaises(ValueError):
                ProductWriter(dao).update(1, values)
        with self.assertRaises(ConfigurationError):
            ProductWriter(dao, "4.70").update(1, {"Name": "x"})
        with self.assertRaises(ValueError):
            ProductWriter(dao).insert({"Name": "x"})
        dao.update_r_dict.assert_not_called()

    def test_age_fields_required_even_with_defaults(self):
        dao = catalog("4.90")
        for row in dao.get_list.return_value:
            row["default_object_id"] = 1
        with self.assertRaisesRegex(ValueError, "MinimumAgeToPurchase"):
            ProductWriter(dao).insert({"Name": "x", "AgeVerification": True})
        dao.update_r_dict.assert_not_called()
