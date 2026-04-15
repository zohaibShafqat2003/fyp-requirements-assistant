# Sprint 3A Corpus Rules

Last updated: 2026-04-15

## Goal

Define the target normalized record and quality gates for corpus shaping before implementation changes.

## Target Normalized Record (Minimum)

Every normalized record must include:

- `id`
- `domain` (`hospital`, `finance`, `ecommerce`)
- `journey` (canonical journey id)
- `persona` (canonical persona)
- `title` (action-oriented, specific)
- `story_text` or `summary`
- `source`
- `doc_kind`

Strongly recommended:

- `acceptance_criteria` (list of strings)
- `quality_tier`
- `keywords`
- `business_objective`
- `capability_group`

Current enforced normalized shape in code:

- `schema_version`
- `id`
- `domain`
- `journey`
- `persona`
- `title`
- `summary`
- `story_text`
- `body`
- `story`
- `business_objective`
- `module`
- `capability_group`
- `process_flow`
- `acceptance_criteria`
- `tags`
- `source`
- `doc_kind`
- `keywords`
- `quality_tier`
- `source_quality`
- `schema_variant`
- `schema_repair_variant`
- `derived_fields`
- `content_signature`
- `completeness_score`
- `indexable`

## Hard Rules

- Journey/persona should not be null unless genuinely unclassifiable.
- Normalization must be deterministic.
- One coherent story per chunk in builder output.
- Duplicate filtering must use stable keys and deterministic tie-breakers.

## Canonical Journey Targets

Hospital target families:

- `opd_consultation`
- `emergency_intake`
- `inpatient_admission_discharge`
- `diagnostics_lab`
- `pharmacy_dispense`
- `billing_insurance`
- `bed_ward_transfer`
- `followup_referral`
- `approvals_compliance`
- `grievance_support`

Hospital alias normalization (legacy -> canonical):

- `opd` -> `opd_consultation`
- `clinical-care` -> `opd_consultation`
- `ipd` -> `inpatient_admission_discharge`
- `labs` -> `diagnostics_lab`
- `billing` -> `billing_insurance`
- `audit_and_compliance` -> `approvals_compliance`

Finance target families:

- `account_opening`
- `account_management`
- `loan_application`
- `loan_underwriting`
- `payment_processing`
- `transaction_monitoring`
- `customer_support`
- `compliance_audit`
- `reporting_reconciliation`
- `fraud_review`

Finance alias normalization (legacy -> canonical):

- `lending` -> `loan_application`
- `finance_compliance` -> `compliance_audit`
- `reconciliation` -> `reporting_reconciliation`

Ecommerce target families:

- `browse_search`
- `cart_checkout`
- `payment`
- `order_fulfillment`
- `returns_refunds`
- `inventory_management`
- `seller_operations`
- `customer_support`
- `promotions_pricing`
- `order_tracking`

Ecommerce alias normalization (legacy -> canonical):

- `browsing` -> `browse_search`
- `checkout` -> `cart_checkout`
- `postpurchase` -> `returns_refunds`

## Canonical Persona Targets

Hospital:

- Patient
- Doctor
- Nurse
- Receptionist
- Lab Technician
- Pharmacist
- Billing Officer
- Hospital Admin

Finance:

- Customer
- Relationship Manager
- Loan Officer
- Compliance Officer
- Finance Admin
- Operations Analyst
- Auditor

Ecommerce:

- Customer
- Seller
- Warehouse Staff
- Customer Support Agent
- Store Admin
- Inventory Manager

Alias normalization examples:

- Hospital: `Healthcare Provider` -> `Doctor`, `Medical Staff` -> `Nurse`, `Admin` -> `Hospital Admin`
- Finance: `Account Holder` -> `Customer`, `Advisor` -> `Relationship Manager`, `Admin` -> `Finance Admin`
- Ecommerce: `Buyer` -> `Customer`, `Merchant` -> `Seller`, `Support` -> `Customer Support Agent`

Fallback policy (deterministic, non-null):

- hospital -> `Hospital Admin`
- finance -> `Operations Analyst`
- ecommerce -> `Customer`

## Quality Gates (Pre-Build)

- Journey null rate <= 5%
- Persona null rate <= 5%
- Duplicate title ratio <= 10%
- Minimum rows:
  - hospital >= 300
  - finance >= 100
  - ecommerce >= 80
