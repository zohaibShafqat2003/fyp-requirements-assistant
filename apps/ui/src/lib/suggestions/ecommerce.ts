// apps/ui/src/lib/suggestions/ecommerce.ts
export const ecommerceSuggestions = {
    primaryUsers: ["Buyer", "Seller", "Delivery Agent", "Guest User"],
    operatorRoles: ["Store Admin", "Product Manager", "Customer Support"],
    externalStakeholders: ["Payment Gateway", "Shipping Partner", "Return Vendor"],
    customRoleHints: "e.g. Delivery Agent, Warehouse Manager, Returns Processor",
    complianceHints: ["Consumer data protection", "Secure payment handling (PCI-ish)", "Return policy documentation"],
    integrationHints: ["Payment gateway", "Shipping API", "SMS/email notifications", "Analytics"],
    defaultDataClasses: ["pii", "transaction_data"],
    defaultCapabilities: ["identity_access", "records_management", "transactions", "search"],
};
