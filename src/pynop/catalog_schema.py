"""Read-only catalog inspection and opt-in SQL Server writes."""
from pynop._commerce_profiles import COMMERCE_TABLES, commerce_profiles
from pynop._detail_profiles import PICTURE_LINKS, detail_profiles
from pynop.config import ConfigurationError
from pynop._product_profiles import PROFILES as PRODUCTS

_SHARED = frozenset("""
Id Name Description MetaKeywords MetaDescription MetaTitle PictureId PageSize
AllowCustomersToSelectPageSize PageSizeOptions SubjectToAcl LimitedToStores
Published Deleted DisplayOrder CreatedOnUtc UpdatedOnUtc
""".split())
_STORE = frozenset("""
Id Name Url SslEnabled Hosts DefaultLanguageId DisplayOrder CompanyName
CompanyAddress CompanyPhoneNumber CompanyVat
""".split())
_STORE_EXTRA = {"DefaultMetaKeywords", "DefaultMetaDescription", "DefaultTitle",
                "HomepageTitle", "HomepageDescription", "Deleted"}
_MAPPING = frozenset({"Id", "ProductId", "IsFeaturedProduct", "DisplayOrder"})


def _profiles(version):
    # Series have fixed-width minor components.
    pricing = ({"PriceRanges"} if version < "4.40" else
               {"PriceRangeFiltering", "PriceFrom", "PriceTo", "ManuallyPriceRange"})
    category = _SHARED | pricing | {"CategoryTemplateId", "ParentCategoryId", "ShowOnHomepage"}
    if version < "4.90":
        category |= {"IncludeInTopMenu"}
    if version >= "4.80":
        category |= {"RestrictFromVendors"}
    return {
        "Product": PRODUCTS[version],
        "Category": category,
        "Manufacturer": _SHARED | pricing | {"ManufacturerTemplateId"},
        "Store": _STORE if version < "4.60" else _STORE | _STORE_EXTRA,
        "Product_Category_Mapping": _MAPPING | {"CategoryId"},
        "Product_Manufacturer_Mapping": _MAPPING | {"ManufacturerId"},
        "StoreMapping": frozenset({"Id", "EntityId", "EntityName", "StoreId"}),
    }


_RELEASES = {v: _profiles(v) for v in PRODUCTS}
TABLES = tuple(_RELEASES["4.20"])
DETAIL_TABLES = tuple(detail_profiles("4.90"))
for _version, _tables in _RELEASES.items():
    _tables.update(detail_profiles(_version))
    _tables.update(commerce_profiles(_version))
_METADATA = """
SELECT name, is_nullable, is_identity, is_computed, default_object_id, generated_always_type
FROM sys.columns WHERE object_id = OBJECT_ID(?, N'U')
"""
_MANAGED = {"Id", "CreatedOnUtc", "UpdatedOnUtc"}


def _columns(dao, table):
    return {row["name"]: row for row in dao.get_list(_METADATA, [table])}


def _report(table, columns):
    names = set(columns)
    if table == "Product":
        names.discard("CartPrice")
    differences = {}
    absent_in = []
    for version, tables in _RELEASES.items():
        if table not in tables:
            absent_in.append(version)
            continue
        actual = names
        if table in PICTURE_LINKS and version >= "4.70":
            actual = names - {"PictureId"}
        # EF Core can materialize this 4.20 navigation property as a shadow foreign key.
        if table == "Order" and version == "4.20":
            actual = names - {"RedeemedRewardPointsEntryId"}
        expected = tables[table]
        differences[version] = (expected - actual, actual - expected)
    distances = {v: len(missing) + len(extra) for v, (missing, extra) in differences.items()}
    matches = [v for v, distance in distances.items() if not distance]
    report = {"candidates": matches, "closest": {}}
    if table == "Product":
        report["cart_price"] = "CartPrice" in columns
    if not columns:
        report["error"] = "Table missing or metadata unavailable"
        if absent_in:
            report["absent_in"] = absent_in
    elif not matches:
        for version, distance in distances.items():
            if distance == min(distances.values()):
                missing, extra = differences[version]
                report["closest"][version] = {"missing": sorted(missing), "extra": sorted(extra)}
    return report


def inspect_catalog(dao, *, details=False):
    """Return per-table diagnostics and the intersection of matching releases."""
    tables = TABLES + DETAIL_TABLES if details else TABLES
    return _inspect(dao, tables)


def inspect_store(dao):
    """Check catalog and commerce tables together without reading store data."""
    return _inspect(dao, TABLES + DETAIL_TABLES + COMMERCE_TABLES)


def _inspect(dao, tables):
    reports = {table: _report(table, _columns(dao, table)) for table in tables}
    candidates = [
        v for v in PRODUCTS if all(
            v in r["candidates"] or v in r.get("absent_in", ()) for r in reports.values()
        )
    ]
    if candidates:
        for report in reports.values():
            if "absent_in" in report:
                del report["error"]
    return {"tables": reports, "candidates": candidates}


class CatalogWriter:
    """Each operation checks its target table and commits separately."""

    def __init__(self, dao, version="auto"):
        if version != "auto" and version not in PRODUCTS:
            raise ConfigurationError("Unknown nopCommerce series")
        self.dao = dao
        self.version = version

    def _prepare(self, table, values, *, inserting):
        if type(table) is not str or table not in TABLES + DETAIL_TABLES:
            raise ValueError("Unknown catalog table")
        columns = _columns(self.dao, table)
        matches = _report(table, columns)["candidates"]
        if not matches or (self.version != "auto" and self.version not in matches):
            raise ConfigurationError(f"{table} columns do not match the requested profile")
        if not columns["Id"]["is_identity"]:
            raise ConfigurationError(f"Expected an identity {table}.Id")
        version = matches[0] if self.version == "auto" else self.version
        allowed = _RELEASES[version][table] - _MANAGED
        if table == "Product" and "CartPrice" in columns:
            allowed = allowed | {"CartPrice"}
        values = dict(values)
        if table in PICTURE_LINKS and "PictureId" in values:
            link = PICTURE_LINKS[table]
            if (version >= "4.70" or "PictureId" not in columns
                    or columns["PictureId"]["is_nullable"] or _columns(self.dao, link)):
                raise ConfigurationError(f"Legacy PictureId unavailable or ambiguous. Check {link}")
        if table == "PictureBinary" and "BinaryData" in values:
            binary = values["BinaryData"]
            if binary is not None and not isinstance(binary, (bytes, bytearray)):
                raise ValueError("BinaryData must be bytes or bytearray")
        if not values or any(type(k) is not str or k not in allowed for k in values):
            raise ValueError(f"Empty changes or unsupported {table} fields")
        for name, column in columns.items():
            if name == "Id":
                continue
            if column["is_computed"] or column["is_identity"] or column["generated_always_type"]:
                raise ConfigurationError(f"Unexpected generated column {name}")
            if name in _MANAGED:
                continue
            required = not column["is_nullable"] and not column["default_object_id"]
            if name in values:
                if values[name] is None and not column["is_nullable"]:
                    raise ValueError(f"{name} cannot be null")
            elif inserting and (required or name in {"AgeVerification", "MinimumAgeToPurchase"}):
                raise ValueError(f"Missing required field {name}")
        fields = sorted(values)
        return fields, [values[name] for name in fields], "UpdatedOnUtc" in columns

    def insert(self, table, values):
        fields, params, timestamps = self._prepare(table, values, inserting=True)
        names = [f"[{name}]" for name in fields]
        markers = ["?"] * len(fields)
        if timestamps:
            names.extend(["CreatedOnUtc", "UpdatedOnUtc"])
            markers.extend(["GETUTCDATE()", "GETUTCDATE()"])
        sql = (f"INSERT INTO [{table}] ({', '.join(names)}) "
               f"OUTPUT INSERTED.* VALUES ({', '.join(markers)})")
        return self.dao.update_r_dict(sql, params)

    def update(self, table, row_id, values):
        if type(row_id) is not int or row_id <= 0:
            raise ValueError("Expected a positive integer Id")
        fields, params, timestamps = self._prepare(table, values, inserting=False)
        assignments = [f"[{name}] = ?" for name in fields]
        if timestamps:
            assignments.append("UpdatedOnUtc = GETUTCDATE()")
        sql = (f"UPDATE [{table}] SET {', '.join(assignments)} "
               "OUTPUT INSERTED.* WHERE Id = ?")
        return self.dao.update_r_dict(sql, params + [row_id])
