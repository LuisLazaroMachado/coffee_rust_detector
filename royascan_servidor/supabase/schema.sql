-- =====================================================================================
-- RoyaScan · base de datos en Supabase (PostgreSQL + PostGIS)
-- Pegar completo en: Supabase → SQL Editor → New query → Run.  Se puede ejecutar más de una vez.
-- =====================================================================================

-- PostGIS: tipos y funciones geográficas (puntos GPS, distancias, mapas)
create extension if not exists postgis with schema extensions;

-- -------------------------------------------------------------------------------------
-- 1. Administradores del panel (solo los usuarios listados aquí pueden ver los datos)
-- -------------------------------------------------------------------------------------
create table if not exists public.administradores (
  user_id uuid primary key references auth.users (id) on delete cascade,
  email   text not null,
  creado  timestamptz not null default now()
);
alter table public.administradores enable row level security;

create or replace function public.es_admin() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.administradores where user_id = auth.uid());
$$;

drop policy if exists "admin lee administradores" on public.administradores;
create policy "admin lee administradores" on public.administradores
  for select to authenticated using (public.es_admin());

-- -------------------------------------------------------------------------------------
-- 2. Evaluaciones: una fila por foto de hoja analizada en el celular
-- -------------------------------------------------------------------------------------
create table if not exists public.evaluaciones (
  id                uuid primary key,                         -- lo genera el celular (evita duplicados al reintentar)
  creado            timestamptz not null,                     -- fecha y hora en que se tomó la foto
  recibido          timestamptz not null default now(),       -- fecha y hora en que llegó al servidor
  agricultor        text not null,
  dispositivo       text not null,                            -- identificador anónimo de la instalación
  -- ubicación (puede faltar si el GPS estaba apagado)
  lat               double precision,
  lon               double precision,
  precision_gps_m   double precision,
  ubicacion         extensions.geography(point, 4326)
                      generated always as (
                        case when lat is not null and lon is not null
                             then extensions.st_setsrid(extensions.st_makepoint(lon, lat), 4326)::extensions.geography end
                      ) stored,
  pais              text,                                     -- se completan desde el panel (geocodificación inversa)
  region            text,                                     -- departamento / estado / provincia
  localidad         text,
  -- diagnóstico
  estado            text not null check (estado in ('roya', 'sin_roya', 'no_concluyente')),
  p_roya            real not null check (p_roya between 0 and 1),
  pct_roya          real not null,
  pct_bajo          real not null,
  pct_alto          real not null,
  nivel             smallint not null check (nivel between 0 and 4),
  confianza_nivel   real,
  salvable          text generated always as (
                      case when estado <> 'roya' then 'sana_o_sin_roya'
                           when nivel <= 2 then 'si'
                           when nivel = 3 then 'en_riesgo'
                           else 'no' end) stored,
  enfermedades      jsonb not null default '{}'::jsonb,        -- {"minador": 0.02, "phoma": 0.10, "ojo_de_gallo": 0.00}
  otra_afeccion     boolean not null default false,
  cuadros           jsonb not null default '[]'::jsonb,        -- [[x1,y1,x2,y2], ...] en la imagen de 640×640
  intento           smallint not null default 0,
  ms_inferencia     integer,
  acelerador        text,
  version_modelo    text,
  version_app       text,
  -- archivos en Storage (bucket "hojas")
  ruta_foto         text,
  ruta_procesada    text,
  ruta_mapa_calor   text
);

create index if not exists idx_eval_creado    on public.evaluaciones (creado desc);
create index if not exists idx_eval_nivel     on public.evaluaciones (nivel);
create index if not exists idx_eval_pais      on public.evaluaciones (pais, region);
create index if not exists idx_eval_ubicacion on public.evaluaciones using gist (ubicacion);

alter table public.evaluaciones enable row level security;

-- El celular (rol "anon", sin cuenta) solo puede INSERTAR. No puede leer, cambiar ni borrar nada.
drop policy if exists "celular inserta evaluaciones" on public.evaluaciones;
create policy "celular inserta evaluaciones" on public.evaluaciones
  for insert to anon, authenticated with check (true);

-- Solo los administradores pueden leer y completar país/región.
drop policy if exists "admin lee evaluaciones" on public.evaluaciones;
create policy "admin lee evaluaciones" on public.evaluaciones
  for select to authenticated using (public.es_admin());

drop policy if exists "admin actualiza evaluaciones" on public.evaluaciones;
create policy "admin actualiza evaluaciones" on public.evaluaciones
  for update to authenticated using (public.es_admin()) with check (public.es_admin());

-- -------------------------------------------------------------------------------------
-- 3. Almacenamiento de fotos: bucket privado "hojas"
-- -------------------------------------------------------------------------------------
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('hojas', 'hojas', false, 5242880, array['image/jpeg', 'image/png'])
on conflict (id) do update set public = false, file_size_limit = 5242880, allowed_mime_types = array['image/jpeg', 'image/png'];

drop policy if exists "celular sube fotos" on storage.objects;
create policy "celular sube fotos" on storage.objects
  for insert to anon, authenticated with check (bucket_id = 'hojas');

drop policy if exists "admin ve fotos" on storage.objects;
create policy "admin ve fotos" on storage.objects
  for select to authenticated using (bucket_id = 'hojas' and public.es_admin());

-- -------------------------------------------------------------------------------------
-- 4. Vista para el panel (no expone nada nuevo: hereda la seguridad de la tabla)
-- -------------------------------------------------------------------------------------
create or replace view public.resumen_por_region with (security_invoker = true) as
select coalesce(pais, 'Sin país') as pais,
       coalesce(region, 'Sin región') as region,
       count(*)                                         as evaluaciones,
       count(*) filter (where estado = 'roya')          as con_roya,
       round(avg(pct_roya) filter (where estado = 'roya')::numeric, 2) as pct_roya_promedio,
       max(creado)                                      as ultima
from public.evaluaciones
group by 1, 2;

-- -------------------------------------------------------------------------------------
-- 4b. Permisos de la API (los proyectos nuevos de Supabase no los dan por defecto).
--     Las reglas RLS de arriba siguen limitando qué fila puede tocar cada quien.
-- -------------------------------------------------------------------------------------
grant usage on schema public to anon, authenticated;
grant insert on public.evaluaciones to anon, authenticated;
grant select, update on public.evaluaciones to authenticated;
grant select on public.administradores to authenticated;
grant select on public.resumen_por_region to authenticated;
grant execute on function public.es_admin() to anon, authenticated;

-- -------------------------------------------------------------------------------------
-- 5. Registrarte como administrador
--    a) Crea tu usuario en Authentication → Users → "Add user" (correo + contraseña).
--    b) Desactiva los registros públicos: Authentication → Sign In / Providers → "Allow new users to sign up" = OFF.
--    c) Cambia el correo de abajo por el tuyo y ejecuta SOLO estas dos líneas:
-- -------------------------------------------------------------------------------------
-- insert into public.administradores (user_id, email)
-- select id, email from auth.users where email = 'TU_CORREO@ejemplo.com' on conflict do nothing;
