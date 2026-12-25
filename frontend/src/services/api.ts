
import type {
  AnalyticsResponse,
  DatasetValidationResponse,
} from "../types/analytics";

import type {
  LoginRequest,
  RegisterRequest,
  Restaurant,
  TokenResponse,
} from "../types/auth";

import type { Dataset } from "../types/dataset";

import type {
  DatasetInsightsResponse,
} from "../types/dataset-insights";

import type {
  BusinessRecommendationsResponse,
} from "../types/business-recommendations";

import type {
  RevenuePredictionResponse,
} from "../types/prediction";

const TOKEN_STORAGE_KEY = "restoiq_access_token";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "")
  .trim()
  .replace(/\/+$/, "");

function apiUrl(endpoint: string): string {
  const normalizedEndpoint = endpoint.startsWith("/")
    ? endpoint
    : `/${endpoint}`;

  return `${API_BASE_URL}${normalizedEndpoint}`;
}

interface ApiErrorDetail {
  message?: unknown;
  errors?: unknown;
  missing_columns?: unknown;
}

function getErrorMessage(
  payload: unknown,
  statusCode: number
): string {
  const fallback = `Request failed with status ${statusCode}.`;

  if (!payload || typeof payload !== "object") {
    return fallback;
  }

  const body = payload as { detail?: unknown };
  const detail = body.detail;

  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    return detail.map((item) => {
      if (
        item &&
        typeof item === "object" &&
        "msg" in item &&
        typeof item.msg === "string"
      ) {
        return item.msg;
      }

      return "Invalid request data.";
    }).join(" ");
  }

  if (detail && typeof detail === "object") {
    const info = detail as ApiErrorDetail;
    const parts: string[] = [];

    if (typeof info.message === "string") {
      parts.push(info.message);
    }

    const errors = Array.isArray(info.errors)
      ? info.errors.filter(
          (item): item is string => typeof item === "string"
        )
      : [];

    parts.push(...errors);

    if (
      errors.length === 0 &&
      Array.isArray(info.missing_columns) &&
      info.missing_columns.length > 0
    ) {
      parts.push(
        `Missing required columns: ${info.missing_columns.join(", ")}`
      );
    }

    if (parts.length > 0) {
      return parts.join(" ");
    }
  }

  return fallback;
}

// --------------------------------------------------
// AUTHENTICATION TOKEN MANAGEMENT
// --------------------------------------------------

export function getAccessToken(): string | null {
  if (typeof window === "undefined") {
    return null;
  }

  return window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setAccessToken(token: string): void {
  window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function clearAccessToken(): void {
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

// --------------------------------------------------
// AUTHENTICATED REQUEST HELPER
// --------------------------------------------------

async function requestJson<T>(
  endpoint: string,
  method: "GET" | "POST" | "DELETE",
  body?: unknown,
  authenticated = false
): Promise<T> {
  const token = getAccessToken();

  if (authenticated && !token) {
    throw new Error("Please log in to continue.");
  }

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };

  if (authenticated && token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response: Response;

  try {
    response = await fetch(apiUrl(endpoint), {
      method,
      headers,
      ...(body !== undefined
        ? { body: JSON.stringify(body) }
        : {}),
    });
  } catch {
    throw new Error(
      "Cannot connect to the backend. Make sure FastAPI is running on port 8000."
    );
  }

  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => null);

    if (authenticated && response.status === 401) {
      clearAccessToken();

      throw new Error(
        "Your session has expired. Please log in again."
      );
    }

    throw new Error(
      getErrorMessage(payload, response.status)
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const payload: unknown = await response.json().catch(() => null);

  return payload as T;
}

// --------------------------------------------------
// AUTHENTICATION API
// --------------------------------------------------

export function registerRestaurant(
  data: RegisterRequest
): Promise<TokenResponse> {
  return requestJson<TokenResponse>(
    "/api/v1/auth/register",
    "POST",
    data
  );
}

export function loginRestaurant(
  data: LoginRequest
): Promise<TokenResponse> {
  return requestJson<TokenResponse>(
    "/api/v1/auth/login",
    "POST",
    data
  );
}

export function getCurrentRestaurant(): Promise<Restaurant> {
  return requestJson<Restaurant>(
    "/api/v1/auth/me",
    "GET",
    undefined,
    true
  );
}

// --------------------------------------------------
// AUTHENTICATED CSV UPLOAD
// --------------------------------------------------

async function uploadFile<T>(
  endpoint: string,
  file: File
): Promise<T> {
  const token = getAccessToken();

  if (!token) {
    throw new Error("Please log in to continue.");
  }

  const formData = new FormData();
  formData.append("file", file);

  let response: Response;

  try {
    response = await fetch(apiUrl(endpoint), {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: formData,
    });
  } catch {
    throw new Error(
      "Cannot connect to the backend. Make sure FastAPI is running on port 8000."
    );
  }

  const payload: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    if (response.status === 401) {
      clearAccessToken();

      throw new Error(
        "Your session has expired. Please log in again."
      );
    }

    throw new Error(
      getErrorMessage(payload, response.status)
    );
  }

  return payload as T;
}

// --------------------------------------------------
// DATASET VALIDATION
// --------------------------------------------------

export function validateDataset(
  file: File
): Promise<DatasetValidationResponse> {
  return uploadFile<DatasetValidationResponse>(
    "/api/v1/datasets/validate",
    file
  );
}

// --------------------------------------------------
// RESTAURANT ANALYTICS
// --------------------------------------------------

export function analyzeDataset(
  file: File
): Promise<AnalyticsResponse> {
  return uploadFile<AnalyticsResponse>(
    "/api/v1/analytics",
    file
  );
}

// --------------------------------------------------
// REVENUE PREDICTION
// --------------------------------------------------

export function predictRevenue(
  file: File,
  forecastDays: number = 7,
  retrain: boolean = true
): Promise<RevenuePredictionResponse> {
  if (
    !Number.isInteger(forecastDays) ||
    forecastDays < 1 ||
    forecastDays > 30
  ) {
    return Promise.reject(
      new Error("Forecast days must be between 1 and 30.")
    );
  }

  const params = new URLSearchParams({
    forecast_days: String(forecastDays),
    retrain: String(retrain),
  });

  return uploadFile<RevenuePredictionResponse>(
    `/api/v1/predictions/revenue?${params.toString()}`,
    file
  );
}

// --------------------------------------------------
// DATASET MANAGEMENT
// --------------------------------------------------

export function uploadDataset(
  file: File
): Promise<Dataset> {
  return uploadFile<Dataset>(
    "/api/v1/datasets/upload",
    file
  );
}

export function getDatasets(): Promise<Dataset[]> {
  return requestJson<Dataset[]>(
    "/api/v1/datasets",
    "GET",
    undefined,
    true
  );
}

export function getDatasetDetails(
  datasetId: string
): Promise<Dataset> {
  return requestJson<Dataset>(
    `/api/v1/datasets/${encodeURIComponent(datasetId)}`,
    "GET",
    undefined,
    true
  );
}

// Retrieve analytical insights for one stored dataset.
export function getDatasetInsights(
  datasetId: string
): Promise<DatasetInsightsResponse> {
  return requestJson<DatasetInsightsResponse>(
    `/api/v1/datasets/${encodeURIComponent(datasetId)}/insights`,
    "GET",
    undefined,
    true
  );
}

// Retrieve business recommendations for one stored dataset.
export function getBusinessRecommendations(
  datasetId: string
): Promise<BusinessRecommendationsResponse> {
  return requestJson<BusinessRecommendationsResponse>(
    `/api/v1/datasets/${encodeURIComponent(datasetId)}/recommendations`,
    "GET",
    undefined,
    true
  );
}

// Download the original CSV file.
export async function downloadDataset(
  datasetId: string
): Promise<Blob> {
  const token = getAccessToken();

  if (!token) {
    throw new Error("Please log in to continue.");
  }

  let response: Response;

  try {
    response = await fetch(apiUrl(`/api/v1/datasets/${encodeURIComponent(datasetId)}/download`),
      {
        method: "GET",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      }
    );
  } catch {
    throw new Error(
      "Cannot connect to the backend. Make sure FastAPI is running on port 8000."
    );
  }

  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => null);

    if (response.status === 401) {
      clearAccessToken();

      throw new Error(
        "Your session has expired. Please log in again."
      );
    }

    throw new Error(
      getErrorMessage(payload, response.status)
    );
  }

  return response.blob();
}

// Delete a saved dataset.
export function deleteDataset(
  datasetId: string
): Promise<void> {
  return requestJson<void>(
    `/api/v1/datasets/${encodeURIComponent(datasetId)}`,
    "DELETE",
    undefined,
    true
  );
}
