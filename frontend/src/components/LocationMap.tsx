import { useEffect, useRef } from "react";
import L from "leaflet";

interface Props {
  latitude: number;
  longitude: number;
  locationName: string;
  aqiLabel: string;
}

export function LocationMap({ latitude, longitude, locationName, aqiLabel }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    if (!mapRef.current) {
      const map = L.map(el, {
        center: [latitude, longitude],
        zoom: 11,
        scrollWheelZoom: false,
      });
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 18,
      }).addTo(map);
      mapRef.current = map;
    } else {
      mapRef.current.setView([latitude, longitude], 11);
    }

    const popupEl = document.createElement("div");
    const titleEl = document.createElement("strong");
    titleEl.textContent = locationName;
    popupEl.appendChild(titleEl);
    popupEl.appendChild(document.createElement("br"));
    popupEl.appendChild(document.createTextNode(aqiLabel));
    popupEl.appendChild(document.createElement("br"));
    popupEl.appendChild(document.createTextNode("Approximate modelled grid zone"));

    const map = mapRef.current;
    const circle = L.circle([latitude, longitude], {
      radius: 4500,
      color: "#14452f",
      fillColor: "#0d7a72",
      fillOpacity: 0.22,
      weight: 2,
    })
      .addTo(map)
      .bindPopup(popupEl);

    return () => {
      circle.remove();
    };
  }, [latitude, longitude, locationName, aqiLabel]);

  useEffect(() => {
    return () => {
      mapRef.current?.remove();
      mapRef.current = null;
    };
  }, []);

  return (
    <figure className="rounded-xl border border-[#d5dfd7] bg-white p-3">
      <div
        ref={containerRef}
        className="h-60 w-full rounded-lg bg-[#edf1ec]"
        role="region"
        aria-label={`Approximate modelled air-quality zone map for ${locationName}`}
      />
      <figcaption className="mt-2 text-xs text-[#43574c]">
        Map displays an approximate 4.5 km grid area around {locationName} (rounded coordinates for privacy; OpenStreetMap tiles).
      </figcaption>
    </figure>
  );
}
