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

[[README|Inicio]] · [[Semana2/0 INDICE|Semana 2]] · [[Semana2/Clase 8/Clase 8 - Diapositivas|Diapositivas]] · [[Semana2/CLASE 8|Apuntes extendidos]] · [[Semana2/CLASE 9|Clase 9]] →

> [!abstract] Objetivo
> Que el personal inicie sesión con correo y contraseña **sin guardar ni devolver nunca la contraseña**, con cada archivo en su lugar dentro del módulo `users` del proyecto **Disco**.

## Agenda (60 min)

| Min   | Bloque                                        |
| ----- | --------------------------------------------- |
| 0–5   | Objetivo y repaso                             |
| 5–15  | Identidad, credencial, sesión. Hash ≠ cifrado |
| 15–22 | Cookies y JWT                                 |
| 22–42 | **Arquitectura del proyecto + código**        |
| 42–50 | Demo: seed + login (Bruno o `curl`)           |
| 50–57 | Caso: cuenta desactivada con cookie válida    |
| 57–60 | Tarea y criterios                             |

---

## 1. Tres palabras que no son lo mismo

- **Autenticar**: comprobar quién eres.
- **Credencial**: la evidencia que presentas (correo + contraseña).
- **Sesión**: lo que permite que las siguientes peticiones sigan siendo "tú" sin volver a mandar la contraseña.

La **cuenta** vive en la base (`User`). La **sesión** vive en una cookie y caduca. Que la cookie siga viva no significa que la cuenta siga activa (lo vemos al final).

## 2. Contraseñas: hash, no cifrado

- No necesitamos recuperar la contraseña: solo comprobar que el intento coincide.
- `bcrypt.hash(password, 12)` → genera un **salt** aleatorio y aplica un coste. Dos contraseñas iguales dan hashes distintos.
- `bcrypt.compare(intento, hash)` → verifica. **Nunca** vuelvas a hashear y compares strings.
- El hash también es sensible: no va en JSON, ni en logs, ni en la sesión. En la base el campo se llama siempre `passwordHash`.
- bcrypt solo usa **72 bytes** (no caracteres). La misma regla al crear cuenta y al entrar → por eso vive en el **contrato**.

## 3. Cookies y JWT

| Propiedad | Aporta | No resuelve |
| --- | --- | --- |
| `HttpOnly` | JS del navegador no puede leer la cookie | Un script malicioso aún puede actuar desde la página (XSS) |
| `Secure` | Solo viaja por HTTPS | Permisos |
| `SameSite` | Limita envíos entre sitios | Todo CSRF (por eso existe `requireSameOrigin`, clase 9) |

- La cookie es el **transporte**; JWT es un **formato** de token.
- **Decisión del curso**: Auth.js v5 (`next-auth@5.0.0-beta.32`, fijada en el lockfile) + Credentials + estrategia JWT en cookie. No escribimos nuestro propio JWT ni lo guardamos en `localStorage`.
- **No hay registro público**: el ADMIN crea las cuentas; el primer ADMIN sale del seed.
- `AUTH_SECRET` va en `.env` (generado con `npx auth secret`); `.env.example` solo trae el marcador.

---

## 4. Arquitectura del proyecto Disco

Recordatorio de cómo está organizado el repositorio (ver `README.md` del proyecto):

```text
src/features/<modulo>/
├─ shared/schemas/<entidad>.schema.ts        # CONTRATO zod puro (front + back)
├─ backend/
│  ├─ dtos/<entidad>.dto.ts                  # select público + toDto
│  ├─ controllers/<entidad>/crud/<verbo>.ts  # requireRoles + requireSameOrigin + zod
│  ├─ controllers/<entidad>/<accion>.ts      # endpoints que no son CRUD
│  ├─ services/<entidad>/crud/<verbo>.ts     # reglas + Prisma
│  └─ services/<entidad>/<accion>.ts         # acciones que no son CRUD
└─ frontend/                                 # componentes cliente
src/app/                                     # SOLO enruta (route.ts re-exporta)
src/shared/lib/                              # prisma, access, api-error, origin…
```

**Flujo**: `route.ts → controller → service → Prisma`. Todo archivo de `backend/` empieza con `import "server-only"`. Los imports usan siempre `@/…`.

### 4.1 Lo que hay hoy en `src/auth.ts` (y por qué está mal ubicado)

Hoy `src/auth.ts` hace **todo**: define su propio `loginSchema`, consulta Prisma, compara con bcrypt y decide si la cuenta está activa.

Problemas:

1. La lógica de **usuarios** vive fuera de `features/users`.
2. El esquema de login está escondido: el `login-form.tsx` no puede reutilizarlo.
3. El correo se pasa a minúsculas en un sitio distinto al seed y a la creación de cuentas → riesgo de cuentas que "existen" pero no se encuentran.

**Regla de hoy**: `auth.ts` funciona como un **controlador** de Auth.js: valida con el contrato y delega en un servicio. No importa Prisma ni bcrypt.

### 4.2 Mapa de archivos de la clase

```text
src/
├─ auth.ts                                              # solo cablea Auth.js
├─ types/next-auth.d.ts                                 # ya existe
├─ app/api/auth/[...nextauth]/route.ts                  # ya existe
├─ app/api/users/route.ts                               # + POST
└─ features/users/
   ├─ shared/schemas/user.schema.ts                     # + loginSchema, createUserSchema
   └─ backend/
      ├─ dtos/user.dto.ts                               # ya existe (userSelect, toUserDto)
      ├─ controllers/user/crud/create.ts                # NUEVO: POST /api/users
      ├─ services/user/crud/create.ts                   # NUEVO: crear cuenta STAFF
      └─ services/user/verify-credentials.ts            # NUEVO: acción no CRUD
prisma/seed.ts                                          # ya existe: primer ADMIN
```

```mermaid
flowchart LR
  R1["app/api/auth/[...nextauth]/route.ts"] --> A[auth.ts]
  A --> S[shared/schemas/user.schema.ts]
  A --> V[services/user/verify-credentials.ts]
  R2[app/api/users/route.ts] --> C[controllers/user/crud/create.ts]
  C --> S
  C --> SC[services/user/crud/create.ts]
  SC --> D[dtos/user.dto.ts]
  V --> P[(Prisma)]
  SC --> P
```

### 4.3 Contrato — `features/users/shared/schemas/user.schema.ts`

Se **añade** debajo de lo que ya existe (`userRoleSchema`, `userDtoSchema`, `userListSchema`):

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

- `loginSchema` **no** lleva `.strict()`: Auth.js manda campos propios (`csrfToken`, `callbackUrl`); `z.object` simplemente los descarta.
- `createUserSchema` **sí** es `.strict()`: el rol nunca lo elige el cliente.
- Es puro (solo `zod` y `@/shared/lib/permissions`): lo puede importar el frontend sin arrastrar Prisma. ESLint lo vigila (regla 3 de `eslint.config.mjs`).

### 4.4 Servicio — `backend/services/user/verify-credentials.ts`

Login no es CRUD, así que va como **acción** junto a `crud/`:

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

- Es el **único** sitio donde se lee `passwordHash`, y no sale de esta función.
- Todo fallo devuelve `null` → Auth.js responde con el mismo error genérico: no revelamos si el correo existe.
- No usamos `DomainError` aquí: Auth.js solo entiende "usuario" o `null`.

### 4.5 Crear cuentas — `services/user/crud/create.ts`

```ts
import "server-only";
import bcrypt from "bcryptjs";
import { prisma } from "@/shared/lib/prisma";
import { toUserDto, userSelect } from "@/features/users/backend/dtos/user.dto";
import type { CreateUserInput } from "@/features/users/shared/schemas/user.schema";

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

- En Disco el rol es una **tabla** (`Role`), por eso se conecta por nombre.
- `userSelect` y `toUserDto` ya existen en `dtos/user.dto.ts`: reutilizarlos garantiza que la respuesta nunca incluya el hash.

### 4.6 Controlador y ruta — `controllers/user/crud/create.ts`

```ts
import "server-only";
import { createUserSchema } from "@/features/users/shared/schemas/user.schema";
import { createStaffUser } from "@/features/users/backend/services/user/crud/create";
import { requireRoles } from "@/shared/lib/access";
import { requireSameOrigin } from "@/shared/lib/origin";
import { apiError } from "@/shared/lib/api-error";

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
// src/app/api/users/route.ts — solo re-exporta
export { getUsers as GET } from "@/features/users/backend/controllers/user/crud/list";
export { postUser as POST } from "@/features/users/backend/controllers/user/crud/create";
```

Correo repetido → Prisma lanza `P2002` → `apiError` ya lo traduce a **409**. Campo extra (`role`) → `ZodError` → **400**.

### 4.7 `src/auth.ts` — solo cableado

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

- `jwt`: guarda el id **al iniciar sesión**.
- `session`: lo copia a lo que ve la app. Nunca `passwordHash`, nunca un rol (el rol se consulta en la base, ver §6).

### 4.8 Lo que ya existe y solo hay que entender

```ts
// src/types/next-auth.d.ts — DESCRIBE el campo; el callback lo CREA
declare module "next-auth" {
  interface Session { user: { id: string } & DefaultSession["user"]; }
}
```

```ts
// src/app/api/auth/[...nextauth]/route.ts — solo enruta
import { handlers } from "@/auth";
export const { GET, POST } = handlers;
```

**Seed** (`prisma/seed.ts`): usa **su propio** `PrismaClient` y `bcrypt.hash` directamente. No puede importar los servicios porque son `server-only`. Lee `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` del `.env`, valida 8 caracteres / 72 bytes y conecta el rol `ADMIN`. Ninguna contraseña está escrita en el código.

---

## 5. Demo: login real (8 min)

**Con Bruno** (colección del proyecto, carpeta `collections/auth`): `1 CSRF` → `2 Login` → `3 Sesión`. La contraseña es una variable secreta del entorno `local` (`adminPassword`), no está en el repo.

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
curl -i -b cookies.txt "$BASE/api/users"
```

1. `GET /api/auth/csrf` → token + cookie CSRF.
2. `POST /api/auth/callback/credentials` → responde **302 acierte o falle**: no mires solo el estado.
3. `GET /api/auth/session` → usuario si entraste, `null` si no. La cookie se llama `authjs.session-token`.
4. `GET /api/users` con la cookie del ADMIN → 200; sin cookie → 401.
5. `cookies.txt` **es tu sesión**: en `.gitignore` y `rm cookies.txt` al terminar.

Probar en vivo: correo con mayúsculas ✔ (se normaliza) · contraseña mala ✘ · cuenta con `active = false` ✘.

## 6. Caso: cuenta desactivada con cookie válida (7 min)

15:00 María inicia sesión (cookie de 8 h). 16:00 el ADMIN la desactiva. Su cookie **sigue existiendo**.

- Si el servidor solo mirara "token válido" → María seguiría operando. ❌
- En Disco la sesión guarda **solo el id**, y `requireRoles` (en `src/shared/lib/access.ts`) consulta la base en **cada** operación:

```ts
const user = await prisma.user.findUnique({
  where: { id: session.user.id },
  select: { id: true, active: true, role: { select: { name: true } } },
});
if (!user || !user.active) throw new ApiError(401, "Sesión no válida");
```

> La sesión dice **quién eres**. La base dice **qué puedes hacer hoy**.

Por eso **desactivamos, no borramos**: borrar rompería el historial de ventas (`BarSale`). Lo profundizamos en la clase 9.

---

## Tarea

1. Mover la lógica de `src/auth.ts` al módulo `users` siguiendo el mapa de §4.2.
2. Añadir `POST /api/users` (solo ADMIN) y una petición Bruno `collections/users/create.bru`.
3. Test del contrato en `user.schema.test.ts`: normaliza el correo, rechaza `role`, rechaza más de 72 bytes.
4. PR con evidencia: login correcto, contraseña incorrecta, cuenta inactiva, crear STAFF con ADMIN (201) y con STAFF (403).

## Ampliación opcional: limitar intentos de login

Sin límite, cualquiera puede probar miles de contraseñas. El contador **no** puede ir en memoria (cada instancia tendría el suyo); va en PostgreSQL. Disco **no tiene aún** este modelo: se propone por PR al modelo común y se migra con `npm run db:migrate`.

```prisma
model LoginThrottle {
  key         String   @id
  count       Int      @default(0)
  windowStart DateTime @default(now())
}
```

Archivo: `features/users/backend/services/user/login-throttle.ts` (con `consumeLoginAttempt` y `clearLoginAttempts`; código completo en los [[Semana2/CLASE 8#Limitar intentos de login|apuntes extendidos]], solo cambia la ruta). Se usa desde `verify-credentials.ts`:

```ts
const key = `login:${email}`;
if (!(await consumeLoginAttempt(key))) return null;   // antes de comparar
// … búsqueda y bcrypt.compare …
await clearLoginAttempts(key);                         // solo al acertar
```

## Criterios de finalización

- [ ] Solo se persiste `passwordHash`; ningún `select` público lo devuelve.
- [ ] La sesión contiene `id`, no hash ni rol enviado por el cliente.
- [ ] `src/auth.ts` no importa Prisma ni bcrypt.
- [ ] `loginSchema` y `createUserSchema` viven en `shared/schemas/user.schema.ts`.
- [ ] Archivos nuevos de `backend/` con `import "server-only"`.
- [ ] `npm run lint && npm run typecheck && npm test` en verde.
- [ ] Sin registro público ni secretos versionados.

## Preguntas rápidas

- **¿Puedo devolver el hash si no es la contraseña?** No: permite adivinar contraseñas fuera de tu servidor.
- **¿`next-auth.d.ts` crea `session.user.id`?** No. Lo describe; el callback `session` lo asigna.
- **¿Por qué el esquema de login no está en `auth.ts`?** Porque es contrato: lo comparten backend y `login-form.tsx`.
- **¿Por qué `verify-credentials.ts` no está en `crud/`?** Porque no es CRUD: es una acción, y en Disco las acciones van junto a `crud/`.

## Conceptos clave

**Credencial** · **Salt** · **Hash** · **Cookie** · **HttpOnly** · **JWT** · **Callback** · **Contrato**

[[Recursos/Conceptos/Sesiones cookies y seguridad web|Sesiones, cookies y seguridad web]] · [[Proyecto/4. Arquitectura vertical y contratos|Arquitectura vertical]] · [[Semana2/CLASE 9|Clase 9 →]]
