// apps/ui/src/types/gaps.ts

export interface DuplicatePair {
  keep_id: string;
  drop_id: string;
  score: number;
  strength: "candidate" | "strong";
}

export interface DuplicateCluster {
  representative_id: string;
  member_ids: string[];
  avg_score: number;
}

export interface CoverageSummary {
  journeys_covered: string[];
  journeys_missing: string[];
  roles_covered: string[];
  roles_missing: string[];
  nfr_categories_covered: string[];
  nfr_categories_missing: string[];
}

export interface GapItem {
  type: "journey" | "role" | "nfr_category";
  id: string;
  message: string;
  severity: "high" | "medium" | "low";
}

export interface DedupeResult {
  merges: DuplicatePair[];
  clusters: DuplicateCluster[];
}

export interface CoverageResult {
  summary: CoverageSummary;
  gaps: GapItem[];
}

export interface GapReport {
  dedupe: DedupeResult;
  coverage: CoverageResult;
}
