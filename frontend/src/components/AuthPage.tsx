
import { useState, type FormEvent } from "react";
import {
  Activity,
  ArrowRight,
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  Store,
  Utensils,
} from "lucide-react";

import {
  loginRestaurant,
  registerRestaurant,
  setAccessToken,
} from "../services/api";

import type { Restaurant } from "../types/auth";

interface Props {
  onAuthenticated: (restaurant: Restaurant) => void;
}

export default function AuthPage({ onAuthenticated }: Props) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [restaurantName, setRestaurantName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (mode === "register" && restaurantName.trim().length < 2) {
      setError("Restaurant name must contain at least 2 characters.");
      return;
    }

    if (password.length < (mode === "register" ? 8 : 1)) {
      setError(
        mode === "register"
          ? "Password must contain at least 8 characters."
          : "Please enter your password."
      );
      return;
    }

    setBusy(true);

    try {
      const result =
        mode === "register"
          ? await registerRestaurant({
              restaurant_name: restaurantName.trim(),
              owner_email: email.trim(),
              password,
            })
          : await loginRestaurant({
              owner_email: email.trim(),
              password,
            });

      setAccessToken(result.access_token);
      onAuthenticated(result.restaurant);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Authentication failed. Please try again."
      );
    } finally {
      setBusy(false);
    }
  };

  const switchMode = (nextMode: "login" | "register") => {
    setMode(nextMode);
    setError(null);
    setPassword("");
  };

  return (
    <main className="flex min-h-screen bg-slate-50">
      <section className="relative hidden flex-1 flex-col justify-between overflow-hidden bg-emerald-950 p-12 text-white lg:flex">
        <div className="relative z-10 flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500">
            <Utensils size={25} />
          </div>
          <div>
            <h1 className="text-xl font-bold">RestoIQ</h1>
            <p className="text-xs text-emerald-200">
              Restaurant Intelligence
            </p>
          </div>
        </div>

        <div className="relative z-10 max-w-xl">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-emerald-700 bg-emerald-900/60 px-4 py-2 text-sm text-emerald-100">
            <Activity size={16} />
            Data-driven restaurant management
          </div>

          <h2 className="text-5xl font-bold leading-tight tracking-tight">
            Turn your sales data into smarter decisions.
          </h2>

          <p className="mt-6 max-w-lg text-lg leading-8 text-emerald-100/80">
            Analyze restaurant performance, understand sales trends,
            manage your datasets and forecast future revenue.
          </p>

          <div className="mt-10 grid grid-cols-2 gap-4">
            <div className="rounded-2xl border border-emerald-800 bg-emerald-900/50 p-5">
              <p className="text-sm text-emerald-200">Analytics</p>
              <p className="mt-2 text-lg font-semibold">
                Sales insights
              </p>
            </div>

            <div className="rounded-2xl border border-emerald-800 bg-emerald-900/50 p-5">
              <p className="text-sm text-emerald-200">Machine learning</p>
              <p className="mt-2 text-lg font-semibold">
                Revenue forecasts
              </p>
            </div>
          </div>
        </div>

        <p className="relative z-10 text-xs text-emerald-300">
          Smart Restaurant Analytics & Revenue Prediction
        </p>

        <div className="pointer-events-none absolute -right-40 -top-40 h-96 w-96 rounded-full border-[60px] border-emerald-800/30" />
        <div className="pointer-events-none absolute -bottom-48 -left-32 h-96 w-96 rounded-full border-[60px] border-emerald-800/30" />
      </section>

      <section className="flex w-full items-center justify-center px-5 py-12 lg:w-[560px] lg:shrink-0 lg:px-12">
        <div className="w-full max-w-md">
          <div className="mb-9 flex items-center gap-3 lg:hidden">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-600 text-white">
              <Utensils size={23} />
            </div>
            <div>
              <h1 className="text-lg font-bold text-slate-900">
                RestoIQ
              </h1>
              <p className="text-xs text-slate-500">
                Restaurant Intelligence
              </p>
            </div>
          </div>

          <div className="mb-8">
            <p className="text-sm font-semibold text-emerald-700">
              RESTAURANT WORKSPACE
            </p>

            <h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-900">
              {mode === "login" ? "Welcome back" : "Create your account"}
            </h2>

            <p className="mt-2 text-sm leading-6 text-slate-500">
              {mode === "login"
                ? "Sign in to access your restaurant analytics dashboard."
                : "Register your restaurant to get started with RestoIQ."}
            </p>
          </div>

          <div className="mb-7 grid grid-cols-2 rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => switchMode("login")}
              className={`rounded-lg py-2.5 text-sm font-semibold transition ${
                mode === "login"
                  ? "bg-white text-emerald-700 shadow-sm"
                  : "text-slate-500 hover:text-slate-800"
              }`}
            >
              Sign in
            </button>

            <button
              type="button"
              onClick={() => switchMode("register")}
              className={`rounded-lg py-2.5 text-sm font-semibold transition ${
                mode === "register"
                  ? "bg-white text-emerald-700 shadow-sm"
                  : "text-slate-500 hover:text-slate-800"
              }`}
            >
              Register
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-5">
            {mode === "register" && (
              <div>
                <label
                  htmlFor="restaurantName"
                  className="mb-2 block text-sm font-medium text-slate-700"
                >
                  Restaurant name
                </label>

                <div className="relative">
                  <Store
                    size={18}
                    className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
                  />
                  <input
                    id="restaurantName"
                    type="text"
                    value={restaurantName}
                    onChange={(event) =>
                      setRestaurantName(event.target.value)
                    }
                    required
                    minLength={2}
                    maxLength={150}
                    autoComplete="organization"
                    placeholder="Enter restaurant name"
                    className="w-full rounded-xl border border-slate-200 bg-white py-3 pl-11 pr-4 text-sm outline-none transition focus:border-emerald-500 focus:ring-4 focus:ring-emerald-100"
                  />
                </div>
              </div>
            )}

            <div>
              <label
                htmlFor="email"
                className="mb-2 block text-sm font-medium text-slate-700"
              >
                Owner email address
              </label>

              <div className="relative">
                <Mail
                  size={18}
                  className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
                />
                <input
                  id="email"
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                  maxLength={255}
                  autoComplete="email"
                  placeholder="name@example.com"
                  className="w-full rounded-xl border border-slate-200 bg-white py-3 pl-11 pr-4 text-sm outline-none transition focus:border-emerald-500 focus:ring-4 focus:ring-emerald-100"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="password"
                className="mb-2 block text-sm font-medium text-slate-700"
              >
                Password
              </label>

              <div className="relative">
                <LockKeyhole
                  size={18}
                  className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
                />
                <input
                  id="password"
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                  minLength={mode === "register" ? 8 : 1}
                  maxLength={128}
                  autoComplete={
                    mode === "login" ? "current-password" : "new-password"
                  }
                  placeholder="Enter your password"
                  className="w-full rounded-xl border border-slate-200 bg-white py-3 pl-11 pr-12 text-sm outline-none transition focus:border-emerald-500 focus:ring-4 focus:ring-emerald-100"
                />

                <button
                  type="button"
                  onClick={() => setShowPassword((value) => !value)}
                  aria-label={
                    showPassword ? "Hide password" : "Show password"
                  }
                  className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
                >
                  {showPassword ? (
                    <EyeOff size={18} />
                  ) : (
                    <Eye size={18} />
                  )}
                </button>
              </div>

              {mode === "register" && (
                <p className="mt-2 text-xs text-slate-400">
                  Use at least 8 characters.
                </p>
              )}
            </div>

            {error && (
              <div
                role="alert"
                className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
              >
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={busy}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-3.5 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {busy
                ? mode === "login"
                  ? "Signing in..."
                  : "Creating account..."
                : mode === "login"
                  ? "Sign in to dashboard"
                  : "Create restaurant account"}

              {!busy && <ArrowRight size={17} />}
            </button>
          </form>

          <p className="mt-8 text-center text-xs leading-5 text-slate-400">
            Protected restaurant workspace · Secure authentication
          </p>
        </div>
      </section>
    </main>
  );
}
