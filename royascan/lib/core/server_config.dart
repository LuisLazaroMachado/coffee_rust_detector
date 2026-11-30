/// Conexión con el servidor (Supabase). Completar con los datos del proyecto:
/// Supabase → Project Settings → API → "Project URL" y "anon / publishable key".
/// La clave publicable está hecha para ir dentro de la app: con ella el celular solo puede SUBIR
/// evaluaciones (reglas de seguridad en royascan_servidor/supabase/schema.sql), nunca leer datos de otros.
/// Si se dejan vacíos, la app funciona igual (todo queda en el celular) y no intenta subir nada.
const String kSupabaseUrl = String.fromEnvironment(
  'SUPABASE_URL',
  defaultValue: '',
);
const String kSupabaseKey = String.fromEnvironment(
  'SUPABASE_KEY',
  defaultValue: '',
);

bool get serverConfigured => kSupabaseUrl.isNotEmpty && kSupabaseKey.isNotEmpty;

const String kAppVersion = '1.0.0';
