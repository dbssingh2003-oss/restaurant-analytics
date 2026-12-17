
import { lazy, Suspense, useEffect, useState } from "react";

import {
  Activity,
  BarChart3,
  CalendarDays,
  Database,
  FileSpreadsheet,
  LayoutDashboard,
  LogOut,
  ShoppingBag,
  TrendingUp,
  Utensils,
  Wallet,
} from "lucide-react";

import MetricCard from "./components/MetricCard";
import UploadPanel from "./components/UploadPanel";
import PerformanceCard from "./components/PerformanceCard";
import AuthPage from "./components/AuthPage";

import {
  analyzeDataset,
  validateDataset,
  predictRevenue,
  getAccessToken,
  getCurrentRestaurant,
  clearAccessToken,
} from "./services/api";

import type {
  AnalyticsResponse,
  DatasetValidationResponse,
} from "./types/analytics";

import type { Restaurant } from "./types/auth";

import type {
  RevenuePredictionResponse,
} from "./types/prediction";

import {
  formatCurrency,
  formatNumber,
} from "./utils/format";

// Load heavier dashboard modules only when needed.
const RevenueChart = lazy(
  () => import("./components/RevenueChart")
);

const PredictionPanel = lazy(
  () => import("./components/PredictionPanel")
);

const DatasetManager = lazy(
  () => import("./components/DatasetManager")
);

function ModuleLoader() {
  return (
    <div className="flex min-h-64 items-center justify-center rounded-2xl border border-slate-200 bg-white text-sm text-slate-500">
      <Activity size={18} className="mr-2 animate-spin text-emerald-600" />
      Loading dashboard module...
    </div>
  );
}

function App() {
  const [restaurant, setRestaurant] =
    useState<Restaurant | null>(null);

  const [authLoading, setAuthLoading] = useState(true);
  const [authError, setAuthError] = useState<string | null>(null);

  const [file, setFile] = useState<File | null>(null);

  const [validation, setValidation] =
    useState<DatasetValidationResponse | null>(null);

  const [analytics, setAnalytics] =
    useState<AnalyticsResponse | null>(null);

  const [prediction, setPrediction] =
    useState<RevenuePredictionResponse | null>(null);

  const [busy, setBusy] =
    useState<"validate" | "analyze" | null>(null);

  const [predictionBusy, setPredictionBusy] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // --------------------------------------------------
  // RESTORE AUTHENTICATED SESSION
  // --------------------------------------------------

  useEffect(() => {
    let cancelled = false;

    const restoreSession = async () => {
      const token = getAccessToken();

      if (!token) {
        setAuthLoading(false);
        return;
      }

      try {
        const currentRestaurant =
          await getCurrentRestaurant();

        if (!cancelled) {
          setRestaurant(currentRestaurant);
        }
      } catch (caught) {
        if (!cancelled) {
          setAuthError(
            caught instanceof Error
              ? caught.message
              : "Unable to restore your session."
          );
        }
      } finally {
        if (!cancelled) {
          setAuthLoading(false);
        }
      }
    };

    void restoreSession();

    return () => {
      cancelled = true;
    };
  }, []);

  // --------------------------------------------------
  // AUTHENTICATION
  // --------------------------------------------------

  const handleAuthenticated = (
    authenticatedRestaurant: Restaurant
  ) => {
    setRestaurant(authenticatedRestaurant);
    setAuthError(null);
  };

  const handleLogout = () => {
    clearAccessToken();

    setRestaurant(null);
    setFile(null);
    setValidation(null);
    setAnalytics(null);
    setPrediction(null);

    setError(null);
    setNotice(null);
    setAuthError(null);

    setBusy(null);
    setPredictionBusy(false);
  };

  // --------------------------------------------------
  // FILE SELECTION
  // --------------------------------------------------

  const handleFileChange = (selectedFile: File | null) => {
    setFile(selectedFile);
    setValidation(null);
    setAnalytics(null);
    setPrediction(null);

    setError(null);
    setNotice(null);
  };

  // --------------------------------------------------
  // DATASET VALIDATION
  // --------------------------------------------------

  const handleValidate = async () => {
    if (!file) return;

    setBusy("validate");
    setError(null);
    setNotice(null);

    try {
      const result = await validateDataset(file);

      setValidation(result);

      setNotice(
        result.is_valid
          ? "Your CSV passed dataset validation."
          : "The CSV contains validation errors. Review the details below."
      );
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Dataset validation failed."
      );
    } finally {
      setBusy(null);
    }
  };

  // --------------------------------------------------
  // RESTAURANT ANALYTICS
  // --------------------------------------------------

  const handleAnalyze = async () => {
    if (!file) return;

    setBusy("analyze");
    setError(null);
    setNotice(null);

    try {
      const result = await analyzeDataset(file);

      setAnalytics(result);

      setNotice(
        "Restaurant analytics generated successfully."
      );
    } catch (caught) {
      setAnalytics(null);

      setError(
        caught instanceof Error
          ? caught.message
          : "Analytics generation failed."
      );
    } finally {
      setBusy(null);
    }
  };

  // --------------------------------------------------
  // REVENUE PREDICTION
  // --------------------------------------------------

  const handlePredict = async (
    forecastDays: number,
    retrain: boolean
  ) => {
    if (!file) {
      setError("Please select a CSV file first.");
      return;
    }

    setPredictionBusy(true);
    setPrediction(null);
    setError(null);
    setNotice(null);

    try {
      const result = await predictRevenue(
        file,
        forecastDays,
        retrain
      );

      setPrediction(result);

      setNotice(
        result.model_reused
          ? "Revenue forecast generated using your existing saved model."
          : "Revenue forecast generated and a new model version saved successfully."
      );
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Revenue prediction failed."
      );
    } finally {
      setPredictionBusy(false);
    }
  };

  // --------------------------------------------------
  // AUTHENTICATION LOADING
  // --------------------------------------------------

  if (authLoading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="text-center">
          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-emerald-100 border-t-emerald-600" />

          <p className="mt-4 text-sm font-medium text-slate-600">
            Restoring your restaurant session...
          </p>
        </div>
      </main>
    );
  }

  // --------------------------------------------------
  // LOGIN / REGISTRATION
  // --------------------------------------------------

  if (!restaurant) {
    return (
      <>
        <AuthPage
          onAuthenticated={handleAuthenticated}
        />

        {authError && (
          <div
            role="alert"
            className="fixed bottom-4 left-4 right-4 z-50 mx-auto max-w-lg rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800 shadow-lg"
          >
            {authError}
          </div>
        )}
      </>
    );
  }

  // --------------------------------------------------
  // RESTAURANT DASHBOARD
  // --------------------------------------------------

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <div className="mx-auto flex min-h-screen max-w-[1600px]">

        {/* SIDEBAR */}

        <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white px-6 py-8 lg:flex lg:flex-col">

          <div className="mb-10 flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-600 text-white">
              <Utensils size={23} />
            </div>

            <div>
              <h2 className="text-lg font-bold">
                RestoIQ
              </h2>

              <p className="text-xs text-slate-400">
                Restaurant Intelligence
              </p>
            </div>
          </div>

          <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Workspace
          </p>

          <nav className="space-y-2">

            <a
              href="#overview"
              className="flex items-center gap-3 rounded-xl bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-700"
            >
              <LayoutDashboard size={18} />
              Overview
            </a>

            <a
              href="#upload"
              className="flex items-center gap-3 rounded-xl px-4 py-3 text-sm text-slate-600 hover:bg-slate-50"
            >
              <FileSpreadsheet size={18} />
              Upload Data
            </a>

            <a
              href="#datasets"
              className="flex items-center gap-3 rounded-xl px-4 py-3 text-sm text-slate-600 hover:bg-slate-50"
            >
              <Database size={18} />
              Datasets
            </a>

            <a
              href="#analytics"
              className="flex items-center gap-3 rounded-xl px-4 py-3 text-sm text-slate-600 hover:bg-slate-50"
            >
              <BarChart3 size={18} />
              Sales Analytics
            </a>

            <a
              href="#predictions"
              className="flex items-center gap-3 rounded-xl px-4 py-3 text-sm text-slate-600 hover:bg-slate-50"
            >
              <TrendingUp size={18} />
              Revenue Prediction
            </a>

          </nav>

          <div className="mt-auto rounded-2xl bg-slate-50 p-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-700">
              <Activity
                size={17}
                className="text-emerald-600"
              />
              Backend Integration
            </div>

            <p className="mt-2 text-xs leading-5 text-slate-500">
              Connected through the FastAPI development proxy.
            </p>

            <div className="mt-3 flex items-center gap-2 text-xs font-medium text-emerald-700">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              Authenticated
            </div>
          </div>

        </aside>

        {/* MAIN CONTENT */}

        <div className="min-w-0 flex-1">

          {/* HEADER */}

          <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 bg-white px-5 py-5 lg:px-10">

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-emerald-700">
                Restaurant Intelligence
              </p>

              <h1 className="mt-1 text-xl font-bold tracking-tight sm:text-2xl">
                Restaurant Overview
              </h1>

              <p className="mt-1 text-sm text-slate-500">
                Welcome, {restaurant.restaurant_name}.
              </p>
            </div>

            <div className="flex items-center gap-3">
              <div className="hidden rounded-full border border-emerald-100 bg-emerald-50 px-4 py-2 text-xs font-semibold text-emerald-700 sm:block">
                Analytics Workspace
              </div>

              <button
                type="button"
                onClick={handleLogout}
                className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-600 transition hover:border-red-200 hover:bg-red-50 hover:text-red-600"
              >
                <LogOut size={17} />
                Logout
              </button>
            </div>

          </header>

          {/* DASHBOARD BODY */}

          <main className="space-y-7 px-5 py-7 lg:px-10 lg:py-9">

            {/* STATUS MESSAGES */}

            {notice && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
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

            {/* BUSINESS PERFORMANCE */}

            <section id="overview">
              <div className="mb-4">
                <h2 className="font-semibold text-slate-800">
                  Business Performance
                </h2>

                <p className="mt-1 text-sm text-slate-500">
                  Key restaurant performance indicators.
                </p>
              </div>

              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">

                <MetricCard
                  title="Total Revenue"
                  value={
                    analytics
                      ? formatCurrency(analytics.total_revenue)
                      : "—"
                  }
                  hint="Based on uploaded sales data"
                  icon={Wallet}
                  accent="emerald"
                />

                <MetricCard
                  title="Total Orders"
                  value={
                    analytics
                      ? formatNumber(analytics.order_count)
                      : "—"
                  }
                  hint="Unique restaurant orders"
                  icon={ShoppingBag}
                  accent="blue"
                />

                <MetricCard
                  title="Average Order Value"
                  value={
                    analytics
                      ? formatCurrency(analytics.average_order_value)
                      : "—"
                  }
                  hint="Revenue per unique order"
                  icon={BarChart3}
                  accent="violet"
                />

                <MetricCard
                  title="Sales Days"
                  value={
                    analytics
                      ? formatNumber(analytics.daily_revenue.length)
                      : "—"
                  }
                  hint="Days represented in the dataset"
                  icon={CalendarDays}
                  accent="amber"
                />

              </div>
            </section>

            {/* CSV UPLOAD AND REVENUE CHART */}

            <section className="grid gap-5 xl:grid-cols-2">

              <UploadPanel
                file={file}
                validation={validation}
                busy={busy}
                onFileChange={handleFileChange}
                onValidate={handleValidate}
                onAnalyze={handleAnalyze}
              />

              {analytics ? (
                <Suspense fallback={<ModuleLoader />}>
                  <RevenueChart
                    data={analytics.daily_revenue}
                  />
                </Suspense>
              ) : (
                <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="mb-6">
                    <h2 className="font-semibold text-slate-900">
                      Revenue Overview
                    </h2>

                    <p className="mt-1 text-sm text-slate-500">
                      Daily restaurant revenue
                    </p>
                  </div>

                  <div className="flex h-64 items-center justify-center text-center">
                    <div>
                      <BarChart3
                        size={34}
                        className="mx-auto text-slate-300"
                      />

                      <p className="mt-3 text-sm font-medium text-slate-500">
                        No revenue data yet
                      </p>

                      <p className="mt-1 text-sm text-slate-400">
                        Upload and analyze a CSV file to view revenue.
                      </p>
                    </div>
                  </div>
                </section>
              )}

            </section>

            {/* DATASET MANAGEMENT */}

            <section id="datasets">
              <Suspense fallback={<ModuleLoader />}>
                <DatasetManager />
              </Suspense>
            </section>

            {/* PRODUCT AND CATEGORY ANALYTICS */}

            <section id="analytics">
              <div className="mb-4">
                <h2 className="font-semibold text-slate-800">
                  Sales Performance Analysis
                </h2>

                <p className="mt-1 text-sm text-slate-500">
                  Product and category performance from your uploaded data.
                </p>
              </div>

              <div className="grid gap-5 xl:grid-cols-2">
                <PerformanceCard
                  title="Top Selling Products"
                  subtitle="Ranked by generated revenue"
                  items={analytics?.top_products ?? []}
                  tone="emerald"
                />

                <PerformanceCard
                  title="Category Performance"
                  subtitle="Revenue by restaurant category"
                  items={analytics?.top_categories ?? []}
                  tone="violet"
                />
              </div>
            </section>

            {/* ML REVENUE PREDICTION */}

            <section id="predictions">
              <div className="mb-4">
                <h2 className="font-semibold text-slate-800">
                  Revenue Forecasting
                </h2>

                <p className="mt-1 text-sm text-slate-500">
                  Generate future revenue estimates using historical sales data.
                </p>
              </div>

              <Suspense fallback={<ModuleLoader />}>
                <PredictionPanel
                  file={file}
                  prediction={prediction}
                  busy={predictionBusy}
                  onPredict={handlePredict}
                />
              </Suspense>
            </section>

            {/* FOOTER */}

            <footer className="border-t border-slate-200 pt-5 text-center text-xs text-slate-400">
              Smart Restaurant Analytics & Revenue Prediction · Built with React and FastAPI
            </footer>

          </main>
        </div>

      </div>
    </div>
  );
}

export default App;
