import { AlertOctagon, AlertTriangle, CheckCircle2, HelpCircle, Info, ShieldAlert } from "lucide-react";
import type { SeverityLevel } from "../types/api";

interface Props {
  severity: SeverityLevel;
  label?: string;
}

const CONFIG: Record<
  SeverityLevel,
  { bg: string; text: string; border: string; defaultLabel: string; Icon: typeof CheckCircle2 }
> = {
  good: {
    bg: "bg-emerald-50",
    text: "text-emerald-900",
    border: "border-emerald-300",
    defaultLabel: "Good",
    Icon: CheckCircle2,
  },
  satisfactory: {
    bg: "bg-teal-50",
    text: "text-teal-900",
    border: "border-teal-300",
    defaultLabel: "Satisfactory",
    Icon: Info,
  },
  moderate: {
    bg: "bg-amber-50",
    text: "text-amber-950",
    border: "border-amber-300",
    defaultLabel: "Moderately Polluted",
    Icon: AlertTriangle,
  },
  poor: {
    bg: "bg-orange-50",
    text: "text-orange-950",
    border: "border-orange-300",
    defaultLabel: "Poor",
    Icon: AlertTriangle,
  },
  very_poor: {
    bg: "bg-red-50",
    text: "text-red-950",
    border: "border-red-300",
    defaultLabel: "Very Poor",
    Icon: ShieldAlert,
  },
  severe: {
    bg: "bg-rose-100",
    text: "text-rose-950",
    border: "border-rose-400",
    defaultLabel: "Severe",
    Icon: AlertOctagon,
  },
  unavailable: {
    bg: "bg-slate-100",
    text: "text-slate-800",
    border: "border-slate-300",
    defaultLabel: "Unavailable",
    Icon: HelpCircle,
  },
};

export function SeverityBadge({ severity, label }: Props) {
  const cfg = CONFIG[severity] ?? CONFIG.unavailable;
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${cfg.bg} ${cfg.text} ${cfg.border}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label ?? cfg.defaultLabel}</span>
    </span>
  );
}
