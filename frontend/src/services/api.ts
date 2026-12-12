
import type {
  AnalyticsResponse,
  DatasetValidationResponse,
} from "../types/analytics";

interface ApiErrorDetail {
  message?: unknown;
  errors?: unknown;
  missing_columns?: unknown;
}

async function uploadCsv<T>(
  endpoint: string,
  file: File
): Promise<T> {
  const formData = new FormData();
  formData.append("file", file);

  let response: Response;

  try {
    response = await fetch(endpoint, {
      method: "POST",
      body: formData,
    });
  } catch {
    throw new Error(
      "Cannot connect to the backend. Make sure FastAPI is running on port 8000."
    );
  }

  const payload: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const body = payload as { detail?: unknown } | null;
    const detail = body?.detail;

    let message = `Request failed with status ${response.status}.`;

    if (typeof detail === "string") {
      message = detail;
    } else if (
      detail &&
      typeof detail === "object" &&
      !Array.isArray(detail)
    ) {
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

      // Show missing columns separately only when
      // detailed validation errors are unavailable.
      if (errors.length === 0 && Array.isArray(info.missing_columns)) {
        if (info.missing_columns.length > 0) {
          parts.push(
            `Missing required columns: ${info.missing_columns.join(", ")}`
          );
        }
      }

      if (parts.length > 0) {
        message = parts.join(" ");
      }
    }

    throw new Error(message);
  }

  return payload as T;
}

export function validateDataset(file: File) {
  return uploadCsv<DatasetValidationResponse>(
    "/api/v1/datasets/validate",
    file
  );
}

export function analyzeDataset(file: File) {
  return uploadCsv<AnalyticsResponse>(
    "/api/v1/analytics",
    file
  );
}


