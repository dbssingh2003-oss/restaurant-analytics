import type { PerformanceItem } from "../types/analytics";
import { formatCurrency } from "../utils/format";

interface Props {
  title: string;
  subtitle: string;
  items: PerformanceItem[];
  tone: "emerald" | "violet";
}

export default function PerformanceCard({
  title,
  subtitle,
  items,
  tone,
}: Props) {
  const maximumRevenue = Math.max(
    1,
    ...items.map((item) => item.revenue)
  );

  const barColor =
    tone === "emerald" ? "bg-emerald-500" : "bg-violet-500";

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-5">
        <h2 className="font-semibold text-slate-900">{title}</h2>
        <p className="mt-1 text-sm text-slate-500">{subtitle}</p>
      </div>

      {items.length === 0 ? (
        <p className="py-10 text-center text-sm text-slate-400">
          No performance data available.
        </p>
      ) : (
        <div className="space-y-5">
          {items.map((item, index) => (
            <div key={`${item.name}-${index}`}>
              <div className="mb-2 flex items-center justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-xs font-semibold text-slate-600">
                    {index + 1}
                  </span>

                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-800">
                      {item.name}
                    </p>
                    <p className="text-xs text-slate-400">
                      {item.quantity_sold} units sold
                    </p>
                  </div>
                </div>

                <span className="shrink-0 text-sm font-semibold text-slate-700">
                  {formatCurrency(item.revenue)}
                </span>
              </div>

              <div className="ml-10 h-2 overflow-hidden rounded-full bg-slate-100">
                <div
                  className={`h-full rounded-full ${barColor}`}
                  style={{
                    width: `${(item.revenue / maximumRevenue) * 100}%`,
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
