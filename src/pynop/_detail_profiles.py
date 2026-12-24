"""Column names for picture, attribute and specification tables."""

PICTURE_LINKS = {
    "ProductAttributeValue": "ProductAttributeValuePicture",
    "ProductAttributeCombination": "ProductAttributeCombinationPicture",
}


def _fields(names):
    return frozenset(names.split()) | {"Id"}


_BASE = {
    "Picture": _fields("AltAttribute IsNew MimeType SeoFilename TitleAttribute VirtualPath"),
    "PictureBinary": _fields("BinaryData PictureId"),
    "Product_Picture_Mapping": _fields("DisplayOrder PictureId ProductId"),
    "ProductAttribute": _fields("Description Name"),
    "Product_ProductAttribute_Mapping": _fields("""
        AttributeControlTypeId ConditionAttributeXml DefaultValue DisplayOrder IsRequired
        ProductAttributeId ProductId TextPrompt ValidationFileAllowedExtensions
        ValidationFileMaximumSize ValidationMaxLength ValidationMinLength
    """),
    "ProductAttributeValue": _fields("""
        AssociatedProductId AttributeValueTypeId ColorSquaresRgb Cost CustomerEntersQty
        DisplayOrder ImageSquaresPictureId IsPreSelected Name PictureId PriceAdjustment
        PriceAdjustmentUsePercentage ProductAttributeMappingId Quantity WeightAdjustment
    """),
    "PredefinedProductAttributeValue": _fields("""
        Cost DisplayOrder IsPreSelected Name PriceAdjustment PriceAdjustmentUsePercentage
        ProductAttributeId WeightAdjustment
    """),
    "ProductAttributeCombination": _fields("""
        AllowOutOfStockOrders AttributesXml Gtin ManufacturerPartNumber NotifyAdminForQuantityBelow
        OverriddenPrice PictureId ProductId Sku StockQuantity
    """),
    "SpecificationAttribute": _fields("DisplayOrder Name"),
    "SpecificationAttributeOption": _fields("ColorSquaresRgb DisplayOrder Name SpecificationAttributeId"),
    "Product_SpecificationAttribute_Mapping": _fields("""
        AllowFiltering AttributeTypeId CustomValue DisplayOrder ProductId ShowOnProductPage
        SpecificationAttributeOptionId
    """),
}


def detail_profiles(version):
    tables = _BASE.copy()
    if version >= "4.40":
        tables["SpecificationAttributeGroup"] = _fields("DisplayOrder Name")
        tables["SpecificationAttribute"] |= {"SpecificationAttributeGroupId"}
        tables["ProductAttributeCombination"] |= {"MinStockQuantity"}
    if version >= "4.70":
        for parent, link in PICTURE_LINKS.items():
            tables[link] = _fields(f"PictureId {parent}Id")
            # Some installs retain the nullable migration column.
            tables[parent] -= {"PictureId"}
    return tables
