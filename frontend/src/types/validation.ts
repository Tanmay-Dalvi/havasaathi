import { z } from "zod";

export const preferenceFormSchema = z.object({
  preferred_city: z.string().trim().min(1, "City name is required").max(120),
  occupation_lifestyle: z.string().trim().min(2, "Select a lifestyle profile"),
  work_schedule: z.string().trim().min(3, "Enter typical work hours, e.g. 09:00-18:00").max(80),
  school_schedule: z.string().max(80).nullable(),
  commute_mode: z.string().min(2),
  daily_distance_km: z.coerce.number().min(0, "Distance cannot be negative").max(300, "Max 300 km"),
  exercise_habit: z.string().min(2),
  home_ventilation: z.string().min(2),
  budget_preference: z.enum(["zero_cost", "low", "moderate", "flexible"]),
  vulnerability_note: z.string().max(120).nullable(),
});

export const mobilityCompareSchema = z.object({
  distance_km: z.coerce.number().gt(0, "Distance must be greater than 0 km").max(300, "Max 300 km"),
  trips_per_week: z.coerce.number().int().min(1, "At least 1 trip").max(50, "Max 50 trips/week"),
  baseline_mode: z.enum(["private_car", "two_wheeler", "bus", "metro", "carpool", "ev_car"]),
});

export const impactRecordSchema = z.object({
  activity_type: z.enum(["sustainable_trip", "carpool", "public_transit", "avoided_drive", "household_action"]),
  baseline_mode: z.enum(["private_car", "two_wheeler", "none"]),
  chosen_mode: z.enum(["walking", "cycling", "metro", "bus", "carpool", "ev_car", "indoor_action"]),
  distance_km: z.coerce.number().min(0, "Distance cannot be negative").max(300),
  notes: z.string().max(240).optional(),
});

export const communityJoinSchema = z.object({
  challenge_id: z.number().int().positive(),
  region_label: z.string().trim().min(2, "Enter a neighborhood or zone name").max(80),
  action_note: z.string().trim().min(3, "Describe your clean-air action").max(200),
  actions_count: z.coerce.number().int().min(1).max(20),
});

export const assistantMessageSchema = z.object({
  message: z.string().trim().min(2, "Please type at least 2 characters").max(1000),
});
