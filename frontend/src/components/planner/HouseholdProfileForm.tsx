import { RefreshCw } from "lucide-react";

export type BudgetPreference = "zero_cost" | "low" | "moderate" | "flexible";

export interface HouseholdFormState {
  lifestyle: string;
  workSchedule: string;
  schoolSchedule: string;
  commuteMode: string;
  distanceKm: string;
  exerciseHabit: string;
  ventilation: string;
  budget: BudgetPreference;
  vulnerability: string;
}

interface HouseholdProfileFormProps {
  cityName: string;
  values: HouseholdFormState;
  onChange: <K extends keyof HouseholdFormState>(field: K, value: HouseholdFormState[K]) => void;
  onSubmit: () => void;
  isSubmitting: boolean;
  formError: string | null;
  feedback: string | null;
}

const INPUT_CLASS = "mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm";

export function HouseholdProfileForm({
  cityName,
  values,
  onChange,
  onSubmit,
  isSubmitting,
  formError,
  feedback,
}: HouseholdProfileFormProps) {
  return (
    <section aria-label="Lifestyle Onboarding Form" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
      <h2 className="text-base font-semibold text-[#14452f]">Household Profile — {cityName}</h2>
      <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div>
          <label htmlFor="lifestyle-select" className="block text-xs font-medium text-[#43574c]">
            Occupation / Lifestyle
          </label>
          <select
            id="lifestyle-select"
            value={values.lifestyle}
            onChange={(e) => onChange("lifestyle", e.target.value)}
            className={INPUT_CLASS}
          >
            <option value="office_commuter">Office Commuter</option>
            <option value="remote_worker">Work from Home</option>
            <option value="family_with_school_kids">Family with School Children</option>
            <option value="outdoor_worker">Frequent Outdoor Worker</option>
            <option value="senior_household">Older Adult Household</option>
          </select>
        </div>

        <div>
          <label htmlFor="work-hours-input" className="block text-xs font-medium text-[#43574c]">
            Typical Work Schedule
          </label>
          <input
            id="work-hours-input"
            type="text"
            value={values.workSchedule}
            onChange={(e) => onChange("workSchedule", e.target.value)}
            className={INPUT_CLASS}
          />
        </div>

        <div>
          <label htmlFor="school-hours-input" className="block text-xs font-medium text-[#43574c]">
            School Schedule (Optional)
          </label>
          <input
            id="school-hours-input"
            type="text"
            placeholder="e.g., 07:30-14:00"
            value={values.schoolSchedule}
            onChange={(e) => onChange("schoolSchedule", e.target.value)}
            className={INPUT_CLASS}
          />
        </div>

        <div>
          <label htmlFor="commute-select" className="block text-xs font-medium text-[#43574c]">
            Primary Commute Mode
          </label>
          <select
            id="commute-select"
            value={values.commuteMode}
            onChange={(e) => onChange("commuteMode", e.target.value)}
            className={INPUT_CLASS}
          >
            <option value="private_car">Private Car</option>
            <option value="two_wheeler">Two-Wheeler</option>
            <option value="metro">Metro / Rail</option>
            <option value="bus">Public Bus</option>
            <option value="carpool">Carpool</option>
            <option value="walking">Walking</option>
            <option value="cycling">Cycling</option>
          </select>
        </div>

        <div>
          <label htmlFor="distance-input" className="block text-xs font-medium text-[#43574c]">
            Daily Travel Distance (km)
          </label>
          <input
            id="distance-input"
            type="number"
            min={0}
            max={300}
            step="0.5"
            value={values.distanceKm}
            onChange={(e) => onChange("distanceKm", e.target.value)}
            className={INPUT_CLASS}
          />
        </div>

        <div>
          <label htmlFor="exercise-select" className="block text-xs font-medium text-[#43574c]">
            Outdoor Exercise Habit
          </label>
          <select
            id="exercise-select"
            value={values.exerciseHabit}
            onChange={(e) => onChange("exerciseHabit", e.target.value)}
            className={INPUT_CLASS}
          >
            <option value="morning_walk">Morning Walk</option>
            <option value="evening_jog">Evening Jog</option>
            <option value="outdoor_cycling">Outdoor Cycling</option>
            <option value="indoor_only">Indoor Workouts Only</option>
          </select>
        </div>

        <div>
          <label htmlFor="ventilation-select" className="block text-xs font-medium text-[#43574c]">
            Home Ventilation Type
          </label>
          <select
            id="ventilation-select"
            value={values.ventilation}
            onChange={(e) => onChange("ventilation", e.target.value)}
            className={INPUT_CLASS}
          >
            <option value="natural_windows">Natural Windows</option>
            <option value="exhaust_assisted">Exhaust Fan Assisted</option>
            <option value="hepa_equipped">HEPA Air Purifier Equipped</option>
          </select>
        </div>

        <div>
          <label htmlFor="budget-select" className="block text-xs font-medium text-[#43574c]">
            Budget Preference
          </label>
          <select
            id="budget-select"
            value={values.budget}
            onChange={(e) => onChange("budget", e.target.value as BudgetPreference)}
            className={INPUT_CLASS}
          >
            <option value="zero_cost">Zero Cost Only</option>
            <option value="low">Low Budget</option>
            <option value="moderate">Moderate Budget</option>
            <option value="flexible">Flexible</option>
          </select>
        </div>

        <div>
          <label htmlFor="vuln-input" className="block text-xs font-medium text-[#43574c]">
            Optional Sensitivity Consideration
          </label>
          <input
            id="vuln-input"
            type="text"
            placeholder="Optional (e.g., young kids, mild asthma)"
            value={values.vulnerability}
            onChange={(e) => onChange("vulnerability", e.target.value)}
            className={INPUT_CLASS}
          />
        </div>
      </div>

      {formError && (
        <p className="mt-3 text-xs font-semibold text-rose-800" role="alert">
          {formError}
        </p>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <button
          type="button"
          disabled={isSubmitting}
          onClick={onSubmit}
          className="inline-flex items-center gap-2 rounded-xl bg-[#14452f] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#1c5a3e] disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${isSubmitting ? "animate-spin" : ""}`} aria-hidden="true" />
          {isSubmitting ? "Generating Plan..." : "Generate Personalized Routine"}
        </button>
        {feedback && (
          <span className="text-xs font-medium text-[#0d7a72]" role="status">
            {feedback}
          </span>
        )}
      </div>
    </section>
  );
}
