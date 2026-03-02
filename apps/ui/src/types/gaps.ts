// apps/ui/src/types/gaps.ts
// Aligned with MAF GapReport Pydantic model (maf/state/contracts.py)

/**
 * CoverageSummary
 * ----------------
 * Nested { covered[], missing[] } per category.
 * Replaces old flat journeys_covered/journeys_missing fields.
 */
export interface CoverageCategory {
  covered: string[];
  missing: string[];
}

export interface CoverageSummary {
  journeys: CoverageCategory;
  personas: CoverageCategory;
  nfr_categories: CoverageCategory;
}

/**
 * GapItem
 * -------
 * Field is gap_type (not type). No id field in MAF model.
 */
export interface GapItem {
  gap_type: "journey" | "persona" | "nfr_category";
  severity: "high" | "med" | "low";
  message: string;
}

/**
 * DuplicatePair
 * -------------
 * Field is similarity (not score). strength is candidate|strong.
 */
export interface DuplicatePair {
  keep_id: string;
  drop_id: string;
  similarity: number;
  strength: "candidate" | "strong";
}

/**
 * GapReport
 * ---------
 * Matches the MAF GapReport Pydantic model.
 * coverage IS the summary object (no .summary nesting).
 * duplicates replaces old dedupe.merges/clusters.
 */
export interface GapReport {
  coverage: CoverageSummary;
  gaps: GapItem[];
  duplicates: DuplicatePair[];
}
