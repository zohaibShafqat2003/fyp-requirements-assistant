// apps/ui/src/lib/intake/consequenceEngine.ts
// Deterministic consequence engine: facts builder → rule evaluation → typed outputs.
// No LLM calls. All outputs are computed from IntakeV2 alone.

import type { IntakeV2 } from "@/lib/contracts/intakeSchemaV2";
import { DOMAIN_CONFIGS, getDomainConfig, type ConsequenceCategory } from "@/lib/domainConfig";
import { allRoles } from "@/lib/contracts/intakeSchemaV2";

// ── Computed facts (built once, consumed by all rules) ────────────────────────
export interface DomainFacts {
  domain:           string | null;
  region:           string | null;
  module_ids:       Set<string>;
  all_roles:        string[];
  availability:     string;
  concurrent_users: number;
  audit_logs:       boolean;
  rbac:             boolean;
  mfa:              boolean;
  rate_limits:      boolean;
  compliance_level: string;
  payment_provider: boolean;
  sms_email:        boolean;
  external_api:     boolean;
  backups:          boolean;
  dr:               boolean;
  monitoring:       boolean;
  caching:          boolean;
  output_pack:      string;
  depth:            string;
  max_stories:      number;
}

export function buildFacts(intake: IntakeV2): DomainFacts {
  const { north_star, domain, roles, capabilities, quality, output } = intake;
  return {
    domain:           domain ?? null,
    region:           north_star.region ?? null,
    module_ids:       new Set(capabilities.map(c => c.module_id)),
    all_roles:        allRoles(roles),
    availability:     quality.reliability.availability,
    concurrent_users: quality.performance.concurrent_users ?? 0,
    audit_logs:       quality.security.audit_logs,
    rbac:             quality.security.rbac,
    mfa:              quality.security.mfa,
    rate_limits:      quality.security.rate_limits,
    compliance_level: quality.compliance.level,
    payment_provider: quality.integrations.payment_provider,
    sms_email:        quality.integrations.sms_email,
    external_api:     quality.integrations.external_api,
    backups:          quality.reliability.backups,
    dr:               quality.reliability.dr,
    monitoring:       quality.reliability.monitoring,
    caching:          quality.performance.caching,
    output_pack:      output.pack,
    depth:            output.depth,
    max_stories:      output.max_stories,
  };
}

/** Check if a rule's trigger conditions are fully satisfied by the facts. */
function ruleMatches(facts: DomainFacts, trigger: Record<string, unknown>): boolean {
  if (trigger.domain        !== undefined && facts.domain !== trigger.domain) return false;
  if (trigger.region        !== undefined && facts.region !== trigger.region) return false;
  if (trigger.availability  !== undefined && facts.availability !== trigger.availability) return false;
  if (trigger.compliance_level !== undefined && facts.compliance_level !== trigger.compliance_level) return false;
  if (trigger.quality_flag  !== undefined) {
    const flag = trigger.quality_flag as string;
    if (!(facts as unknown as Record<string, unknown>)[flag]) return false;
  }
  if (trigger.integration !== undefined) {
    const int = trigger.integration as string;
    if (!(facts as unknown as Record<string, unknown>)[int]) return false;
  }
  if (trigger.module_id !== undefined && !facts.module_ids.has(trigger.module_id as string)) return false;
  if (trigger.min_users !== undefined && facts.concurrent_users < (trigger.min_users as number)) return false;
  return true;
}

// ── Output types ──────────────────────────────────────────────────────────────
export interface ConsequenceItem {
  id:          string;
  category:    ConsequenceCategory;
  consequence: string;
}

export interface DerivedEntity {
  module_id: string;
  label:     string;
  entities:  string[];
}

export interface MissingItem {
  id:      string;
  message: string;
  step:    number;  // which wizard step to fix it
}

export interface ConsequenceResult {
  consequences:  ConsequenceItem[];     // fired rules
  entities:      DerivedEntity[];       // implied DB/API entities
  missing:       MissingItem[];         // completeness gaps
  completeness:  number;                // 0–100
}

// ── Missing-item rules (always evaluated) ────────────────────────────────────
function computeMissing(intake: IntakeV2, facts: DomainFacts): MissingItem[] {
  const items: MissingItem[] = [];

  if (!intake.north_star.project_name.trim())
    items.push({ id: "name",        message: "Project name is required",         step: 1 });
  if (!intake.north_star.primary_objective.trim())
    items.push({ id: "objective",   message: "Primary objective is required",     step: 1 });
  if (!intake.domain)
    items.push({ id: "domain",      message: "Domain selection is required",      step: 2 });
  if (facts.all_roles.length === 0)
    items.push({ id: "roles",       message: "At least one role must be selected", step: 3 });
  if (intake.capabilities.length === 0)
    items.push({ id: "caps",        message: "At least one capability is required", step: 4 });

  // Capability completeness: warn if selected cap has no flows chosen
  for (const cap of intake.capabilities) {
    const hasFlows = cap.selected_flows.length > 0 || cap.custom_flows.length > 0;
    if (!hasFlows) {
      items.push({
        id:      `flow_${cap.module_id}`,
        message: `"${cap.label ?? cap.module_id}" has no flows selected — add at least one must-have flow`,
        step:    4,
      });
    }
  }

  // Finance + payments with no payment_provider toggle
  if (facts.domain === "finance" && facts.module_ids.has("payments") && !facts.payment_provider) {
    items.push({ id: "fin_payment_int", message: "Payments module selected — enable Payment Provider integration in Quality step", step: 5 });
  }

  // Healthcare + 24x7 but no DR
  if (facts.domain === "healthcare" && facts.availability === "24x7" && !facts.dr) {
    items.push({ id: "hc_dr", message: "Clinical 24×7 system — enable Disaster Recovery in Quality → Reliability", step: 5 });
  }

  // 24x7 but no monitoring (T4 compliance)
  if (facts.availability === "24x7" && !facts.monitoring) {
    items.push({ id: "monitoring_24x7", message: "24×7 availability requires monitoring — enable in Quality → Reliability", step: 5 });
  }

  // 24x7 requires RPO/RTO definition — show as missing item (T4)
  if (facts.availability === "24x7") {
    items.push({ id: "rpo_rto_24x7", message: "24×7 system — define RPO (recovery point objective) and RTO (recovery time objective) in Quality notes", step: 5 });
  }

  // Strict compliance but no audit logs
  if (facts.compliance_level === "strict" && !facts.audit_logs) {
    items.push({ id: "strict_audit", message: "Strict compliance level requires audit logging — enable in Quality → Security", step: 5 });
  }

  return items;
}

// ── Completeness score (0–100, deductive) ─────────────────────────────────────
export interface CompletenessSection {
  label: string;
  pct:   number;
}

export function computeCompleteness(intake: IntakeV2): { score: number; sections: CompletenessSection[] } {
  let total = 100;
  const sections: CompletenessSection[] = [];

  const add = (label: string, max: number, deducted: number) => {
    const d = Math.min(deducted, max);
    total -= d;
    sections.push({ label, pct: Math.round(((max - d) / max) * 100) });
  };

  const { north_star: ns, domain, roles, capabilities, quality } = intake;

  add("North Star", 25,
    (!ns.project_name.trim() ? 10 : 0) +
    (!ns.primary_objective.trim() ? 10 : 0) +
    (!ns.region ? 3 : 0) +
    (ns.audience.length === 0 ? 2 : 0)
  );

  add("Domain", 15, domain ? 0 : 15);

  add("Roles", 15,
    (roles.selected.length + roles.custom.length) === 0 ? 15 :
    (roles.selected.length + roles.custom.length) < 2   ? 5  : 0
  );

  const capCount = capabilities.length;
  const flowCount = capabilities.filter(c => c.selected_flows.length > 0 || c.custom_flows.length > 0).length;
  add("Capabilities", 25,
    capCount === 0 ? 25 :
    capCount === 1 ? 8  :
    flowCount < capCount ? (capCount - flowCount) * 4 : 0
  );

  add("Quality", 20,
    (!quality.security.rbac && !quality.security.audit_logs ? 5 : 0) +
    (quality.reliability.availability === "business_hours" ? 5 : 0) +
    (quality.compliance.level === "none" && domain === "healthcare" ? 10 : quality.compliance.level === "none" && domain === "finance" ? 8 : 0)
  );

  return { score: Math.max(0, Math.min(100, total)), sections };
}

// ── Main engine entry point ───────────────────────────────────────────────────
export function computeConsequences(intake: IntakeV2): ConsequenceResult {
  const facts  = buildFacts(intake);
  const domain = intake.domain;

  // 1. Fire domain-specific + global rules
  const fired: ConsequenceItem[] = [];
  const seen  = new Set<string>();

  if (domain && DOMAIN_CONFIGS[domain]) {
    for (const rule of DOMAIN_CONFIGS[domain].consequence_rules) {
      if (!seen.has(rule.id) && ruleMatches(facts, rule.trigger as Record<string, unknown>)) {
        fired.push({ id: rule.id, category: rule.category, consequence: rule.consequence });
        seen.add(rule.id);
      }
    }
  }

  // 2. Global cross-domain rules
  const GLOBAL_RULES: typeof DOMAIN_CONFIGS["healthcare"]["consequence_rules"] = [
    { id: "g_audit_retention",  trigger: { quality_flag: "audit_logs" },     category: "security",    consequence: "Audit log retention period should be defined (default: 7 years for finance, 6 years for healthcare, 2 years general)." },
    { id: "g_rbac_perms",       trigger: { quality_flag: "rbac" },            category: "security",    consequence: "RBAC requires role definitions, permission matrices, and a role assignment audit trail." },
    { id: "g_mfa_methods",      trigger: { quality_flag: "mfa" },             category: "security",    consequence: "MFA requires at least two supported methods (TOTP app + SMS OTP) with recovery code fallback." },
    { id: "g_24x7_rpo",         trigger: { availability: "24x7" },           category: "reliability", consequence: "24×7 availability requires explicit RPO (≤ 15 min) and RTO (≤ 1 hr) definitions in requirements." },
    { id: "g_ext_api_versioning",trigger: { integration: "external_api" },   category: "security",    consequence: "External API integrations require versioning, API key rotation policy, and rate-limit handling." },
    { id: "g_pay_pci",          trigger: { integration: "payment_provider" }, category: "compliance",  consequence: "Payment provider integration triggers PCI DSS scope — card data must be tokenised server-side." },
  ];

  for (const rule of GLOBAL_RULES) {
    if (!seen.has(rule.id) && ruleMatches(facts, rule.trigger as Record<string, unknown>)) {
      fired.push({ id: rule.id, category: rule.category, consequence: rule.consequence });
      seen.add(rule.id);
    }
  }

  // 3. Derived entities from selected capabilities
  const entities: DerivedEntity[] = [];
  if (domain) {
    const domainCfg = getDomainConfig(domain);
    for (const cap of intake.capabilities) {
      const modCfg = domainCfg?.modules.find(m => m.module_id === cap.module_id);
      if (modCfg && modCfg.entities.length > 0) {
        entities.push({ module_id: cap.module_id, label: cap.label ?? modCfg.label, entities: modCfg.entities });
      }
    }
  }

  // 4. Missing items
  const missing = computeMissing(intake, facts);

  // 5. Completeness score
  const { score } = computeCompleteness(intake);

  return { consequences: fired, entities, missing, completeness: score };
}
