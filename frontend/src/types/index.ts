export interface SubmissionMetadata {
  tags?: string[];
  campaign_goal?: string;
  asset_urls?: string[];
  source?: string;
}

export type GreenlightRecommendation =
  | 'advance'
  | 'needs_review'
  | 'needs_revision'
  | 'hold';

export interface AnalysisResult {
  content_classification: string;
  themes: string[];
  target_audience_interpretation: string;
  strengths: string[];
  opportunities: string[];
  risks_or_ambiguities: string[];
  recommended_next_actions: string[];
  greenlight_recommendation: GreenlightRecommendation;
}

export interface SubmissionListItem {
  submission_id: string;
  title: string;
  content_type?: string;
  target_audience?: string;
  processing_tier?: string;
  provider_used?: string;
  status?: string;
  created_at?: string;
}

export interface Submission extends SubmissionListItem {
  content: string;
  metadata?: SubmissionMetadata;
  analysis?: AnalysisResult;
}

export interface SimilarSubmission {
  submission_id: string;
  title: string;
  content_type?: string;
  similarity_score: number;
}

export interface SubmissionCreatePayload {
  title: string;
  content: string;
  content_type?: string;
  target_audience?: string;
}
