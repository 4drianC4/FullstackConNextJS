---
tipo: clase
clase: 8
semana: 2
duracion_minutos: 60
proyecto: Discoteca
tags:
  - curso/fullstack
  - semana/2
---

# Clase 8 — Autenticación y sesiones (versión 1 hora)

[[README|Inicio]] · [[Semana2/0 INDICE|Semana 2]] · [[Semana2/Clase 8/Clase 8 - Diapositivas|Diapositivas]] · [[Semana2/CLASE 9|Clase 9]] →

> [!abstract] Objetivo
> Entender qué es un JWT, cómo lo protege Auth.js y dónde viven la sesión y el token, y ver cómo el proyecto **Disco** autentica al personal **sin guardar ni devolver nunca la contraseña**.

## Agenda (60 min)

| Min   | Bloque                                                  |
| ----- | ------------------------------------------------------- |
| 0–5   | Objetivo                                                |
| 5–12  | Identidad, credencial, sesión · hash de contraseñas     |
| 12–24 | **JWT**: estructura, cómo lo aplica Auth.js, cómo se protege |
| 24–30 | Cookie · dónde viven sesión y token · cliente vs servidor |
| 30–43 | Arquitectura y código en Disco                          |
| 43–51 | Demo: login y abrir el token                            |
| 51–57 | Caso: cuenta desactivada con cookie válida              |
| 57–60 | Tarea y criterios                                       |

---

## 1. Tres palabras que no son lo mismo

- **Autenticar**: comprobar quién eres.
- **Credencial**: la evidencia que presentas (correo + contraseña).
- **Sesión**: lo que permite que las siguientes peticiones sigan siendo "tú" sin volver a mandar la contraseña.

La **cuenta** vive en la base (`User`). La **sesión** viaja en una cookie y caduca.

## 2. Contraseñas: hash, no cifrado

- No necesitamos recuperar la contraseña: solo comprobar que el intento coincide.
- `bcrypt.hash(password, 12)` → genera un **salt** aleatorio y aplica un coste (2¹² rondas). Dos contraseñas iguales dan hashes distintos.
- `bcrypt.compare(intento, hash)` → verifica.
- El hash también es sensible: no va en JSON, ni en logs, ni en el token. En la base el campo se llama `passwordHash`.
- bcrypt solo usa **72 bytes** (no caracteres). La misma regla al crear cuenta y al entrar → vive en el **contrato**.

> [!note] Dos protecciones distintas
> **bcrypt** protege la contraseña guardada en la base. **`AUTH_SECRET`** protege el token que viaja en la cookie. Son mecanismos y secretos diferentes.

---

## 3. JWT

### 3.1 Estructura

Un **JWT** (JSON Web Token) es un JSON con datos (*claims*) empaquetado en texto `base64url` y separado por puntos. Hay dos formas:

**JWS — firmado (3 partes)**

```text
eyJhbGciOiJIUzI1NiJ9 . eyJzdWIiOiIxMjMiLCJleHAiOjE3OTd9 . T2sxZm1hX3NpZ25hdHVyZQ
      header                      payload                         firma
```

- `header`: algoritmo (`{"alg":"HS256"}`).
- `payload`: los claims (`sub`, `exp`…).
- `firma`: garantiza que nadie lo **modificó**.
- ⚠️ El payload **solo está codificado, no cifrado**: cualquiera puede leerlo con un decodificador base64.

**JWE — cifrado (5 partes)** ← **el que usa Auth.js**

```text
header . clave . iv . contenido-cifrado . tag
```

| Parte | Qué es |
| --- | --- |
| `header` | `{"alg":"dir","enc":"A256CBC-HS512","kid":"…"}` |
| `clave` | Vacía: con `alg: "dir"` se usa directamente la clave derivada del secreto |
| `iv` | Valor aleatorio distinto en cada token |
| `contenido-cifrado` | Los claims, cifrados con AES-256 |
| `tag` | HMAC-SHA-512: detecta cualquier modificación |

Claims que lleva el token de Disco:

| Claim | Significado | Quién lo pone |
| --- | --- | --- |
| `sub` | id del usuario (*subject*) | Auth.js con el `user.id` que devuelve `authorize` |
| `name`, `email` | datos para mostrar | Auth.js por defecto |
| `iat` | emitido en (*issued at*) | automático |
| `exp` | expira en | automático: `iat + maxAge` (8 h) |
| `jti` | id único del token | automático |

### 3.2 Cómo lo aplica Auth.js

```mermaid
sequenceDiagram
    participant N as Navegador
    participant A as Auth.js (servidor)
    participant B as PostgreSQL
    N->>A: POST /api/auth/callback/credentials (correo, contraseña)
    A->>B: authorize → verifyCredentials
    B-->>A: { id, name, email } o null
    A->>A: callback jwt → claims { sub, name, email }
    A->>A: cifrar con clave derivada de AUTH_SECRET (+ iat, exp, jti)
    A-->>N: Set-Cookie: authjs.session-token=<JWE>
    N->>A: siguientes peticiones con la cookie
    A->>A: auth(): descifrar, comprobar exp, callback session
```

1. `authorize` devuelve la identidad (o `null`).
2. El callback **`jwt`** decide qué claims entran al token.
3. Auth.js **deriva** una clave de 512 bits con HKDF a partir de `AUTH_SECRET` (usando el nombre de la cookie como *salt*) y cifra el token.
4. Lo envía en la cookie `authjs.session-token`.
5. En cada petición, `auth()` descifra la cookie, comprueba `exp` y pasa por el callback **`session`**, que construye el objeto que usa la app.

Con el provider **Credentials**, Auth.js **solo** permite la estrategia JWT.

### 3.3 Cómo asegurar el JWT

Con `A256CBC-HS512` y un secreto aleatorio, **descifrarlo o falsificarlo por fuerza bruta no es viable**. La seguridad real depende de lo que hagas alrededor:

| Medida | Cómo en Disco | Qué evita |
| --- | --- | --- |
| Secreto aleatorio y largo | `npx auth secret` → `AUTH_SECRET` en `.env` | Adivinar la clave probando millones de opciones |
| Secreto fuera del repo | `.env` en `.gitignore`; `.env.example` solo trae un marcador | Que quien lea el repo pueda fabricar tokens |
| Un secreto por entorno | local ≠ producción | Que un token de pruebas sirva en producción |
| Vida corta | `maxAge: 8 * 60 * 60` (por defecto serían 30 días) | Que una cookie robada sirva semanas |
| Payload mínimo | Solo `sub` (+ `name`/`email`) | Filtrar datos o usar permisos viejos |
| HTTPS en producción | Auth.js activa `Secure` y el prefijo `__Secure-` | Robar la cookie en la red |
| Verificar siempre en el servidor | `auth()` / `requireRoles` | Confiar en algo que dice el cliente |
| Rotación del secreto | `AUTH_SECRET_1`, `AUTH_SECRET_2`…: el de número más alto cifra, los demás aún descifran | Cambiar la clave sin cerrar todas las sesiones de golpe |

**Lo que un JWT no permite:** anularlo antes de `exp`. Si roban una cookie, sirve hasta que caduque. Por eso la vida es corta y, en cada operación, `requireRoles` consulta la cuenta en la base (§7).

---

## 4. Qué lleva la cookie

La cookie lleva **solo el token**. El token lleva **solo identidad**.

| ✅ Sí | ❌ Nunca |
| --- | --- |
| `sub` (id) | contraseña o `passwordHash` |
| `name`, `email` (para mostrar) | rol o permisos (pueden cambiar mientras la cookie vive) |
| `iat`, `exp`, `jti` (automáticos) | `active` (es estado actual: se consulta en la base) |
|  | datos personales extra, tokens de otras APIs |

Atributos que Auth.js pone a la cookie (en `@auth/core`):

| Atributo | Valor | Para qué |
| --- | --- | --- |
| `HttpOnly` | sí | El JavaScript de la página no puede leerla |
| `SameSite` | `Lax` | No se envía en peticiones `POST` iniciadas desde otros sitios |
| `Secure` | en HTTPS | Solo viaja cifrada |
| Prefijo | `__Secure-` en HTTPS | El navegador rechaza la cookie si no es `Secure` |
| `Path` | `/` | Válida para toda la app |
| Tamaño | máx. ~4 KB | Si crece, Auth.js la parte en `.0`, `.1`… → mantener el payload pequeño |

## 5. Dónde vive la sesión y dónde vive el token

| Pieza | Dónde vive | Quién puede leerla |
| --- | --- | --- |
| **Token** (JWE) | Navegador, dentro de la cookie `authjs.session-token` | Nadie más que el servidor (necesita `AUTH_SECRET`) |
| **Sesión** `{ user: { id, name, email }, expires }` | En **ningún** almacén: el servidor la **reconstruye** en cada petición al descifrar el token | Tu código vía `auth()`; el navegador vía `GET /api/auth/session` (recibe el objeto, nunca el token) |
| **Estado de la cuenta** (`active`, rol) | PostgreSQL (`User`, `Role`) | Solo el servidor |
| **`AUTH_SECRET`** | `.env` del servidor | Solo el servidor |

```mermaid
flowchart LR
  subgraph Navegador
    C["Cookie HttpOnly<br/>authjs.session-token<br/>(token cifrado)"]
  end
  subgraph Servidor
    S["auth()<br/>sesión reconstruida"]
    K[".env<br/>AUTH_SECRET"]
  end
  subgraph PostgreSQL
    U["User / Role<br/>active, rol"]
  end
  C -- cada petición --> S
  K -. descifra .-> S
  S -- requireRoles --> U
```

**Diferencia clave:** el *token* es un objeto físico que viaja (la cookie). La *sesión* es la interpretación que hace el servidor de ese token en cada petición.

> La otra estrategia de Auth.js, **sesión en base de datos**, guarda una fila `Session` en la base y la cookie lleva solo un id aleatorio. Auth.js no la permite con Credentials, por eso Disco usa JWT.

## 6. Identidad del lado del cliente vs del lado del servidor

La pregunta es: **¿dónde se guarda la prueba de quién eres, y quién puede leerla, cambiarla o anularla?**

| | Cliente sin protección (`localStorage`) | **Cookie con token cifrado (Disco)** | Sesión en servidor (BD) |
| --- | --- | --- | --- |
| Dónde | Navegador, legible por JS | Navegador, cookie `HttpOnly` | Servidor; la cookie solo trae un id |
| Un XSS puede robarla | Sí | No (aunque puede actuar desde la página) | No |
| Quién lee el contenido | Cualquiera | Solo el servidor | Solo el servidor |
| Cerrar la sesión de alguien ya | No | No hasta `exp` | Sí: borrar la fila |
| Coste por petición | Ninguno | Descifrar (CPU) | Una consulta |
| Escalar a varias instancias | Fácil | Fácil (no guarda estado) | Necesita un almacén compartido |

- **Del lado del cliente** = el dato vive en el navegador. Es más simple y escala, pero el servidor no puede "recogerlo".
- **Del lado del servidor** = el dato vive en tu infraestructura. Puedes revocarlo cuando quieras, a cambio de una consulta por petición.
- **Disco combina ambos**: la *identidad* viaja en el cliente (cookie cifrada) y el *estado vigente* (activo, rol) se consulta en el servidor en cada operación. Así obtiene la simplicidad del JWT y el control inmediato de la base.

> En el cliente se puede **mostrar** según el rol (ocultar un botón). La **decisión** de permiso se toma siempre en el servidor.

---

## 7. Arquitectura y código en Disco

### 7.1 Estructura de un módulo

```text
src/features/<modulo>/
├─ shared/schemas/<entidad>.schema.ts        # CONTRATO zod puro (front + back)
├─ backend/
│  ├─ dtos/<entidad>.dto.ts                  # select público + toDto
│  ├─ controllers/<entidad>/crud/<verbo>.ts  # requireRoles + requireSameOrigin + zod
│  ├─ services/<entidad>/crud/<verbo>.ts     # reglas + Prisma
│  └─ services/<entidad>/<accion>.ts         # acciones que no son CRUD
└─ frontend/                                 # componentes cliente
src/app/                                     # SOLO enruta (route.ts re-exporta)
src/shared/lib/                              # prisma, access, api-error, origin…
```

**Flujo**: `route.ts → controller → service → Prisma`. Todo archivo de `backend/` empieza con `import "server-only"`. Los imports usan `@/…`.

### 7.2 Archivos de autenticación

```text
src/
├─ auth.ts                                     # configuración de Auth.js
├─ types/next-auth.d.ts                        # tipo de session.user.id
├─ app/api/auth/[...nextauth]/route.ts         # endpoints de Auth.js
├─ app/api/users/route.ts                      # GET y POST /api/users
└─ features/users/
   ├─ shared/schemas/user.schema.ts            # loginSchema, createUserSchema, userDtoSchema
   └─ backend/
      ├─ dtos/user.dto.ts                      # userSelect, toUserDto
      ├─ controllers/user/crud/create.ts       # POST /api/users (solo ADMIN)
      ├─ services/user/crud/create.ts          # crear cuenta STAFF
      └─ services/user/verify-credentials.ts   # comprobar correo + contraseña
prisma/seed.ts                                 # primer ADMIN
```

Reparto de responsabilidades: `auth.ts` **configura** Auth.js, el **contrato** valida y el **servicio** verifica contra la base.

### 7.3 Contrato — `features/users/shared/schemas/user.schema.ts`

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
}).strict(); // nadie puede mandar role: "ADMIN"
export type CreateUserInput = z.infer<typeof createUserSchema>;
```

- `loginSchema` sin `.strict()`: Auth.js manda campos propios (`csrfToken`, `callbackUrl`) y `z.object` los descarta.
- `createUserSchema` con `.strict()`: el rol nunca lo elige el cliente.
- Es puro: lo pueden importar el backend y el `login-form.tsx`.

### 7.4 Servicio — `backend/services/user/verify-credentials.ts`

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

- Login no es CRUD → va como **acción** junto a `crud/`.
- Es el único sitio donde se lee `passwordHash`, y no sale de la función.
- Todo fallo devuelve `null` → mismo error genérico: no revela si el correo existe.

### 7.5 `src/auth.ts`

```ts
import NextAuth from "next-auth";
import Credentials from "next-auth/providers/credentials";
import { loginSchema } from "@/features/users/shared/schemas/user.schema";
import { verifyCredentials } from "@/features/users/backend/services/user/verify-credentials";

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

- `session.strategy: "jwt"` + `maxAge` → token cifrado de 8 h (§3).
- `jwt`: se ejecuta al iniciar sesión (`user` existe) y en cada lectura; aquí se decide el payload.
- `session`: convierte el token en el objeto que ve la app.

### 7.6 Crear cuentas — servicio, controlador y ruta

```ts
// backend/services/user/crud/create.ts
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

```ts
// backend/controllers/user/crud/create.ts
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

Correo repetido → `P2002` → **409**. Campo `role` en el body → **400**. Sin sesión → **401**. STAFF → **403**.

### 7.7 Tipos, ruta de Auth.js y seed

```ts
// src/types/next-auth.d.ts — DESCRIBE el campo; el callback session lo CREA
declare module "next-auth" {
  interface Session { user: { id: string } & DefaultSession["user"]; }
}
```

```ts
// src/app/api/auth/[...nextauth]/route.ts
import { handlers } from "@/auth";
export const { GET, POST } = handlers;
```

`prisma/seed.ts` crea el primer ADMIN con su propio `PrismaClient` y `bcrypt.hash`, leyendo `SEED_ADMIN_EMAIL` y `SEED_ADMIN_PASSWORD` del `.env`.

---

## 8. Demo: login y abrir el token (8 min)

**Con Bruno** (`collections/auth`): `1 CSRF` → `2 Login` → `3 Sesión`. La contraseña es la variable secreta `adminPassword` del entorno `local`.

**Con `curl`**:

```bash
BASE=http://localhost:3000
read -r TEST_EMAIL
read -rs TEST_PASSWORD
CSRF=$(curl -s -c cookies.txt "$BASE/api/auth/csrf" | jq -r .csrfToken)
curl -s -o /dev/null -w '%{http_code}\n' -b cookies.txt -c cookies.txt \
  -X POST "$BASE/api/auth/callback/credentials" \
  --data-urlencode "csrfToken=$CSRF" \
  --data-urlencode "email=$TEST_EMAIL" \
  --data-urlencode "password=$TEST_PASSWORD"
curl -s -b cookies.txt "$BASE/api/auth/session"
```

- El `POST` responde **302 acierte o falle**: el resultado se mira en `/api/auth/session`.
- `cookies.txt` **es tu sesión**: no lo subas y bórralo al terminar (`rm cookies.txt`).

**Abrir el token** para ver que está cifrado:

```bash
TOKEN=$(awk '$6=="authjs.session-token"{print $7}' cookies.txt)
echo "$TOKEN" | awk -F. '{print NF " partes"}'
node -e 'console.log(Buffer.from(process.argv[1].split(".")[0],"base64url").toString())' "$TOKEN"
```

Resultado esperado:

```text
5 partes
{"alg":"dir","enc":"A256CBC-HS512","kid":"…"}
```

La cabecera se lee, pero el contenido (parte 4) es ilegible sin `AUTH_SECRET`. Compáralo con la respuesta de `/api/auth/session`: ahí sí ves `id`, `name` y `email`, porque el **servidor** lo descifró por ti.

## 9. Caso: cuenta desactivada con cookie válida (6 min)

15:00 María inicia sesión (token de 8 h). 16:00 el ADMIN la desactiva. Su cookie **sigue siendo válida** hasta las 23:00.

`requireRoles` (en `src/shared/lib/access.ts`) consulta la base en **cada** operación:

```ts
const user = await prisma.user.findUnique({
  where: { id: session.user.id },
  select: { id: true, active: true, role: { select: { name: true } } },
});
if (!user || !user.active) throw new ApiError(401, "Sesión no válida");
```

La próxima operación de María se rechaza aunque su token no haya expirado.

> La sesión dice **quién eres**. La base dice **qué puedes hacer hoy**.

Por eso las cuentas se **desactivan**, no se borran: borrarlas rompería el historial de ventas (`BarSale`). Lo profundizamos en la clase 9.

---

## Tarea

1. En Bruno, comprobar y guardar captura de: login correcto, contraseña incorrecta, cuenta inactiva, `POST /api/users` como ADMIN (201), repetido (409) y como STAFF (403).
2. Abrir tu token con el comando de la demo y explicar en el PR: cuántas partes tiene, qué dicen `alg` y `enc`, y por qué no se puede leer el contenido.
3. Añadir un caso al test del contrato (`user.schema.test.ts`), por ejemplo un nombre de 1 carácter.
4. Confirmar que tu `.env` tiene un `AUTH_SECRET` generado con `npx auth secret` y que `.env` no está en git.

## Ampliación opcional: limitar intentos de login

Sin límite, cualquiera puede probar miles de contraseñas. El contador va en PostgreSQL (en memoria, cada instancia tendría el suyo). Requiere proponer el modelo por PR al [[Proyecto/6. Modelo de datos|modelo común]]:

```prisma
model LoginThrottle {
  key         String   @id
  count       Int      @default(0)
  windowStart DateTime @default(now())
}
```

```ts
// features/users/backend/services/user/login-throttle.ts
import "server-only";
import { prisma } from "@/shared/lib/prisma";

const WINDOW_MS = 15 * 60 * 1000;
const MAX_ATTEMPTS = 5;

export async function consumeLoginAttempt(key: string) {
  const now = new Date();
  return prisma.$transaction(async (tx) => {
    await tx.loginThrottle.updateMany({ // ventana vencida → reinicia
      where: { key, windowStart: { lt: new Date(now.getTime() - WINDOW_MS) } },
      data: { count: 0, windowStart: now },
    });
    const row = await tx.loginThrottle.upsert({
      where: { key },
      create: { key, count: 1, windowStart: now },
      update: { count: { increment: 1 } }, // atómico
    });
    return row.count <= MAX_ATTEMPTS;
  });
}

export async function clearLoginAttempts(key: string) {
  await prisma.loginThrottle.deleteMany({ where: { key } });
}
```

En `verify-credentials.ts`: ``consumeLoginAttempt(`login:${email}`)`` antes de comparar y `clearLoginAttempts` al acertar.

## Criterios de finalización

- [ ] Solo se persiste `passwordHash`; ningún `select` público lo devuelve.
- [ ] El token lleva identidad (`sub`), nunca hash, rol ni permisos.
- [ ] `AUTH_SECRET` generado, fuera del repo y distinto por entorno.
- [ ] Sesión de 8 h (`maxAge`).
- [ ] `npm run lint && npm run typecheck && npm test` en verde.

## Preguntas rápidas

- **¿Puedo leer el JWT de Auth.js en jwt.io?** No: es un JWE cifrado. jwt.io solo lee JWT firmados (JWS), cuyo contenido es público.
- **¿Si alguien roba la cookie?** Puede usarla hasta `exp`. Por eso: `HttpOnly`, HTTPS, 8 h de vida y comprobación de la cuenta en cada operación.
- **¿Por qué no guardo el rol en el token?** Porque puede cambiar mientras el token sigue vivo; se consulta en la base.
- **¿`next-auth.d.ts` crea `session.user.id`?** No. Lo describe; el callback `session` lo asigna.

## Conceptos clave

- **JWS**: JWT firmado; contenido legible, integridad garantizada.
- **JWE**: JWT cifrado; contenido ilegible sin la clave.
- **Claim**: dato dentro del token (`sub`, `exp`…).
- **HKDF**: función que deriva una clave de cifrado a partir de un secreto.
- **Salt**: valor aleatorio dentro de un hash de contraseña.
- **HttpOnly / Secure / SameSite**: atributos que limitan quién lee y cuándo se envía una cookie.

[[Recursos/Conceptos/Sesiones cookies y seguridad web|Sesiones, cookies y seguridad web]] · [[Proyecto/4. Arquitectura vertical y contratos|Arquitectura vertical]] · [[Semana2/CLASE 9|Clase 9 →]]
