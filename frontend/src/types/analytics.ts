export interface DailyRevenue {
  order_date: string;
  revenue: number;
}

export interface PerformanceItem {
  name: string;
  revenue: number;
  quantity_sold: number;
}

export interface AnalyticsResponse {
  filename: string;
  total_revenue: number;
  order_count: number;
  average_order_value: number;
  daily_revenue: DailyRevenue[];
  top_products: PerformanceItem[];
  top_categories: PerformanceItem[];
}

export interface DatasetValidationResponse {
  filename: string;
  is_valid: boolean;
  row_count: number;
  column_count: number;
  missing_columns: string[];
  errors: string[];
  warnings: string[];
}
