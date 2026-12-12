import { useRef, type DragEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileSpreadsheet,
  Upload,
} from "lucide-react";

import type {
  DatasetValidationResponse,
} from "../types/analytics";

interface Props {
  file: File | null;
  validation: DatasetValidationResponse | null;
  busy: "validate" | "analyze" | null;
  onFileChange: (file: File | null) => void;
  onValidate: () => void;
  onAnalyze: () => void;
}

export default function UploadPanel({
  file,
  validation,
  busy,
  onFileChange,
  onValidate,
  onAnalyze,
}: Props) {
  const inputRef = useRef<HTMLInputElement>(null);

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    const selectedFile = event.dataTransfer.files[0];

    if (selectedFile) {
      onFileChange(selectedFile);
    }
  };

  return (
    <section
      id="upload"
      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      <div className="mb-5">
        <h2 className="font-semibold text-slate-900">
          Import restaurant data
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Upload a CSV file to validate and analyze sales.
        </p>
      </div>

      <input
        ref={inputRef}
        type="file"
        accept=".csv,text/csv"
        className="hidden"
        onChange={(event) =>
          onFileChange(event.target.files?.[0] ?? null)
        }
      />

      <div
        onDragOver={(event) => event.preventDefault()}
        onDrop={handleDrop}
        className="rounded-xl border-2 border-dashed border-slate-200 bg-slate-50 px-5 py-8 text-center transition hover:border-emerald-300"
      >
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
          <Upload size={23} />
        </div>

        <p className="font-medium text-slate-800">
          Drag and drop your CSV file
        </p>

        <p className="mt-1 text-sm text-slate-400">
          Or choose a file from your computer
        </p>

        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          className="mt-4 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100"
        >
          Browse CSV
        </button>
      </div>

      {file && (
        <div className="mt-4 flex items-center gap-3 rounded-xl bg-slate-50 p-3">
          <FileSpreadsheet className="shrink-0 text-emerald-600" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-slate-800">
              {file.name}
            </p>
            <p className="text-xs text-slate-400">
              {(file.size / 1024).toFixed(1)} KB
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              onFileChange(null);
              if (inputRef.current) inputRef.current.value = "";
            }}
            className="text-xs font-semibold text-slate-500 hover:text-red-600"
          >
            Remove
          </button>
        </div>
      )}

      <div className="mt-4 grid grid-cols-2 gap-3">
        <button
          type="button"
          disabled={!file || busy !== null}
          onClick={onValidate}
          className="rounded-xl border border-slate-300 px-3 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {busy === "validate" ? "Validating..." : "Validate Data"}
        </button>

        <button
          type="button"
          disabled={!file || busy !== null}
          onClick={onAnalyze}
          className="rounded-xl bg-emerald-600 px-3 py-3 text-sm font-semibold text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {busy === "analyze" ? "Analyzing..." : "Analyze Sales"}
        </button>
      </div>

      {validation && (
        <div
          className={`mt-4 rounded-xl border p-4 ${
            validation.is_valid
              ? "border-emerald-200 bg-emerald-50"
              : "border-red-200 bg-red-50"
          }`}
        >
          <div className="flex items-center gap-2">
            {validation.is_valid ? (
              <CheckCircle2 size={19} className="text-emerald-700" />
            ) : (
              <AlertCircle size={19} className="text-red-600" />
            )}

            <p className="text-sm font-semibold text-slate-800">
              {validation.is_valid
                ? "Dataset validated successfully"
                : "Dataset validation failed"}
            </p>
          </div>

          <p className="mt-2 text-xs text-slate-600">
            {validation.row_count} rows · {validation.column_count} columns
          </p>

          {validation.errors.map((error, index) => (
            <p key={index} className="mt-2 text-sm text-red-700">
              • {error}
            </p>
          ))}

          {validation.warnings.map((warning, index) => (
            <p key={index} className="mt-2 text-sm text-amber-700">
              • {warning}
            </p>
          ))}
        </div>
      )}
    </section>
  );
}
