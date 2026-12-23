
export interface BusinessRecommendation {
  title: string;
  category: string;
  priority: string;
  description: string;
  supporting_metric: string;
  suggested_action: string;
}

export interface BusinessRecommendationsResponse {
  dataset_id: string;
  filename: string;
  total_recommendations: number;
  recommendations: BusinessRecommendation[];
  insights_summary: string[];
  limitations: string[];
}
