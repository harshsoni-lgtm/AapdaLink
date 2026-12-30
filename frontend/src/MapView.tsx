import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Incident, Shelter } from "./api";

type Props = { shelters: Shelter[]; items: Incident[]; colors: string[]; picked: { lat: string; lon: string }; onPick: (lat: string, lon: string) => void };

export default function MapView({ shelters, items, colors, picked, onPick }: Props) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map>(null!);
  const layer = useRef<L.LayerGroup>(null!);
  useEffect(() => {
    map.current = L.map(el.current!).setView([26, 92.5], 6); // North-East India
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap contributors" }).addTo(map.current);
    map.current.on("click", (e) => onPick(e.latlng.lat.toFixed(5), e.latlng.wrap().lng.toFixed(5)));
    layer.current = L.layerGroup().addTo(map.current);
    return () => { map.current.remove(); };
  }, []);
  useEffect(() => {
    layer.current.clearLayers();
    for (const i of items.filter((x) => x.status !== "rejected"))
      L.circleMarker([i.lat, i.lon], { radius: 8, color: colors[i.severity - 1], fillOpacity: 0.7 })
        .bindTooltip(`#${i.id} ${i.category.replace(/_/g, " ")}`).addTo(layer.current);
    for (const s of shelters) {
      const tip = document.createElement("span"); // text only, shelter names are user input
      tip.textContent = `${s.name}: ${s.capacity - s.occupancy} places free`;
      L.marker([s.lat, s.lon], { icon: L.divIcon({ className: "shelter-pin", iconSize: [16, 16] }) }).bindTooltip(tip).addTo(layer.current);
    }
    if (picked.lat && picked.lon) L.circleMarker([+picked.lat, +picked.lon], { radius: 10, color: "#2563eb", dashArray: "4" }).addTo(layer.current);
  }, [items, shelters, picked]);
  return <div ref={el} className="card relative z-0 h-80 !p-0" aria-label="Incident map" />;
}
