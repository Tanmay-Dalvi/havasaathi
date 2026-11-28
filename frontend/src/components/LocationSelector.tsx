import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MapPin, Navigation, Search, Check, Loader2 } from "lucide-react";
import { api } from "../services/api";
import { useDebounce } from "../hooks/useDebounce";
import type { LocationCandidate } from "../types/api";

interface Props {
  currentCity: string;
  onLocationChanged?: () => void;
}

export function LocationSelector({ currentCity, onLocationChanged }: Props) {
  const queryClient = useQueryClient();
  const [searchInput, setSearchInput] = useState("");
  const debouncedQuery = useDebounce(searchInput, 350);
  const [geoMessage, setGeoMessage] = useState<string | null>(null);

  const searchQuery = useQuery({
    queryKey: ["location-search", debouncedQuery],
    queryFn: () => api.searchLocations(debouncedQuery),
    enabled: debouncedQuery.trim().length >= 2,
  });

  const savedQuery = useQuery({
    queryKey: ["saved-locations"],
    queryFn: api.listSavedLocations,
  });

  const selectMutation = useMutation({
    mutationFn: (loc: LocationCandidate) => api.saveLocation({ ...loc, is_preferred: true }),
    onSuccess: async () => {
      setSearchInput("");
      setGeoMessage("Preferred location updated.");
      await queryClient.invalidateQueries({ queryKey: ["preferences"] });
      await queryClient.invalidateQueries({ queryKey: ["saved-locations"] });
      await queryClient.invalidateQueries({ queryKey: ["air-quality"] });
      await queryClient.invalidateQueries({ queryKey: ["air-quality-forecast"] });
      onLocationChanged?.();
    },
  });

  const handleUseBrowserGeo = () => {
    if (!("geolocation" in navigator)) {
      setGeoMessage("Browser geolocation is not supported in this environment. Use city search instead.");
      return;
    }
    setGeoMessage("Requesting explicit browser location permission...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        // Round coordinates to 2 decimals (~1.1km) to avoid storing unnecessary precision
        const lat = Math.round(pos.coords.latitude * 100) / 100;
        const lon = Math.round(pos.coords.longitude * 100) / 100;
        selectMutation.mutate({
          name: "Current Area",
          country: "Local",
          country_code: null,
          latitude: lat,
          longitude: lon,
          timezone: "auto",
        });
      },
      (err) => {
        if (err.code === err.PERMISSION_DENIED) {
          setGeoMessage("Location permission declined. Search and select your city manually above.");
        } else {
          setGeoMessage("Could not acquire browser location. Please search your city manually.");
        }
      },
      { timeout: 8000 }
    );
  };

  return (
    <div className="rounded-xl border border-[#d5dfd7] bg-white p-4 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-[#14452f]">
          <MapPin className="h-4 w-4" aria-hidden="true" />
          <span>Active Location: {currentCity}</span>
        </div>
        <button
          type="button"
          onClick={handleUseBrowserGeo}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-1.5 text-xs font-medium text-[#13221a] hover:bg-[#e7f6f4]"
        >
          <Navigation className="h-3.5 w-3.5 text-[#0d7a72]" aria-hidden="true" />
          Use Browser Location
        </button>
      </div>

      <div className="mt-3">
        <label htmlFor="city-search-input" className="block text-xs font-medium text-[#43574c]">
          Search city or locality
        </label>
        <div className="relative mt-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#43574c]" aria-hidden="true" />
          <input
            id="city-search-input"
            type="search"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Type city name (e.g., Delhi, Gurugram, Lucknow, London)..."
            className="w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] py-2 pl-9 pr-3 text-sm text-[#13221a] focus:border-[#0d7a72] focus:bg-white"
          />
        </div>
      </div>

      {searchQuery.isFetching && (
        <p className="mt-2 flex items-center gap-1.5 text-xs text-[#43574c]">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          Searching locations...
        </p>
      )}

      {searchQuery.data && debouncedQuery.trim().length >= 2 && (
        <div className="mt-2 space-y-1" role="region" aria-label="Geocoding search results">
          {searchQuery.data.message && (
            <p className="text-xs text-amber-800">{searchQuery.data.message}</p>
          )}
          <ul className="divide-y divide-[#edf1ec] rounded-lg border border-[#d5dfd7]">
            {searchQuery.data.results.map((item, idx) => (
              <li key={`${item.name}-${item.latitude}-${idx}`}>
                <button
                  type="button"
                  onClick={() => selectMutation.mutate(item)}
                  className="flex w-full items-center justify-between px-3 py-2 text-left text-xs hover:bg-[#e7f6f4]"
                >
                  <span>
                    <strong className="text-[#13221a]">{item.name}</strong>
                    <span className="text-[#43574c]">
                      {item.admin1 ? `, ${item.admin1}` : ""} · {item.country}
                    </span>
                  </span>
                  <span className="font-medium text-[#0d7a72]">Select</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {savedQuery.data && savedQuery.data.length > 0 && (
        <div className="mt-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-[#43574c]">Saved Locations</p>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {savedQuery.data.map((loc) => (
              <button
                key={loc.id}
                type="button"
                onClick={() => selectMutation.mutate(loc)}
                className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs font-medium ${
                  loc.is_preferred
                    ? "border-[#14452f] bg-[#14452f] text-white"
                    : "border-[#d5dfd7] bg-[#f6f7f4] text-[#13221a] hover:bg-[#e7f6f4]"
                }`}
              >
                {loc.is_preferred && <Check className="h-3 w-3" aria-hidden="true" />}
                {loc.name}
              </button>
            ))}
          </div>
        </div>
      )}

      {geoMessage && (
        <p className="mt-2 text-xs text-[#0d7a72]" role="status">
          {geoMessage}
        </p>
      )}
    </div>
  );
}
