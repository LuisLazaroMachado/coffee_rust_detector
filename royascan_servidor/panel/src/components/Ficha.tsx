"use client";
import { useEffect, useState } from "react";
import { ENFERMEDADES, ESTADOS, Evaluacion, NIVELES, SALVABLE, supabase } from "@/lib/supabase";

/** Ficha de una evaluación: foto procesada con mapa de calor y cuadros (con interruptores) + todos los datos. */
export default function Ficha({ e, onClose }: { e: Evaluacion; onClose: () => void }) {
  const [urls, setUrls] = useState<Record<string, string>>({});
  const [calor, setCalor] = useState(true);
  const [cuadros, setCuadros] = useState(true);

  useEffect(() => {
    const rutas = [e.ruta_procesada, e.ruta_mapa_calor, e.ruta_foto].filter(Boolean) as string[];
    supabase.storage.from("hojas").createSignedUrls(rutas, 3600).then(({ data }) => {
      const m: Record<string, string> = {};
      data?.forEach((d) => { if (d.path && d.signedUrl) m[d.path] = d.signedUrl; });
      setUrls(m);
    });
  }, [e]);

  const fila = (k: string, v: React.ReactNode) => (
    <div key={k} className="flex justify-between border-b py-1.5 text-sm"><span className="text-gray-500">{k}</span><span className="font-medium text-right">{v}</span></div>
  );
  const roya = e.estado === "roya";

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4" onClick={onClose}>
      <div className="bg-white rounded-2xl max-w-5xl w-full max-h-[92vh] overflow-auto p-6" onClick={(x) => x.stopPropagation()}>
        <div className="flex justify-between items-center mb-4">
          <h2 className="text-xl font-extrabold">{e.agricultor} · {new Date(e.creado).toLocaleString("es-PE")}</h2>
          <button onClick={onClose} className="text-2xl px-2">✕</button>
        </div>
        <div className="grid md:grid-cols-2 gap-6">
          <div>
            <div className="relative aspect-square bg-gray-100 rounded-xl overflow-hidden">
              {e.ruta_procesada && urls[e.ruta_procesada] && <img src={urls[e.ruta_procesada]} alt="hoja" className="absolute inset-0 w-full h-full" />}
              {roya && calor && e.ruta_mapa_calor && urls[e.ruta_mapa_calor] && <img src={urls[e.ruta_mapa_calor]} alt="mapa de calor" className="absolute inset-0 w-full h-full" />}
              {roya && cuadros && (
                <svg viewBox="0 0 640 640" className="absolute inset-0 w-full h-full">
                  {e.cuadros.map((b, i) => <rect key={i} x={b[0]} y={b[1]} width={b[2] - b[0]} height={b[3] - b[1]} fill="none" stroke="#ffeb3b" strokeWidth={2.5} />)}
                </svg>
              )}
            </div>
            {roya && (
              <div className="flex gap-6 mt-3 text-sm">
                <label className="flex items-center gap-2"><input type="checkbox" checked={calor} onChange={() => setCalor(!calor)} /> Mapa de calor</label>
                <label className="flex items-center gap-2"><input type="checkbox" checked={cuadros} onChange={() => setCuadros(!cuadros)} /> Cuadros ({e.cuadros.length})</label>
              </div>
            )}
            {e.ruta_foto && urls[e.ruta_foto] && <a href={urls[e.ruta_foto]} target="_blank" className="text-sm text-[#2e6b3f] underline mt-2 inline-block">Abrir foto original</a>}
          </div>
          <div>
            <div className="rounded-xl p-4 text-white mb-4" style={{ background: roya ? NIVELES[e.nivel].color : e.estado === "sin_roya" ? "#2e6b3f" : "#607d8b" }}>
              <div className="text-3xl font-black">{ESTADOS[e.estado].toUpperCase()}</div>
              <div>Probabilidad de roya: {(e.p_roya * 100).toFixed(0)} %</div>
              {roya && <div className="mt-1 font-bold">{e.pct_roya.toFixed(1)} % de la hoja · Nivel {e.nivel}: {NIVELES[e.nivel].nombre}</div>}
            </div>
            {roya && fila("Rango del %", `${e.pct_bajo.toFixed(1)} – ${e.pct_alto.toFixed(1)} %`)}
            {roya && fila("Seguridad del nivel", e.confianza_nivel != null ? `${(e.confianza_nivel * 100).toFixed(0)} %` : "—")}
            {fila("Estado de la hoja", SALVABLE[e.salvable])}
            {Object.entries(e.enfermedades).map(([k, v]) => fila(ENFERMEDADES[k] ?? k, `${(v * 100).toFixed(0)} %`))}
            {e.otra_afeccion && fila("Aviso", "Manchas no reconocidas: consultar especialista")}
            {fila("Ubicación", e.lat != null ? `${e.lat.toFixed(5)}, ${e.lon!.toFixed(5)} (±${e.precision_gps_m?.toFixed(0) ?? "?"} m)` : "Sin GPS")}
            {fila("País / región", [e.pais, e.region, e.localidad].filter(Boolean).join(" · ") || "—")}
            {fila("Tiempo del modelo", e.ms_inferencia != null ? `${e.ms_inferencia} ms (${e.acelerador})` : "—")}
            {fila("Versión app / modelo", `${e.version_app ?? "?"} / ${e.version_modelo ?? "?"}`)}
            {fila("Recibido en el servidor", new Date(e.recibido).toLocaleString("es-PE"))}
            {fila("Dispositivo", e.dispositivo.slice(0, 8))}
          </div>
        </div>
      </div>
    </div>
  );
}
