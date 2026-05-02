// apps/ui/src/lib/intake/compilerV2.ts
// Deterministic compiler: IntakeV2 → RichBrief.
// All arrays are sorted to guarantee same input → same output (testable).

import type { IntakeV2 }  from "@/lib/contracts/intakeSchemaV2";
import { INTAKE_VERSION, DOMAIN_CONFIG_VERSION, COMPILER_VERSION, allRoles } from "@/lib/contracts/intakeSchemaV2";
import { getDomainConfig } from "@/lib/domainConfig";

// ── Region compliance strings (deterministic, no framework names) ─────────────
const REGION_CONSTRAINT: Record<string, string> = {
  usa:         "System must comply with applicable federal and state-level privacy regulations in the United States.",
  uk_eu:       "System must comply with applicable data protection and consent regulations in the UK/EU region.",
  pakistan:    "System must comply with applicable national data protection and privacy regulations.",
  middle_east: "System must comply with applicable data protection and sovereignty regulations in the Middle East.",
  other:       "System must comply with applicable data protection regulations in the deployment region.",
};

// ── Domain compliance constraints ─────────────────────────────────────────────
const DOMAIN_CONSTRAINT: Record<string, string> = {
  healthcare: "Health data must be handled with strict confidentiality, role-based access controls, and access logging.",
  finance:    "Financial records must be protected with integrity controls, dual-entry accounting, and access audit trails.",
  ecommerce:  "Customer and transaction data must be protected with encryption at rest and in transit.",
};

// ── Quality flag → constraint text ────────────────────────────────────────────
const QUALITY_CONSTRAINT: Record<string, string> = {
  rbac:             "System must enforce role-based access control with least-privilege principles.",
  mfa:              "System must require multi-factor authentication for all privileged accounts.",
  audit_logs:       "All critical operations must be audit-logged with tamper-evident, non-repudiable records.",
  rate_limits:      "System must enforce API rate limiting and brute-force protections on all endpoints.",
  backups:          "System must perform automated backups with verified restore testing on a regular schedule.",
  dr:               "System must have a tested Disaster Recovery plan with defined RPO and RTO.",
  monitoring:       "System must implement real-time monitoring, alerting, and incident response procedures.",
  caching:          "System must implement caching strategies to meet performance targets under peak load.",
  payment_provider: "System must integrate payment processing via a PCI-compliant gateway; card data must not be stored.",
  sms_email:        "System must integrate SMS/email notification services with delivery confirmation and opt-out support.",
  external_api:     "System must integrate with external APIs via versioned, documented, and secure endpoints.",
};

const AVAILABILITY_CONSTRAINT: Record<string, string> = {
  "24x7":          "System must maintain 24×7 availability with automated failover and defined recovery capabilities.",
  extended:        "System must maintain extended-hours availability with a defined SLA beyond standard business hours.",
  business_hours:  "",
};

function sortedSet(items: string[]): string[] {
  return [...new Set(items.filter(Boolean))].sort();
}

// ── Scope sentence builder ─────────────────────────────────────────────────────
function compileScope(intake: IntakeV2): string {
  const roles = allRoles(intake.roles);
  const caps  = intake.capabilities.map(c => c.label ?? c.module_id.replace(/_/g, " ").replace(/^custom:/, ""));

  let actorClause = "";
  if (roles.length === 1)      actorClause = `enables ${roles[0]}`;
  else if (roles.length === 2) actorClause = `enables ${roles[0]} and ${roles[1]}`;
  else if (roles.length > 2)   actorClause = `enables ${roles.slice(0, -1).join(", ")}, and ${roles.at(-1)}`;

  let capClause = "";
  if (caps.length === 1)      capClause = `with support for ${caps[0]}`;
  else if (caps.length === 2) capClause = `with support for ${caps[0]} and ${caps[1]}`;
  else if (caps.length > 2)   capClause = `with support for ${caps.slice(0, -1).join(", ")}, and ${caps.at(-1)}`;

  const ns = intake.north_star;

  if (ns.primary_objective.trim()) {
    const actorPart = actorClause ? `, ${actorClause}` : "";
    const capPart   = capClause   ? `, ${capClause}`   : "";
    return `${ns.primary_objective.trim()}${actorPart} to perform core workflows${capPart}.`;
  }
  if (actorClause && capClause)  return `This system ${actorClause} to perform core workflows, ${capClause}.`;
  if (actorClause)               return `This system ${actorClause} to perform core operational workflows.`;
  if (capClause)                 return `This system provides ${capClause.replace("with support for ", "")} capabilities.`;
  return `${ns.project_name.trim() || "System"} — scope to be defined.`;
}

// ── Constraints compiler ───────────────────────────────────────────────────────
function compileConstraints(intake: IntakeV2): string[] {
  const constraints = new Set<string>();

  // Region compliance
  if (intake.north_star.region) {
    const c = REGION_CONSTRAINT[intake.north_star.region];
    if (c) constraints.add(c);
  }

  // Domain baseline
  if (intake.domain) {
    const c = DOMAIN_CONSTRAINT[intake.domain];
    if (c) constraints.add(c);
  }

  // Quality flags
  const sec = intake.quality.security;
  if (sec.rbac)        constraints.add(QUALITY_CONSTRAINT.rbac);
  if (sec.mfa)         constraints.add(QUALITY_CONSTRAINT.mfa);
  if (sec.audit_logs)  constraints.add(QUALITY_CONSTRAINT.audit_logs);
  if (sec.rate_limits) constraints.add(QUALITY_CONSTRAINT.rate_limits);

  const rel = intake.quality.reliability;
  if (rel.backups)    constraints.add(QUALITY_CONSTRAINT.backups);
  if (rel.dr)         constraints.add(QUALITY_CONSTRAINT.dr);
  if (rel.monitoring) constraints.add(QUALITY_CONSTRAINT.monitoring);

  const avail = AVAILABILITY_CONSTRAINT[rel.availability];
  if (avail) constraints.add(avail);

  const perf = intake.quality.performance;
  if (perf.caching) constraints.add(QUALITY_CONSTRAINT.caching);
  if (perf.concurrent_users && perf.concurrent_users > 0) {
    constraints.add(`System must support at least ${perf.concurrent_users} concurrent users without performance degradation.`);
  }
  if (perf.latency_ms && perf.latency_ms > 0) {
    constraints.add(`System must respond within ${perf.latency_ms}ms under normal load conditions.`);
  }

  // Integrations
  const ints = intake.quality.integrations;
  if (ints.payment_provider) constraints.add(QUALITY_CONSTRAINT.payment_provider);
  if (ints.sms_email)        constraints.add(QUALITY_CONSTRAINT.sms_email);
  if (ints.external_api)     constraints.add(QUALITY_CONSTRAINT.external_api);

  // Compliance level
  if (intake.quality.compliance.level === "strict") {
    constraints.add("System must meet strict regulatory compliance requirements with documented evidence of conformance.");
  }

  // Known constraints (verbatim, deduplicated)
  for (const kc of intake.quality.compliance.known_constraints) {
    if (kc.trim()) constraints.add(kc.trim());
  }

  return sortedSet([...constraints]);
}

// ── Capability items for RichBrief ────────────────────────────────────────────
function compileCapabilities(intake: IntakeV2) {
  const domainCfg = intake.domain ? getDomainConfig(intake.domain) : null;

  return intake.capabilities.map(cap => {
    const modCfg = domainCfg?.modules.find(m => m.module_id === cap.module_id);
    return {
      module_id:      cap.module_id,
      label:          cap.label ?? modCfg?.label ?? cap.module_id,
      selected_flows: sortedSet(cap.selected_flows),
      custom_flows:   sortedSet(cap.custom_flows),
      integrations:   sortedSet(cap.integrations),
      edge_cases:     cap.edge_cases ?? "",
      entities:       modCfg?.entities ?? [],
    };
  }).sort((a, b) => a.module_id.localeCompare(b.module_id));
}

// ── Main entry point ───────────────────────────────────────────────────────────
export interface RichBrief {
  // Version pins
  schema_version:       typeof INTAKE_VERSION;
  domain_config_version: typeof DOMAIN_CONFIG_VERSION;
  compiler_version:     typeof COMPILER_VERSION;

  // Core fields
  title:             string;
  primary_objective: string;
  domain:            string;
  region?:           string;
  roles:             string[];
  capabilities:      ReturnType<typeof compileCapabilities>;
  constraints:       string[];
  quality_flags:     {
    rbac:              boolean;
    mfa:               boolean;
    audit_logs:        boolean;
    rate_limits:       boolean;
    availability:      string;
    backups:           boolean;
    dr:                boolean;
    monitoring:        boolean;
    caching:           boolean;
    compliance_level:  string;
    concurrent_users:  number;
    latency_ms:        number;
    payment_provider:  boolean;
    sms_email:         boolean;
    external_api:      boolean;
  };
  output_pack:   string;
  depth:         string;
  max_stories:   number;
  success_metrics: string[];

  // Backward-compat fields for existing MAF agents
  scope:        string;
  domain_hint:  string;
}

export function compileRichBrief(intake: IntakeV2): RichBrief {
  const ns   = intake.north_star;
  const q    = intake.quality;
  const roles = sortedSet(allRoles(intake.roles));
  const outputPack = "spec";
  const outputDepth = "detailed";
  const maxStories = 50;

  return {
    schema_version:        INTAKE_VERSION,
    domain_config_version: DOMAIN_CONFIG_VERSION,
    compiler_version:      COMPILER_VERSION,

    title:             ns.project_name.trim().replace(/\b\w/g, c => c.toUpperCase()) || "Untitled Project",
    primary_objective: ns.primary_objective.trim(),
    domain:            intake.domain ?? "",
    region:            ns.region,
    roles,
    capabilities:      compileCapabilities(intake),
    constraints:       compileConstraints(intake),
    quality_flags: {
      rbac:             q.security.rbac,
      mfa:              q.security.mfa,
      audit_logs:       q.security.audit_logs,
      rate_limits:      q.security.rate_limits,
      availability:     q.reliability.availability,
      backups:          q.reliability.backups,
      dr:               q.reliability.dr,
      monitoring:       q.reliability.monitoring,
      caching:          q.performance.caching,
      compliance_level: q.compliance.level,
      concurrent_users: q.performance.concurrent_users ?? 0,
      latency_ms:       q.performance.latency_ms ?? 0,
      payment_provider: q.integrations.payment_provider,
      sms_email:        q.integrations.sms_email,
      external_api:     q.integrations.external_api,
    },
    output_pack:     outputPack,
    depth:           outputDepth,
    max_stories:     maxStories,
    success_metrics: sortedSet(ns.success_metrics),

    // Backward-compat
    scope:       compileScope(intake),
    domain_hint: intake.domain ?? "",
  };
}
