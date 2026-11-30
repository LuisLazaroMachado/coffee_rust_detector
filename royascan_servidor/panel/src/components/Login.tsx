"use client";
import { useState } from "react";
import { supabase } from "@/lib/supabase";

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [cargando, setCargando] = useState(false);

  async function entrar(e: React.FormEvent) {
    e.preventDefault();
    setCargando(true);
    setError(null);
    const { error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) setError("Correo o contraseña incorrectos.");
    setCargando(false);
  }

  return (
    <main className="min-h-screen flex items-center justify-center bg-[#fff8ec] p-6">
      <form onSubmit={entrar} className="w-full max-w-sm bg-white rounded-2xl shadow p-8 space-y-4">
        <div className="text-center">
          <div className="text-5xl">☕</div>
          <h1 className="text-2xl font-extrabold text-[#2e6b3f] mt-2">RoyaScan · Panel</h1>
          <p className="text-sm text-gray-500">Acceso solo para el administrador</p>
        </div>
        <input className="w-full border rounded-lg p-3" type="email" placeholder="Correo" value={email}
          onChange={(e) => setEmail(e.target.value)} required />
        <input className="w-full border rounded-lg p-3" type="password" placeholder="Contraseña" value={password}
          onChange={(e) => setPassword(e.target.value)} required />
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <button disabled={cargando} className="w-full bg-[#2e6b3f] text-white font-bold rounded-lg p-3 disabled:opacity-50">
          {cargando ? "Entrando…" : "Entrar"}
        </button>
      </form>
    </main>
  );
}
