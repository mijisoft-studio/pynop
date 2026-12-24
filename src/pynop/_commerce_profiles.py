"""SQL Server column names for customer, sales and warehouse data."""


def _fields(names):
    return frozenset(names.split())


_BASE = {
    "Customer": _fields("""
        Active AdminComment AffiliateId BillingAddress_Id CannotLoginUntilDateUtc
        CreatedOnUtc CustomerGuid Deleted Email EmailToRevalidate FailedLoginAttempts
        HasShoppingCartItems Id IsSystemAccount IsTaxExempt LastActivityDateUtc
        LastIpAddress LastLoginDateUtc RegisteredInStoreId RequireReLogin
        ShippingAddress_Id SystemName Username VendorId
    """),
    "CustomerRole": _fields("""
        Active DefaultTaxDisplayTypeId EnablePasswordLifetime FreeShipping Id IsSystemRole
        Name OverrideTaxDisplayType PurchasedWithProductId SystemName TaxExempt
    """),
    "Customer_CustomerRole_Mapping": _fields("""
        Customer_Id CustomerRole_Id
    """),
    "Order": _fields("""
        AffiliateId AllowStoringCreditCardNumber AuthorizationTransactionCode
        AuthorizationTransactionId AuthorizationTransactionResult BillingAddressId
        CaptureTransactionId CaptureTransactionResult CardCvv2 CardExpirationMonth
        CardExpirationYear CardName CardNumber CardType CheckoutAttributeDescription
        CheckoutAttributesXml CreatedOnUtc CurrencyRate CustomOrderNumber CustomValuesXml
        CustomerCurrencyCode CustomerId CustomerIp CustomerLanguageId
        CustomerTaxDisplayTypeId Deleted Id MaskedCreditCardNumber OrderDiscount OrderGuid
        OrderShippingExclTax OrderShippingInclTax OrderStatusId
        OrderSubTotalDiscountExclTax OrderSubTotalDiscountInclTax OrderSubtotalExclTax
        OrderSubtotalInclTax OrderTax OrderTotal PaidDateUtc
        PaymentMethodAdditionalFeeExclTax PaymentMethodAdditionalFeeInclTax
        PaymentMethodSystemName PaymentStatusId PickupAddressId PickupInStore
        RefundedAmount RewardPointsHistoryEntryId ShippingAddressId ShippingMethod
        ShippingRateComputationMethodSystemName ShippingStatusId StoreId
        SubscriptionTransactionId TaxRates VatNumber
    """),
    "OrderItem": _fields("""
        AttributeDescription AttributesXml DiscountAmountExclTax DiscountAmountInclTax
        DownloadCount Id IsDownloadActivated ItemWeight LicenseDownloadId OrderId
        OrderItemGuid OriginalProductCost PriceExclTax PriceInclTax ProductId Quantity
        RentalEndDateUtc RentalStartDateUtc UnitPriceExclTax UnitPriceInclTax
    """),
    "OrderNote": _fields("""
        CreatedOnUtc DisplayToCustomer DownloadId Id Note OrderId
    """),
    "Warehouse": _fields("""
        AddressId AdminComment Id Name
    """),
    "ProductWarehouseInventory": _fields("""
        Id ProductId ReservedQuantity StockQuantity WarehouseId
    """),
    "StockQuantityHistory": _fields("""
        CombinationId CreatedOnUtc Id Message ProductId QuantityAdjustment StockQuantity
        WarehouseId
    """),
    "Shipment": _fields("""
        AdminComment CreatedOnUtc DeliveryDateUtc Id OrderId ShippedDateUtc TotalWeight
        TrackingNumber
    """),
    "ShipmentItem": _fields("""
        Id OrderItemId Quantity ShipmentId WarehouseId
    """),
}

COMMERCE_TABLES = tuple(_BASE)


def commerce_profiles(version):
    tables = _BASE.copy()
    if version >= "4.30":
        tables["Order"] |= {"RedeemedRewardPointsEntryId"}
    if version >= "4.50":
        tables["Shipment"] |= {"ReadyForPickupDateUtc"}
    if version >= "4.60":
        tables["Customer"] |= _fields("""
            City Company CountryId County CurrencyId CustomCustomerAttributesXML DateOfBirth
            Fax FirstName Gender LanguageId LastName Phone StateProvinceId StreetAddress
            StreetAddress2 TaxDisplayTypeId TimeZoneId VatNumber VatNumberStatusId ZipPostalCode
        """)
    if version >= "4.80":
        tables["Customer"] |= {"MustChangePassword"}
    return tables
