"""Backward-compatible Product interface for SQL Server catalog access."""
from pynop._product_profiles import PROFILES
from pynop.catalog_schema import CatalogWriter, _columns, _report
from pynop.config import ConfigurationError

__all__ = ["PROFILES", "ProductWriter", "inspect_product"]


def inspect_product(dao):
    """Read metadata only. Report all possible series for ambiguous profiles."""
    columns = _columns(dao, "Product")
    if not columns:
        raise ConfigurationError("Product table missing or metadata unavailable")
    return _report("Product", columns)


class ProductWriter:
    """Opt-in direct SQL for a verified staging store. Each call commits separately."""

    def __init__(self, dao, version="auto"):
        self._writer = CatalogWriter(dao, version)

    def insert(self, values):
        return self._writer.insert("Product", values)

    def update(self, product_id, values):
        return self._writer.update("Product", product_id, values)
