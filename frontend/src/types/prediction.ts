export interface ModelMetrics {
  mae: number;
  rmse: number;
  r2: number | null;
}

export interface RevenueForecastPoint {
  forecast_date: string;
  predicted_revenue: number;
}

export interface RevenuePredictionResponse {
  filename: string;
  restaurant_id: string;

  selected_model: string;
  model_version: number;
  model_reused: boolean;

  historical_days: number;
  training_samples: number;
  forecast_days: number;

  model_metrics: Record<string, ModelMetrics>;

  forecast: RevenueForecastPoint[];

  notes: string[];
}