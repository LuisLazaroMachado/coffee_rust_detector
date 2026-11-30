import { createClient } from "@supabase/supabase-js";

// Datos públicos del proyecto (Project URL y publishable/anon key). Se configuran en .env.local o en Vercel.
// La seguridad la ponen las reglas RLS de schema.sql: solo los usuarios de la tabla "administradores" leen datos.
export const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL ?? "https://configurar.supabase.co",
  process.env.NEXT_PUBLIC_SUPABASE_KEY ?? "configurar",
);

export type Evaluacion = {
  id: string;
  creado: string;
  recibido: string;
  agricultor: string;
  dispositivo: string;
  lat: number | null;
  lon: number | null;
  precision_gps_m: number | null;
  pais: string | null;
  region: string | null;
  localidad: string | null;
  estado: "roya" | "sin_roya" | "no_concluyente";
  p_roya: number;
  pct_roya: number;
  pct_bajo: number;
  pct_alto: number;
  nivel: number;
  confianza_nivel: number | null;
  salvable: "si" | "en_riesgo" | "no" | "sana_o_sin_roya";
  enfermedades: Record<string, number>;
  otra_afeccion: boolean;
  cuadros: number[][];
  ms_inferencia: number | null;
  acelerador: string | null;
  version_modelo: string | null;
  version_app: string | null;
  ruta_foto: string | null;
  ruta_procesada: string | null;
  ruta_mapa_calor: string | null;
};

export const NIVELES: Record<number, { nombre: string; color: string; rango: string }> = {
  0: { nombre: "Sin roya", color: "#9e9e9e", rango: "0 %" },
  1: { nombre: "Leve", color: "#2e7d32", rango: "≤ 5 %" },
  2: { nombre: "Moderada", color: "#f9a825", rango: "5–10 %" },
  3: { nombre: "Severa", color: "#ef6c00", rango: "10–20 %" },
  4: { nombre: "Muy severa", color: "#c62828", rango: "≥ 20 %" },
};

export const ESTADOS: Record<string, string> = { roya: "Roya", sin_roya: "Sin roya", no_concluyente: "No concluyente" };
export const SALVABLE: Record<string, string> = { si: "Recuperable", en_riesgo: "En riesgo", no: "No recuperable", sana_o_sin_roya: "Sana / sin roya" };
export const ENFERMEDADES: Record<string, string> = { minador: "Minador", phoma: "Phoma", ojo_de_gallo: "Ojo de gallo" };
