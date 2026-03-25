// apps/ui/src/lib/domainConfig.ts
// Source of truth for all domain-reactive UI behaviour.
// Bump DOMAIN_CONFIG_VERSION whenever modules, entities, or rules change.

export const DOMAIN_CONFIG_VERSION = "2026-03-04";

export type DomainId = "healthcare" | "finance" | "ecommerce";

export type ConsequenceCategory =
  | "security"
  | "performance"
  | "reliability"
  | "compliance"
  | "entity"
  | "suggestion"
  | "missing";

// ── Rule trigger: all present fields must match (AND logic) ───────────────────
export interface RuleTrigger {
  domain?:            DomainId;
  module_id?:         string;        // any selected capability
  region?:            string;        // e.g. "usa", "uk_eu"
  quality_flag?:      string;        // "audit_logs" | "rbac" | "mfa" | "dr" | etc.
  availability?:      string;        // "24x7" | "extended"
  compliance_level?:  string;        // "strict" | "basic"
  integration?:       string;        // "payment_provider" | "sms_email"
  min_users?:         number;        // concurrent_users >= this
}

export interface ConsequenceRule {
  id:          string;
  trigger:     RuleTrigger;
  category:    ConsequenceCategory;
  consequence: string;
}

export interface ModuleConfig {
  module_id:        string;
  label:            string;
  description:      string;
  suggested_flows:  string[];
  entities:         string[];   // implied DB tables / API resources
  integration_hints?: string[];
}

export interface DomainConfig {
  domain_config_version: string;
  label:                 string;
  emoji:                 string;
  description:           string;
  suggested_roles:       string[];
  modules:               ModuleConfig[];
  compliance_defaults: {
    audit_logs:        boolean;
    compliance_level:  "none" | "basic" | "strict";
    data_classes:      string[];
  };
  consequence_rules: ConsequenceRule[];
}

// ── Healthcare ────────────────────────────────────────────────────────────────
const HEALTHCARE: DomainConfig = {
  domain_config_version: DOMAIN_CONFIG_VERSION,
  label: "Healthcare",
  emoji: "🏥",
  description: "EHR, clinical workflows, telemedicine, prescriptions, patient management",
  suggested_roles: ["Patient", "Doctor", "Nurse", "Receptionist", "Lab Technician", "Pharmacist", "Admin", "Auditor"],
  compliance_defaults: { audit_logs: true, compliance_level: "strict", data_classes: ["health_data", "pii"] },
  modules: [
    {
      module_id: "ehr",
      label: "EHR / Patient Records",
      description: "Create, view, update, and manage electronic health records",
      suggested_flows: ["create_patient", "view_record", "update_record", "discharge", "transfer"],
      entities: ["Patient", "Encounter", "MedicalRecord", "Diagnosis", "Allergy"],
    },
    {
      module_id: "appointments",
      label: "Appointments",
      description: "Booking, cancellation, rescheduling, and reminders",
      suggested_flows: ["book", "cancel", "reschedule", "send_reminder", "walk_in"],
      entities: ["Appointment", "Slot", "Provider", "Location"],
    },
    {
      module_id: "prescriptions",
      label: "Prescriptions",
      description: "Issue, fill, track, and refill prescriptions",
      suggested_flows: ["issue", "fill", "track", "refill", "cancel"],
      entities: ["Prescription", "Medication", "Dosage", "Pharmacy"],
      integration_hints: ["pharmacy_system", "drug_database"],
    },
    {
      module_id: "telemedicine",
      label: "Telemedicine",
      description: "Video consultations and async messaging between patient and provider",
      suggested_flows: ["schedule_video", "join_session", "send_message", "share_documents"],
      entities: ["VideoSession", "ChatThread", "SharedDocument"],
      integration_hints: ["video_provider", "secure_messaging"],
    },
    {
      module_id: "billing",
      label: "Billing & Claims",
      description: "Invoicing, insurance claims, and payment processing",
      suggested_flows: ["generate_invoice", "submit_claim", "process_payment", "refund"],
      entities: ["Invoice", "Claim", "InsurancePolicy", "Payment"],
      integration_hints: ["insurance_gateway", "payment_provider"],
    },
    {
      module_id: "lab_results",
      label: "Lab Results",
      description: "Order tests, receive results, and notify providers",
      suggested_flows: ["order_test", "receive_result", "notify_provider", "flag_critical"],
      entities: ["LabOrder", "LabResult", "TestType", "CriticalFlag"],
    },
  ],
  consequence_rules: [
    { id: "hc_hipaa_us",     trigger: { domain: "healthcare", region: "usa" },           category: "compliance",  consequence: "HIPAA compliance required — PHI encryption, BAA agreements, and breach notification rules apply." },
    { id: "hc_gdpr_eu",      trigger: { domain: "healthcare", region: "uk_eu" },          category: "compliance",  consequence: "GDPR + UK GDPR apply — explicit consent for health data, right-to-erasure, and DPA reporting." },
    { id: "hc_ehr_audit",    trigger: { module_id: "ehr" },                               category: "security",    consequence: "EHR access must be audit-logged with non-repudiable, tamper-evident records per record." },
    { id: "hc_tele_avail",   trigger: { module_id: "telemedicine" },                      category: "reliability", consequence: "Telemedicine requires real-time availability SLA; video session failure must gracefully degrade to async." },
    { id: "hc_rx_drug",      trigger: { module_id: "prescriptions" },                     category: "entity",      consequence: "Prescription module implies Medication, Dosage, and Pharmacy entities. Drug interaction checking should be considered." },
    { id: "hc_billing_pci",  trigger: { module_id: "billing", integration: "payment_provider" }, category: "compliance", consequence: "Payment collection in healthcare triggers PCI DSS scope — card data must not be stored; use tokenisation." },
    { id: "hc_24x7_ha",      trigger: { domain: "healthcare", availability: "24x7" },     category: "reliability", consequence: "Clinical system with 24×7 uptime requires HA deployment, failover < 60s, and RPO/RTO definitions." },
  ],
};

// ── Finance ───────────────────────────────────────────────────────────────────
const FINANCE: DomainConfig = {
  domain_config_version: DOMAIN_CONFIG_VERSION,
  label: "Finance",
  emoji: "💰",
  description: "Banking, payments, KYC/AML, ledger, compliance, and transaction management",
  suggested_roles: ["Customer", "Teller", "Loan Officer", "Compliance Officer", "Auditor", "Risk Manager", "Admin"],
  compliance_defaults: { audit_logs: true, compliance_level: "strict", data_classes: ["financial_info", "transaction_data", "pii"] },
  modules: [
    {
      module_id: "kyc_aml",
      label: "KYC / AML",
      description: "Know-Your-Customer onboarding and Anti-Money-Laundering monitoring",
      suggested_flows: ["submit_identity", "verify_documents", "risk_score", "flag_suspicious"],
      entities: ["KYCProfile", "IdentityDocument", "RiskScore", "SuspiciousActivityReport"],
      integration_hints: ["identity_verification", "sanctions_list"],
    },
    {
      module_id: "accounts",
      label: "Account Management",
      description: "Open, maintain, and close financial accounts",
      suggested_flows: ["open_account", "view_balance", "update_info", "close_account", "freeze"],
      entities: ["Account", "AccountHolder", "AccountType", "Statement"],
    },
    {
      module_id: "transactions",
      label: "Transactions",
      description: "Deposits, withdrawals, transfers, and transaction history",
      suggested_flows: ["deposit", "withdraw", "transfer", "view_history", "dispute"],
      entities: ["Transaction", "Ledger", "LedgerEntry", "TransactionStatus"],
    },
    {
      module_id: "payments",
      label: "Payments",
      description: "Bill payments, peer-to-peer transfers, and payment gateway integration",
      suggested_flows: ["pay_bill", "send_money", "schedule_payment", "cancel_payment"],
      entities: ["Payment", "PaymentOrder", "Beneficiary", "PaymentMethod"],
      integration_hints: ["payment_gateway", "sms_otp"],
    },
    {
      module_id: "loans",
      label: "Loans & Credit",
      description: "Loan applications, approvals, disbursements, and repayments",
      suggested_flows: ["apply", "review", "approve", "disburse", "repay", "restructure"],
      entities: ["LoanApplication", "LoanAccount", "RepaymentSchedule", "Collateral"],
    },
    {
      module_id: "statements",
      label: "Statements & Reports",
      description: "Generate and download account statements and audit reports",
      suggested_flows: ["generate_statement", "download_pdf", "schedule_email"],
      entities: ["Statement", "ReportTemplate", "AuditLog"],
    },
    {
      module_id: "approvals",
      label: "Approval Workflow",
      description: "Multi-level authorization for high-value or sensitive operations",
      suggested_flows: ["submit_request", "first_approval", "second_approval", "reject", "escalate"],
      entities: ["ApprovalRequest", "ApprovalLevel", "Approver", "AuditTrail"],
    },
  ],
  consequence_rules: [
    { id: "fin_pci",          trigger: { module_id: "payments", integration: "payment_provider" }, category: "compliance",  consequence: "PCI DSS scope applies — card data must be tokenised; never log raw card numbers. Quarterly ASV scans required." },
    { id: "fin_kyc_aml",     trigger: { module_id: "kyc_aml" },                                    category: "compliance",  consequence: "AML/KYC regulations require Suspicious Activity Reports (SAR), transaction monitoring, and customer risk scoring." },
    { id: "fin_pk_reg",      trigger: { domain: "finance", region: "pakistan" },                    category: "compliance",  consequence: "SBP regulations apply — financial reporting requirements and local data residency rules must be followed." },
    { id: "fin_us_reg",      trigger: { domain: "finance", region: "usa" },                         category: "compliance",  consequence: "US regulations (BSA, FinCEN) apply — AML program, SAR filing, and record retention ≥ 5 years required." },
    { id: "fin_eu_gdpr",     trigger: { domain: "finance", region: "uk_eu" },                       category: "compliance",  consequence: "PSD2 + GDPR apply — open banking API obligations, strong customer authentication (SCA), and data subject rights." },
    { id: "fin_tx_immute",   trigger: { module_id: "transactions" },                                category: "security",    consequence: "Transaction records must be immutable after posting; ledger entries require dual-control and audit trail." },
    { id: "fin_24x7_avail",  trigger: { domain: "finance", availability: "24x7" },                  category: "reliability", consequence: "Financial platform with 24×7 uptime requires Active-Active DB, RPO ≤ 15min, RTO ≤ 1hr." },
    { id: "fin_audit_strict",trigger: { domain: "finance", quality_flag: "audit_logs" },            category: "security",    consequence: "All financial operations must produce tamper-evident audit records retained for ≥ 7 years." },
    { id: "fin_perf_conc",   trigger: { domain: "finance", min_users: 500 },                        category: "performance", consequence: "High-concurrency financial platform requires connection pooling, distributed caching, and rate limiting per user." },
  ],
};

// ── E-commerce ────────────────────────────────────────────────────────────────
const ECOMMERCE: DomainConfig = {
  domain_config_version: DOMAIN_CONFIG_VERSION,
  label: "E-commerce",
  emoji: "🛒",
  description: "Catalog, cart, checkout, orders, inventory, and seller management",
  suggested_roles: ["Buyer", "Seller", "Guest", "Support Agent", "Warehouse Staff", "Delivery Partner", "Admin"],
  compliance_defaults: { audit_logs: false, compliance_level: "basic", data_classes: ["pii", "transaction_data"] },
  modules: [
    {
      module_id: "catalog",
      label: "Product Catalog",
      description: "Product listing, search, categories, and pricing",
      suggested_flows: ["browse", "search", "filter", "view_product", "compare"],
      entities: ["Product", "Category", "Price", "ProductImage", "Review"],
    },
    {
      module_id: "cart",
      label: "Shopping Cart",
      description: "Add, update, and remove items; save for later",
      suggested_flows: ["add_item", "update_quantity", "remove_item", "save_for_later", "apply_coupon"],
      entities: ["Cart", "CartItem", "Coupon", "Discount"],
    },
    {
      module_id: "checkout",
      label: "Checkout",
      description: "Address entry, payment, and order confirmation",
      suggested_flows: ["enter_address", "select_payment", "review_order", "place_order", "confirm"],
      entities: ["CheckoutSession", "ShippingAddress", "PaymentMethod", "OrderSummary"],
      integration_hints: ["payment_gateway", "address_validation"],
    },
    {
      module_id: "orders",
      label: "Order Management",
      description: "Track, cancel, and return orders",
      suggested_flows: ["view_order", "track_shipment", "cancel_order", "request_return", "reorder"],
      entities: ["Order", "OrderItem", "OrderStatus", "ReturnRequest", "Shipment"],
    },
    {
      module_id: "inventory",
      label: "Inventory",
      description: "Stock management, low-stock alerts, and warehouse operations",
      suggested_flows: ["update_stock", "receive_stock", "transfer_stock", "low_stock_alert"],
      entities: ["InventoryItem", "Warehouse", "StockLevel", "StockMovement"],
    },
    {
      module_id: "seller_portal",
      label: "Seller Portal",
      description: "Seller onboarding, product management, and payouts",
      suggested_flows: ["register", "list_product", "manage_orders", "view_payout", "dispute"],
      entities: ["Seller", "SellerProfile", "SellerProduct", "Payout", "Commission"],
    },
    {
      module_id: "reviews_ratings",
      label: "Reviews & Ratings",
      description: "Product reviews, seller ratings, and moderation",
      suggested_flows: ["submit_review", "rate_seller", "moderate", "flag_review"],
      entities: ["Review", "Rating", "ModerationFlag"],
    },
  ],
  consequence_rules: [
    { id: "ec_pci",         trigger: { module_id: "checkout", integration: "payment_provider" }, category: "compliance",  consequence: "PCI DSS scope — card data must not be stored; use payment gateway tokenisation (Stripe/Braintree pattern)." },
    { id: "ec_gdpr_eu",     trigger: { domain: "ecommerce", region: "uk_eu" },                   category: "compliance",  consequence: "GDPR applies — cookie consent, email marketing opt-in, and right-to-erasure for customer accounts." },
    { id: "ec_inv_perf",    trigger: { module_id: "inventory", min_users: 200 },                  category: "performance", consequence: "High-volume inventory requires optimistic locking or queue-based stock reservation to prevent oversell." },
    { id: "ec_search",      trigger: { module_id: "catalog" },                                    category: "entity",      consequence: "Product catalog implies Search index (Elasticsearch/Typesense), Category tree, and Price index entities." },
    { id: "ec_seller_kyc",  trigger: { module_id: "seller_portal" },                              category: "compliance",  consequence: "Seller onboarding requires identity verification and payout tax document collection (1099/W-8 in US)." },
    { id: "ec_24x7_peak",   trigger: { domain: "ecommerce", availability: "24x7" },               category: "reliability", consequence: "E-commerce 24×7 requires CDN for catalog, circuit breakers for checkout, and cart persistence across sessions." },
    { id: "ec_mobile_perf", trigger: { domain: "ecommerce", min_users: 1000 },                    category: "performance", consequence: "High-traffic catalog requires image CDN, lazy loading, and API response caching (TTL-based)." },
  ],
};

// ── Public registry ───────────────────────────────────────────────────────────
export const DOMAIN_CONFIGS: Record<DomainId, DomainConfig> = {
  healthcare: HEALTHCARE,
  finance:    FINANCE,
  ecommerce:  ECOMMERCE,
};

/** Get config for a domain (with safe fallback). */
export function getDomainConfig(domain: DomainId | string | undefined): DomainConfig | null {
  if (!domain) return null;
  const key = domain.trim().toLowerCase() as DomainId;
  return DOMAIN_CONFIGS[key] ?? null;
}

/** Get module config by module_id from any domain. */
export function getModuleConfig(domain: DomainId, module_id: string): ModuleConfig | null {
  const cfg = DOMAIN_CONFIGS[domain];
  return cfg?.modules.find(m => m.module_id === module_id) ?? null;
}

/** Build a deterministic "custom:<slug>" ID from user input. */
export function slugifyCustomModule(label: string): string {
  const slug = label
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 40);
  return `custom:${slug}`;
}
