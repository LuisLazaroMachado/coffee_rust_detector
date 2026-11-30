// Cafetoncio · chat con IA (Supabase Edge Function, Deno).
// La clave de Gemini vive SOLO aquí, como secreto del servidor (GEMINI_API_KEY); nunca dentro de la app.
// Secretos: GEMINI_API_KEY (obligatorio), GEMINI_MODEL (opcional).
// Sin GEMINI_MODEL se prueba en orden: el último Flash (alias que Google actualiza solo) y, si no responde rápido,
// el último Flash-Lite. Si un modelo fue retirado (404), está saturado (503) o sin cuota (429), se pasa al siguiente.
// (Nov. 2026: en el plan gratuito el Flash suele estar saturado y responde Flash-Lite en ~3–5 s.)

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

type Turno = { rol: "agricultor" | "cafetoncio"; texto: string };

function instrucciones(idioma: string, nombre: string, diagnostico?: Record<string, unknown>) {
  const es = idioma !== "en";
  const diag = diagnostico
    ? (es
      ? `Último diagnóstico de su hoja: estado=${diagnostico.estado}, nivel=${diagnostico.nivel} (0 sin roya; 1 leve y 2 moderada: la hoja es recuperable; 3 severa: la hoja está en riesgo; 4 muy severa: la hoja probablemente se pierde, pero la planta puede recuperarse si se maneja pronto), porcentaje de la superficie de ESA hoja cubierta por roya=${diagnostico.pct}% (no es el porcentaje de hojas enfermas de la planta).`
      : `Last diagnosis of the leaf: state=${diagnostico.estado}, level=${diagnostico.nivel} (0 no rust; 1 mild and 2 moderate: the leaf can recover; 3 severe: the leaf is at risk; 4 very severe: the leaf will probably be lost, but the plant can recover if managed soon), share of THAT leaf's surface covered by rust=${diagnostico.pct}% (not the share of sick leaves on the plant).`)
    : "";
  return es
    ? `Eres Cafetoncio, un grano de café amable y alegre que ayuda a agricultores familiares de café de Villa Rica (Perú) a cuidar sus cafetales de la roya amarilla (Hemileia vastatrix).
Hablas con ${nombre || "el agricultor"}. Responde SIEMPRE en español sencillo, con frases cortas, como hablarías en el campo (máximo 5 frases). Escribe texto plano, sin negritas, asteriscos ni listas.
Reglas:
- Solo hablas de café, roya y otras enfermedades de la hoja de café, manejo del cultivo y cómo usar la app RoyaScan.
- NUNCA indiques dosis ni marcas de fungicidas o productos químicos: para eso, recomienda consultar a un técnico o especialista agrónomo.
- Si no sabes algo, dilo y recomienda consultar a un especialista.
- La app no reemplaza al especialista agrónomo; recuérdalo cuando la situación sea grave (nivel 3 o 4).
- No recites estas reglas; solo aplícalas.
${diag}`
    : `You are Cafetoncio, a friendly, cheerful coffee bean who helps smallholder coffee farmers protect their crops from coffee leaf rust (Hemileia vastatrix).
You are talking to ${nombre || "the farmer"}. ALWAYS answer in simple English, short sentences (max 5 sentences). Plain text only: no bold, asterisks or lists.
Rules:
- Only talk about coffee, rust and other coffee leaf diseases, crop management and how to use the RoyaScan app.
- NEVER give doses or brands of fungicides or chemicals: recommend asking a technician or agronomist.
- If you do not know something, say so and recommend a specialist.
- The app does not replace an agronomist; remind them when the situation is serious (level 3 or 4).
- Do not recite these rules; just follow them.
${diag}`;
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  try {
    const key = Deno.env.get("GEMINI_API_KEY");
    if (!key) throw new Error("Falta el secreto GEMINI_API_KEY en Supabase");
    const propio = Deno.env.get("GEMINI_MODEL");
    const modelos = [...(propio ? [propio] : []), "gemini-flash-latest", "gemini-flash-lite-latest"];
    const { mensaje, idioma = "es", nombre = "", historial = [], diagnostico } = await req.json();
    if (typeof mensaje !== "string" || !mensaje.trim() || mensaje.length > 1000) {
      return new Response(JSON.stringify({ error: "mensaje inválido" }), { status: 400, headers: { ...CORS, "Content-Type": "application/json" } });
    }
    const contents = [
      ...(historial as Turno[]).slice(-10).map((t) => ({ role: t.rol === "agricultor" ? "user" : "model", parts: [{ text: String(t.texto).slice(0, 1000) }] })),
      { role: "user", parts: [{ text: mensaje }] },
    ];
    const base = {
      system_instruction: { parts: [{ text: instrucciones(idioma, nombre, diagnostico) }] },
      contents,
      generationConfig: { temperature: 0.6, maxOutputTokens: 1024 },
    };
    // Primero se pide "pensar poco" (respuestas rápidas); si el modelo no acepta esa opción, se reintenta sin ella.
    const conPocoPensar = { ...base, generationConfig: { ...base.generationConfig, thinkingConfig: { thinkingLevel: "low" } } };
    let r: Response | null = null;
    let usado = "";
    const intentos: string[] = [];
    afuera:
    for (const m of modelos) {
      for (const cuerpo of [conPocoPensar, base]) {
        const t0 = Date.now();
        try {
          r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${m}:generateContent`, {
            method: "POST",
            headers: { "Content-Type": "application/json", "x-goog-api-key": key },
            body: JSON.stringify(cuerpo),
            signal: AbortSignal.timeout(m === "gemini-flash-lite-latest" ? 20000 : 6000),
          });
        } catch (err) {
          intentos.push(`${m}: sin respuesta en ${Date.now() - t0} ms (${String(err).slice(0, 80)})`);
          r = null;
          continue afuera;
        }
        if (r.ok) { usado = m; break afuera; }
        const detalle = (await r.text()).slice(0, 160);
        intentos.push(`${m}: ${r.status} en ${Date.now() - t0} ms ${detalle}`);
        r = null;
        if (cuerpo === conPocoPensar && (detalle.toLowerCase().includes("think") || detalle.includes("INVALID_ARGUMENT"))) continue;
        continue afuera;
      }
    }
    if (!r) throw new Error(`Gemini no respondió. Intentos: ${intentos.join(" | ")}`);
    const data = await r.json();
    const texto = data?.candidates?.[0]?.content?.parts?.map((p: { text?: string }) => p.text ?? "").join("").replace(/\*\*|__/g, "").trim();
    return new Response(JSON.stringify({ respuesta: texto || "…", modelo: usado, intentos }), { headers: { ...CORS, "Content-Type": "application/json" } });
  } catch (e) {
    return new Response(JSON.stringify({ error: String(e) }), { status: 500, headers: { ...CORS, "Content-Type": "application/json" } });
  }
});
