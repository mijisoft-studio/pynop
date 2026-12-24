"""Model snapshots from the release tags listed in docs/catalog-compatibility.md."""
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock

from pynop.catalog_schema import CatalogWriter, inspect_catalog
from pynop.cli import _parser, _run
from pynop.config import ConfigurationError
from pynop.product_schema import PROFILES

MODELS = json.loads(Path(__file__).with_name("catalog_models.json").read_text())


def fixture(version):
    tables = {"Product": PROFILES[version]}
    for table, snapshots in MODELS.items():
        tables[table] = next(s["names"].split() for s in snapshots if version in s["versions"])
    return {
        table: [dict(name=n, is_identity=n == "Id", is_computed=False, is_nullable=False,
                     default_object_id=0, generated_always_type=0) for n in names]
        for table, names in tables.items()
    }


def database(tables):
    dao = Mock()
    dao.get_list.side_effect = lambda sql, params: tables.get(params[0], [])
    return dao


class CatalogTests(unittest.TestCase):
    def test_release_intersection(self):
        for group in (["4.20", "4.30"], ["4.40", "4.50"], ["4.60"], ["4.70"], ["4.80"], ["4.90"]):
            for version in group:
                with self.subTest(version=version):
                    dao = database(fixture(version))
                    report = inspect_catalog(dao)
                    self.assertEqual(report["candidates"], group)
                    self.assertEqual(set(report["tables"]), set(MODELS) | {"Product"})
                    self.assertTrue(all(c.args[0].strip().startswith("SELECT")
                                        for c in dao.get_list.call_args_list))
                    dao.update_r_dict.assert_not_called()

    def test_incompatible_tables(self):
        tables = fixture("4.90")
        tables["Category"] = fixture("4.80")["Category"]
        dao = database(tables)
        report = inspect_catalog(dao)
        self.assertFalse(report["candidates"])
        self.assertEqual(report["tables"]["Category"]["candidates"], ["4.80"])
        with self.assertRaises(ConfigurationError):
            CatalogWriter(dao, "4.90").update("Category", 1, {"Name": "Example"})
        dao.update_r_dict.assert_not_called()

    def test_cli_missing_and_custom_columns(self):
        tables = fixture("4.90")
        del tables["StoreMapping"]
        tables["Manufacturer"].append({"name": "CartPrice"})
        for flags in ([], ["--json"]):
            with redirect_stdout(io.StringIO()) as out:
                args = _parser().parse_args(["schema", "--catalog"] + flags)
                self.assertEqual(_run(args, database(tables)), 1)
            self.assertIn("metadata unavailable", out.getvalue())
            self.assertIn("CartPrice", out.getvalue())
            if flags:
                self.assertEqual(json.loads(out.getvalue())["candidates"], [])

    def test_writes_for_all_models(self):
        for version in PROFILES:
            tables = fixture(version)
            dao = database(tables)
            writer = CatalogWriter(dao, version)
            for table in MODELS:
                with self.subTest(table=table, version=version):
                    timed = table in ("Category", "Manufacturer")
                    fields = {c["name"]: 1 for c in tables[table]
                              if c["name"] not in ("Id", "CreatedOnUtc", "UpdatedOnUtc")}
                    writer.insert(table, fields)
                    sql, params = dao.update_r_dict.call_args.args
                    self.assertIn(f"INSERT INTO [{table}]", sql)
                    self.assertEqual(sql.count("?"), len(fields))
                    self.assertEqual(len(params), len(fields))
                    self.assertEqual(sql.count("GETUTCDATE()"), 2 if timed else 0)
                    key = "Name" if "Name" in fields else next(iter(fields))
                    writer.update(table, 7, {key: "x'y"})
                    sql, params = dao.update_r_dict.call_args.args
                    self.assertIn(f"UPDATE [{table}] SET [{key}] = ?", sql)
                    self.assertTrue(sql.endswith("WHERE Id = ?"))
                    self.assertEqual(sql.count("GETUTCDATE()"), int(timed))
                    self.assertNotIn("x'y", sql)
                    self.assertEqual(params, ["x'y", 7])

    def test_reject_unsupported_fields_and_tables(self):
        dao = database(fixture("4.90"))
        writer = CatalogWriter(dao)
        with self.assertRaises(ValueError):
            writer.update("Store] --", 1, {"Name": "Bad"})
        dao.get_list.assert_not_called()
        for table, key in (("Store", "CreatedOnUtc"), ("Manufacturer", "PriceRanges"),
                           ("Category", "IncludeInTopMenu"), ("StoreMapping", "Id")):
            with self.assertRaises(ValueError):
                writer.update(table, 1, {key: 1})
        with self.assertRaises(ValueError):
            writer.insert("StoreMapping", {"StoreId": 2})
        dao.update_r_dict.assert_not_called()


DETAILS = json.loads(Path(__file__).with_name("detail_models.json").read_text())
PARENTS = ("ProductAttributeValue", "ProductAttributeCombination")


def detail_fixture(version):
    tables = fixture(version)
    for table, snapshots in DETAILS.items():
        for model in snapshots:
            if version in model["versions"]:
                tables[table] = [
                    dict(name=name, is_identity=name == "Id", is_computed=False,
                         is_nullable=version >= "4.70" and table in PARENTS and name == "PictureId",
                         default_object_id=0, generated_always_type=0)
                    for name in model["names"].split()
                ]
    return tables


class DetailTests(unittest.TestCase):
    def test_profiles_and_read_only_cli(self):
        for version in PROFILES:
            with self.subTest(version=version):
                dao = database(detail_fixture(version))
                with redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(_run(_parser().parse_args(["schema", "--details", "--json"]), dao), 0)
                report = json.loads(out.getvalue())
                self.assertEqual(report["candidates"], inspect_catalog(dao)["candidates"])
                self.assertEqual(set(report["tables"]), set(DETAILS) | set(MODELS) | {"Product"})
                for item in report["tables"].values():
                    self.assertNotIn("error", item)
                self.assertTrue(all(c.args[0].strip().startswith("SELECT")
                                    for c in dao.get_list.call_args_list))
                dao.update_r_dict.assert_not_called()

    def test_insert_update_each_release(self):
        for version in PROFILES:
            tables = detail_fixture(version)
            dao = database(tables)
            writer = CatalogWriter(dao, version)
            for table in DETAILS.keys() & tables.keys():
                with self.subTest(version=version, table=table):
                    values = {c["name"]: 1 for c in tables[table]
                              if not c["is_identity"] and not c["is_nullable"]}
                    if table == "PictureBinary":
                        values["BinaryData"] = b"\x00\xff\x10"
                    if table == "ProductAttributeCombination":
                        values["AttributesXml"] = "<Attributes />"
                    writer.insert(table, values)
                    sql, params = dao.update_r_dict.call_args.args
                    self.assertIn(f"INSERT INTO [{table}]", sql)
                    self.assertEqual(sql.count("?"), len(values))
                    self.assertEqual(params, [values[k] for k in sorted(values)])
                    self.assertNotIn("GETUTCDATE()", sql)
                    key = sorted(values)[0]
                    writer.update(table, 91, {key: values[key]})
                    sql, params = dao.update_r_dict.call_args.args
                    self.assertIn(f"UPDATE [{table}] SET [{key}] = ?", sql)
                    self.assertEqual(params, [values[key], 91])

    def test_obsolete_column_present_or_removed(self):
        for parent in PARENTS:
            tables = detail_fixture("4.70")
            dao = database(tables)
            for retained in (True, False):
                if not retained:
                    tables[parent] = [x for x in tables[parent] if x["name"] != "PictureId"]
                self.assertEqual(inspect_catalog(dao, details=True)["candidates"], ["4.70"])
                for version in ("auto", "4.70", "4.60"):
                    with self.assertRaises(ConfigurationError):
                        CatalogWriter(dao, version).update(parent, 3, {"PictureId": 4})
            dao.update_r_dict.assert_not_called()

    def test_legacy_picture_and_new_links(self):
        for parent in PARENTS:
            old = database(detail_fixture("4.60"))
            CatalogWriter(old).update(parent, 3, {"PictureId": 4})
            self.assertEqual(old.update_r_dict.call_args.args[1], [4, 3])
            new = database(detail_fixture("4.90"))
            CatalogWriter(new).insert(parent + "Picture", {parent + "Id": 3, "PictureId": 4})
            self.assertEqual(new.update_r_dict.call_args.args[1], [4, 3])

    def test_required_table_missing(self):
        tables = detail_fixture("4.80")
        del tables["ProductAttributeValuePicture"]
        dao = database(tables)
        self.assertEqual(inspect_catalog(dao)["candidates"], ["4.80"])
        self.assertFalse(inspect_catalog(dao, details=True)["candidates"])
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(_run(_parser().parse_args(["schema", "--details"]), dao), 1)
        self.assertIn("metadata unavailable", out.getvalue())

    def test_invalid_binary_and_version_specific_fields(self):
        dao = database(detail_fixture("4.30"))
        for table, key in (("PictureBinary", "BinaryData"),
                           ("SpecificationAttribute", "SpecificationAttributeGroupId"),
                           ("ProductAttributeCombination", "MinStockQuantity")):
            with self.assertRaises(ValueError):
                CatalogWriter(dao).update(table, 4, {key: "bad"})
        with self.assertRaises(ConfigurationError):
            CatalogWriter(dao).update("SpecificationAttributeGroup", 4, {"Name": "group"})
        dao.update_r_dict.assert_not_called()
