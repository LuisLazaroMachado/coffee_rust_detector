"use client";
import "leaflet/dist/leaflet.css";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import { Evaluacion, ESTADOS, NIVELES } from "@/lib/supabase";

/** Mapa del mundo: un punto por foto (lugar donde se tomó), coloreado por nivel de severidad. */
export default function Mapa({ datos, onSelect }: { datos: Evaluacion[]; onSelect: (e: Evaluacion) => void }) {
  const conGps = datos.filter((d) => d.lat != null && d.lon != null);
  const centro: [number, number] = conGps.length
    ? [conGps.reduce((s, d) => s + d.lat!, 0) / conGps.length, conGps.reduce((s, d) => s + d.lon!, 0) / conGps.length]
    : [-10.73, -75.27]; // Villa Rica, Pasco
  return (
    <MapContainer center={centro} zoom={conGps.length ? 9 : 6} className="h-[420px] w-full rounded-xl z-0">
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {conGps.map((d) => (
        <CircleMarker key={d.id} center={[d.lat!, d.lon!]} radius={8}
          pathOptions={{ color: "#222", weight: 1, fillColor: d.estado === "roya" ? NIVELES[d.nivel].color : d.estado === "sin_roya" ? "#2e6b3f" : "#607d8b", fillOpacity: 0.85 }}>
          <Popup>
            <b>{d.agricultor}</b><br />
            {ESTADOS[d.estado]}{d.estado === "roya" ? ` · ${d.pct_roya.toFixed(1)} % · nivel ${d.nivel}` : ""}<br />
            {new Date(d.creado).toLocaleString("es-PE")}<br />
            <button className="text-[#2e6b3f] underline" onClick={() => onSelect(d)}>Ver ficha</button>
          </Popup>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}
