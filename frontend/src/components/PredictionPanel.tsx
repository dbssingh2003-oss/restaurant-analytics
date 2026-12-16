
import { useState } from "react";
import {
  Activity,
  BrainCircuit,
  CalendarDays,
  ChartNoAxesCombined,
  RefreshCw,
  TrendingUp,
} from "lucide-react";

import RevenueForecastChart from "./RevenueForecastChart";

import type {
  RevenuePredictionResponse,
} from "../types/prediction";

import { formatCurrency } from "../utils/format";

interface Props {
  file: File | null;
  prediction: RevenuePredictionResponse | null;
  busy: boolean;
  onPredict: (
    forecastDays: number,
    retrain: boolean
  ) => void;
}

export default function PredictionPanel({
  file,
  prediction,
  busy,
  onPredict,
}: Props) {
  const [forecastDays, setForecastDays] = useState(7);
  const [retrain, setRetrain] = useState(true);

  const totalPredictedRevenue =
    prediction?.forecast.reduce(
      (total, point) => total + point.predicted_revenue,
      0
    ) ?? 0;

  const averagePredictedRevenue =
    prediction && prediction.forecast.length > 0
      ? totalPredictedRevenue / prediction.forecast.length
      : 0;

  const formatModelName = (name: string) =>
    name
      .split("_")
      .map(
        (word) =>
          word.charAt(0).toUpperCase() + word.slice(1)
      )
      .join(" ");

  return (
    <section className="space-y-5">

      {/* PREDICTION CONTROLS */}

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">

        <div className="mb-5 flex items-center gap-3">
          <div className="rounded-xl bg-violet-50 p-3 text-violet-700">
            <BrainCircuit size={23} />
          </div>

          <div>
            <h2 className="font-semibold text-slate-900">
              AI Revenue Prediction
            </h2>

            <p className="mt-1 text-sm text-slate-500">
              Forecast your restaurant's future revenue using machine learning.
            </p>
          </div>
        </div>

        {/* SELECTED DATASET */}

        <div className="mb-5 rounded-xl bg-slate-50 p-4">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            Selected sales dataset
          </p>

          <p className="mt-2 truncate text-sm font-semibold text-slate-800">
            {file ? file.name : "No CSV file selected"}
          </p>

          <p className="mt-1 text-xs text-slate-400">
            {file
              ? `${(file.size / 1024).toFixed(1)} KB`
              : "Upload a restaurant sales CSV above to continue."}
          </p>
        </div>

        {/* FORECAST DURATION */}

        <div className="mb-5">
          <label
            htmlFor="forecastDays"
            className="mb-2 block text-sm font-semibold text-slate-700"
          >
            Forecast duration
          </label>

          <div className="relative">
            <CalendarDays
              size={18}
              className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
            />

            <select
              id="forecastDays"
              value={forecastDays}
              onChange={(event) =>
                setForecastDays(Number(event.target.value))
              }
              disabled={busy}
              className="w-full rounded-xl border border-slate-200 bg-white py-3 pl-11 pr-4 text-sm font-medium text-slate-700 outline-none transition focus:border-violet-500 focus:ring-4 focus:ring-violet-100 disabled:opacity-50"
            >
              <option value={7}>Next 7 days</option>
              <option value={14}>Next 14 days</option>
              <option value={30}>Next 30 days</option>
            </select>
          </div>
        </div>

        {/* MODEL TRAINING OPTION */}

        <label className="mb-5 flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 p-4">
          <input
            type="checkbox"
            checked={retrain}
            disabled={busy}
            onChange={(event) =>
              setRetrain(event.target.checked)
            }
            className="mt-1 h-4 w-4 accent-violet-600"
          />

          <span>
            <span className="block text-sm font-semibold text-slate-800">
              Train a new machine learning model
            </span>

            <span className="mt-1 block text-xs leading-5 text-slate-500">
              Evaluate available models, select the best-performing model,
              and save a new model version.
            </span>

            <span className="mt-2 block text-xs font-medium text-violet-700">
              Uncheck this option to reuse the latest saved model.
              A saved model must already exist.
            </span>
          </span>
        </label>

        {/* GENERATE PREDICTION */}

        <button
          type="button"
          disabled={!file || busy}
          onClick={() => onPredict(forecastDays, retrain)}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-violet-600 px-4 py-3.5 text-sm font-semibold text-white transition hover:bg-violet-700 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {busy ? (
            <>
              <RefreshCw size={18} className="animate-spin" />
              Generating prediction...
            </>
          ) : (
            <>
              <TrendingUp size={18} />
              Generate Revenue Forecast
            </>
          )}
        </button>

        <p className="mt-3 text-center text-xs leading-5 text-slate-400">
          Requires sufficient historical sales data.
          Forecasts are estimates, not guaranteed revenue.
        </p>

      </div>

      {/* PREDICTION RESULTS */}

      {prediction && (
        <>

          {/* MODEL SUMMARY */}

          <div className="rounded-2xl border border-violet-200 bg-violet-50 p-5">

            <div className="flex flex-wrap items-center justify-between gap-3">

              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-violet-700">
                  Selected machine learning model
                </p>

                <h3 className="mt-2 text-xl font-bold text-slate-900">
                  {formatModelName(prediction.selected_model)}
                </h3>

                <p className="mt-1 text-sm text-slate-600">
                  Model version: {prediction.model_version}
                </p>
              </div>

              <span className="rounded-full bg-white px-3 py-2 text-xs font-semibold text-violet-700">
                {prediction.model_reused
                  ? "Existing model reused"
                  : "New model trained"}
              </span>

            </div>

          </div>

          {/* FORECAST METRICS */}

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center gap-2 text-sm text-slate-500">
                <TrendingUp size={17} className="text-emerald-600" />
                Total forecast revenue
              </div>

              <p className="mt-3 text-2xl font-bold text-slate-900">
                {formatCurrency(totalPredictedRevenue)}
              </p>

              <p className="mt-1 text-xs text-slate-400">
                Across {prediction.forecast_days} forecast days
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center gap-2 text-sm text-slate-500">
                <ChartNoAxesCombined size={17} className="text-blue-600" />
                Average daily forecast
              </div>

              <p className="mt-3 text-2xl font-bold text-slate-900">
                {formatCurrency(averagePredictedRevenue)}
              </p>

              <p className="mt-1 text-xs text-slate-400">
                Average predicted revenue per day
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center gap-2 text-sm text-slate-500">
                <CalendarDays size={17} className="text-violet-600" />
                Historical days
              </div>

              <p className="mt-3 text-2xl font-bold text-slate-900">
                {prediction.historical_days}
              </p>

              <p className="mt-1 text-xs text-slate-400">
                Days used from historical sales
              </p>
            </div>

          </div>

          {/* FORECAST CHART */}

          <RevenueForecastChart
            data={prediction.forecast}
          />

          {/* MODEL PERFORMANCE */}

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">

            <div className="mb-5">
              <h3 className="font-semibold text-slate-900">
                Model Performance
              </h3>

              <p className="mt-1 text-sm text-slate-500">
                Evaluation metrics returned by the backend.
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">

                <thead>
                  <tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
                    <th className="px-3 py-3">Model</th>
                    <th className="px-3 py-3">MAE</th>
                    <th className="px-3 py-3">RMSE</th>
                    <th className="px-3 py-3">R²</th>
                  </tr>
                </thead>

                <tbody>
                  {Object.entries(prediction.model_metrics).map(
                    ([modelName, metrics]) => (
                      <tr
                        key={modelName}
                        className="border-b border-slate-100 last:border-0"
                      >
                        <td className="px-3 py-4 font-medium text-slate-800">
                          {formatModelName(modelName)}
                        </td>

                        <td className="px-3 py-4 text-slate-600">
                          {formatCurrency(metrics.mae)}
                        </td>

                        <td className="px-3 py-4 text-slate-600">
                          {formatCurrency(metrics.rmse)}
                        </td>

                        <td className="px-3 py-4 text-slate-600">
                          {metrics.r2 === null
                            ? "N/A"
                            : metrics.r2.toFixed(3)}
                        </td>
                      </tr>
                    )
                  )}
                </tbody>

              </table>
            </div>

            <p className="mt-4 text-xs text-slate-400">
              MAE and RMSE are measured in revenue units. Lower values generally indicate lower prediction errors.
            </p>

          </div>

          {/* FORECAST NOTES */}

          {prediction.notes.length > 0 && (
            <div className="rounded-2xl border border-amber-200 bg-amber-50 p-5">

              <div className="mb-3 flex items-center gap-2">
                <Activity size={18} className="text-amber-700" />

                <h3 className="font-semibold text-amber-900">
                  Forecast assumptions and notes
                </h3>
              </div>

              <ul className="space-y-2">
                {prediction.notes.map((note, index) => (
                  <li
                    key={index}
                    className="text-sm leading-6 text-amber-900"
                  >
                    • {note}
                  </li>
                ))}
              </ul>

            </div>
          )}

        </>
      )}

    </section>
  );
}
