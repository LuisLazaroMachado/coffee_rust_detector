# RoyaScan · Puesta en marcha del servidor (Supabase + panel web)

Tiempo aproximado: 10 minutos. No necesitas programar nada.

## 1. Crear las tablas (2 min)
1. Supabase → tu proyecto → **SQL Editor** → **New query**.
2. Copia y pega **todo** el archivo `supabase/schema.sql` y presiona **Run**. Debe decir "Success".

## 2. Tu usuario de administrador (2 min)
1. **Authentication → Users → Add user → Create new user**: tu correo y una contraseña segura. Marca "Auto Confirm User".
2. **Authentication → Sign In / Providers**: desactiva **"Allow new users to sign up"**. Así nadie más puede crear cuentas.
3. Vuelve al **SQL Editor** y ejecuta esto, cambiando el correo por el tuyo:
   ```sql
   insert into public.administradores (user_id, email)
   select id, email from auth.users where email = 'TU_CORREO@ejemplo.com' on conflict do nothing;
   ```

## 3. Datos para la app y el panel (1 min)
En el botón verde **Connect** (o en Project Settings → API Keys), copia:
- **Project URL**: `https://xxxx.supabase.co`
- **Publishable key**: `sb_publishable_...` (o "anon public")

Esos dos datos son públicos por diseño. **Nunca compartas** la *secret key* ni la *service_role*.

## 4. Chat de Cafetoncio con IA (5 min)
1. Entra a **aistudio.google.com** → **Get API key** → **Create API key**. Cópiala; **no la compartas con nadie**.
2. Supabase → **Edge Functions** → **Secrets** → agrega:
   - `GEMINI_API_KEY` = la clave que copiaste
   - (opcional) `GEMINI_MODEL` = un modelo concreto de Gemini. Si no lo pones, la función usa el último modelo Flash gratuito (`gemini-flash-latest`), y si está saturado o tarda más de 6 s usa `gemini-flash-lite-latest`.
3. Supabase → **Edge Functions** → **Deploy a new function** → **Via Editor**:
   - Nombre: `cafetoncio`
   - Pega todo el contenido de `supabase/functions/cafetoncio/index.ts` y presiona **Deploy**.
   - En la configuración de la función, **desactiva "Verify JWT"**. La app usa la publishable key, que no es un JWT.

## 5. Panel web
- **En tu PC:** en `panel/`, copia `.env.local.example` como `.env.local` y escribe tu URL y tu publishable key. Luego ejecuta `npm run dev` y abre http://localhost:3000.
- **En internet (Vercel, gratis):** sube la carpeta `panel` a un repositorio de GitHub, impórtalo en vercel.com y agrega las dos variables `NEXT_PUBLIC_SUPABASE_URL` y `NEXT_PUBLIC_SUPABASE_KEY`.

## Seguridad (resumen)
| Quién | Qué puede hacer |
|---|---|
| Celular con la app (sin cuenta) | Solo **subir** evaluaciones y fotos. No puede leer, cambiar ni borrar nada. |
| Administrador (tú, con correo y contraseña) | Ver todo en el panel y completar país/región. |
| Cualquier otra persona | Nada. Los registros públicos están desactivados. |

La clave de Gemini solo existe como secreto en Supabase: no está ni en la app ni en el panel.
