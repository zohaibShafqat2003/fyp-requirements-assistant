// apps/ui/src/types/quality.ts

export interface InvestScores {
  independent: number;
  negotiable: number;
  valuable: number;
  estimable: number;
  small: number;
  testable: number;
  total_invest: number;
}

export interface IsoScores {
  necessary: number;
  unambiguous: number;
  verifiable: number;
  achievable: number;
  traceable: number;
  total_iso: number;
}

export interface StoryQuality {
  story_id: string;
  invest: InvestScores;
  iso: IsoScores;
  avg_score: number;
  status: "pass" | "warn" | "fail";
  thresholds_met: boolean;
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
  story_qualities: StoryQuality[];
  global_summary: GlobalQualitySummary;
  ambiguities: AmbiguityFinding[];
}
