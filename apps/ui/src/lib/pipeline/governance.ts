type RS = Record<string, unknown>;

function asObj(v: unknown): RS {
  return v && typeof v === "object" && !Array.isArray(v) ? (v as RS) : {};
}

function asNum(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function asBool(v: unknown): boolean | null {
  return typeof v === "boolean" ? v : null;
}

function asStr(v: unknown): string | null {
  return typeof v === "string" && v.trim() ? v : null;
}

function asStrArr(v: unknown): string[] {
  return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : [];
}

export interface GovernanceMetrics {
  officialQualityScore: number | null;
  qualityScore: number | null;
  coverageAdjustedScore: number | null;
  scoreSemantics: Record<string, string>;
  repairAdviceCount: number;
  patchAccepted: boolean | null;
  patchRejectedReasons: string[];
  qualityDipToleranceApplied: boolean;
  gapsCurrent: number;
  gapsBefore: number | null;
  gapsAfter: number | null;
  actionsApplied: number;
  actionsRejected: number;
  opCountsApplied: Record<string, number>;
  opCountsRejected: Record<string, number>;
  finalDecision: string | null;
  finalGuard: string | null;
  bestEffort: boolean;
  blockerGaps: number;
  blockerFails: number;
  blockerGovernance: number;
}

export function getCheckpointFingerprint(state: RS): { idx: number | null; sha: string | null } {
  return {
    idx: asNum(state.idx),
    sha: asStr(state.state_sha256),
  };
}

export function extractGovernanceMetrics(state: RS): GovernanceMetrics {
  const qualityReport = asObj(state.quality_report);
  const globalSummary = asObj(qualityReport.global_summary);
  const gapReport = asObj(state.gap_report);
  const routing = asObj(state.routing);
  const patchEval = asObj(state.gap_patch_evaluation);
  const patchSummary = asObj(state.gap_patch_summary);
  const finalBlockers = asObj((state as RS).final_blockers);
  const patchMeta = asObj(patchSummary.patch_meta);

  const coverage = asObj(gapReport.coverage);
  const gaps = Array.isArray(coverage.gaps) ? coverage.gaps : Array.isArray(gapReport.gaps) ? gapReport.gaps : [];

  const official = asNum(globalSummary.official_quality_score);
  const quality = asNum(state.quality_score);
  const coverageAdjusted = asNum((state as RS).coverage_adjusted_score) ?? quality;
  const semanticsObj = asObj((state as RS).score_semantics);
  const scoreSemantics: Record<string, string> = {
    official_quality_score:
      typeof semanticsObj.official_quality_score === "string"
        ? semanticsObj.official_quality_score
        : "base_deterministic_story_quality",
    coverage_adjusted_score:
      typeof semanticsObj.coverage_adjusted_score === "string"
        ? semanticsObj.coverage_adjusted_score
        : "base_score_adjusted_by_gap/severity logic",
    legacy_quality_score_alias:
      typeof semanticsObj.legacy_quality_score_alias === "string"
        ? semanticsObj.legacy_quality_score_alias
        : "coverage_adjusted_score",
  };

  const adviceCountRaw =
    asNum((state as RS).repair_advice_count) ??
    asNum(asObj(state.validate_reason_summary).repair_advice_count) ??
    0;

  const actionsApplied =
    asNum((state as RS).actions_applied) ??
    asNum(patchMeta.actions_applied) ??
    asNum(patchMeta.applied_action_count) ??
    0;
  const actionsRejected =
    asNum((state as RS).actions_rejected) ??
    asNum(patchMeta.actions_rejected) ??
    asNum(patchMeta.rejected_action_count) ??
    0;

  return {
    officialQualityScore: official,
    qualityScore: quality,
    coverageAdjustedScore: coverageAdjusted,
    scoreSemantics,
    repairAdviceCount: adviceCountRaw ?? 0,
    patchAccepted: asBool((state as RS).patch_accepted) ?? asBool(patchEval.patch_accepted),
    patchRejectedReasons:
      asStrArr((state as RS).patch_rejected_reasons).length > 0
        ? asStrArr((state as RS).patch_rejected_reasons)
        : asStrArr(patchEval.rejected_reasons),
    qualityDipToleranceApplied:
      Boolean(asBool((state as RS).quality_dip_tolerance_applied)) ||
      Boolean(asBool(patchEval.quality_dip_tolerance_applied)),
    gapsCurrent: gaps.length,
    gapsBefore: asNum((state as RS).previous_gaps_count) ?? asNum(patchEval.previous_gaps_count),
    gapsAfter: asNum((state as RS).new_gaps_count) ?? asNum(patchEval.new_gaps_count),
    actionsApplied: actionsApplied ?? 0,
    actionsRejected: actionsRejected ?? 0,
    opCountsApplied: asObj(patchMeta.op_counts_applied) as Record<string, number>,
    opCountsRejected: asObj(patchMeta.op_counts_rejected) as Record<string, number>,
    finalDecision: asStr((state as RS).decision) ?? asStr(routing.last_decision),
    finalGuard: asStr((state as RS).guard) ?? asStr(routing.last_guard),
    bestEffort: Boolean(state.best_effort) || String(asStr(routing.last_guard) || "").startsWith("compose_best_effort_"),
    blockerGaps: asNum(finalBlockers.gaps_count) ?? 0,
    blockerFails: asNum(finalBlockers.story_fail_count) ?? 0,
    blockerGovernance: asNum(finalBlockers.governance_high_count) ?? 0,
  };
}
