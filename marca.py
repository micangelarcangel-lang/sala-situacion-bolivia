# -*- coding: utf-8 -*-
"""Marca de la Sala de Situación Bolivia: genera el logotipo y TODOS sus formatos derivados desde un único origen.

Qué produce (en docs/marca/ y docs/site.webmanifest):
  marca.svg · favicon.svg · favicon.ico · apple-touch-icon.png · icon-192.png · icon-512.png · icon-maskable-512.png · og.png
y la franja de <head> (icono de pestaña, icono de instalación, color de barra y vista previa al compartir el enlace)
entre las marcas <!--marca:inicio--> y <!--marca:fin--> de cada página de docs/*.html.

Variantes de la marca (--variante): A «Territorio vigilado» (silueta de Bolivia con pulso de alerta en La Paz),
B «Chakana en alerta» (cruz andina con punto de alerta), C «Curva epidémica» (barras con la punta en rojo).
La silueta de Bolivia sale del mismo contorno del país que usan los mapas (docs/geo_pais.geojson): no hay un dibujo aparte que mantener.

Uso:  python3 marca.py                 genera todo con la variante A
      python3 marca.py --variante B    cambia de variante (regenera todo y las cabeceras)
      python3 marca.py --tablero       genera además un tablero comparativo (/tmp) para elegir
"""
import argparse, glob, hashlib, json, math, os, re, subprocess, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(AQUI, "docs")
SALIDA = os.path.join(DOCS, "marca")
SITIO = "https://micangelarcangel-lang.github.io/sala-situacion-bolivia/"
NOMBRE = "Sala de Situación Bolivia"
DESCRIPCION = "Vigilancia de eventos y amenazas en Bolivia con datos abiertos: alertas, mapas, fichas por departamento y municipio, e informes. Actualización automática."
COLOR_BARRA = "#0a2a4d"

# La Paz (sede de gobierno y del CCES): ahí se ubica el pulso de alerta de la variante A
LAPAZ = (-68.15, -16.50)


def _contorno():
    """Puntos [lon, lat] del contorno del país, simplificados para que lean bien a 16 px."""
    g = json.load(open(os.path.join(DOCS, "geo_pais.geojson"), encoding="utf-8"))
    cs = g["features"][0]["geometry"]["coordinates"]
    return [(p[0], p[1]) for p in cs]


def _dp(pts, eps):
    """Douglas–Peucker (iterativo). Un anillo cerrado se parte en su punto más lejano al inicio (si no, la cuerda mide 0)."""
    if len(pts) < 3:
        return pts
    if pts[0] == pts[-1]:
        m = max(range(len(pts)), key=lambda i: (pts[i][0] - pts[0][0]) ** 2 + (pts[i][1] - pts[0][1]) ** 2)
        return _dp(pts[:m + 1], eps) + _dp(pts[m:], eps)[1:]
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    pila = [(0, len(pts) - 1)]
    while pila:
        a, b = pila.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy) or 1e-12
        dmax, im = 0, -1
        for i in range(a + 1, b):
            d = abs(dy * pts[i][0] - dx * pts[i][1] + x2 * y1 - y2 * x1) / n
            if d > dmax:
                dmax, im = d, i
        if dmax > eps and im > 0:
            keep[im] = True
            pila += [(a, im), (im, b)]
    return [p for p, k in zip(pts, keep) if k]


def silueta(lado, eps=0.085):
    """Silueta de Bolivia ajustada a un cuadrado de `lado` px: devuelve (path, función lon/lat→x/y, nº de vértices)."""
    pts = _contorno()
    la0 = sum(p[1] for p in pts) / len(pts)
    k = math.cos(math.radians(la0))
    xy = [(p[0] * k, -p[1]) for p in pts]
    xy = _dp(xy, eps)
    xs, ys = [p[0] for p in xy], [p[1] for p in xy]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    esc = lado / max(x1 - x0, y1 - y0)
    ox, oy = (lado - (x1 - x0) * esc) / 2, (lado - (y1 - y0) * esc) / 2

    def f(lon, lat):
        return ((lon * k - x0) * esc + ox, (-lat - y0) * esc + oy)
    d = "M" + " L".join("%.1f %.1f" % ((x - x0) * esc + ox, (y - y0) * esc + oy) for x, y in xy) + "Z"
    return d, f, len(xy)


# ───────────────────────── variantes (lienzo de 512 × 512) ─────────────────────────
def _fondo(redondeo=112, extra=""):
    return ('<defs><linearGradient id="fd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#14609f"/><stop offset=".55" stop-color="#0a2f56"/><stop offset="1" stop-color="#051a33"/></linearGradient>'
            '<linearGradient id="pa" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#8ec8f7"/></linearGradient>%s</defs>'
            '<rect width="512" height="512" rx="%d" fill="url(#fd)"/>' % (extra, redondeo))


def svg_a(favicon=False, redondeo=112):
    """Territorio vigilado: silueta de Bolivia + pulso de alerta en La Paz."""
    lado = 376 if not favicon else 408
    d, f, _ = silueta(lado, eps=0.085 if not favicon else 0.14)
    ox = (512 - lado) / 2
    cx, cy = f(*LAPAZ)
    cx, cy = cx + ox, cy + ox
    if favicon:
        pulso = '<circle cx="%.1f" cy="%.1f" r="70" fill="#ff4d3a" opacity=".32"/><circle cx="%.1f" cy="%.1f" r="42" fill="#ff4d3a" stroke="#fff" stroke-width="15"/>' % (cx, cy, cx, cy)
    else:
        pulso = ('<circle cx="%.1f" cy="%.1f" r="74" fill="none" stroke="#ff4d3a" stroke-width="9" opacity=".35"/><circle cx="%.1f" cy="%.1f" r="50" fill="none" stroke="#ff4d3a" stroke-width="10" opacity=".65"/>'
                 '<circle cx="%.1f" cy="%.1f" r="27" fill="#ff4d3a" stroke="#fff" stroke-width="11"/>') % (cx, cy, cx, cy, cx, cy)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="%s">' % NOMBRE + _fondo(redondeo) +
            '<g transform="translate(%.1f %.1f)"><path d="%s" fill="url(#pa)" stroke="#0a2f56" stroke-width="5" stroke-linejoin="round"/></g>' % (ox, ox, d) + pulso + '</svg>')


def svg_b(favicon=False, redondeo=112):
    """Chakana en alerta: cruz andina escalonada con un punto de alerta en el centro."""
    u = 50 if not favicon else 54
    c = 256
    P = [(-1, -3), (1, -3), (1, -2), (2, -2), (2, -1), (3, -1), (3, 1), (2, 1), (2, 2), (1, 2), (1, 3), (-1, 3), (-1, 2), (-2, 2), (-2, 1), (-3, 1), (-3, -1), (-2, -1), (-2, -2), (-1, -2)]
    d = "M" + " L".join("%.1f %.1f" % (c + x * u, c + y * u) for x, y in P) + "Z"
    hueco = '<circle cx="%d" cy="%d" r="%d" fill="#0a2f56"/>' % (c, c, u * 0.92)
    punto = '<circle cx="%d" cy="%d" r="%d" fill="#ff4d3a" stroke="#fff" stroke-width="%d"/>' % (c, c, u * 0.5, 9 if not favicon else 11)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="%s">' % NOMBRE + _fondo(redondeo) +
            '<path d="%s" fill="url(#pa)" stroke="#0a2f56" stroke-width="5" stroke-linejoin="round"/>' % d + hueco + punto + '</svg>')


def svg_c(favicon=False, redondeo=112):
    """Curva epidémica: barras que suben a un pico rojo."""
    alt = [92, 150, 214, 300, 236, 168, 110]
    col = ["#52c28a", "#8fd16a", "#f5c542", "#ff4d3a", "#f59a3b", "#f5c542", "#8fd16a"]
    n, w, sep = len(alt), 44, 12
    x0 = (512 - (n * w + (n - 1) * sep)) / 2
    base = 400
    b = ""
    for i, (h, cl) in enumerate(zip(alt, col)):
        b += '<rect x="%.1f" y="%d" width="%d" height="%d" rx="9" fill="%s"/>' % (x0 + i * (w + sep), base - h, w, h, cl)
    eje = '<rect x="%.1f" y="%d" width="%d" height="9" rx="4.5" fill="#cfe6fb" opacity=".8"/>' % (x0, base + 18, n * w + (n - 1) * sep)
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="%s">' % NOMBRE + _fondo(redondeo) + b + eje + '</svg>'


VARIANTES = {"A": svg_a, "B": svg_b, "C": svg_c}
NOMBRES = {"A": "Territorio vigilado", "B": "Chakana en alerta", "C": "Curva epidémica"}


# ───────────────────────── exportación ─────────────────────────
def _png(svg_txt, destino, px):
    p = destino + ".svg.tmp"
    open(p, "w", encoding="utf-8").write(svg_txt)
    try:
        subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), "-o", destino, p], check=True)
    finally:
        os.remove(p)


def _og(variante):
    """Imagen 1200×630 para vista previa al compartir el enlace (WhatsApp, Telegram, Facebook, LinkedIn)."""
    marca = VARIANTES[variante]().replace('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"', '<svg x="70" y="119" width="392" height="392" viewBox="0 0 512 512"')
    s = ('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">'
         '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#04162b"/><stop offset="1" stop-color="#0c4378"/></linearGradient></defs>'
         '<rect width="1200" height="630" fill="url(#g)"/><circle cx="1040" cy="90" r="320" fill="#1a74b8" opacity=".12"/>'
         + marca +
         '<text x="520" y="268" font-family="Inter" font-weight="800" font-size="84" fill="#ffffff">Sala de Situación</text>'
         '<text x="520" y="362" font-family="Inter" font-weight="800" font-size="84" fill="#7cc0ff">Bolivia</text>'
         '<text x="520" y="425" font-family="Inter" font-weight="500" font-size="30" fill="#cfe3f7">Vigilancia de eventos y amenazas con datos abiertos</text>'
         '<text x="520" y="468" font-family="Inter" font-weight="500" font-size="30" fill="#cfe3f7">Alertas, mapas y fichas por municipio · actualización automática</text>'
         '<text x="520" y="560" font-family="Inter" font-weight="600" font-size="24" fill="#8fb4d9">micangelarcangel-lang.github.io/sala-situacion-bolivia</text>'
         '<rect y="614" width="400" height="16" fill="#d52b1e"/><rect x="400" y="614" width="400" height="16" fill="#f9c80e"/><rect x="800" y="614" width="400" height="16" fill="#12803c"/></svg>')
    tmp = os.path.join(SALIDA, "og.svg.tmp")
    open(tmp, "w", encoding="utf-8").write(s)
    try:
        subprocess.run(["rsvg-convert", "-w", "1200", "-h", "630", "-o", os.path.join(SALIDA, "og.png"), tmp], check=True)
    finally:
        os.remove(tmp)
    # WhatsApp pide menos de ~300 KB: se reduce la paleta sin pérdida visible
    try:
        subprocess.run(["convert", os.path.join(SALIDA, "og.png"), "-colors", "128", "-strip", "PNG8:" + os.path.join(SALIDA, "og.png")], check=True)
    except Exception:
        pass


def generar(variante="A"):
    os.makedirs(SALIDA, exist_ok=True)
    f = VARIANTES[variante]
    full, fav = f(), f(favicon=True)
    open(os.path.join(SALIDA, "marca.svg"), "w", encoding="utf-8").write(full)
    open(os.path.join(SALIDA, "favicon.svg"), "w", encoding="utf-8").write(fav)
    _png(fav, os.path.join(SALIDA, "icon-32.png"), 32)
    _png(fav, os.path.join(SALIDA, "icon-48.png"), 48)
    _png(fav, os.path.join(SALIDA, "icon-16.png"), 16)
    _png(full, os.path.join(SALIDA, "icon-192.png"), 192)
    _png(full, os.path.join(SALIDA, "icon-512.png"), 512)
    # iOS y «maskable» ponen su propia máscara: lienzo cuadrado a sangre (sin esquinas redondeadas)
    _png(f(redondeo=0), os.path.join(SALIDA, "apple-touch-icon.png"), 180)
    _png(f(redondeo=0), os.path.join(SALIDA, "icon-maskable-512.png"), 512)
    subprocess.run(["convert", os.path.join(SALIDA, "icon-16.png"), os.path.join(SALIDA, "icon-32.png"), os.path.join(SALIDA, "icon-48.png"), os.path.join(SALIDA, "favicon.ico")], check=True)
    for t in ("icon-16.png", "icon-48.png"):
        os.remove(os.path.join(SALIDA, t))
    _og(variante)
    man = {"name": NOMBRE, "short_name": "Sala Bolivia", "description": DESCRIPCION, "lang": "es-BO", "start_url": "./index.html", "scope": "./", "display": "standalone",
           "background_color": COLOR_BARRA, "theme_color": COLOR_BARRA,
           "icons": [{"src": "marca/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"}, {"src": "marca/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                     {"src": "marca/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}, {"src": "marca/marca.svg", "sizes": "any", "type": "image/svg+xml"}]}
    json.dump(man, open(os.path.join(DOCS, "site.webmanifest"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return len(silueta(376)[0].split("L"))


# ───────────────────────── cabeceras de las páginas ─────────────────────────
def franja(pagina, titulo):
    esc = lambda s: s.replace("&", "&amp;").replace('"', "&quot;")
    url = SITIO + ("" if pagina == "index.html" else pagina)
    return ("<!--marca:inicio-->"
            '<link rel="icon" href="marca/favicon.svg" type="image/svg+xml"><link rel="icon" href="marca/favicon.ico" sizes="48x48"><link rel="apple-touch-icon" href="marca/apple-touch-icon.png">'
            '<link rel="manifest" href="site.webmanifest"><meta name="theme-color" content="%s"><meta name="application-name" content="%s"><meta name="description" content="%s">'
            '<meta property="og:type" content="website"><meta property="og:site_name" content="%s"><meta property="og:locale" content="es_BO"><meta property="og:title" content="%s">'
            '<meta property="og:description" content="%s"><meta property="og:url" content="%s"><meta property="og:image" content="%smarca/og.png"><meta property="og:image:width" content="1200">'
            '<meta property="og:image:height" content="630"><meta property="og:image:alt" content="Sala de Situación Bolivia: silueta de Bolivia con un pulso de alerta"><meta name="twitter:card" content="summary_large_image">'
            "<!--marca:fin-->") % (COLOR_BARRA, NOMBRE, esc(DESCRIPCION), NOMBRE, esc(titulo), esc(DESCRIPCION), url, SITIO)


def _hash(nombre):
    return hashlib.md5(open(os.path.join(DOCS, nombre), "rb").read()).hexdigest()[:8]


def bloque_nav():
    """Hoja y guion de la navegación común (manifiesto único en nav.js). Va al FINAL del <head> para ganar a las hojas anteriores."""
    return '<!--nav:inicio--><link rel="stylesheet" href="nav.css?v=%s"><script defer src="nav.js?v=%s"></script><!--nav:fin-->' % (_hash("nav.css"), _hash("nav.js"))


def versiones(t):
    """El «?v=» de cada recurso propio es el resumen de su contenido: ya no hay que subir versiones a mano ni queda caché vieja."""
    def f(m):
        nombre = m.group(2)
        return '%s="%s?v=%s"' % (m.group(1), nombre, _hash(nombre)) if os.path.exists(os.path.join(DOCS, nombre)) else m.group(0)
    return re.sub(r'(src|href)="([A-Za-z0-9_\-]+\.(?:js|css))\?v=[^"]*"', f, t)


def diferir(t):
    """Todo <script src> lleva «defer»: espera a que el HTML esté leído y conserva su orden. Los guiones pesados del <head> (echarts 1 MB, maplibre 0,8 MB, las
    librerías propias) bloqueaban la primera pintura: en un celular de gama media (1,6 Mbps, CPU 4 veces más lenta) la pantalla seguía en blanco 4,3 s antes de
    mostrar nada. Con defer el esqueleto y los textos se pintan en cuanto llega el HTML y las hojas de estilo."""
    def f(m):
        tag = m.group(0)
        if re.search(r"\s(defer|async)(\s|>|=)", tag) or re.search(r'type\s*=\s*["\']module', tag):
            return tag
        return tag.replace("<script", "<script defer", 1)
    return re.sub(r"<script\b[^>]*\ssrc=[^>]*>", f, t)


def esperar_guiones(t):
    """Los guiones en línea del cuerpo (BIO.iniciar(), TERR.dep(…), (function(){ var S=SALA… })()) usan las librerías diferidas: se envuelven en DOMContentLoaded,
    que ocurre cuando ya corrieron todas. Quedan como están los del <head> y los que solo fijan banderas antes de cargar los módulos (window.HECHOS_SIN_*)."""
    i = t.find("</head>")
    cabeza, cuerpo = (t[:i], t[i:]) if i >= 0 else ("", t)
    def f(m):
        attrs, js = m.group(1), m.group(2)
        if "type=" in attrs or "HECHOS_SIN_" in js or js.lstrip().startswith('document.addEventListener("DOMContentLoaded"'):
            return m.group(0)
        return '<script%s>document.addEventListener("DOMContentLoaded",function(){%s\n});</script>' % (attrs, js)
    return cabeza + re.sub(r"<script(?![^>]*\ssrc=)([^>]*)>(.*?)</script>", f, cuerpo, flags=re.S)


def cabeceras():
    n = 0
    for ruta in sorted(glob.glob(os.path.join(DOCS, "*.html"))):
        t = open(ruta, encoding="utf-8").read()
        pagina = os.path.basename(ruta)
        m = re.search(r"<title>(.*?)</title>", t, re.S)
        titulo = re.sub(r"\s+", " ", m.group(1)).strip() if m else NOMBRE
        # quitar descripción previa suelta para no duplicarla
        bloque = franja(pagina, titulo)
        if "<!--marca:inicio-->" in t:
            nuevo = re.sub(r"<!--marca:inicio-->.*?<!--marca:fin-->", lambda _: bloque, t, flags=re.S)
        else:
            t2 = re.sub(r'\s*<meta name="description"[^>]*>', "", t, count=1)
            if "</title>" not in t2:
                print("  sin <title>:", pagina)
                continue
            nuevo = t2.replace("</title>", "</title>" + bloque, 1)
        bn = bloque_nav()
        if "<!--nav:inicio-->" in nuevo:
            nuevo = re.sub(r"<!--nav:inicio-->.*?<!--nav:fin-->", lambda _: bn, nuevo, flags=re.S)
        else:
            nuevo = nuevo.replace("</head>", bn + "</head>", 1)
        nuevo = esperar_guiones(diferir(versiones(nuevo)))
        if nuevo != t:
            open(ruta, "w", encoding="utf-8").write(nuevo)
            n += 1
    return n


def tablero(salida="/tmp/claude-0/tablero_marca.html"):
    """Página comparativa (para captura de pantalla) con las tres variantes a distintos tamaños y en pestañas de navegador."""
    html = ['<!doctype html><meta charset="utf-8"><style>body{margin:0;font-family:Inter,system-ui,sans-serif;background:#eef2f7;color:#10243b;padding:28px 32px;width:1180px}'
            'h1{font-size:22px;margin:0 0 4px}p.s{margin:0 0 22px;color:#51647e;font-size:14px}.f{display:flex;gap:18px}.c{flex:1;background:#fff;border-radius:16px;padding:20px;box-shadow:0 2px 10px rgba(16,36,59,.08)}'
            '.c h2{margin:0 0 2px;font-size:19px}.c .t{color:#51647e;font-size:13px;margin-bottom:14px;min-height:34px}.big{display:flex;justify-content:center;margin-bottom:14px}.row{display:flex;align-items:flex-end;gap:16px;justify-content:center;margin-bottom:16px}'
            '.row figure{margin:0;text-align:center;font-size:11px;color:#51647e}.px{image-rendering:pixelated}.tab{display:flex;align-items:center;gap:8px;padding:8px 14px;border-radius:10px 10px 0 0;font-size:12.5px;margin-top:6px}'
            '.tab.d{background:#35363a;color:#e8eaed}.tab.l{background:#fff;color:#202124;border:1px solid #dadce0;border-bottom:0}.tab img{width:16px;height:16px}.bar{height:8px}.bar.d{background:#292a2d}.bar.l{background:#f1f3f4}</style>'
            '<h1>Icono de la Sala de Situación · opciones</h1><p class="s">Cada opción se muestra grande, a 64 / 32 px, ampliada la versión de 16 px (la de la pestaña) y dentro de una pestaña real oscura y clara.</p><div class="f">']
    for v in ("A", "B", "C"):
        html.append('<div class="c"><h2>%s · %s</h2><div class="t">%s</div><div class="big"><img src="data:image/svg+xml;base64,%%s_%s" width="190" height="190"></div>'
                    '<div class="row"><figure><img src="data:image/png;base64,%%p64_%s" width="64" height="64"><br>64</figure><figure><img src="data:image/png;base64,%%p32_%s" width="32" height="32"><br>32</figure>'
                    '<figure><img class="px" src="data:image/png;base64,%%p16_%s" width="64" height="64"><br>16 px ×4</figure></div>'
                    '<div class="tab d"><img src="data:image/png;base64,%%p16_%s">Sala de Situación Bolivia</div><div class="bar d"></div><div class="tab l"><img src="data:image/png;base64,%%p16_%s">Sala de Situación Bolivia</div><div class="bar l"></div></div>'
                    % (v, NOMBRES[v], {"A": "Silueta de Bolivia (del mismo contorno de los mapas) con un pulso de alerta sobre La Paz.", "B": "La chakana, cruz andina escalonada, con un punto de alerta al centro.", "C": "Barras de una curva epidémica que sube hasta un pico rojo."}[v], v, v, v, v, v, v))
    html.append("</div>")
    return "".join(html)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--variante", default="A", choices=sorted(VARIANTES))
    ap.add_argument("--tablero", action="store_true")
    a = ap.parse_args()
    nv = generar(a.variante)
    n = cabeceras()
    print("marca %s «%s»: silueta con %d vértices · cabeceras actualizadas en %d páginas" % (a.variante, NOMBRES[a.variante], nv, n))
    if a.tablero:
        import base64, tempfile
        h = tablero()
        for v in ("A", "B", "C"):
            tmp = tempfile.mkdtemp()
            svg = VARIANTES[v]()
            h = h.replace("%%s_%s" % v, base64.b64encode(svg.encode()).decode())
            fav = VARIANTES[v](favicon=True)
            for px in (64, 32, 16):
                p = os.path.join(tmp, "x%d.png" % px)
                _png(fav, p, px)
                h = h.replace("%%p%d_%s" % (px, v), base64.b64encode(open(p, "rb").read()).decode())
        open("/tmp/claude-0/tablero_marca.html", "w", encoding="utf-8").write(h)
        print("tablero: /tmp/claude-0/tablero_marca.html")
