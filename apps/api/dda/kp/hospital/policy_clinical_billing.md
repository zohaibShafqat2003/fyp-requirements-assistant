# kp:hospital:policies:clinical_billing

## Clinical vs Billing Separation
- Clinical decisions (diagnosis, prescriptions, lab results) must not be influenced by billing or insurance status.
- Billing users must not alter clinical records (diagnoses, prescriptions, lab results).
- Clinical users should not directly modify billing amounts or discounts.

## Access Boundaries
- Only clinical staff may update medical findings and treatment plans.
- Only billing staff may update invoices, payment status, and discounts.
- Cross-role actions should require explicit logs and approvals.

## Auditability
- All changes to bills after discharge should be logged with reason and actor.
- All voided or cancelled invoices should be traceable.

