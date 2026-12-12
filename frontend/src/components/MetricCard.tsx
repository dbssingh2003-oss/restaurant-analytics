import type { LucideIcon } from "lucide-react";

interface MetricCardProps {
  title: string;
  value: string;
  hint: string;
  icon: LucideIcon;
  accent: "emerald" | "blue" | "violet" | "amber";
}

const accents = {
  emerald: "bg-emerald-50 text-emerald-700",
  blue: "bg-blue-50 text-blue-700",
  violet: "bg-violet-50 text-violet-700",
  amber: "bg-amber-50 text-amber-700",
};

export default function MetricCard({
  title,
  value,
  hint,
  icon: Icon,
  accent,
}: MetricCardProps) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm font-medium text-slate-500">{title}</p>
          <h3 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
            {value}
          </h3>
          <p className="mt-2 text-xs text-slate-400">{hint}</p>
        </div>

        <div className={`rounded-xl p-3 ${accents[accent]}`}>
          <Icon size={21} />
        </div>
      </div>
    </div>
  );
}
