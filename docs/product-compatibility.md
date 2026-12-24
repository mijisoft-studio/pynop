# SQL Server Product audit

Compared public scalar auto-properties of each tagged Product model plus inherited Id.
Reviewed the corresponding mapping for ignored properties and explicit constraints.
Counts include Id and both timestamps. The last column lists fields outside the
101 shared names. T denotes IsTelecommunicationsOrBroadcastingOrElectronicServices.

| Series | Model | Data layer | Count | Additional fields |
| --- | --- | --- | ---: | --- |
| 4.20 | [release-4.20](https://github.com/nopSolutions/nopCommerce/blob/release-4.20/src/Libraries/Nop.Core/Domain/Catalog/Product.cs) | [Mapping](https://github.com/nopSolutions/nopCommerce/blob/release-4.20/src/Libraries/Nop.Data/Mapping/Catalog/ProductMap.cs) | 104 | T, HasTierPrices, HasDiscountsApplied |
| 4.30 | [release-4.30](https://github.com/nopSolutions/nopCommerce/blob/release-4.30/src/Libraries/Nop.Core/Domain/Catalog/Product.cs) | [Mapping](https://github.com/nopSolutions/nopCommerce/blob/release-4.30/src/Libraries/Nop.Data/Mapping/Builders/Catalog/ProductBuilder.cs) | 104 | T, HasTierPrices, HasDiscountsApplied |
| 4.40 | [release-4.40](https://github.com/nopSolutions/nopCommerce/blob/release-4.40/src/Libraries/Nop.Core/Domain/Catalog/Product.cs) | [Mapping](https://github.com/nopSolutions/nopCommerce/blob/release-4.40/src/Libraries/Nop.Data/Mapping/Builders/Catalog/ProductBuilder.cs) | 104 | T, HasTierPrices, HasDiscountsApplied |
| 4.50 | [release-4.50.0](https://github.com/nopSolutions/nopCommerce/blob/release-4.50.0/src/Libraries/Nop.Core/Domain/Catalog/Product.cs) | [Mapping](https://github.com/nopSolutions/nopCommerce/blob/release-4.50.0/src/Libraries/Nop.Data/Mapping/Builders/Catalog/ProductBuilder.cs) | 104 | T, HasTierPrices, HasDiscountsApplied |
| 4.60 | [release-4.60](https://github.com/nopSolutions/nopCommerce/blob/release-4.60/src/Libraries/Nop.Core/Domain/Catalog/Product.cs) | [Mapping](https://github.com/nopSolutions/nopCommerce/blob/release-4.60/src/Libraries/Nop.Data/Mapping/Builders/Catalog/ProductBuilder.cs) | 104 | T, HasTierPrices, HasDiscountsApplied |
| 4.70 | [release-4.70.0](https://github.com/nopSolutions/nopCommerce/blob/release-4.70.0/src/Libraries/Nop.Core/Domain/Catalog/Product.cs) | [Mapping](https://github.com/nopSolutions/nopCommerce/blob/release-4.70.0/src/Libraries/Nop.Data/Mapping/Builders/Catalog/ProductBuilder.cs) | 104 | DisplayAttributeCombinationImagesOnly, HasTierPrices, HasDiscountsApplied |
| 4.80 | [release-4.80.0](https://github.com/nopSolutions/nopCommerce/blob/release-4.80.0/src/Libraries/Nop.Core/Domain/Catalog/Product.cs) | [Mapping](https://github.com/nopSolutions/nopCommerce/blob/release-4.80.0/src/Libraries/Nop.Data/Mapping/Builders/Catalog/ProductBuilder.cs) | 102 | DisplayAttributeCombinationImagesOnly |
| 4.90 | [release-4.90.0](https://github.com/nopSolutions/nopCommerce/blob/release-4.90.0/src/Libraries/Nop.Core/Domain/Catalog/Product.cs) | [Mapping](https://github.com/nopSolutions/nopCommerce/blob/release-4.90.0/src/Libraries/Nop.Data/Mapping/Builders/Catalog/ProductBuilder.cs) | 104 | DisplayAttributeCombinationImagesOnly, AgeVerification, MinimumAgeToPurchase |

The 4.20–4.60 names are identical. A column match identifies candidates, never an
installed patch level. A customized or partly upgraded store can mimic another
release. Check the application's version separately. These sources describe models,
not every deployed migration, column type, constraint, trigger or plugin.

Both legacy product templates include CartPrice, absent from every model above.
The 4_4 insert omits eight optional model fields, including MetaKeywords and date
ranges. The 4_8 insert also omits them. Neither template covers the 4.70 mix
or supplies 4.90 age settings. Keep legacy templates for matching custom stores.
Audit PictureEtag and Product_Package_Upc separately before using image or package
helpers. This comparison covers Product only.

## Staging verification still required

For each series install a clean SQL Server copy, run the schema check, insert a
complete unpublished fixture with valid store-specific IDs, then update its price.
Read it back through nopCommerce and confirm other fields are unchanged. Repeat
with CartPrice on a customized copy. Check rollback or restore using a disposable
database. Direct SQL bypasses application events, validation and cache invalidation.
