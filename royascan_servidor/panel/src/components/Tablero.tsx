"use client";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Ficha from "./Ficha";
import { ENFERMEDADES, ESTADOS, Evaluacion, NIVELES, SALVABLE, supabase } from "@/lib/supabase";

const Mapa = dynamic(() => import("./Mapa"), { ssr: false, loading: () => <div className="h-[420px] bg-gray-100 rounded-xl" /> });

type Filtros = { pais: string; region: string; estado: string; nivel: string; salvable: string; enfermedad: string; agricultor: string; desde: string; hasta: string; pctMin: string; pctMax: string };
const VACIO: Filtros = { pais: "", region: "", estado: "", nivel: "", salvable: "", enfermedad: "", agricultor: "", desde: "", hasta: "", pctMin: "", pctMax: "" };

/** Geocodificación inversa (OpenStreetMap / Nominatim): país, región y localidad a partir de las coordenadas.
 *  Funciona en cualquier país. Se hace desde el panel, 1 consulta por segundo (política de uso de Nominatim). */
async function geocodificar(d: Evaluacion) {
  const r = await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=10&accept-language=es&lat=${d.lat}&lon=${d.lon}`);
  if (!r.ok) return null;
  const j = await r.json();
  const a = j.address ?? {};
  return { pais: a.country ?? null, region: a.state ?? a.region ?? a.province ?? null, localidad: a.city ?? a.town ?? a.village ?? a.county ?? null };
}

export default function Tablero({ email }: { email: string }) {
  const [datos, setDatos] = useState<Evaluacion[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [f, setF] = useState<Filtros>(VACIO);
  const [sel, setSel] = useState<Evaluacion | null>(null);
  const [geo, setGeo] = useState<string | null>(null);

  const cargar = useCallback(async () => {
    const { data, error } = await supabase.from("evaluaciones").select("*").order("creado", { ascending: false }).limit(5000);
    if (error) setError(error.message);
    else setDatos((data ?? []) as Evaluacion[]);
  }, []);

  // eslint-disable-next-line react-hooks/set-state-in-effect -- carga inicial de datos desde Supabase
  useEffect(() => { cargar(); }, [cargar]);

  // Completa país/región de las evaluaciones nuevas que tienen GPS
  useEffect(() => {
    const pendientes = datos.filter((d) => d.lat != null && d.lon != null && !d.pais);
    if (!pendientes.length || geo) return;
    let cancelado = false;
    (async () => {
      for (let i = 0; i < pendientes.length && !cancelado; i++) {
        setGeo(`Ubicando ${i + 1} de ${pendientes.length}…`);
        const g = await geocodificar(pendientes[i]).catch(() => null);
        if (g) {
          await supabase.from("evaluaciones").update(g).eq("id", pendientes[i].id);
          setDatos((prev) => prev.map((x) => (x.id === pendientes[i].id ? { ...x, ...g } : x)));
        }
        await new Promise((r) => setTimeout(r, 1100));
      }
      setGeo(null);
    })();
    return () => { cancelado = true; };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [datos.length]);

  const opciones = (k: keyof Evaluacion) => [...new Set(datos.map((d) => d[k]).filter(Boolean) as string[])].sort();

  const vista = useMemo(() => datos.filter((d) =>
    (!f.pais || d.pais === f.pais) &&
    (!f.region || d.region === f.region) &&
    (!f.estado || d.estado === f.estado) &&
    (!f.nivel || String(d.nivel) === f.nivel) &&
    (!f.salvable || d.salvable === f.salvable) &&
    (!f.enfermedad || (d.enfermedades?.[f.enfermedad] ?? 0) >= 0.5) &&
    (!f.agricultor || d.agricultor.toLowerCase().includes(f.agricultor.toLowerCase())) &&
    (!f.desde || d.creado >= f.desde) &&
    (!f.hasta || d.creado <= f.hasta + "T23:59:59") &&
    (!f.pctMin || d.pct_roya >= Number(f.pctMin)) &&
    (!f.pctMax || d.pct_roya <= Number(f.pctMax))
  ), [datos, f]);

  const conRoya = vista.filter((d) => d.estado === "roya");
  const porNivel = [0, 1, 2, 3, 4].map((n) => ({ nivel: `${n} · ${NIVELES[n].nombre}`, n, cantidad: vista.filter((d) => (d.estado === "roya" ? d.nivel : 0) === n && d.estado !== "no_concluyente").length }));
  const porMes = Object.entries(vista.reduce<Record<string, { total: number; roya: number }>>((acc, d) => {
    const m = d.creado.slice(0, 7);
    acc[m] ??= { total: 0, roya: 0 };
    acc[m].total++;
    if (d.estado === "roya") acc[m].roya++;
    return acc;
  }, {})).sort().map(([mes, v]) => ({ mes, ...v, pct: Math.round((100 * v.roya) / v.total) }));

  function exportar() {
    const cols = ["id", "creado", "agricultor", "pais", "region", "localidad", "lat", "lon", "estado", "p_roya", "pct_roya", "pct_bajo", "pct_alto", "nivel", "confianza_nivel", "salvable", "minador", "phoma", "ojo_de_gallo", "otra_afeccion", "ms_inferencia", "version_modelo"];
    const filas = vista.map((d) => cols.map((c) => {
      const v = c in ENFERMEDADES ? d.enfermedades?.[c] : (d as unknown as Record<string, unknown>)[c];
      const s = v == null ? "" : String(v);
      return /[;"\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    }).join(";"));
    const csv = "﻿" + [cols.join(";"), ...filas].join("\n"); // BOM + ";" → Excel en español lo abre bien
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    a.download = `royascan_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
  }

  const sel_ = (k: keyof Filtros, label: string, opts: [string, string][]) => (
    <select className="border rounded-lg p-2 text-sm bg-white" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value, ...(k === "pais" ? { region: "" } : {}) })}>
      <option value="">{label}</option>
      {opts.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
    </select>
  );
  const kpi = (t: string, v: string, sub?: string) => (
    <div className="bg-white rounded-xl p-4 shadow-sm"><div className="text-sm text-gray-500">{t}</div><div className="text-3xl font-black">{v}</div>{sub && <div className="text-xs text-gray-400">{sub}</div>}</div>
  );

  return (
    <main className="min-h-screen bg-[#fff8ec] p-6 space-y-5 text-[#1f1a17]">
      <header className="flex flex-wrap justify-between items-center gap-3">
        <h1 className="text-2xl font-extrabold text-[#2e6b3f]">☕ RoyaScan · Panel de vigilancia de la roya</h1>
        <div className="flex items-center gap-3 text-sm">
          {geo && <span className="text-gray-500">{geo}</span>}
          <span className="text-gray-500">{email}</span>
          <button onClick={cargar} className="border rounded-lg px-3 py-1.5 bg-white">Actualizar</button>
          <button onClick={() => supabase.auth.signOut()} className="border rounded-lg px-3 py-1.5 bg-white">Salir</button>
        </div>
      </header>
      {error && <div className="bg-red-100 text-red-800 rounded-lg p-3">No se pudieron leer los datos: {error}. ¿Tu usuario está en la tabla &quot;administradores&quot;?</div>}

      <section className="bg-white rounded-xl p-4 shadow-sm flex flex-wrap gap-2 items-center">
        {sel_("pais", "Todos los países", opciones("pais").map((p) => [p, p]))}
        {sel_("region", "Todas las regiones", [...new Set(datos.filter((d) => !f.pais || d.pais === f.pais).map((d) => d.region).filter(Boolean) as string[])].sort().map((r) => [r, r]))}
        {sel_("estado", "Todos los estados", Object.entries(ESTADOS))}
        {sel_("nivel", "Todos los niveles", Object.entries(NIVELES).map(([n, v]) => [n, `${n} · ${v.nombre}`]))}
        {sel_("salvable", "Recuperable o no", Object.entries(SALVABLE))}
        {sel_("enfermedad", "Otra enfermedad", Object.entries(ENFERMEDADES))}
        <input className="border rounded-lg p-2 text-sm w-36" placeholder="Agricultor" value={f.agricultor} onChange={(e) => setF({ ...f, agricultor: e.target.value })} />
        <input className="border rounded-lg p-2 text-sm w-20" placeholder="% mín" type="number" value={f.pctMin} onChange={(e) => setF({ ...f, pctMin: e.target.value })} />
        <input className="border rounded-lg p-2 text-sm w-20" placeholder="% máx" type="number" value={f.pctMax} onChange={(e) => setF({ ...f, pctMax: e.target.value })} />
        <input className="border rounded-lg p-2 text-sm" type="date" value={f.desde} onChange={(e) => setF({ ...f, desde: e.target.value })} />
        <input className="border rounded-lg p-2 text-sm" type="date" value={f.hasta} onChange={(e) => setF({ ...f, hasta: e.target.value })} />
        <button onClick={() => setF(VACIO)} className="text-sm underline">Limpiar</button>
        <button onClick={exportar} className="ml-auto bg-[#2e6b3f] text-white rounded-lg px-4 py-2 text-sm font-bold">Exportar a Excel ({vista.length})</button>
      </section>

      <section className="grid grid-cols-2 md:grid-cols-5 gap-4">
        {kpi("Hojas revisadas", String(vista.length))}
        {kpi("Con roya", String(conRoya.length), vista.length ? `${Math.round((100 * conRoya.length) / vista.length)} % de las hojas` : "")}
        {kpi("% de hoja con roya (promedio)", conRoya.length ? `${(conRoya.reduce((s, d) => s + d.pct_roya, 0) / conRoya.length).toFixed(1)} %` : "—", "solo hojas con roya")}
        {kpi("Graves (nivel 3–4)", String(conRoya.filter((d) => d.nivel >= 3).length))}
        {kpi("Agricultores", String(new Set(vista.map((d) => d.dispositivo)).size))}
      </section>

      <section className="grid lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 bg-white rounded-xl p-3 shadow-sm">
          <h2 className="font-bold mb-2">Mapa · un punto por foto, color según el nivel</h2>
          <Mapa datos={vista} onSelect={setSel} />
        </div>
        <div className="bg-white rounded-xl p-3 shadow-sm space-y-4">
          <h2 className="font-bold">Hojas por nivel</h2>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={porNivel}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="n" /><YAxis allowDecimals={false} /><Tooltip />
              <Bar dataKey="cantidad">{porNivel.map((p) => <Cell key={p.n} fill={NIVELES[p.n].color} />)}</Bar></BarChart>
          </ResponsiveContainer>
          <h2 className="font-bold">% de hojas con roya por mes</h2>
          <ResponsiveContainer width="100%" height={180}>
            <LineChart data={porMes}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="mes" /><YAxis unit="%" /><Tooltip />
              <Line type="monotone" dataKey="pct" stroke="#c62828" strokeWidth={2} /></LineChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="bg-white rounded-xl shadow-sm overflow-auto">
        <table className="w-full text-sm">
          <thead className="bg-[#ddebd7] text-left">
            <tr>{["Foto", "Fecha", "Agricultor", "Lugar", "Estado", "% roya", "Nivel", "Hoja", "Otras"].map((h) => <th key={h} className="p-2">{h}</th>)}</tr>
          </thead>
          <tbody>
            {vista.slice(0, 300).map((d) => (
              <tr key={d.id} className="border-t hover:bg-[#fff8ec] cursor-pointer" onClick={() => setSel(d)}>
                <td className="p-2"><Miniatura ruta={d.ruta_procesada} /></td>
                <td className="p-2 whitespace-nowrap">{new Date(d.creado).toLocaleString("es-PE")}</td>
                <td className="p-2">{d.agricultor}</td>
                <td className="p-2">{[d.localidad, d.region, d.pais].filter(Boolean).join(", ") || (d.lat != null ? "ubicando…" : "sin GPS")}</td>
                <td className="p-2">{ESTADOS[d.estado]}</td>
                <td className="p-2">{d.estado === "roya" ? `${d.pct_roya.toFixed(1)} %` : "—"}</td>
                <td className="p-2"><span className="px-2 py-0.5 rounded-full text-white text-xs" style={{ background: NIVELES[d.estado === "roya" ? d.nivel : 0].color }}>{d.estado === "roya" ? `${d.nivel} · ${NIVELES[d.nivel].nombre}` : "—"}</span></td>
                <td className="p-2">{SALVABLE[d.salvable]}</td>
                <td className="p-2">{Object.entries(d.enfermedades ?? {}).filter(([, v]) => v >= 0.5).map(([k]) => ENFERMEDADES[k]).join(", ") || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {vista.length > 300 && <p className="p-3 text-sm text-gray-500">Mostrando 300 de {vista.length}. Usa los filtros o exporta a Excel para ver todo.</p>}
        {!vista.length && !error && <p className="p-6 text-center text-gray-500">Aún no hay evaluaciones. Llegarán solas cuando los celulares tengan señal.</p>}
      </section>
      {sel && <Ficha e={sel} onClose={() => setSel(null)} />}
    </main>
  );
}

function Miniatura({ ruta }: { ruta: string | null }) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (ruta) supabase.storage.from("hojas").createSignedUrl(ruta, 3600).then(({ data }) => setUrl(data?.signedUrl ?? null));
  }, [ruta]);
  return url ? <img src={url} alt="" className="w-12 h-12 rounded object-cover" /> : <div className="w-12 h-12 rounded bg-gray-100" />;
}
