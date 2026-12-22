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

<span class="runa">Next.js 16 · Auth.js v5 · bcrypt · Prisma 7</span>

note: 0–5 min. Objetivo: el personal entra con correo y contraseña sin que guardemos ni devolvamos nunca la contraseña, y cada archivo en su sitio dentro de features/users.

---

## Hoy

| Min | Bloque |
| --- | --- |
| 0–5 | Objetivo |
| 5–15 | Identidad, credencial, sesión · hash |
| 15–22 | Cookies y JWT |
| 22–42 | **Arquitectura Disco + código** |
| 42–50 | Demo (Bruno / `curl`) |
| 50–57 | Caso: cuenta desactivada |
| 57–60 | Tarea |

---

## Tres palabras distintas

<div class="cartas">
<div class="carta"><div class="icono">🔮</div><div class="titulo">Autenticar</div>Comprobar quién eres</div>
<div class="carta"><div class="icono">🗝️</div><div class="titulo">Credencial</div>La evidencia: correo + contraseña</div>
<div class="carta"><div class="icono">📜</div><div class="titulo">Sesión</div>Seguir siendo "tú" sin reenviar la contraseña</div>
</div>

> La **cuenta** vive en la base. La **sesión** vive en una cookie y caduca.

note: 5–10 min. Que la cookie siga viva no quiere decir que la cuenta siga activa. Volvemos a esto al final.

---

## Contraseñas: hash, no cifrado

- No hay que **recuperar** la contraseña, solo **comprobarla**
- `bcrypt.hash(pw, 12)` → salt aleatorio + coste
- `bcrypt.compare(intento, hash)` → verifica
- <span class="bad">✘</span> hashear otra vez y comparar strings
- <span class="bad">✘</span> `passwordHash` en JSON, logs o sesión
- Límite: **72 bytes** (no caracteres) → va en el **contrato**

note: 10–15 min. ¿Por qué dos contraseñas iguales dan hashes distintos? Salt. ¿Por qué el hash también es secreto? Permite adivinar contraseñas offline.

---

## Cookies y JWT

| Propiedad | Aporta | No resuelve |
| --- | --- | --- |
| `HttpOnly` | JS no lee la cookie | XSS puede actuar igual |
| `Secure` | Solo HTTPS | Permisos |
| `SameSite` | Limita envíos entre sitios | Todo CSRF → `requireSameOrigin` |

Cookie = **transporte** · JWT = **formato**

note: 15–19 min. No implementamos nuestro propio JWT. Nada en localStorage.

---

## Decisión del curso

- Auth.js `5.0.0-beta.32` fijada en el lockfile
- Provider **Credentials** + sesión **JWT** en cookie
- **Sin registro público**: el ADMIN crea cuentas
- Primer ADMIN → `prisma/seed.ts` con `SEED_ADMIN_*` del `.env`
- `AUTH_SECRET` → `.env` (`npx auth secret`)

note: 19–22 min.

---

<!-- slide class="seccion" -->

## Arquitectura Disco

### ¿Dónde va cada archivo?

note: 22 min. Bloque central.

--

## Cómo está organizado un módulo

```text
src/features/<modulo>/
├─ shared/schemas/<entidad>.schema.ts        # CONTRATO zod
├─ backend/
│  ├─ dtos/<entidad>.dto.ts                  # select público
│  ├─ controllers/<entidad>/crud/<verbo>.ts
│  ├─ controllers/<entidad>/<accion>.ts      # no CRUD
│  ├─ services/<entidad>/crud/<verbo>.ts
│  └─ services/<entidad>/<accion>.ts         # no CRUD
└─ frontend/
src/app/          → solo enruta
src/shared/lib/   → prisma, access, api-error, origin
```

`route.ts → controller → service → Prisma`

note: Esto es lo que dice el README del proyecto. Todo backend con import "server-only". Imports con @/.

--

## <span class="bad">✘</span> `src/auth.ts` hoy

Hace **todo**:

- su propio `loginSchema`
- `prisma.user.findUnique`
- `bcrypt.compare`
- revisa `active`

→ lógica de **users** fuera de `features/users`<br>
→ `login-form.tsx` no puede reutilizar el esquema<br>
→ el correo se normaliza en sitios distintos

note: Mostrar el archivo real en el editor.

--

## <span class="ok">✔</span> Mapa de la clase

```text
src/
├─ auth.ts                                 # solo cablea Auth.js
├─ app/api/users/route.ts                  # + POST
└─ features/users/
   ├─ shared/schemas/user.schema.ts        # + loginSchema, createUserSchema
   └─ backend/
      ├─ dtos/user.dto.ts                  # ya existe
      ├─ controllers/user/crud/create.ts   # NUEVO
      ├─ services/user/crud/create.ts      # NUEVO
      └─ services/user/verify-credentials.ts  # NUEVO (acción)
```

`auth.ts` = **controlador** de Auth.js: valida con el contrato y delega

--

## Dependencias

```mermaid
flowchart LR
  R1["api/auth/[...nextauth]"] --> A[auth.ts]
  A --> S[user.schema.ts]
  A --> V[verify-credentials.ts]
  R2[api/users/route.ts] --> C[controllers/user/crud/create]
  C --> S
  C --> SC[services/user/crud/create]
  SC --> D[dtos/user.dto.ts]
  V --> P[(Prisma)]
  SC --> P
```

---

## Contrato · `shared/schemas/user.schema.ts`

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

<span class="small">Se añade debajo de userDtoSchema. loginSchema sin .strict(): Auth.js añade csrfToken.</span>

note: 25 min. ESLint (regla 3) impide que este archivo importe backend o prisma.

---

## Servicio · `services/user/verify-credentials.ts`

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

Acción **no CRUD** → junto a `crud/` · todo fallo → `null` → error genérico

note: 28 min. Único sitio donde se lee passwordHash. No usamos DomainError: Auth.js solo entiende usuario o null.

---

## Crear cuenta · `services/user/crud/create.ts`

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

note: 31 min. En Disco el rol es una tabla Role: se conecta por nombre. userSelect y toUserDto ya existen.

--

## Controlador · `controllers/user/crud/create.ts`

```ts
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

Correo repetido → `P2002` → **409** · `role` extra → **400**

note: Mismo orden que postEvent: rol, origen, contrato, servicio.

---

## `src/auth.ts` · solo cableado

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

note: 35 min. Comparar con el archivo actual: ya no hay prisma ni bcrypt.

---

## Lo que ya existe

```ts
// src/types/next-auth.d.ts → DESCRIBE el campo
declare module "next-auth" {
  interface Session { user: { id: string } & DefaultSession["user"]; }
}
```

```ts
// src/app/api/auth/[...nextauth]/route.ts → solo enruta
import { handlers } from "@/auth";
export const { GET, POST } = handlers;
```

> El `.d.ts` **describe** `session.user.id`; el callback `session` lo **crea**.

<span class="small">prisma/seed.ts usa su propio PrismaClient + bcrypt: no puede importar servicios server-only.</span>

note: 38–42 min.

---

## Demo · login real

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
curl -i -b cookies.txt "$BASE/api/users"
```

POST → **302 siempre** · `cookies.txt` **es tu sesión** → `rm`

note: 42–50 min. Probar: correo con mayúsculas OK, contraseña mala, cuenta inactiva. /api/users con ADMIN → 200, sin cookie → 401.

---

## Caso: cuenta desactivada

**15:00** María inicia sesión (cookie 8 h) · **16:00** la desactivan · **16:05** su cookie **sigue viva**

```ts
// src/shared/lib/access.ts → requireRoles, en CADA operación
const user = await prisma.user.findUnique({
  where: { id: session.user.id },
  select: { id: true, active: true, role: { select: { name: true } } },
});
if (!user || !user.active) throw new ApiError(401, "Sesión no válida");
```

> La sesión dice **quién eres**. La base dice **qué puedes hacer hoy**.

note: 50–57 min. Por eso desactivamos y no borramos: borrar rompe el historial de BarSale. Profundizamos en la clase 9.

---

## Tarea

1. Mover la lógica de `auth.ts` a `features/users` (mapa de la clase)
2. `POST /api/users` (solo ADMIN) + `collections/users/create.bru`
3. Tests del contrato: correo normalizado · `role` rechazado · > 72 bytes
4. PR con evidencia: login ✔ · contraseña mala · cuenta inactiva · ADMIN 201 · STAFF 403

<span class="small">Ampliación: LoginThrottle en PostgreSQL → ver apuntes</span>

---

## Criterios de finalización

- [ ] Solo se persiste `passwordHash`; ningún `select` público lo devuelve
- [ ] La sesión tiene `id`, no hash ni rol del cliente
- [ ] `auth.ts` no importa Prisma ni bcrypt
- [ ] Esquemas en `shared/schemas/user.schema.ts`
- [ ] `npm run lint && npm run typecheck && npm test` en verde

---

<!-- slide class="portada" -->

# ¿Preguntas?

<span class="sello">Próxima · Clase 9</span>

Autorización y protección de operaciones
