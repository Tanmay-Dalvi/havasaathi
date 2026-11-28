import { Activity, PlusCircle } from "lucide-react";

export interface ImpactFormValues {
  activityType: string;
  baselineMode: string;
  chosenMode: string;
  distanceKm: string;
  notes: string;
}

interface ImpactRecordFormProps {
  values: ImpactFormValues;
  onChange: <K extends keyof ImpactFormValues>(field: K, value: ImpactFormValues[K]) => void;
  onSubmit: () => void;
  isSubmitting: boolean;
  formError: string | null;
}

const INPUT_CLASS = "mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm";

export function ImpactRecordForm({
  values,
  onChange,
  onSubmit,
  isSubmitting,
  formError,
}: ImpactRecordFormProps) {
  return (
    <section aria-label="Record Sustainable Activity" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
      <h2 className="flex items-center gap-2 text-base font-semibold text-[#14452f]">
        <Activity className="h-4 w-4 text-[#0d7a72]" aria-hidden="true" />
        Log a Sustainable Trip or Household Action
      </h2>
      <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <div>
          <label htmlFor="imp-type" className="block text-xs font-medium text-[#43574c]">
            Activity Type
          </label>
          <select
            id="imp-type"
            value={values.activityType}
            onChange={(e) => onChange("activityType", e.target.value)}
            className={INPUT_CLASS}
          >
            <option value="public_transit">Public Transit</option>
            <option value="carpool">Carpool</option>
            <option value="sustainable_trip">Sustainable Trip</option>
            <option value="avoided_drive">Avoided Solo Drive</option>
            <option value="household_action">Household Action</option>
          </select>
        </div>
        <div>
          <label htmlFor="imp-base" className="block text-xs font-medium text-[#43574c]">
            Replaced Baseline
          </label>
          <select
            id="imp-base"
            value={values.baselineMode}
            onChange={(e) => onChange("baselineMode", e.target.value)}
            className={INPUT_CLASS}
          >
            <option value="private_car">Private Car</option>
            <option value="two_wheeler">Two-Wheeler</option>
            <option value="none">None (Non-trip action)</option>
          </select>
        </div>
        <div>
          <label htmlFor="imp-chosen" className="block text-xs font-medium text-[#43574c]">
            Chosen Mode / Action
          </label>
          <select
            id="imp-chosen"
            value={values.chosenMode}
            onChange={(e) => onChange("chosenMode", e.target.value)}
            className={INPUT_CLASS}
          >
            <option value="metro">Metro / Rail</option>
            <option value="bus">Public Bus</option>
            <option value="carpool">Carpool</option>
            <option value="ev_car">Electric Car</option>
            <option value="walking">Walking</option>
            <option value="cycling">Cycling</option>
            <option value="indoor_action">Indoor Clean-Air Action</option>
          </select>
        </div>
        <div>
          <label htmlFor="imp-dist" className="block text-xs font-medium text-[#43574c]">
            Distance (km)
          </label>
          <input
            id="imp-dist"
            type="number"
            min="0"
            max="300"
            step="0.5"
            value={values.distanceKm}
            onChange={(e) => onChange("distanceKm", e.target.value)}
            className={INPUT_CLASS}
          />
        </div>
        <div>
          <label htmlFor="imp-notes" className="block text-xs font-medium text-[#43574c]">
            Notes (Optional)
          </label>
          <input
            id="imp-notes"
            type="text"
            placeholder="e.g., Office metro trip"
            value={values.notes}
            onChange={(e) => onChange("notes", e.target.value)}
            className={INPUT_CLASS}
          />
        </div>
      </div>

      {formError && (
        <p className="mt-2 text-xs font-semibold text-rose-800" role="alert">
          {formError}
        </p>
      )}

      <button
        type="button"
        disabled={isSubmitting}
        onClick={onSubmit}
        className="mt-4 inline-flex items-center gap-2 rounded-xl bg-[#14452f] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#1c5a3e] disabled:opacity-60"
      >
        <PlusCircle className="h-4 w-4" aria-hidden="true" />
        Record Activity
      </button>
    </section>
  );
}
