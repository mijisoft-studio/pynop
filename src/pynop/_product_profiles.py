"""SQL Server Product column profiles. See docs/product-compatibility.md."""

_COMMON = frozenset("""
AdditionalShippingCharge AdminComment AllowAddingOnlyExistingAttributeCombinations
AllowBackInStockSubscriptions AllowCustomerReviews AllowedQuantities ApprovedRatingSum
ApprovedTotalReviews AutomaticallyAddRequiredProducts AvailableEndDateTimeUtc
AvailableForPreOrder AvailableStartDateTimeUtc BackorderModeId BasepriceAmount
BasepriceBaseAmount BasepriceBaseUnitId BasepriceEnabled BasepriceUnitId CallForPrice
CreatedOnUtc CustomerEntersPrice Deleted DeliveryDateId DisableBuyButton
DisableWishlistButton DisplayOrder DisplayStockAvailability DisplayStockQuantity
DownloadActivationTypeId DownloadExpirationDays DownloadId FullDescription GiftCardTypeId
Gtin HasSampleDownload HasUserAgreement Height Id IsDownload IsFreeShipping IsGiftCard
IsRecurring IsRental IsShipEnabled IsTaxExempt Length LimitedToStores LowStockActivityId
ManageInventoryMethodId ManufacturerPartNumber MarkAsNew MarkAsNewEndDateTimeUtc
MarkAsNewStartDateTimeUtc MaxNumberOfDownloads MaximumCustomerEnteredPrice MetaDescription
MetaKeywords MetaTitle MinStockQuantity MinimumCustomerEnteredPrice Name
NotApprovedRatingSum NotApprovedTotalReviews NotReturnable NotifyAdminForQuantityBelow
OldPrice OrderMaximumQuantity OrderMinimumQuantity OverriddenGiftCardAmount
ParentGroupedProductId PreOrderAvailabilityStartDateTimeUtc Price
ProductAvailabilityRangeId ProductCost ProductTemplateId ProductTypeId Published
RecurringCycleLength RecurringCyclePeriodId RecurringTotalCycles RentalPriceLength
RentalPricePeriodId RequireOtherProducts RequiredProductIds SampleDownloadId
ShipSeparately ShortDescription ShowOnHomepage Sku StockQuantity SubjectToAcl
TaxCategoryId UnlimitedDownloads UpdatedOnUtc UseMultipleWarehouses UserAgreementText
VendorId VisibleIndividually WarehouseId Weight Width
""".split())
_FLAGS = {"HasDiscountsApplied", "HasTierPrices"}
_IMAGES = {"DisplayAttributeCombinationImagesOnly"}
_EARLY = _COMMON | _FLAGS | {"IsTelecommunicationsOrBroadcastingOrElectronicServices"}
PROFILES = {
    **{v: _EARLY for v in ("4.20", "4.30", "4.40", "4.50", "4.60")},
    "4.70": _COMMON | _FLAGS | _IMAGES,
    "4.80": _COMMON | _IMAGES,
    "4.90": _COMMON | _IMAGES | {"AgeVerification", "MinimumAgeToPurchase"},
}
