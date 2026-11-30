"use client";
import { useEffect, useState } from "react";
import type { Session } from "@supabase/supabase-js";
import Login from "@/components/Login";
import Tablero from "@/components/Tablero";
import { supabase } from "@/lib/supabase";

export default function Home() {
  const [session, setSession] = useState<Session | null | undefined>(undefined);

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setSession(data.session));
    const { data } = supabase.auth.onAuthStateChange((_e, s) => setSession(s));
    return () => data.subscription.unsubscribe();
  }, []);

  if (session === undefined) return <main className="min-h-screen bg-[#fff8ec]" />;
  return session ? <Tablero email={session.user.email ?? ""} /> : <Login />;
}
