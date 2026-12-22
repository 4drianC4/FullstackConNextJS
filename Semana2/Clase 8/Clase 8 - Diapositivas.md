---
theme: black
highlightTheme: zenburn
css: Recursos/Diapositivas/tema-arcano.css
transition: slide
progress: true
slideNumber: true
width: 1280
height: 720
---

<!-- slide class="portada" -->

<span class="sello">Semana II · Proyecto Disco</span>

# Clase 8
## Autenticación y sesiones

<span class="runa">JWT · cookies · Auth.js v5 · bcrypt</span>

note: 0–5 min. Objetivo: entender qué es un JWT, cómo lo protege Auth.js, dónde viven sesión y token, y cómo Disco autentica sin guardar ni devolver la contraseña.

---

## Hoy

| Min | Bloque |
| --- | --- |
| 0–5 | Objetivo |
| 5–12 | Identidad · hash de contraseñas |
| 12–24 | **JWT**: estructura, Auth.js, seguridad |
| 24–30 | Cookie · sesión vs token · cliente vs servidor |
| 30–43 | Arquitectura y código en Disco |
| 43–51 | Demo: login y abrir el token |
| 51–57 | Caso: cuenta desactivada |
| 57–60 | Tarea |

---

## Tres palabras distintas

<div class="cartas">
<div class="carta"><div class="icono">🔮</div><div class="titulo">Autenticar</div><div class="texto">Comprobar quién eres</div></div>
<div class="carta"><div class="icono">🗝️</div><div class="titulo">Credencial</div><div class="texto">La evidencia: correo + contraseña</div></div>
<div class="carta"><div class="icono">📜</div><div class="titulo">Sesión</div><div class="texto">Seguir siendo "tú" sin reenviar la contraseña</div></div>
</div>

> La **cuenta** vive en la base. La **sesión** viaja en una cookie y caduca.

note: 5–8 min.

---

## Contraseñas: hash, no cifrado

- No hay que **recuperar** la contraseña, solo **comprobarla**
- `bcrypt.hash(pw, 12)` → salt aleatorio + coste
- `bcrypt.compare(intento, hash)` → verifica
- `passwordHash` nunca en JSON, logs ni token
- Límite: **72 bytes** → regla en el contrato

> **bcrypt** protege la contraseña en la base. **AUTH_SECRET** protege el token en la cookie.

note: 8–12 min. Remarcar que son dos protecciones distintas: esto responde a "cómo evito que rompan el hash".

---

<!-- slide class="seccion" -->

## JWT

### Estructura · Auth.js · Seguridad

note: 12 min.

--

## JWS · firmado · 3 partes

```text
eyJhbGciOiJIUzI1NiJ9 . eyJzdWIiOiIxMjMiLCJleHAiOjE3OTd9 . T2sxZm1hX3NpZ25hdHVyZQ
      header                      payload                         firma
```

- **header**: algoritmo `{"alg":"HS256"}`
- **payload**: los datos (*claims*)
- **firma**: nadie lo **modificó**
- ⚠️ payload **codificado, no cifrado** → se lee en jwt.io

note: El JWT "clásico". Cualquiera puede leer el contenido; la firma solo impide cambiarlo.

--

## JWE · cifrado · 5 partes

```text
header . clave . iv . contenido-cifrado . tag
```

| Parte | Qué es |
| --- | --- |
| `header` | `{"alg":"dir","enc":"A256CBC-HS512"}` |
| `clave` | vacía: se usa la clave derivada del secreto |
| `iv` | aleatorio en cada token |
| `contenido-cifrado` | claims con AES-256 |
| `tag` | HMAC-SHA-512: detecta cambios |

<span class="sello">Auth.js usa JWE</span>

note: Lo comprobamos en la demo: 5 partes y esa cabecera.

--

## Claims del token de Disco

| Claim | Significado | Quién lo pone |
| --- | --- | --- |
| `sub` | id del usuario | `authorize` → `user.id` |
| `name`, `email` | para mostrar | Auth.js por defecto |
| `iat` | emitido en | automático |
| `exp` | expira en | `iat + maxAge` (8 h) |
| `jti` | id único del token | automático |

note: 16 min.

---

## Cómo lo aplica Auth.js

```mermaid
sequenceDiagram
    participant N as Navegador
    participant A as Auth.js
    participant B as PostgreSQL
    N->>A: POST credentials
    A->>B: verifyCredentials
    B-->>A: { id, name, email } o null
    A->>A: jwt → { sub, name, email }
    A->>A: cifrar con AUTH_SECRET (+iat, exp, jti)
    A-->>N: Set-Cookie authjs.session-token
    N->>A: siguientes peticiones + cookie
    A->>A: auth(): descifrar · exp · session
```

<span class="small">Clave = HKDF(AUTH_SECRET, nombre de la cookie) · Credentials solo admite estrategia JWT</span>

note: 17–20 min. Callback jwt decide el payload; callback session construye el objeto de la app.

---

## Cómo asegurar el JWT

| Medida | En Disco |
| --- | --- |
| Secreto aleatorio y largo | `npx auth secret` → `AUTH_SECRET` |
| Secreto fuera del repo | `.env` en `.gitignore` |
| Un secreto por entorno | local ≠ producción |
| Vida corta | `maxAge: 8 h` (defecto: 30 días) |
| Payload mínimo | solo `sub` (+ `name`, `email`) |
| HTTPS en producción | `Secure` + prefijo `__Secure-` |
| Verificar en el servidor | `auth()` · `requireRoles` |

note: 20–24 min. Con A256CBC-HS512 y secreto aleatorio, romperlo por fuerza bruta no es viable. El riesgo real: secreto filtrado o débil, cookie robada.

--

## Lo que un JWT no permite

- **Anularlo antes de `exp`** → una cookie robada sirve hasta que caduque
- Por eso: vida **corta** + `requireRoles` consulta la base en **cada** operación
- **Rotar** el secreto: `AUTH_SECRET_1`, `_2`…<br><span class="small">el de número más alto cifra, los demás aún descifran</span>

> Fuerza bruta: inviable. Riesgo real: **secreto filtrado** o **cookie robada**.

---

## Qué lleva la cookie

| <span class="ok">✔</span> Sí | <span class="bad">✘</span> Nunca |
| --- | --- |
| `sub` (id) | contraseña o `passwordHash` |
| `name`, `email` | rol o permisos |
| `iat`, `exp`, `jti` | `active` (estado actual) |
| | datos personales extra, tokens de otras APIs |

> La cookie lleva **solo el token**. El token lleva **solo identidad**.

note: 24–26 min. Rol y active cambian mientras la cookie vive: se consultan en la base.

--

## Atributos de la cookie

| Atributo | Valor | Para qué |
| --- | --- | --- |
| `HttpOnly` | sí | JS de la página no la lee |
| `SameSite` | `Lax` | no viaja en POST desde otros sitios |
| `Secure` | en HTTPS | solo viaja cifrada |
| Prefijo | `__Secure-` | el navegador exige `Secure` |
| Tamaño | ~4 KB | si crece, se parte en `.0`, `.1`… |

<span class="small">Valores por defecto de @auth/core: no hay que configurarlos.</span>

---

## ¿Dónde vive cada cosa?

<div class="cartas" style="--n:4">
<div class="carta"><div class="icono">🍪</div><div class="titulo">Token</div><div class="texto">Navegador, en la cookie. Solo el servidor lo descifra</div></div>
<div class="carta"><div class="icono">✨</div><div class="titulo">Sesión</div><div class="texto">En ningún almacén: el servidor la reconstruye en cada petición</div></div>
<div class="carta"><div class="icono">🏰</div><div class="titulo">Cuenta</div><div class="texto">PostgreSQL: active y rol</div></div>
<div class="carta"><div class="icono">🔑</div><div class="titulo">Secreto</div><div class="texto">.env del servidor</div></div>
</div>

> El **token** viaja. La **sesión** es lo que el servidor interpreta de él.

note: 26–28 min. /api/auth/session devuelve el objeto sesión, nunca el token.

--

## Recorrido

```mermaid
flowchart LR
  C["🍪 Cookie HttpOnly<br/>token cifrado"] -- cada petición --> S["auth()<br/>sesión reconstruida"]
  K["🔑 .env<br/>AUTH_SECRET"] -. descifra .-> S
  S -- requireRoles --> U["🏰 PostgreSQL<br/>active · rol"]
```

<span class="small">Alternativa: sesión en base de datos (fila Session + id aleatorio en la cookie). Auth.js no la permite con Credentials.</span>

---

## Identidad: ¿cliente o servidor?

| | `localStorage` | **Cookie cifrada (Disco)** | Sesión en BD |
| --- | --- | --- | --- |
| Dónde | navegador, JS la lee | navegador, `HttpOnly` | servidor |
| XSS la roba | sí | no | no |
| Quién lee el contenido | cualquiera | solo el servidor | solo el servidor |
| Anular ya | no | no hasta `exp` | sí |
| Coste por petición | nada | descifrar | una consulta |
| Varias instancias | fácil | fácil | almacén compartido |

note: 28–30 min. Pregunta: ¿dónde está la prueba de quién eres y quién puede leerla, cambiarla o anularla?

--

## Disco combina ambos

<div class="cartas" style="--n:2">
<div class="carta"><div class="icono">🍪</div><div class="titulo">Cliente</div><div class="texto">La <strong>identidad</strong> viaja cifrada en la cookie: simple y sin estado</div></div>
<div class="carta"><div class="icono">🏰</div><div class="titulo">Servidor</div><div class="texto">El <strong>estado vigente</strong> (active, rol) se consulta en cada operación</div></div>
</div>

> El cliente puede **mostrar** según el rol. La **decisión** siempre es del servidor.

---

<!-- slide class="seccion" -->

## Arquitectura Disco

### ¿Dónde va cada archivo?

note: 30 min.

--

## Cómo está organizado un módulo

```text
src/features/<modulo>/
├─ shared/schemas/<entidad>.schema.ts        # CONTRATO zod
├─ backend/
│  ├─ dtos/<entidad>.dto.ts                  # select público
│  ├─ controllers/<entidad>/crud/<verbo>.ts
│  ├─ services/<entidad>/crud/<verbo>.ts
│  └─ services/<entidad>/<accion>.ts         # no CRUD
└─ frontend/
src/app/          → solo enruta
src/shared/lib/   → prisma, access, api-error, origin
```

`route.ts → controller → service → Prisma`

--

## Archivos de autenticación

```text
src/
├─ auth.ts                                   # configura Auth.js
├─ types/next-auth.d.ts
├─ app/api/auth/[...nextauth]/route.ts
├─ app/api/users/route.ts                    # GET · POST
└─ features/users/
   ├─ shared/schemas/user.schema.ts          # loginSchema, createUserSchema
   └─ backend/
      ├─ dtos/user.dto.ts
      ├─ controllers/user/crud/create.ts
      ├─ services/user/crud/create.ts
      └─ services/user/verify-credentials.ts
```

`auth.ts` **configura** · el contrato **valida** · el servicio **verifica**

---

## Contrato · `user.schema.ts`

```ts
// Una sola normalización del correo para crear cuentas y para entrar.
const emailSchema = z.string().trim().toLowerCase().pipe(z.email());
const passwordSchema = z.string().min(8, "Mínimo 8 caracteres")
  .refine((s) => new TextEncoder().encode(s).length <= 72, "Máximo 72 bytes");

export const loginSchema = z.object({ email: emailSchema, password: passwordSchema });
export type LoginInput = z.infer<typeof loginSchema>;

export const createUserSchema = z.object({
  name: z.string().trim().min(2).max(80),
  email: emailSchema,
  password: passwordSchema,
}).strict(); // nadie manda role: "ADMIN"
export type CreateUserInput = z.infer<typeof createUserSchema>;
```

<span class="small">loginSchema sin .strict(): Auth.js añade csrfToken y z.object lo descarta.</span>

note: 32 min.

---

## Servicio · `verify-credentials.ts`

```ts
import "server-only";
import bcrypt from "bcryptjs";
import { prisma } from "@/shared/lib/prisma";
import type { LoginInput } from "@/features/users/shared/schemas/user.schema";

// Identidad mínima para la sesión, o null. Nunca dice por qué falló.
export async function verifyCredentials({ email, password }: LoginInput) {
  const user = await prisma.user.findUnique({
    where: { email },
    select: { id: true, name: true, email: true, active: true, passwordHash: true },
  });
  if (!user || !user.active) return null;
  if (!(await bcrypt.compare(password, user.passwordHash))) return null;
  return { id: user.id, name: user.name, email: user.email };
}
```

Acción **no CRUD** → junto a `crud/` · todo fallo → `null`

note: 35 min. Único sitio donde se lee passwordHash.

---

<!-- slide class="denso" -->

## `src/auth.ts`

```ts
export const { handlers, auth, signIn, signOut } = NextAuth({
  session: { strategy: "jwt", maxAge: 8 * 60 * 60 },
  pages: { signIn: "/login" },
  providers: [Credentials({
    credentials: { email: {}, password: {} },
    async authorize(raw) {
      const parsed = loginSchema.safeParse(raw);
      return parsed.success ? verifyCredentials(parsed.data) : null;
    },
  })],
  callbacks: {
    jwt({ token, user }) { if (user) token.sub = user.id; return token; },
    session({ session, token }) { if (token.sub) session.user.id = token.sub; return session; },
  },
});
```

`jwt` → decide el **payload** · `session` → construye el objeto de la app

note: 38 min. Conectar con la sección JWT: aquí se ve strategy, maxAge y los dos callbacks.

---

## Crear cuentas

```ts
// services/user/crud/create.ts
export async function createStaffUser(input: CreateUserInput) {
  const row = await prisma.user.create({
    data: {
      name: input.name,
      email: input.email,
      passwordHash: await bcrypt.hash(input.password, 12),
      role: { connect: { name: "STAFF" } }, // el rol lo fija el servidor
    },
    select: userSelect, // nunca passwordHash
  });
  return toUserDto(row);
}
```

`P2002` → **409** · `role` en el body → **400** · STAFF → **403**

note: 40 min.

--

## Controlador y ruta

```ts
// controllers/user/crud/create.ts
export async function postUser(request: Request) {
  try {
    await requireRoles(["ADMIN"]);
    requireSameOrigin(request);
    const input = createUserSchema.parse(await request.json());
    return Response.json(await createStaffUser(input), { status: 201 });
  } catch (error: unknown) { return apiError(error); }
}
```

```ts
// src/app/api/users/route.ts
export { getUsers as GET } from "@/features/users/backend/controllers/user/crud/list";
export { postUser as POST } from "@/features/users/backend/controllers/user/crud/create";
```

--

## Tipos y ruta de Auth.js

```ts
// src/types/next-auth.d.ts → DESCRIBE el campo
declare module "next-auth" {
  interface Session { user: { id: string } & DefaultSession["user"]; }
}
```

```ts
// src/app/api/auth/[...nextauth]/route.ts
import { handlers } from "@/auth";
export const { GET, POST } = handlers;
```

> El `.d.ts` **describe** `session.user.id`; el callback `session` lo **crea**.

note: 41–43 min. Seed: primer ADMIN desde SEED_ADMIN_* del .env.

---

## Demo · login

**Bruno** → `collections/auth`: `1 CSRF` → `2 Login` → `3 Sesión`

```bash
BASE=http://localhost:3000
read -r TEST_EMAIL; read -rs TEST_PASSWORD
CSRF=$(curl -s -c cookies.txt "$BASE/api/auth/csrf" | jq -r .csrfToken)
curl -s -o /dev/null -w '%{http_code}\n' -b cookies.txt -c cookies.txt \
  -X POST "$BASE/api/auth/callback/credentials" \
  --data-urlencode "csrfToken=$CSRF" \
  --data-urlencode "email=$TEST_EMAIL" \
  --data-urlencode "password=$TEST_PASSWORD"
curl -s -b cookies.txt "$BASE/api/auth/session"
```

POST → **302 siempre** · `cookies.txt` **es tu sesión** → `rm`

note: 43–47 min.

--

<!-- slide class="denso" -->

## Demo · abrir el token

```bash
TOKEN=$(awk '$6=="authjs.session-token"{print $7}' cookies.txt)
echo "$TOKEN" | awk -F. '{print NF " partes"}'
node -e 'console.log(Buffer.from(process.argv[1].split(".")[0],"base64url").toString())' "$TOKEN"
```

```text
5 partes
{"alg":"dir","enc":"A256CBC-HS512","kid":"…"}
```

- La cabecera se lee; el contenido **no** sin `AUTH_SECRET`
- `/api/auth/session` sí muestra `id`, `name`, `email`: lo **descifró el servidor**

note: 47–51 min. Probar pegar el token en jwt.io: no puede leerlo.

---

## Caso: cuenta desactivada

**15:00** María inicia sesión (token 8 h) · **16:00** la desactivan · token válido hasta **23:00**

```ts
// src/shared/lib/access.ts → requireRoles, en CADA operación
const user = await prisma.user.findUnique({
  where: { id: session.user.id },
  select: { id: true, active: true, role: { select: { name: true } } },
});
if (!user || !user.active) throw new ApiError(401, "Sesión no válida");
```

> La sesión dice **quién eres**. La base dice **qué puedes hacer hoy**.

note: 51–57 min. Desactivar, no borrar: el historial de BarSale se conserva. Clase 9.

---

## Tarea

1. Bruno: login ✔ · contraseña mala · cuenta inactiva · ADMIN crea (201) · repetido (409) · STAFF (403)
2. Abrir tu token y explicar en el PR: partes, `alg`, `enc` y por qué no se lee
3. Un caso más en `user.schema.test.ts`
4. `AUTH_SECRET` generado y `.env` fuera de git

<span class="small">Ampliación: límite de intentos con LoginThrottle → ver apuntes</span>

---

## Criterios de finalización

- [ ] Solo se persiste `passwordHash`; ningún `select` público lo devuelve
- [ ] El token lleva `sub`, nunca hash, rol ni permisos
- [ ] `AUTH_SECRET` fuera del repo y distinto por entorno
- [ ] Sesión de 8 h
- [ ] `npm run lint && npm run typecheck && npm test` en verde

---

<!-- slide class="portada" -->

# ¿Preguntas?

<span class="sello">Próxima · Clase 9</span>

Autorización y protección de operaciones
