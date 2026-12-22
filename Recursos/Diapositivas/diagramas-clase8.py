"""Genera los diagramas SVG de la clase 8 con la paleta del tema arcano.

Uso (desde la raíz de la bóveda):  python3 Recursos/Diapositivas/diagramas-clase8.py Images/clase8
"""
import os
import sys
from xml.sax.saxutils import escape as esc

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

ORO, ORO_CLARO, ORO_OSC = "#c99a5b", "#f1d9a7", "#8a6233"
PURPURA_CLARO = "#b394e0"
PERG, TINTA = "#ece3d3", "#0b0712"
MONO = "'DejaVu Sans Mono', 'JetBrains Mono', Consolas, monospace"
SANS = "'DejaVu Sans', 'Josefin Sans', 'Segoe UI', sans-serif"
SERIF = "Cinzel, 'DejaVu Serif', Georgia, serif"


def frame(w, h, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
  <defs>
    <radialGradient id="glow" cx="50%" cy="45%" r="65%">
      <stop offset="0" stop-color="#1d0f33"/><stop offset="1" stop-color="{TINTA}"/>
    </radialGradient>
  </defs>
  <rect x="2" y="2" width="{w-4}" height="{h-4}" rx="14" fill="url(#glow)" stroke="{ORO}" stroke-width="2"/>
  <rect x="10" y="10" width="{w-20}" height="{h-20}" rx="10" fill="none" stroke="{ORO_OSC}" stroke-width="1" opacity="0.7"/>
{body}
</svg>
'''


def text(x, y, s, size=16, fill=PERG, family=SANS, anchor="middle", weight="normal", extra=""):
    return (f'  <text x="{x}" y="{y}" font-family="{family}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}" {extra}>{esc(s)}</text>')


def token_diagram(name, parts, note, note_color, h=370, sep=".", gap=26):
    """parts: (ancho, texto base64, titulo, [lineas], color_borde, color_relleno, discontinuo)"""
    x, y, bh = 40, 58, 64
    out = []
    centers = []
    for i, (w, tok, title, lines, stroke, fill, dashed) in enumerate(parts):
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        out.append(f'  <rect x="{x}" y="{y}" width="{w}" height="{bh}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="2"{dash}/>')
        out.append(text(x + w / 2, y + bh / 2 + 7, tok, 19, PERG, MONO))
        cx = x + w / 2
        centers.append(cx)
        # corchete bajo la caja
        out.append(f'  <path d="M{x+8} {y+bh+14} v10 h{w-16} v-10" fill="none" stroke="{stroke}" stroke-width="1.5"/>')
        out.append(f'  <line x1="{cx}" y1="{y+bh+24}" x2="{cx}" y2="{y+bh+36}" stroke="{stroke}" stroke-width="1.5"/>')
        out.append(text(cx, y + bh + 62, title, 18, stroke, SERIF, weight="bold", extra='letter-spacing="2"'))
        for j, line in enumerate(lines):
            fam = MONO if line.startswith("{") else SANS
            out.append(text(cx, y + bh + 90 + j * 24, line, 15 if fam == MONO else 16, PERG, fam))
        x += w
        if i < len(parts) - 1:
            if sep:
                out.append(text(x + gap / 2, y + bh / 2 + 10, sep, 34, ORO_CLARO, MONO, weight="bold"))
            x += gap
    total = x + 40
    # nota inferior
    ny = h - 62
    out.append(f'  <rect x="{(total-860)/2}" y="{ny}" width="860" height="40" rx="20" fill="#1a0e2b" stroke="{note_color}" stroke-width="1.5"/>')
    out.append(text(total / 2, ny + 26, note, 17, note_color))
    svg = frame(total, h, "\n".join(out))
    open(os.path.join(OUT, name), "w", encoding="utf-8").write(svg)
    return total


SIGNED = ("#b394e0", "#24123d")
DATA = (ORO, "#2e2210")
SIG = ("#7fe3a8", "#0f2a24")
IV = ("#9fc4ff", "#121e33")
TAG = ("#f39ab5", "#2e1220")

w1 = token_diagram("clase8-jws.svg", [
    (290, "eyJhbGciOiJIUzI1NiJ9", "HEADER", ["algoritmo", '{"alg":"HS256"}'], *SIGNED, False),
    (440, "eyJzdWIiOiIxMjMiLCJleHAi…", "PAYLOAD", ["los datos (claims)", '{"sub":"123","exp":…}'], *DATA, False),
    (300, "T2sxZm1hX3NpZ25h…", "FIRMA", ["HMAC(header.payload, secreto)", "detecta si lo modificaron"], *SIG, False),
], "⚠  El payload está codificado (base64url), NO cifrado: cualquiera puede leerlo", "#ff9d8a")

w2 = token_diagram("clase8-jwe.svg", [
    (215, "eyJhbGciOiJk…", "HEADER", ["alg: dir", "enc: A256CBC-HS512"], *SIGNED, False),
    (170, "(vacía)", "CLAVE", ["con «dir» se usa", "la clave derivada", "de AUTH_SECRET"], PURPURA_CLARO, "#120b1c", True),
    (165, "3q2-7wX…", "IV", ["vector inicial", "aleatorio en", "cada token"], *IV, False),
    (330, "OtmmjGv4PE5M8T8A…", "CONTENIDO", ["los claims cifrados con AES-256", "ilegible sin AUTH_SECRET"], *DATA, False),
    (170, "Xc9vR2…", "TAG", ["HMAC-SHA-512", "detecta cualquier", "modificación"], *TAG, False),
], "Auth.js usa JWE: solo el servidor, con AUTH_SECRET, puede leer el contenido", "#7fe3a8", h=400)

w3 = token_diagram("clase8-bcrypt.svg", [
    (190, "$2b$", "VERSIÓN", ["algoritmo bcrypt", "($2a$ y $2y$ son", "variantes antiguas)"], *SIGNED, False),
    (190, "12$", "COSTE", ["2¹² = 4096 rondas", "cada +1 duplica", "el tiempo"], *IV, False),
    (330, "z/CDmifb5pRd07DNMmDbue", "SALT", ["22 caracteres = 16 bytes", "aleatorios, nuevo en", "cada bcrypt.hash()"], *SIG, False),
    (430, "4zlR1tSM5jy3ZW3hjtqYwrDcoPaUGt2", "HASH", ["31 caracteres", "resultado de contraseña + salt", "+ coste (no se puede revertir)"], *DATA, False),
], "compare() lee versión, coste y salt del propio texto y recalcula el hash", "#7fe3a8", h=400, sep="", gap=6)


def tree(name, rows, flow=None, comment_x=610):
    """rows: (sangria_con_ramas, nombre, comentario, es_carpeta)"""
    char_w, line_h, y0 = 11.0, 36, 52
    out = []
    width = 1200
    for i, (branch, label, comment, folder) in enumerate(rows):
        y = y0 + i * line_h
        if i % 2 == 0:
            out.append(f'  <rect x="22" y="{y-24}" width="{width-44}" height="{line_h}" rx="6" fill="#ffffff" opacity="0.025"/>')
        x = 44
        out.append(f'  <text x="{x}" y="{y}" font-family="{MONO}" font-size="19" xml:space="preserve">'
                   f'<tspan fill="{ORO_OSC}">{esc(branch)}</tspan>'
                   f'<tspan fill="{ORO_CLARO if folder else PERG}" font-weight="{"bold" if folder else "normal"}">{esc(label)}</tspan></text>')
        if comment:
            end = x + (len(branch) + len(label)) * char_w + 14
            out.append(f'  <line x1="{end}" y1="{y-6}" x2="{comment_x-14}" y2="{y-6}" stroke="{ORO_OSC}" stroke-width="1" stroke-dasharray="2 6"/>')
            out.append(text(comment_x, y, comment, 17, PURPURA_CLARO, anchor="start"))
    h = y0 + len(rows) * line_h + 10
    if flow:
        fy = h + 14
        bx = 44
        for i, step in enumerate(flow):
            w = len(step) * 11 + 34
            out.append(f'  <rect x="{bx}" y="{fy}" width="{w}" height="38" rx="19" fill="#24123d" stroke="{ORO}" stroke-width="1.5"/>')
            out.append(text(bx + w / 2, fy + 25, step, 17, ORO_CLARO, MONO))
            bx += w
            if i < len(flow) - 1:
                out.append(text(bx + 22, fy + 26, "→", 22, ORO))
                bx += 44
        h = fy + 60
    open(os.path.join(OUT, name), "w", encoding="utf-8").write(frame(width, h, "\n".join(out)))


tree("clase8-estructura-modulo.svg", [
    ("", "src/features/<modulo>/", "", True),
    ("├─ ", "shared/schemas/<entidad>.schema.ts", "CONTRATO zod puro (front + back)", False),
    ("├─ ", "backend/", "", True),
    ("│  ├─ ", "dtos/<entidad>.dto.ts", "select público + toDto", False),
    ("│  ├─ ", "controllers/<entidad>/crud/<verbo>.ts", "requireRoles + requireSameOrigin + zod", False),
    ("│  ├─ ", "services/<entidad>/crud/<verbo>.ts", "reglas + Prisma", False),
    ("│  └─ ", "services/<entidad>/<accion>.ts", "acciones que no son CRUD", False),
    ("└─ ", "frontend/", "componentes cliente", True),
    ("", "src/app/", "solo enruta: route.ts re-exporta", True),
    ("", "src/shared/lib/", "prisma, access, api-error, origin…", True),
], flow=["route.ts", "controller", "service", "Prisma"])

tree("clase8-archivos-auth.svg", [
    ("", "src/", "", True),
    ("├─ ", "auth.ts", "configura Auth.js", False),
    ("├─ ", "types/next-auth.d.ts", "tipo de session.user.id", False),
    ("├─ ", "app/api/auth/[...nextauth]/route.ts", "endpoints de Auth.js", False),
    ("├─ ", "app/api/users/route.ts", "GET · POST /api/users", False),
    ("└─ ", "features/users/", "", True),
    ("   ├─ ", "shared/schemas/user.schema.ts", "loginSchema · createUserSchema · userDtoSchema", False),
    ("   └─ ", "backend/", "", True),
    ("      ├─ ", "dtos/user.dto.ts", "userSelect · toUserDto", False),
    ("      ├─ ", "controllers/user/crud/create.ts", "POST /api/users (solo ADMIN)", False),
    ("      ├─ ", "services/user/crud/create.ts", "crear cuenta STAFF", False),
    ("      └─ ", "services/user/verify-credentials.ts", "comprobar correo + contraseña", False),
    ("", "prisma/seed.ts", "primer ADMIN", True),
], flow=["auth.ts configura", "el contrato valida", "el servicio verifica"])

print("ok", w1, w2)
