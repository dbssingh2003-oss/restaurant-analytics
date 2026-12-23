
import { useState } from "react";

import {
  AlertTriangle,
  Lightbulb,
  LoaderCircle,
  X,
} from "lucide-react";

import { getBusinessRecommendations } from "../services/api";

import type {
  BusinessRecommendationsResponse,
} from "../types/business-recommendations";

interface BusinessRecommendationsPanelProps {
  datasetId: string;
  filename: string;
  disabled?: boolean;
}

function getPriorityClass(priority: string): string {
  switch (priority.toLowerCase()) {
    case "high":
      return "bg-red-50 text-red-700";

    case "medium":
      return "bg-amber-50 text-amber-700";

    case "low":
      return "bg-blue-50 text-blue-700";

    default:
      return "bg-slate-100 text-slate-700";
  }
}

export default function BusinessRecommendationsPanel({
  datasetId,
  filename,
  disabled = false,
}: BusinessRecommendationsPanelProps) {
  const [isOpen, setIsOpen] = useState(false);

  const [loading, setLoading] = useState(false);

  const [recommendations, setRecommendations] =
    useState<BusinessRecommendationsResponse | null>(null);

  const [error, setError] = useState<string | null>(null);

  const loadRecommendations = async () => {
    setLoading(true);
    setError(null);
    setRecommendations(null);

    try {
      const result = await getBusinessRecommendations(datasetId);
      setRecommendations(result);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to load business recommendations."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleOpen = () => {
    setIsOpen(true);
    void loadRecommendations();
  };

  const handleClose = () => {
    setIsOpen(false);
  };

  return (
    <>
      <button
        type="button"
        title="View business recommendations"
        aria-label={`View recommendations for ${filename}`}
        disabled={disabled || loading}
        onClick={handleOpen}
        className="flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-2 text-emerald-700 transition hover:bg-emerald-50 disabled:cursor-not-allowed disabled:opacity-40"
      >
        {loading ? (
          <LoaderCircle size={16} className="animate-spin" />
        ) : (
          <Lightbulb size={16} />
        )}

        <span className="text-xs font-semibold">
          Recommendations
        </span>
      </button>

      {isOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4"
          role="presentation"
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="business-recommendations-title"
            className="flex max-h-[90vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl"
          >
            {/* HEADER */}

            <div className="flex items-start justify-between gap-4 border-b border-slate-200 p-5">
              <div className="flex items-center gap-3">
                <div className="rounded-xl bg-emerald-50 p-3 text-emerald-700">
                  <Lightbulb size={23} />
                </div>

                <div>
                  <h2
                    id="business-recommendations-title"
                    className="font-semibold text-slate-900"
                  >
                    Business Recommendations
                  </h2>

                  <p className="mt-1 text-sm text-slate-500">
                    {filename}
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={handleClose}
                aria-label="Close recommendations"
                className="rounded-lg border border-slate-200 p-2 text-slate-500 transition hover:bg-slate-50"
              >
                <X size={18} />
              </button>
            </div>

            {/* CONTENT */}

            <div className="overflow-y-auto p-5">
              {loading && (
                <div className="flex flex-col items-center justify-center gap-3 py-16 text-slate-500">
                  <LoaderCircle
                    size={30}
                    className="animate-spin text-emerald-600"
                  />

                  <p className="text-sm">
                    Analyzing your sales data...
                  </p>
                </div>
              )}

              {!loading && error && (
                <div
                  role="alert"
                  className="rounded-xl border border-red-200 bg-red-50 p-5"
                >
                  <div className="flex items-center gap-2 text-red-700">
                    <AlertTriangle size={19} />

                    <h3 className="font-semibold">
                      Unable to load recommendations
                    </h3>
                  </div>

                  <p className="mt-2 text-sm text-red-700">
                    {error}
                  </p>

                  <button
                    type="button"
                    onClick={() => void loadRecommendations()}
                    className="mt-4 rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-red-700"
                  >
                    Try Again
                  </button>
                </div>
              )}

              {!loading && !error && recommendations && (
                <div className="space-y-6">
                  {/* SUMMARY */}

                  <div className="rounded-xl border border-emerald-100 bg-emerald-50 p-4">
                    <p className="text-sm font-semibold text-emerald-900">
                      Analysis completed
                    </p>

                    <p className="mt-1 text-sm text-emerald-800">
                      {recommendations.total_recommendations} recommendation
                      {recommendations.total_recommendations === 1
                        ? ""
                        : "s"}{" "}
                      generated from this dataset.
                    </p>
                  </div>

                  {/* RECOMMENDATIONS */}

                  <section>
                    <h3 className="mb-3 font-semibold text-slate-800">
                      Recommended Actions
                    </h3>

                    {recommendations.recommendations.length === 0 ? (
                      <div className="rounded-xl border border-dashed border-slate-200 p-8 text-center">
                        <Lightbulb
                          size={28}
                          className="mx-auto text-slate-300"
                        />

                        <p className="mt-3 text-sm font-semibold text-slate-600">
                          No recommendations available
                        </p>

                        <p className="mt-1 text-xs text-slate-400">
                          There are no recommendations to display for this dataset.
                        </p>
                      </div>
                    ) : (
                      <div className="space-y-3">
                        {recommendations.recommendations.map(
                          (recommendation, index) => (
                            <article
                              key={`${recommendation.title}-${index}`}
                              className="rounded-xl border border-slate-200 p-4"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <h4 className="font-semibold text-slate-900">
                                  {recommendation.title}
                                </h4>

                                <span
                                  className={`rounded-full px-3 py-1 text-xs font-semibold ${getPriorityClass(recommendation.priority)}`}
                                >
                                  {recommendation.priority} priority
                                </span>
                              </div>

                              <p className="mt-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
                                {recommendation.category}
                              </p>

                              <p className="mt-3 text-sm leading-6 text-slate-600">
                                {recommendation.description}
                              </p>

                              <div className="mt-4 rounded-lg bg-slate-50 p-3">
                                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                                  Supporting Metric
                                </p>

                                <p className="mt-1 text-sm font-medium text-slate-800">
                                  {recommendation.supporting_metric}
                                </p>
                              </div>

                              <div className="mt-3">
                                <p className="text-xs font-semibold uppercase tracking-wide text-emerald-700">
                                  Suggested Action
                                </p>

                                <p className="mt-1 text-sm leading-6 text-slate-700">
                                  {recommendation.suggested_action}
                                </p>
                              </div>
                            </article>
                          )
                        )}
                      </div>
                    )}
                  </section>

                  {/* INSIGHTS SUMMARY */}

                  {recommendations.insights_summary.length > 0 && (
                    <section>
                      <h3 className="mb-3 font-semibold text-slate-800">
                        Key Sales Insights
                      </h3>

                      <div className="space-y-2">
                        {recommendations.insights_summary.map(
                          (summary, index) => (
                            <div
                              key={index}
                              className="flex gap-3 rounded-lg bg-slate-50 p-3"
                            >
                              <span className="mt-0.5 text-emerald-600">
                                <Lightbulb size={16} />
                              </span>

                              <p className="text-sm leading-6 text-slate-700">
                                {summary}
                              </p>
                            </div>
                          )
                        )}
                      </div>
                    </section>
                  )}

                  {/* LIMITATIONS */}

                  {recommendations.limitations.length > 0 && (
                    <section>
                      <h3 className="mb-3 font-semibold text-slate-800">
                        Analysis Limitations
                      </h3>

                      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
                        <div className="mb-3 flex items-center gap-2 text-amber-800">
                          <AlertTriangle size={17} />

                          <h4 className="text-sm font-semibold">
                            Important Information
                          </h4>
                        </div>

                        <ul className="list-disc space-y-2 pl-5 text-sm leading-6 text-amber-900">
                          {recommendations.limitations.map(
                            (limitation, index) => (
                              <li key={index}>
                                {limitation}
                              </li>
                            )
                          )}
                        </ul>
                      </div>
                    </section>
                  )}

                  <p className="text-xs leading-5 text-slate-400">
                    These are rule-based, data-driven suggestions derived
                    from recorded sales data. They are not predictions
                    from a trained machine learning model.
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
