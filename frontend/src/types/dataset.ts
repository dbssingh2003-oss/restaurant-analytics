
export interface Dataset {
  dataset_id: string;
  restaurant_id: string;
  original_filename: string;
  row_count: number;
  column_count: number;
  file_size_bytes: number;
  created_at: string;
}

export interface DatasetUploadResponse extends Dataset {}

export interface DatasetListResponse extends Array<Dataset> {}
