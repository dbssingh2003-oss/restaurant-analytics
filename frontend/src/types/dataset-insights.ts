
export interface DatasetOverview {
  dataset_id: string;
  filename: string;
  row_count: number;
  column_count: number;
  file_size_bytes: number;
}

export interface DatasetDateRange {
  first_order_date: string | null;
  last_order_date: string | null;
}

export interface DatasetRevenueMetrics {
  total_revenue: number;
  total_quantity: number;
  total_orders: number;
  average_order_value: number;
}

export interface DatasetDataQuality {
  missing_values: Record<string, number>;
  invalid_values: Record<string, number>;
  total_missing_values: number;
  total_invalid_values: number;
  status: string;
}

export interface DatasetInsightsResponse {
  overview: DatasetOverview;
  date_range: DatasetDateRange;
  revenue: DatasetRevenueMetrics;
  data_quality: DatasetDataQuality;
}
