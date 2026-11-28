import { useQuery } from "@tanstack/react-query";
import { api } from "../services/api";
import type { UserPreferencePayload } from "../types/api";

export function useAirQualityData(prefs: UserPreferencePayload | undefined) {
  const aqQuery = useQuery({
    queryKey: ["air-quality", prefs?.preferred_city, prefs?.latitude, prefs?.longitude],
    queryFn: () =>
      api.getAirQuality({
        latitude: prefs?.latitude,
        longitude: prefs?.longitude,
        location_name: prefs?.preferred_city,
        country_code: prefs?.country_code,
      }),
    enabled: Boolean(prefs),
  });

  const forecastQuery = useQuery({
    queryKey: ["air-quality-forecast", prefs?.preferred_city, prefs?.latitude, prefs?.longitude],
    queryFn: () =>
      api.getForecast({
        latitude: prefs?.latitude,
        longitude: prefs?.longitude,
        location_name: prefs?.preferred_city,
      }),
    enabled: Boolean(prefs),
  });

  return { aqQuery, forecastQuery };
}
