import { Clock, Database, Info, AlertCircle } from "lucide-react";
import type { ProvenanceMetadata } from "../types/api";

export function ProvenanceBanner({ provenance }: { provenance: ProvenanceMetadata }) {
  const isUnavailable = provenance.source_type === "unavailable";
  return (
    <section
      aria-label="Data provenance and freshness"
      className={`rounded-xl border p-3.5 text-xs ${
        isUnavailable
          ? "border-amber-300 bg-amber-50 text-amber-950"
          : provenance.is_stale
            ? "border-amber-300 bg-amber-50/70 text-amber-950"
            : "border-[#d5dfd7] bg-[#edf1ec] text-[#283a30]"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-semibold">
          {isUnavailable ? (
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          ) : (
            <Database className="h-4 w-4 shrink-0 text-[#14452f]" aria-hidden="true" />
          )}
          <span>
            Source: {provenance.source_name} ({provenance.source_type.replace("_", " ")})
          </span>
        </div>
        <div className="flex items-center gap-1.5 font-medium">
          <Clock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            {provenance.freshness_label}
            {provenance.observation_timestamp ? ` · Obs: ${provenance.observation_timestamp}` : ""}
          </span>
        </div>
      </div>
      <p className="mt-1.5 flex items-start gap-1.5 text-[11px] leading-relaxed">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>
          <strong>Methodology:</strong> {provenance.methodology} <strong>Limitations:</strong> {provenance.limitations}
        </span>
      </p>
    </section>
  );
}
