# SQL Server catalog compatibility

Run `nopcommerce schema --catalog --json` using a read-only account on SQL Server
2016 or later. The CLI queries sys.columns for each table and returns a common
candidate list plus individual reports. Exit code 1 means no common series, missing
metadata or a connection error. Check stderr for connection problems. The original
`schema` command still checks Product alone.

| Matching series | Category | Manufacturer | Store | Change since prior group |
| --- | ---: | ---: | ---: | --- |
| 4.20 and 4.30 | 22 | 19 | 11 | PriceRanges in Category and Manufacturer |
| 4.40 and 4.50 | 25 | 22 | 11 | PriceRangeFiltering, PriceFrom, PriceTo and ManuallyPriceRange replace PriceRanges |
| 4.60 | 25 | 22 | 17 | Store adds DefaultMetaKeywords, DefaultMetaDescription, DefaultTitle, HomepageTitle, HomepageDescription and Deleted |
| 4.70 | 25 | 22 | 17 | Product changes distinguish this series |
| 4.80 | 26 | 22 | 17 | Category adds RestrictFromVendors |
| 4.90 | 25 | 22 | 17 | Category drops IncludeInTopMenu |

Counts include Id. Product_Category_Mapping and Product_Manufacturer_Mapping each
have five columns including IsFeaturedProduct and DisplayOrder. StoreMapping has
Id, EntityId, EntityName and StoreId. These names stayed constant. Only Product
allows an optional CartPrice extension.

## Using the Python API

With an open AutoDao on a disposable staging database, check the series you expect
before writing. An empty candidate list can indicate mixed migrations or custom
columns. Inspect the individual table reports before continuing.

```python
from pynop.catalog_schema import CatalogWriter, inspect_catalog

report = inspect_catalog(dao)
if "4.80" not in report["candidates"]:
    raise RuntimeError(report["tables"])

writer = CatalogWriter(dao, version="4.80")
# Example only. Substitute existing IDs from the staging database.
# writer.update("Category", 12, {"DisplayOrder": 3})
# writer.insert("Product_Category_Mapping", {
#     "ProductId": 91, "CategoryId": 12, "DisplayOrder": 1, "IsFeaturedProduct": False
# })
```

Each insert or update rechecks only the target table. Auto mode accepts any known
layout for that table. An explicit version checks the selected series. Each call
commits separately and returns the affected row or None for an unmatched update.
Only Product, Category and Manufacturer receive automatic UTC timestamps.
Mappings are ordinary rows. Check for existing links and validate referenced IDs
before inserting. StoreMapping alone does not change LimitedToStores. Direct SQL
bypasses application validation, URL generation, events and cache invalidation.

## Evidence and limits

The [Product audit](product-compatibility.md) links the eight official Git tags.
For each tag, the snapshots in tests/catalog_models.json record scalar properties
plus inherited Id from Nop.Core/Domain/Catalog (Category, Manufacturer,
ProductCategory, ProductManufacturer) and Nop.Core/Domain/Stores (Store,
StoreMapping). Exclude navigation properties. Physical mapping names come from
Nop.Data/Mapping/NopMappingDefaults.cs in 4.20 and BaseNameCompatibility.cs in
later tags. These are model comparisons, not live database certification.

Before deployment, run the check against each actual staging database. Verify
required values, column types, lengths, triggers, constraints and permissions.
Test inserting and editing unpublished fixtures and mapping them to staging
products and stores. Read results through nopCommerce and confirm storefront
visibility after cache refresh. Restore the staging copy after testing.

## Pictures, attributes and specifications

Run `nopcommerce schema --details --json` to include the seven core tables and
14 additional table names. Only tables expected for a release are required.
The check reads metadata only. It does not read image bytes or product XML.

| Series | Expected tables including core | Changes |
| --- | ---: | --- |
| 4.20–4.30 | 18 | Direct PictureId on values and combinations |
| 4.40–4.60 | 19 | SpecificationAttributeGroup, SpecificationAttributeGroupId on specifications, and MinStockQuantity on combinations |
| 4.70–4.90 | 21 | ProductAttributeValuePicture and ProductAttributeCombinationPicture link rows |

The report lists `absent_in` for tables missing from older versions. A missing
table may also mean insufficient metadata permissions. If no shared candidate
remains, inspect the table reports and check access before assuming a migration
is needed. Omit `--details` and use `--catalog` for the original seven-table check.

Use the physical table names with CatalogWriter.

| Purpose | SQL Server tables |
| --- | --- |
| Images | Picture, PictureBinary, Product_Picture_Mapping |
| Attributes | ProductAttribute, Product_ProductAttribute_Mapping, PredefinedProductAttributeValue, ProductAttributeValue, ProductAttributeCombination |
| Picture links since 4.70 | ProductAttributeValuePicture, ProductAttributeCombinationPicture |
| Specifications | SpecificationAttribute, SpecificationAttributeOption, Product_SpecificationAttribute_Mapping, SpecificationAttributeGroup (4.40+) |

For example, on a disposable staging copy with the indicated existing IDs, the
following operations link a picture to an attribute value and enable filtering
on an existing product specification mapping.

```python
report = inspect_catalog(dao, details=True)
if "4.80" not in report["candidates"]:
    raise RuntimeError(report["tables"])
writer = CatalogWriter(dao, version="4.80")
# Check that the link does not already exist before inserting.
# writer.insert("ProductAttributeValuePicture", {"ProductAttributeValueId": 42, "PictureId": 9})
# writer.update("Product_SpecificationAttribute_Mapping", 61, {"AllowFiltering": True})
```

For 4.70 onward the two parent models mark PictureId obsolete. The checker
accepts its presence or absence. Use the link tables even when the old column
remains. ImageSquaresPictureId is separate. For 4.20–4.60 the writer permits a
direct PictureId only when it is non-nullable and the link table is not visible.

Pass bytes or bytearray for PictureBinary.BinaryData. The update key is the
PictureBinary row Id, not its PictureId. Confirm that the store uses database
image storage. These operations do not write external files, create thumbnails,
validate AttributesXml, check duplicate links or synchronize caches. Each call
commits independently. The legacy PictureEtag helper remains outside this audit.

The snapshots in tests/detail_models.json use the same Git tags as the Product
audit. Picture and PictureBinary come from Nop.Core/Domain/Media and the remaining
models from Nop.Core/Domain/Catalog. ProductPicture, ProductAttributeMapping and
ProductSpecificationAttribute use the physical mapping names recorded above.
See the upstream [attribute value](https://github.com/nopSolutions/nopCommerce/blob/release-4.70.0/src/Libraries/Nop.Core/Domain/Catalog/ProductAttributeValue.cs)
and [combination](https://github.com/nopSolutions/nopCommerce/blob/release-4.70.0/src/Libraries/Nop.Core/Domain/Catalog/ProductAttributeCombination.cs)
models for the transition to link tables.
