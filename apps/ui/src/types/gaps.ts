// apps/ui/src/types/gaps.ts
// Exact match to MAF backend validate/models.py GapReport Pydantic model

/**
 * CoverageSummary — flat fields matching Python CoverageSummary
 */
export interface CoverageSummary {
  journeys_covered: string[];
  journeys_missing: string[];
  roles_covered: string[];
  roles_missing: string[];
  nfr_categories_covered: string[];
  nfr_categories_missing: string[];
}

/**
 * GapItem — matches Python GapItem (type, id, message, severity)
 */
export interface GapItem {
  type: string;     // "journey" | "role" | "nfr_category" | "duplicate"
  id: string;
  message: string;
  severity: string; // "high" | "medium" | "low"
}

/**
 * CoverageResult — matches Python CoverageResult (.summary + .gaps)
 */
export interface CoverageResult {
  summary: CoverageSummary;
  gaps: GapItem[];
}

/**
 * DuplicatePair — matches Python DuplicatePair (.score not .similarity)
 */
export interface DuplicatePair {
  keep_id: string;
  drop_id: string;
  score: number;    // Python field is "score", not "similarity"
  strength: "candidate" | "strong";
}

export interface DuplicateCluster {
  representative_id: string;
  member_ids: string[];
  avg_score: number;
}

/**
 * DedupeResult — matches Python DedupeResult (.merges + .clusters)
 */
export interface DedupeResult {
  merges: DuplicatePair[];
  clusters: DuplicateCluster[];
}

/**
 * GapReport — matches Python GapReport exactly
 * .dedupe contains merges/clusters
 * .coverage contains CoverageResult with nested .summary and .gaps
 */
export interface GapReport {
  dedupe: DedupeResult;
  coverage: CoverageResult;
}
