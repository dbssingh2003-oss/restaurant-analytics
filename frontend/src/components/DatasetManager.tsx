
import { useEffect, useState } from "react";

import {
  AlertTriangle,
  BarChart3,
  CalendarDays,
  CheckCircle2,
  Database,
  Download,
  FileSpreadsheet,
  LoaderCircle,
  RefreshCw,
  Trash2,
  Upload,
  X,
} from "lucide-react";

import {
  uploadDataset,
  getDatasets,
  downloadDataset,
  deleteDataset,
  getDatasetInsights,
} from "../services/api";

import type { Dataset } from "../types/dataset";
import type { DatasetInsightsResponse } from "../types/dataset-insights";

import BusinessRecommendationsPanel from "./BusinessRecommendationsPanel";

const MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024;

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDate(value: string): string {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Unknown date";
  }

  return date.toLocaleString();
}

function formatMetric(value: number): string {
  return value.toLocaleString("en-IN", {
    maximumFractionDigits: 2,
  });
}

export default function DatasetManager() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);

  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [insightsLoadingId, setInsightsLoadingId] = useState<string | null>(
    null
  );

  const [insights, setInsights] =
    useState<DatasetInsightsResponse | null>(null);

  const [insightsDatasetName, setInsightsDatasetName] = useState("");

  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // --------------------------------------------------
  // LOAD RESTAURANT DATASETS
  // --------------------------------------------------

  const loadDatasets = async () => {
    setLoading(true);
    setError(null);

    try {
      const result = await getDatasets();
      setDatasets(result);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to load datasets."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDatasets();
  }, []);

  // --------------------------------------------------
  // SELECT CSV FILE
  // --------------------------------------------------

  const handleFileChange = (file: File | null) => {
    setSelectedFile(null);
    setError(null);
    setNotice(null);

    if (!file) return;

    if (!file.name.toLowerCase().endsWith(".csv")) {
      setError("Please select a CSV file.");
      return;
    }

    if (file.size === 0) {
      setError("The selected file is empty.");
      return;
    }

    if (file.size > MAX_UPLOAD_SIZE_BYTES) {
      setError("CSV file cannot exceed 10 MB.");
      return;
    }

    setSelectedFile(file);
  };

  // --------------------------------------------------
  // UPLOAD DATASET
  // --------------------------------------------------

  const handleUpload = async () => {
    if (!selectedFile) {
      setError("Please select a CSV file first.");
      return;
    }

    setUploading(true);
    setError(null);
    setNotice(null);

    try {
      const result = await uploadDataset(selectedFile);

      setNotice(
        `${result.original_filename} uploaded successfully.`
      );

      setSelectedFile(null);

      const input = document.getElementById(
        "dataset-file-input"
      ) as HTMLInputElement | null;

      if (input) {
        input.value = "";
      }

      await loadDatasets();
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Dataset upload failed."
      );
    } finally {
      setUploading(false);
    }
  };

  // --------------------------------------------------
  // DOWNLOAD DATASET
  // --------------------------------------------------

  const handleDownload = async (dataset: Dataset) => {
    setDownloadingId(dataset.dataset_id);
    setError(null);
    setNotice(null);

    try {
      const blob = await downloadDataset(dataset.dataset_id);

      const objectUrl = URL.createObjectURL(blob);

      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = dataset.original_filename;

      document.body.appendChild(link);
      link.click();
      link.remove();

      URL.revokeObjectURL(objectUrl);

      setNotice(
        `${dataset.original_filename} downloaded successfully.`
      );
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Dataset download failed."
      );
    } finally {
      setDownloadingId(null);
    }
  };

  // --------------------------------------------------
  // DELETE DATASET
  // --------------------------------------------------

  const handleDelete = async (dataset: Dataset) => {
    const confirmed = window.confirm(
      `Are you sure you want to permanently delete "${dataset.original_filename}"?`
    );

    if (!confirmed) return;

    setDeletingId(dataset.dataset_id);
    setError(null);
    setNotice(null);

    try {
      await deleteDataset(dataset.dataset_id);

      setNotice(
        `${dataset.original_filename} deleted successfully.`
      );

      if (insights?.overview.dataset_id === dataset.dataset_id) {
        setInsights(null);
        setInsightsDatasetName("");
      }

      await loadDatasets();
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Dataset deletion failed."
      );
    } finally {
      setDeletingId(null);
    }
  };

  // --------------------------------------------------
  // LOAD DATASET INSIGHTS
  // --------------------------------------------------

  const handleInsights = async (dataset: Dataset) => {
    setInsightsLoadingId(dataset.dataset_id);
    setInsights(null);
    setInsightsDatasetName("");
    setError(null);
    setNotice(null);

    try {
      const result = await getDatasetInsights(dataset.dataset_id);

      setInsights(result);
      setInsightsDatasetName(dataset.original_filename);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to load dataset insights."
      );
    } finally {
      setInsightsLoadingId(null);
    }
  };

  const closeInsights = () => {
    setInsights(null);
    setInsightsDatasetName("");
  };

  // --------------------------------------------------
  // RENDER
  // --------------------------------------------------

  return (
    <section className="space-y-5">

      {/* HEADER */}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-blue-50 p-3 text-blue-700">
            <Database size={23} />
          </div>

          <div>
            <h2 className="font-semibold text-slate-900">
              Dataset Management
            </h2>

            <p className="mt-1 text-sm text-slate-500">
              Manage your restaurant's stored sales datasets.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => void loadDatasets()}
          disabled={loading}
          className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-600 transition hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw
            size={16}
            className={loading ? "animate-spin" : ""}
          />
          Refresh
        </button>
      </div>

      {/* UPLOAD PANEL */}

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4">
          <h3 className="font-semibold text-slate-900">
            Upload a new dataset
          </h3>

          <p className="mt-1 text-sm text-slate-500">
            Store your validated restaurant sales CSV securely.
          </p>
        </div>

        <label
          htmlFor="dataset-file-input"
          className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-200 bg-slate-50 px-5 py-8 text-center transition hover:border-blue-300"
        >
          <Upload size={28} className="mb-3 text-blue-600" />

          <span className="text-sm font-semibold text-slate-700">
            Choose a CSV file
          </span>

          <span className="mt-1 text-xs text-slate-400">
            Maximum file size: 10 MB
          </span>

          <input
            id="dataset-file-input"
            type="file"
            accept=".csv,text/csv"
            className="hidden"
            disabled={uploading}
            onChange={(event) =>
              handleFileChange(event.target.files?.[0] ?? null)
            }
          />
        </label>

        {selectedFile && (
          <div className="mt-4 flex items-center gap-3 rounded-xl bg-blue-50 p-3">
            <FileSpreadsheet
              size={22}
              className="shrink-0 text-blue-700"
            />

            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-slate-800">
                {selectedFile.name}
              </p>

              <p className="text-xs text-slate-500">
                {formatFileSize(selectedFile.size)}
              </p>
            </div>
          </div>
        )}

        <button
          type="button"
          disabled={!selectedFile || uploading}
          onClick={() => void handleUpload()}
          className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {uploading ? (
            <>
              <LoaderCircle size={18} className="animate-spin" />
              Uploading dataset...
            </>
          ) : (
            <>
              <Upload size={18} />
              Upload Dataset
            </>
          )}
        </button>
      </div>

      {/* STATUS MESSAGES */}

      {notice && (
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
        >
          {notice}
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          {error}
        </div>
      )}

      {/* DATASET LIST */}

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-5 flex items-center justify-between gap-3">
          <div>
            <h3 className="font-semibold text-slate-900">
              Stored datasets
            </h3>

            <p className="mt-1 text-sm text-slate-500">
              {datasets.length} dataset
              {datasets.length === 1 ? "" : "s"} available
            </p>
          </div>

          <span className="rounded-full bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-700">
            Restaurant storage
          </span>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
            <LoaderCircle size={19} className="animate-spin" />
            Loading datasets...
          </div>
        ) : datasets.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 py-12 text-center">
            <Database size={30} className="mx-auto text-slate-300" />

            <p className="mt-3 text-sm font-semibold text-slate-600">
              No saved datasets yet
            </p>

            <p className="mt-1 text-xs text-slate-400">
              Upload a CSV file to get started.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
                  <th className="px-3 py-3">Dataset</th>
                  <th className="px-3 py-3">Rows</th>
                  <th className="px-3 py-3">Size</th>
                  <th className="px-3 py-3">Uploaded</th>
                  <th className="px-3 py-3 text-right">Actions</th>
                </tr>
              </thead>

              <tbody>
                {datasets.map((dataset) => (
                  <tr
                    key={dataset.dataset_id}
                    className="border-b border-slate-100 last:border-0 hover:bg-slate-50"
                  >
                    <td className="px-3 py-4">
                      <div className="flex items-center gap-2">
                        <FileSpreadsheet
                          size={19}
                          className="shrink-0 text-emerald-600"
                        />

                        <div className="min-w-0">
                          <p className="max-w-[220px] truncate font-semibold text-slate-800">
                            {dataset.original_filename}
                          </p>

                          <p className="mt-1 text-xs text-slate-400">
                            {dataset.column_count} columns
                          </p>
                        </div>
                      </div>
                    </td>

                    <td className="px-3 py-4 text-slate-600">
                      {dataset.row_count.toLocaleString()}
                    </td>

                    <td className="px-3 py-4 text-slate-600">
                      {formatFileSize(dataset.file_size_bytes)}
                    </td>

                    <td className="px-3 py-4 text-xs text-slate-500">
                      {formatDate(dataset.created_at)}
                    </td>

                    <td className="px-3 py-4">
                      <div className="flex justify-end gap-2">

                        <button
                          type="button"
                          title="View dataset insights"
                          aria-label={`View insights for ${dataset.original_filename}`}
                          disabled={
                            insightsLoadingId === dataset.dataset_id ||
                            deletingId === dataset.dataset_id
                          }
                          onClick={() => void handleInsights(dataset)}
                          className="flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-2 text-blue-700 transition hover:bg-blue-50 disabled:opacity-40"
                        >
                          {insightsLoadingId === dataset.dataset_id ? (
                            <LoaderCircle
                              size={16}
                              className="animate-spin"
                            />
                          ) : (
                            <BarChart3 size={16} />
                          )}

                          <span className="text-xs font-semibold">
                            Insights
                          </span>
                        </button>

                                                <BusinessRecommendationsPanel
                          datasetId={dataset.dataset_id}
                          filename={dataset.original_filename}
                          disabled={deletingId === dataset.dataset_id}
                        />

<button
                          type="button"
                          title="Download dataset"
                          aria-label={`Download ${dataset.original_filename}`}
                          disabled={
                            downloadingId === dataset.dataset_id ||
                            deletingId === dataset.dataset_id
                          }
                          onClick={() => void handleDownload(dataset)}
                          className="rounded-lg border border-slate-200 p-2 text-blue-700 transition hover:bg-blue-50 disabled:opacity-40"
                        >
                          {downloadingId === dataset.dataset_id ? (
                            <LoaderCircle
                              size={17}
                              className="animate-spin"
                            />
                          ) : (
                            <Download size={17} />
                          )}
                        </button>

                        <button
                          type="button"
                          title="Delete dataset"
                          aria-label={`Delete ${dataset.original_filename}`}
                          disabled={
                            deletingId === dataset.dataset_id ||
                            downloadingId === dataset.dataset_id
                          }
                          onClick={() => void handleDelete(dataset)}
                          className="rounded-lg border border-slate-200 p-2 text-red-600 transition hover:bg-red-50 disabled:opacity-40"
                        >
                          {deletingId === dataset.dataset_id ? (
                            <LoaderCircle
                              size={17}
                              className="animate-spin"
                            />
                          ) : (
                            <Trash2 size={17} />
                          )}
                        </button>

                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* DATASET INSIGHTS PANEL */}

      {insights && (
        <div className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">

          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-blue-50 p-3 text-blue-700">
                <BarChart3 size={23} />
              </div>

              <div>
                <h3 className="font-semibold text-slate-900">
                  Dataset Insights
                </h3>

                <p className="mt-1 text-sm text-slate-500">
                  {insightsDatasetName}
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={closeInsights}
              aria-label="Close insights"
              className="rounded-lg border border-slate-200 p-2 text-slate-500 transition hover:bg-slate-50"
            >
              <X size={18} />
            </button>
          </div>

          {/* OVERVIEW */}

          <div>
            <h4 className="mb-3 text-sm font-semibold text-slate-700">
              Dataset Overview
            </h4>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="rounded-xl bg-slate-50 p-4">
                <p className="text-xs text-slate-500">Total rows</p>
                <p className="mt-2 text-xl font-bold text-slate-900">
                  {insights.overview.row_count.toLocaleString()}
                </p>
              </div>

              <div className="rounded-xl bg-slate-50 p-4">
                <p className="text-xs text-slate-500">Total columns</p>
                <p className="mt-2 text-xl font-bold text-slate-900">
                  {insights.overview.column_count.toLocaleString()}
                </p>
              </div>

              <div className="rounded-xl bg-slate-50 p-4">
                <p className="text-xs text-slate-500">File size</p>
                <p className="mt-2 text-xl font-bold text-slate-900">
                  {formatFileSize(insights.overview.file_size_bytes)}
                </p>
              </div>
            </div>
          </div>

          {/* DATE RANGE */}

          <div className="rounded-xl border border-slate-200 p-4">
            <div className="mb-3 flex items-center gap-2">
              <CalendarDays size={18} className="text-blue-600" />

              <h4 className="text-sm font-semibold text-slate-700">
                Order Date Range
              </h4>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <p className="text-xs text-slate-500">
                  First order date
                </p>

                <p className="mt-1 text-sm font-semibold text-slate-800">
                  {insights.date_range.first_order_date ?? "Not available"}
                </p>
              </div>

              <div>
                <p className="text-xs text-slate-500">
                  Last order date
                </p>

                <p className="mt-1 text-sm font-semibold text-slate-800">
                  {insights.date_range.last_order_date ?? "Not available"}
                </p>
              </div>
            </div>
          </div>

          {/* REVENUE METRICS */}

          <div>
            <h4 className="mb-3 text-sm font-semibold text-slate-700">
              Revenue Metrics
            </h4>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-slate-200 p-4">
                <p className="text-xs text-slate-500">
                  Total Revenue
                </p>

                <p className="mt-2 text-xl font-bold text-emerald-700">
                  {formatMetric(insights.revenue.total_revenue)}
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 p-4">
                <p className="text-xs text-slate-500">
                  Total Quantity
                </p>

                <p className="mt-2 text-xl font-bold text-slate-900">
                  {formatMetric(insights.revenue.total_quantity)}
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 p-4">
                <p className="text-xs text-slate-500">
                  Total Orders
                </p>

                <p className="mt-2 text-xl font-bold text-slate-900">
                  {formatMetric(insights.revenue.total_orders)}
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 p-4">
                <p className="text-xs text-slate-500">
                  Average Order Value
                </p>

                <p className="mt-2 text-xl font-bold text-slate-900">
                  {formatMetric(insights.revenue.average_order_value)}
                </p>
              </div>
            </div>
          </div>

          {/* DATA QUALITY */}

          <div>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-semibold text-slate-700">
                Data Quality Report
              </h4>

              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold ${
                  insights.data_quality.status === "good"
                    ? "bg-emerald-50 text-emerald-700"
                    : "bg-amber-50 text-amber-700"
                }`}
              >
                {insights.data_quality.status === "good" ? (
                  <CheckCircle2 size={14} />
                ) : (
                  <AlertTriangle size={14} />
                )}

                {insights.data_quality.status === "good"
                  ? "Good Quality"
                  : "Needs Attention"}
              </span>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-slate-200 p-4">
                <p className="text-xs text-slate-500">
                  Total Missing Values
                </p>

                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {insights.data_quality.total_missing_values}
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 p-4">
                <p className="text-xs text-slate-500">
                  Total Invalid Values
                </p>

                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {insights.data_quality.total_invalid_values}
                </p>
              </div>
            </div>

            <div className="mt-3 grid grid-cols-1 gap-4 md:grid-cols-2">

              <div className="rounded-xl bg-slate-50 p-4">
                <h5 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Missing Values by Column
                </h5>

                {Object.keys(insights.data_quality.missing_values).length === 0 ? (
                  <p className="text-sm text-slate-500">
                    No missing values found.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {Object.entries(
                      insights.data_quality.missing_values
                    ).map(([column, count]) => (
                      <div
                        key={column}
                        className="flex justify-between gap-3 text-sm"
                      >
                        <span className="break-all text-slate-600">
                          {column}
                        </span>

                        <span className="font-semibold text-slate-800">
                          {count}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="rounded-xl bg-slate-50 p-4">
                <h5 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Invalid Values by Column
                </h5>

                {Object.keys(insights.data_quality.invalid_values).length === 0 ? (
                  <p className="text-sm text-slate-500">
                    No invalid values found.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {Object.entries(
                      insights.data_quality.invalid_values
                    ).map(([column, count]) => (
                      <div
                        key={column}
                        className="flex justify-between gap-3 text-sm"
                      >
                        <span className="break-all text-slate-600">
                          {column}
                        </span>

                        <span className="font-semibold text-slate-800">
                          {count}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

            </div>
          </div>

          <p className="text-xs text-slate-400">
            Insights are calculated from the stored CSV dataset.
            Revenue values use the same numeric unit as the uploaded data.
          </p>

        </div>
      )}
    </section>
  );
}
