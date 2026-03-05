// apps/ui/src/lib/suggestions/finance.ts
export const financeSuggestions = {
    primaryUsers: ["Account Holder", "Teller", "Branch Manager", "Loan Officer"],
    operatorRoles: ["Finance Admin", "Compliance Officer", "Risk Analyst"],
    externalStakeholders: ["Regulator", "KYC Vendor", "Payment Gateway", "Credit Bureau"],
    customRoleHints: "e.g. Loan Officer, Investment Advisor, Compliance Officer",
    complianceHints: ["AML/KYC compliance", "Audit logs mandatory", "Data retention ≥ 5 years"],
    integrationHints: ["Payment gateway", "KYC vendor API", "Credit bureau", "SBP / SWIFT"],
    defaultDataClasses: ["pii", "financial_info", "transaction_data"],
    defaultCapabilities: ["identity_access", "transactions", "reporting"],
};
