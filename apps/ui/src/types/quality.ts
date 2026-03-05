// apps/ui/src/types/quality.ts

// ── Native validator nested-score shapes ───────────────────────────────────
/**
 * INVEST per-criterion breakdown — returned by the native validator.
 * Each criterion is 0–1; total_invest is 0–6.
 */
export interface InvestScores {
  total_invest: number;
  independent?: number;
  negotiable?: number;
  valuable?: number;
  estimable?: number;
  small?: number;
  testable?: number;
}

/**
 * ISO-29148 per-criterion breakdown — returned by the native validator.
 * Each criterion is 0–1; total_iso is 0–5.
 */
export interface IsoScores {
  total_iso: number;
  necessary?: number;
  unambiguous?: number;
  verifiable?: number;
  achievable?: number;
  traceable?: number;
}

/**
 * StoryQuality — union of BOTH validator shapes.
 *
 * Native validator  → invest: InvestScores, iso: IsoScores (nested)
 * AF validator      → invest_score: number, iso_score: number (flat)
 *
 * Consumers must use:
 *   const investTotal = sq.invest_score ?? sq.invest?.total_invest ?? 0;
 *   const isoTotal    = sq.iso_score    ?? sq.iso?.total_iso        ?? 0;
 */
export interface StoryQuality {
  story_id: string;

  // AF validator shape (flat totals)
  invest_score?: number;   // 0-6 scale
  iso_score?: number;      // 0-5 scale

  // Native validator shape (nested per-criterion breakdown)
  invest?: InvestScores;
  iso?: IsoScores;

  avg_score: number;       // 0-1 normalized combined score
  status: "pass" | "warn" | "fail";
  thresholds_met: boolean;
  issues?: string[];       // AF validator: issues list
  notes?: string[];        // native validator: notes list
}

/**
 * GlobalQualitySummary
 * ---------------------
 * Matches the MAF backend QualityReport Pydantic model.
 * Fields: avg_invest, avg_iso, status, thresholds_met.
 * (Replaced legacy: total_stories, passed, warned, failed, avg_score_global)
 */
export interface GlobalQualitySummary {
  avg_invest: number;
  avg_iso: number;
  status: "pass" | "warn" | "fail";
  thresholds_met: boolean;
}

export interface AmbiguityFinding {
  story_id: string;
  term: string;
  suggestion: string;
}

export interface QualityReport {
  story_scores: StoryQuality[];          // matches Python QualityReport.story_scores
  global_summary: GlobalQualitySummary;
  ambiguity_findings: AmbiguityFinding[]; // matches Python QualityReport.ambiguity_findings
  recommendations?: string[];
}
