
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { RevenueForecastPoint } from "../types/prediction";
import { formatCurrency } from "../utils/format";

interface Props {
  data: RevenueForecastPoint[];
}

export default function RevenueForecastChart({ data }: Props) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-6 flex items-center justify-between gap-3">
        <div>
          <h2 className="font-semibold text-slate-900">
            Revenue Forecast
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Predicted daily restaurant revenue
          </p>
        </div>

        <span className="rounded-lg bg-violet-50 px-3 py-1.5 text-xs font-semibold text-violet-700">
          AI / ML Prediction
        </span>
      </div>

      {data.length === 0 ? (
        <div className="flex h-64 items-center justify-center rounded-xl border border-dashed border-slate-200 text-center">
          <div>
            <p className="font-medium text-slate-500">
              No forecast available
            </p>
            <p className="mt-1 text-sm text-slate-400">
              Generate a revenue prediction to view results.
            </p>
          </div>
        </div>
      ) : (
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={data}
              margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
            >
              <defs>
                <linearGradient
                  id="forecastFill"
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="1"
                >
                  <stop
                    offset="0%"
                    stopColor="#7c3aed"
                    stopOpacity={0.22}
                  />
                  <stop
                    offset="95%"
                    stopColor="#7c3aed"
                    stopOpacity={0.01}
                  />
                </linearGradient>
              </defs>

              <CartesianGrid
                stroke="#e2e8f0"
                strokeDasharray="4 4"
                vertical={false}
              />

              <XAxis
                dataKey="forecast_date"
                tick={{ fontSize: 11, fill: "#64748b" }}
                tickLine={false}
                axisLine={false}
                minTickGap={24}
              />

              <YAxis
                tickFormatter={(value: number) =>
                  value >= 1000
                    ? `₹${(value / 1000).toFixed(1)}k`
                    : `₹${value}`
                }
                tick={{ fontSize: 11, fill: "#64748b" }}
                tickLine={false}
                axisLine={false}
                width={65}
              />

              <Tooltip
                formatter={(value) => formatCurrency(Number(value))}
                labelFormatter={(label) => `Forecast date: ${label}`}
                contentStyle={{
                  borderRadius: 12,
                  border: "1px solid #e2e8f0",
                }}
              />

              <Area
                type="monotone"
                dataKey="predicted_revenue"
                name="Predicted Revenue"
                stroke="#7c3aed"
                strokeWidth={2.5}
                fill="url(#forecastFill)"
                activeDot={{ r: 5, fill: "#7c3aed" }}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}
