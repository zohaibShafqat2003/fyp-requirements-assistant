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

export interface GlobalQualitySummary {
  total_stories: number;
  passed: number;
  warned: number;
  failed: number;
  avg_score_global: number;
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
