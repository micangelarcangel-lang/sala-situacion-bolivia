# -*- coding: utf-8 -*-
"""Captación universal de notas: para CADA portal prueba varios métodos públicos (RSS, API de WordPress, mapa de noticias, sitemap, portada)
y usa el que funcione. Deja el resultado por portal en docs/captacion_estado.json (qué método funcionó, cuántas notas, error si falló)."""
import re, time, json, os, hashlib, datetime, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
import fecha_nota

PORTALES = {
    "La Razón": "https://www.la-razon.com", "Opinión": "https://www.opinion.com.bo", "Los Tiempos": "https://www.lostiempos.com", "El Deber": "https://eldeber.com.bo",
    "Página Siete": "https://www.paginasiete.bo", "Visión 360": "https://www.vision360.bo", "Brújula Digital": "https://brujuladigital.net",
    "Eju.tv": "https://eju.tv", "Unitel": "https://unitel.bo", "Red Uno": "https://www.reduno.com.bo", "ATB": "https://www.atb.com.bo", "El Alteño": "https://elalteno.com.bo",
    "Radio Panamericana": "https://panamericana.bo", "Bolivia Verifica": "https://boliviaverifica.bo", "El Diario": "https://www.eldiario.net", "La Patria": "https://lapatriaenlinea.com",
    "Correo del Sur": "https://correodelsur.com", "El Día": "https://eldia.com.bo", "Erbol": "https://erbol.com.bo", "ABI": "https://abi.bo", "Bolivia.com": "https://www.bolivia.com",
    "Oxígeno": "https://oxigeno.bo", "Urgente.bo": "https://urgente.bo", "Infodeinteres": "https://infodeinteres.com",
    "SENAMHI": "https://www.senamhi.gob.bo", "Defensa Civil / VIDECI": "https://www.defensacivil.gob.bo", "Min. Defensa": "https://www.mindef.gob.bo", "ABC": "https://www.abc.gob.bo",
    "Min. Salud": "https://www.minsalud.gob.bo", "SEDES La Paz": "https://sedeslapaz.gob.bo", "Gob. La Paz": "https://lapaz.gob.bo", "INE": "https://www.ine.gob.bo",
}
PELIGRO = re.compile(r"accident|chocq|choc[oó]|vuelc|colisi|incendi|inunda|riada|granizad|helada|nevad|sism|temblor|deslizam|derrumb|bloque|explosi|dengue|brote|sequ[ií]a|emergencia|desastre|alerta|aviso|lluvia|tormenta|desborde|mazamorra|muert|fallec|herid|rescat|evacu|sarampi|fiebre|chikun|rabia|gripe|aviar|incendio forestal|quema", re.I)
UA = {"User-Agent": "Mozilla/5.0 (compatible; SalaSituacionBolivia/1.0)", "Accept-Language": "es"}

# Registro ampliado por categoría (televisión, radio, prensa regional, agencias, instituciones, gobernaciones, SEDES, alcaldías): medios_bolivia.py
CATEGORIA, NUCLEO = {}, set()
try:
    import medios_bolivia as _MB
    _plano, _cat = _MB.plano()
    _urls = {v.rstrip("/") for v in PORTALES.values()}
    for _n, _u in _plano.items():
        if _n not in PORTALES and _u.rstrip("/") not in _urls:
            PORTALES[_n] = _u; _urls.add(_u.rstrip("/"))
    CATEGORIA = dict(_cat); NUCLEO = set(_MB.NUCLEO)
except Exception:          # sin el registro se sigue con la lista básica
    NUCLEO = set(PORTALES)


import threading
_DL = threading.local()


def _get(url, t=10, n=2_500_000):
    if time.time() > getattr(_DL, "fin", 1e18):
        raise TimeoutError("presupuesto de tiempo del portal agotado")
    r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=min(t, 12))
    return _texto(r.read(n))


def _texto(b):
    """Bytes a texto sin comerse letras: varios portales sirven en Windows-1252 y, leídos como UTF-8, «según» quedaba «segn»."""
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError as ex:
        if ex.start > len(b) - 4:          # solo quedó cortado el último carácter al llegar al tope de lectura
            return b.decode("utf-8", "replace")
        return b.decode("cp1252", "replace")


# Direcciones cuya fecha solo es un indicio: la que pone un buscador (día en que la indexó) o la de modificación del mapa del sitio.
# Notas de hace años entraban así como si fueran de hoy; su fecha se comprueba en la propia página.
SOLO_INDICIO, _SIN_PUBLICACION = set(), set()


TOPE_FECHAS = int(os.environ.get("CAPTACION_FECHAS", "40") or 40)     # páginas que se leen por ciclo para fijar la fecha real de notas sin fecha


def _leer_pagina(url):
    """Cabecera de la página de una nota (ahí está la fecha de publicación)."""
    return _get(url, 6, 150_000)


def _ts(s):
    try:
        s = (s or "").strip().replace("Z", "+00:00")
        d = datetime.datetime.fromisoformat(s) if "T" in s or "-" in s else None
        if d is None:
            raise ValueError
        if d.tzinfo is None:
            d = d.replace(tzinfo=datetime.timezone.utc)
        return int(d.timestamp() * 1000)
    except Exception:
        try:
            import email.utils
            return int(email.utils.parsedate_to_datetime(s).timestamp() * 1000)
        except Exception:
            return 0


def _titulo_de_url(u):
    slug = urllib.parse.urlparse(u).path.rstrip("/").rsplit("/", 1)[-1]
    slug = re.sub(r"\.(html?|php)$", "", slug)
    slug = re.sub(r"[-_]\d{4,}$", "", slug)
    t = re.sub(r"[-_]+", " ", slug).strip()
    return t[:1].upper() + t[1:] if len(t) > 15 and " " in t else ""


def _tag(e):
    return e.tag.rsplit("}", 1)[-1]


def _items_feed(x):
    """Notas (título, enlace, fecha) de un texto RSS/Atom; vacío si no lo es."""
    if "<item" not in x and "<entry" not in x:
        return []
    out = []
    root = ET.fromstring(x.encode("utf-8", "replace"))
    for it in root.iter():
        if _tag(it) in ("item", "entry"):
            d = {_tag(c): (c.text or "") for c in it}
            link = d.get("link") or next((c.get("href") for c in it if _tag(c) == "link" and c.get("href")), "")
            out.append((d.get("title", "").strip(), link, _ts(d.get("pubDate") or d.get("published") or d.get("updated") or d.get("date"))))
    return out


_RE_ENLACE_FEED = re.compile(r"""<(?:link|a)\b[^>]*?href=["']([^"']+)["'][^>]*>""", re.I)


def _feeds_en_pagina(html, url_pagina, maximo=6):
    """Direcciones de feeds que declara una página: <link rel=alternate type=application/rss+xml> y enlaces cuyo destino dice feed, rss o .xml."""
    vistos, out = set(), []
    base_host = urllib.parse.urlparse(url_pagina).netloc.replace("www.", "")
    for m in _RE_ENLACE_FEED.finditer(html or ""):
        etiqueta = m.group(0).lower()
        h = m.group(1).strip()
        if not (("application/rss" in etiqueta or "application/atom" in etiqueta) or re.search(r"(?:/feed|rss|\.xml)(?:[/?#]|$)", h.lower())):
            continue
        u = urllib.parse.urljoin(url_pagina, h).split("#")[0]
        if urllib.parse.urlparse(u).netloc.replace("www.", "") != base_host or u in vistos or u.rstrip("/") == url_pagina.rstrip("/"):
            continue
        vistos.add(u); out.append(u)
    return out[:maximo]


PAGINAS_DE_FEEDS = {"https://abi.bo": ["/rss-abi/"]}      # páginas que enumeran los feeds de un portal (la dirección la indicó el usuario)


def _rss(base):
    for p in ("/rss/listado/", "/feed", "/feed/", "/rss", "/rss.xml", "/feed.xml", "/?feed=rss2", "/index.php/feed", "/rss/portada", "/feeds/posts/default"):
        try:
            out = _items_feed(_get(base + p))
            if out:
                return out, "rss " + p
        except Exception:
            continue
    # autodescubrimiento: la portada (y las páginas de feeds conocidas) declaran dónde está su RSS
    for pag in ["/"] + PAGINAS_DE_FEEDS.get(base.rstrip("/"), []):
        try:
            for u in _feeds_en_pagina(_get(base + pag), base + pag):
                try:
                    out = _items_feed(_get(u))
                except Exception:
                    continue
                if out:
                    return out, "rss descubierto " + u.replace(base, "")[:40]
        except Exception:
            continue
    return [], ""


def _wp(base):
    try:
        j = json.loads(_get(base + "/wp-json/wp/v2/posts?per_page=50&_fields=date_gmt,link,title"))
        out = [(re.sub(r"<[^>]+>", "", (p.get("title") or {}).get("rendered", "")).replace("&#8220;", '"').replace("&#8221;", '"').replace("&#8211;", "-").replace("&#038;", "&").strip(), p.get("link", ""), _ts(p.get("date_gmt"))) for p in j]
        return out, "api wordpress" if out else ""
    except Exception:
        return [], ""


def _sitemap(base):
    cands = []
    try:
        for l in _get(base + "/robots.txt", 15, 60000).splitlines():
            if l.lower().startswith("sitemap:"):
                cands.append(l.split(":", 1)[1].strip())
    except Exception:
        pass
    cands += [base + p for p in ("/sitemap_news.xml", "/news-sitemap.xml", "/sitemap-news.xml", "/sitemap.xml", "/sitemap_index.xml", "/wp-sitemap.xml")]
    vistos, cola, out, nn = set(), list(dict.fromkeys(cands))[:10], [], 0
    while cola and nn < 8:
        u = cola.pop(0)
        if u in vistos:
            continue
        vistos.add(u); nn += 1
        try:
            x = _get(u, 25)
            root = ET.fromstring(x.encode("utf-8", "replace"))
        except Exception:
            continue
        if _tag(root) == "sitemapindex":
            hijos = [(c.findtext("{*}lastmod") or "", c.findtext("{*}loc") or "") for c in root.iter() if _tag(c) == "sitemap"]
            hijos.sort(reverse=True)
            noticia = [h for h in hijos if re.search(r"news|noticia|post|article|nota", h[1], re.I)]
            cola = [h[1] for h in (noticia or hijos)[:3]] + cola
            continue
        for e in root.iter():
            if _tag(e) != "url":
                continue
            loc = e.findtext("{*}loc") or ""
            tit = next((c.text or "" for c in e.iter() if _tag(c) == "title"), "")
            fecha = next((c.text or "" for c in e.iter() if _tag(c) in ("publication_date",)), "")
            if not fecha:
                fecha = e.findtext("{*}lastmod") or ""           # sirve para descartar lo viejo, no para fechar
                if loc:
                    _SIN_PUBLICACION.add(loc)
            out.append((tit.strip() or _titulo_de_url(loc), loc, _ts(fecha)))
        if out:
            out.sort(key=lambda r: -r[2])
            return out[:400], "sitemap " + u.replace(base, "")
    return [], ""


def _portada(base):
    out = []
    for p in ("/", "/noticias", "/prensa"):
        try:
            x = _get(base + p)
        except Exception:
            continue
        for m in re.finditer(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', x, re.S | re.I):
            h, t = m.group(1), re.sub(r"<[^>]+>|\s+", " ", m.group(2)).strip()
            if len(t) >= 35 and " " in t:
                out.append((t, urllib.parse.urljoin(base + p, h), 0))
        if len(out) >= 20:
            break
    return out[:200], "portada" if out else ""



def _bing(base):
    """Bing Noticias (RSS público) filtrado al dominio del portal: respaldo cuando el portal bloquea la lectura directa."""
    dom = urllib.parse.urlparse(base).netloc.replace("www.", "")
    q = urllib.parse.quote(f"site:{dom}")
    try:
        x = _get(f"https://www.bing.com/news/search?q={q}&format=rss&setlang=es-BO&cc=BO")
        root = ET.fromstring(x.encode("utf-8", "replace"))
        out = []
        for it in root.iter("item"):
            link = it.findtext("link") or ""
            m = re.search(r"[?&]url=([^&]+)", link)
            if m:
                link = urllib.parse.unquote(m.group(1))
            out.append(((it.findtext("title") or "").strip(), link, _ts(it.findtext("pubDate"))))
        return out, "bing noticias" if out else ""
    except Exception:
        return [], ""


# ---------------------------------------------------------------- redes públicas y videos (solo lo que es público y sin clave)
RX_RED = {
    "youtube": re.compile(r'https?://(?:www\.)?youtube\.com/((?:channel/UC[\w-]{22})|(?:@[\w.\-]+)|(?:c/[\w\-]+)|(?:user/[\w\-]+))', re.I),
    "telegram": re.compile(r'https?://(?:t\.me|telegram\.me)/(?:s/)?([A-Za-z][\w]{4,})', re.I),
    "facebook": re.compile(r'https?://(?:www\.)?facebook\.com/([\w.\-]{3,})', re.I),
    "x": re.compile(r'https?://(?:www\.)?(?:x|twitter)\.com/([\w]{2,})', re.I),
    "tiktok": re.compile(r'https?://(?:www\.)?tiktok\.com/(@[\w.\-]+)', re.I),
    "instagram": re.compile(r'https?://(?:www\.)?instagram\.com/([\w.\-]{3,})', re.I),
}
_IGN = {"share", "sharer", "intent", "home", "login", "tr", "plugins", "dialog", "watch", "playlist", "embed", "joinchat", "addstickers", "i", "hashtag"}


def descubrir_redes(base):
    """Las cuentas OFICIALES de cada medio se leen de su propio portal (no se adivinan)."""
    try:
        x = _get(base + "/", 12)
    except Exception:
        return {}
    r = {}
    for k, rx in RX_RED.items():
        for m in rx.finditer(x):
            v = m.group(1)
            if v.lower() in _IGN or v.lower().startswith(("sharer", "share")):
                continue
            r.setdefault(k, v)
            break
    return r


def _youtube_canal(ref):
    if ref.startswith("channel/"):
        cid = ref.split("/", 1)[1]
    else:
        x = _get("https://www.youtube.com/" + ref, 12)
        m = re.search(r'"(?:channelId|externalId)":"(UC[\w-]{22})"', x) or re.search(r'channel_id=(UC[\w-]{22})', x)
        if not m:
            return []
        cid = m.group(1)
    x = _get("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid)
    root = ET.fromstring(x.encode("utf-8", "replace"))
    out = []
    for e in root.iter():
        if _tag(e) == "entry":
            d = {}
            for c in e.iter():
                d.setdefault(_tag(c), c.text or "")
            link = next((c.get("href") for c in e if _tag(c) == "link"), "")
            out.append((d.get("title", "").strip(), link, _ts(d.get("published")), (d.get("description") or "")[:400]))
    return out


def _telegram_canal(nombre):
    x = _get("https://t.me/s/" + nombre, 12)
    out = []
    for blk in x.split("tgme_widget_message_wrap")[1:]:
        t = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', blk, re.S)
        d = re.search(r'<a class="tgme_widget_message_date" href="([^"]+)"[^>]*><time[^>]*datetime="([^"]+)"', blk)
        if t and d:
            txt = re.sub(r"<[^>]+>", " ", t.group(1)); txt = re.sub(r"\s+", " ", txt.replace("&quot;", '"').replace("&amp;", "&")).strip()
            out.append((txt[:200], d.group(1), _ts(d.group(2)), txt[:600]))
    return out


def captar_redes(nombre, base, horas):
    """Devuelve (nombre, notas, redes_descubiertas, estado por red)."""
    _DL.fin = time.time() + 60
    redes = descubrir_redes(base)
    notas, est = [], {}
    for k, v in redes.items():
        if k not in ("youtube", "telegram"):
            est[k] = "cuenta encontrada (" + v + "); sin lectura pública sin inicio de sesión"
            continue
        try:
            L = _youtube_canal(v) if k == "youtube" else _telegram_canal(v)
            lim = int(time.time() * 1000) - horas * 3600000
            L = [r for r in L if r[2] == 0 or r[2] >= lim]
            notas += [(t, l, ts, d, k) for t, l, ts, d in L]
            est[k] = f"{len(L)} publicaciones leídas ({v})"
        except Exception as e:
            est[k] = "falló: " + type(e).__name__ + " " + str(e)[:60]
    return nombre, notas, redes, est


def _noticia(t):
    """False si el texto es de menú, dirección, clima, botón «en vivo» o cartelera (no un titular)."""
    try:
        import depurar
        return not depurar.titular_basura(t)
    except Exception:
        return True


def captar_portal(nombre, base, horas, tope=90):
    """Combina TODOS los métodos que respondan (un RSS trae solo ~10 notas; el sitemap y Bing traen más) y quita repetidas."""
    t0 = time.time()
    _DL.fin = t0 + tope
    lim = int(time.time() * 1000) - horas * 3600000
    todas, usados, vistos, errores = [], [], set(), []
    for fn in (_rss, _wp, _sitemap, _bing, _portada):
        try:
            L, met = fn(base)
        except Exception as e:
            L, met = [], ""
            errores.append(type(e).__name__)
        L = [r for r in L if r[1] and r[0] and _noticia(r[0]) and (r[2] == 0 or r[2] >= lim)]
        if L:
            usados.append(met)
            for r in L:
                k = r[1].split("?")[0]
                if k not in vistos:
                    vistos.add(k); todas.append(r)
                    if fn is _bing or (fn is _sitemap and r[1] in _SIN_PUBLICACION):
                        SOLO_INDICIO.add(r[1])
        if len(todas) >= 150 and fn is not _portada:
            break
    if todas:
        return nombre, todas, " + ".join(usados), round(time.time() - t0, 1), ""
    try:
        _DL.fin = time.time() + 15
        r = urllib.request.urlopen(urllib.request.Request(base + "/", headers=UA), timeout=10)
        det = f"responde HTTP {r.status} pero sin notas legibles (página cargada con JavaScript)"
    except Exception as e:
        det = "el portal rechaza la lectura: " + type(e).__name__ + " " + str(e)[:50]
    return nombre, [], "", round(time.time() - t0, 1), det



def _navegador(portales, horas, tope_s=150):
    """Último recurso para portales que cargan sus notas con JavaScript: abre el portal en un navegador real (Chromium sin pantalla)."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        return {}, "navegador no instalado (" + type(e).__name__ + ")"
    out, t0 = {}, time.time()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"])
            ctx = b.new_context(user_agent=UA["User-Agent"], locale="es-BO")
            for nombre, base in portales:
                if time.time() - t0 > tope_s:
                    break
                L = []
                for ruta in ("/", "/noticias", "/prensa"):
                    try:
                        pg = ctx.new_page()
                        pg.goto(base + ruta, timeout=20000, wait_until="domcontentloaded")
                        try:
                            pg.wait_for_load_state("networkidle", timeout=8000)
                        except Exception:
                            pass
                        for t, h in pg.eval_on_selector_all("a", "els => els.map(e => [(e.innerText||e.getAttribute('aria-label')||e.title||'').trim(), e.href])"):
                            t = re.sub(r"\s+", " ", t)
                            if len(t) >= 35 and " " in t and h.startswith("http") and _noticia(t):
                                L.append((t, h, 0))
                        pg.close()
                    except Exception:
                        pass
                    if len(L) >= 20:
                        break
                if L:
                    out[nombre] = L[:200]
            b.close()
    except Exception as e:
        return out, "navegador falló: " + type(e).__name__ + " " + str(e)[:80]
    return out, f"navegador: {len(out)} portales con notas"



# ----------------------------------------------------------------------------------------------------------------------
# Selección por turnos, puerta de aprendizaje automático y captación completa
# ----------------------------------------------------------------------------------------------------------------------
TOPE_ROTACION = 40        # portales fuera del núcleo que se leen en cada ejecución (los menos recientes primero)
TOPE_TOTAL_S = int(os.environ.get("CAPTACION_TOPE_S", "300") or 300)        # presupuesto de tiempo de toda la captación (el ciclo rápido lo baja)
UMBRAL_MODELO = 0.5       # probabilidad mínima del modelo para rescatar una nota que las palabras clave no detectan
FALLOS_PAUSA = 4          # tras tantos fallos seguidos, el portal se reintenta una vez al día (no se retira: puede volver)


GENERICAS = {"radio", "canal", "noticias", "bolivia", "boliviana", "gobierno", "gob", "autonomo", "municipal", "sedes", "gam", "gamea", "digital", "prensa", "agencia", "servicio", "nacional", "red", "tv", "tvu"}
MALOS = ("facebook.", "twitter.", "x.com", "instagram.", "youtube.", "tiktok.", "wikipedia.", "linkedin.", "bing.", "google.", "tripadvisor.", "wikimedia.", "t.me", "telegram.", "radiosaovivo", "tunein", "radio.garden", "zeno.fm", "onlineradiobox", "mytuner", "emisoras.", "streema")
CATEGORIAS_DESCUBRIBLES = {"prensa", "television", "radio", "agencia", "oficial", "gobernacion"}


def _sin_tilde(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def candidatos_dominio(nombre, items):
    """De los resultados de una búsqueda (lista de enlaces) devuelve los sitios que parecen ser el del portal: el dominio debe contener TODAS las palabras distintivas del nombre
    (las genéricas —radio, canal, gob…— no cuentan) y no ser red social, directorio de radios ni enciclopedia."""
    toks = [w for w in re.findall(r"[a-z0-9]+", _sin_tilde(nombre)) if w not in GENERICAS and len(w) >= 3]
    out = []
    for u in items:
        p = urllib.parse.urlparse(u)
        dom = p.netloc.lower().replace("www.", "")
        if not dom or any(m in dom for m in MALOS):
            continue
        compacto = re.sub(r"[^a-z0-9]", "", dom.split(":")[0])
        if toks and all(t in compacto for t in toks):
            o = f"{p.scheme or 'https'}://{p.netloc}"
            if o not in out:
                out.append(o)
    return out[:2]


def _buscar_enlaces(consulta):
    """Bing (RSS público de resultados web, país Bolivia): lista de enlaces."""
    x = _get("https://www.bing.com/search?q=" + urllib.parse.quote(consulta) + "&format=rss&setlang=es-BO&cc=BO")
    root = ET.fromstring(x.encode("utf-8", "replace"))
    return [(it.findtext("link") or "").strip() for it in root.iter("item")]


def descubrir_dominio(nombre, horas=72, buscar=None, leer=None):
    """Busca el sitio real de un portal cuyo dominio registrado no existe y lo da por bueno SOLO si la lectura posterior trae al menos 3 notas.
    Devuelve (url, notas) o (None, [])."""
    buscar = buscar or _buscar_enlaces
    leer = leer or (lambda n, u, h: captar_portal(n, u, h, tope=25))      # verificación corta: el descubrimiento no puede comerse el tiempo de la corrida
    try:
        cands = candidatos_dominio(nombre, buscar(f"{nombre} Bolivia sitio oficial"))
    except Exception:
        return None, []
    for u in cands:
        try:
            _, L, met, seg, err = leer(nombre, u, horas)
        except Exception:
            continue
        if len(L) >= 3:
            return u, L
    return None, []


MIN_NOTAS_BOLIVIA = 3         # un medio nuevo solo se suma si al menos 3 de las notas leídas hablan de Bolivia...
MIN_PARTE_BOLIVIA = 0.25      # ...y son al menos la cuarta parte de las que se pudieron leer (un medio extranjero que cita a Bolivia de vez en cuando no pasa)


def es_boliviano(L, geo):
    """¿Las notas de este sitio hablan de Bolivia? Cuenta las que nombran a Bolivia o a un municipio o departamento del país.
    Sin lista de lugares (geo) no se puede comprobar y la respuesta es no: el sistema no suma un sitio que no sabe verificar."""
    if not L or geo is None:
        return False
    import busqueda                                                   # igual que en captar(): se importa aquí; un error de importación debe verse, no esconderse
    n = 0
    for r in L:
        t = r[0] or ""
        if re.search(r"\bbolivi", t, re.I):
            n += 1
            continue
        try:
            if busqueda.ubicar_por_nombre(geo, t)[0] is not None:
                n += 1
        except Exception:                                             # una nota que no se pueda ubicar no tumba la verificación: simplemente no cuenta
            continue
    return n >= MIN_NOTAS_BOLIVIA and n / len(L) >= MIN_PARTE_BOLIVIA


def _descubiertos(docs):
    try:
        with open(os.path.join(docs, "portales_descubiertos.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"urls": {}, "intentos": {}}


def _estado_previo(docs):
    try:
        return json.load(open(os.path.join(docs, "captacion_estado.json"), encoding="utf-8")).get("portales") or {}
    except Exception:
        return {}


def _vigente(p, url_actual):
    """Si la dirección del portal cambió desde la última lectura (alguien la corrigió), el historial de fallos de la dirección vieja no cuenta."""
    p = p or {}
    if p.get("url") and url_actual and p["url"].rstrip("/") != url_actual.rstrip("/"):
        return {}
    return p


EXPLORACION_MS = 12 * 3_600_000      # ningún portal queda sin leerse más de 12 horas, valga lo que valga
DECAIMIENTO = 0.995                  # memoria del rendimiento de cada portal: unas 200 lecturas (días), no toda la historia


def seleccionar(previo, ahora_ms, portales=None, nucleo=None, tope=TOPE_ROTACION, valor=None):
    """Qué portales se leen en esta ejecución: el núcleo siempre; del resto, los nunca leídos y luego los que más urgen.
    Urgencia = tiempo desde la última lectura × valor del portal (aprendizaje.valor_portales: 0,25–2; sin datos vale 1 y queda la rotación de siempre,
    los menos recientes primero). Un portal con más de 12 horas sin leerse pasa siempre adelante: lo aprendido reordena, no deja a nadie fuera.
    Un portal con FALLOS_PAUSA fallos seguidos se reintenta solo si pasó un día. Devuelve la lista de nombres."""
    portales = PORTALES if portales is None else portales
    nucleo = NUCLEO if nucleo is None else nucleo
    sel = [n for n in portales if n in nucleo]
    resto = []
    for n in portales:
        if n in nucleo:
            continue
        p = _vigente(previo.get(n), portales.get(n))
        if (p.get("fallos") or 0) >= FALLOS_PAUSA and ahora_ms - (p.get("ultima") or 0) < 86400000:
            continue
        edad = ahora_ms - (p.get("ultima") or 0)
        urg = edad * (valor or {}).get(n, 1.0)
        resto.append((-(1e18 + edad) if edad >= EXPLORACION_MS else -urg, n))
    resto.sort()
    return sel + [n for _, n in resto[:tope]]


_MODELO = {}


def _modelo():
    """Clasificador entrenado con las definiciones por tipo y los ejemplos revisados (taxonomía, gold, correcciones). None si no hay scikit-learn."""
    if "m" not in _MODELO:
        try:
            import clasificador as C
            m = C.Clasificador().entrenar([])
            _MODELO["m"] = m; _MODELO["n"] = m.n.get("tipo", 0)
        except Exception as e:
            _MODELO["m"] = None; _MODELO["err"] = type(e).__name__ + " " + str(e)[:80]
    return _MODELO["m"]


def puerta(textos, titulos, modelo=None, umbral=UMBRAL_MODELO):
    """Decide qué notas pasan a los módulos. Pasa si las palabras clave (PELIGRO) la detectan O el modelo cree que es un peligro
    (tipo distinto de «ninguno» con probabilidad ≥ umbral). Devuelve [(pasa, vía, tipo_modelo)], vía = «regla» | «modelo» | ""."""
    out = [None] * len(textos)
    dudosas = []
    for i, t in enumerate(textos):
        if PELIGRO.search(t):
            out[i] = (True, "regla", "")
        else:
            dudosas.append(i)
    if dudosas and modelo is not None:
        try:
            import clasificador as C
            pr = modelo.predecir([C.limpia_titulo(titulos[i]) for i in dudosas])
            for i, p in zip(dudosas, pr):
                ok = p["tipo"] != "ninguno" and p["p_tipo"] >= umbral
                out[i] = (ok, "modelo" if ok else "", p["tipo"] if ok else "")
        except Exception:
            pass
    return [o or (False, "", "") for o in out]


def captar(docs, geo=None, horas=72, log=print, portales=None):
    import busqueda
    import informe_hecho as ih
    t_ini = time.time()
    fin_global = t_ini + TOPE_TOTAL_S
    ahora = int(t_ini * 1000)
    allp = dict(PORTALES if portales is None else portales)
    desc = _descubiertos(docs)
    for n_, u_ in (desc.get("urls") or {}).items():          # dominios que el sistema ya encontró y verificó
        if n_ in allp:
            allp[n_] = u_
    for n_, u_ in (desc.get("nuevos") or {}).items():        # medios que el aprendizaje encontró en las notas, verificó y ya se siguen
        allp.setdefault(n_, u_)
    previo = _estado_previo(docs)
    try:
        import aprendizaje
        valor = aprendizaje.valor_portales(docs, previo, list(allp))
    except Exception:
        valor = None
    sel = seleccionar(previo, ahora, allp, valor=valor)
    P = {n: allp[n] for n in sel}
    estado, eventos, vistos = {}, [], set()

    def _leer(kv):
        if time.time() > fin_global:
            return kv[0], [], "", 0.0, "omitido: se agotó el presupuesto de tiempo de la ejecución"
        return captar_portal(kv[0], kv[1], horas)

    with ThreadPoolExecutor(max_workers=12) as ex:
        res = list(ex.map(_leer, P.items()))
    pobres = [(r[0], P[r[0]]) for r in res if len(r[1]) < 8 and not r[4].startswith("omitido")]
    if pobres and time.time() < fin_global - 60:
        try:
            nv, msg_nav = _navegador(pobres, horas, tope_s=min(150, max(30, int(fin_global - time.time() - 30))))
        except Exception as e:
            nv, msg_nav = {}, "navegador falló: " + type(e).__name__
        log("  · " + msg_nav)
        res = [(n, (nv[n] if n in nv else L), (m + " + navegador" if n in nv else m) if (n in nv or m) else m, s, ("" if n in nv else er)) for n, L, m, s, er in res]
        res = [(n, L, (m.strip(" +") or ("navegador" if L else "")), s, er) for n, L, m, s, er in res]

    def _red(kv):
        if time.time() > fin_global:
            return kv[0], [], {}, {}
        return captar_redes(kv[0], kv[1], horas)

    with ThreadPoolExecutor(max_workers=12) as ex:
        rr = list(ex.map(_red, P.items()))

    # portales cuyo dominio registrado no existe: el sistema busca el sitio real y lo verifica (máx. 3 por ejecución, cada portal una vez por semana)
    nuevos_dom = 0
    if time.time() < fin_global - 45:
        cola = []
        for nombre, L, met, seg, err in res:
            p = previo.get(nombre) or {}
            if (not L and ("Errno -2" in err or "Errno -3" in err or "Name or service" in err or "CERTIFICAT" in err) and CATEGORIA.get(nombre, "prensa") in CATEGORIAS_DESCUBRIBLES
                    and ahora - (desc.get("intentos") or {}).get(nombre, 0) > 7 * 86400000):
                cola.append(nombre)
        def _desc(n):
            return n, descubrir_dominio(n, horas)
        if cola:
            with ThreadPoolExecutor(max_workers=3) as ex:
                for n, (u, L) in ex.map(_desc, cola[:3]):
                    desc.setdefault("intentos", {})[n] = ahora
                    if u:
                        desc.setdefault("urls", {})[n] = u; allp[n] = u; nuevos_dom += 1
                        res = [(n, L, "descubierto: " + u, 0.0, "") if r[0] == n else r for r in res]
            try:
                json.dump(desc, open(os.path.join(docs, "portales_descubiertos.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            except Exception:
                pass
    # medios que aparecen en las notas y no están en el registro: el aprendizaje los propone, aquí se busca su sitio y se verifica con una lectura (máx. 2 por ejecución)
    nuevos_med = 0
    if time.time() < fin_global - 45:
        try:
            import aprendizaje
            pend = aprendizaje.por_descubrir(docs, ahora, tope=2)
        except Exception:
            pend = []
        if pend:
            def _desc2(kv):
                return kv, descubrir_dominio(kv[1], horas)
            with ThreadPoolExecutor(max_workers=2) as ex:
                for (clave, nombre), (u, L) in ex.map(_desc2, pend):
                    i = desc.setdefault("nuevos_intentos", {}).setdefault(clave, {"t": 0, "n": 0})
                    i["t"] = ahora
                    if u and es_boliviano(L, geo):
                        desc.setdefault("nuevos", {})[nombre] = u; allp[nombre] = u; nuevos_med += 1
                        res.append((nombre, L, "descubierto: " + u, 0.0, ""))
                        i.pop("motivo", None)
                    else:
                        i["n"] = (i.get("n") or 0) + 1
                        i["motivo"] = "sus notas no son de Bolivia" if u else "sin sitio verificado"
            try:
                json.dump(desc, open(os.path.join(docs, "portales_descubiertos.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            except Exception:
                pass
    # candidatos: primero las publicaciones de redes (llevan detalle), luego las notas de los portales
    cand, leidas_por = [], {}
    for nombre, L, redes, est in rr:
        for tit, link, ts, det, red in L:
            cand.append({"portal": nombre, "tit": tit, "det": det, "link": link, "ts": ts, "via": red, "txt": tit + " " + det})
    for nombre, L, met, seg, err in res:
        leidas_por[nombre] = len(L)
        for tit, link, ts in L:
            if not fecha_nota.es_articulo(link):   # portada del sitio, etiqueta, categoría, autor…: listan notas, no son una
                continue
            cand.append({"portal": nombre, "tit": tit, "det": "", "link": link, "ts": ts, "via": "", "txt": tit})
    modelo = _modelo()
    pg = puerta([c["txt"] for c in cand], [c["tit"] for c in cand], modelo)
    # Fecha real de cada nota: una nota sin fecha en el feed NO se sella con la hora de lectura (notas viejas que siguen enlazadas en una
    # portada reaparecían cada ciclo como «de hoy»). Se toma de su dirección o de su página; si no se logra, espera al siguiente ciclo.
    registro = fecha_nota.Registro(docs, ahora)
    aprobadas = [c for c, (pasa, _v, _t) in zip(cand, pg) if pasa]
    estrictas = set()
    for c in aprobadas:                                    # la fecha de la dirección corrige a un feed que da la de edición
        if c["link"] in SOLO_INDICIO and not fecha_nota.en_url(c["link"]):
            c["ts"] = 0; estrictas.add(c["link"])          # se comprueba en la página
        tu = fecha_nota.en_url(c["link"])
        if tu and (not c["ts"] or c["ts"] - tu > fecha_nota.MARGEN_URL_H * 3600000):
            c["ts"] = min(tu, ahora)
    # La lectura de fechas tiene su PROPIO tiempo (45 s): si dependiera del presupuesto de la captación, que los portales suelen agotar,
    # no se leería ninguna página y las notas sin fecha esperarían para siempre (así ocurrió en el primer ciclo en producción).
    fechas = fecha_nota.resolver_lote([c["link"] for c in aprobadas if not c["ts"]], registro, leer=_leer_pagina, tope=TOPE_FECHAS,
                                      hasta=time.time() + 45, hilos=8, estrictas=estrictas)
    registro.guardar()
    sin_fecha = viejas = 0
    n_regla = n_modelo = 0
    nuevas, rescat = {}, {}
    for c, (pasa, via_f, tipo_m) in zip(cand, pg):
        if not pasa:
            continue
        k = c["link"].split("?")[0]
        if k in vistos:
            continue
        vistos.add(k)
        ts = c["ts"] or fechas.get(c["link"])
        if not ts:
            sin_fecha += 1                                 # fecha aún no comprobable: se reintenta en el próximo ciclo
            continue
        if ts < ahora - horas * 3600000:
            viejas += 1                                    # nota vieja que sigue enlazada en la portada: no es de hoy
            continue
        tit, det, link = c["tit"], c["det"], c["link"]
        fa, he = ih.cifras(tit + ". " + det if det and len(det) <= 280 else tit)   # un detalle largo suele mezclar titulares ajenos
        nivel = 3 if (fa >= 10 or he >= 30) else 2 if (fa >= 3 or he >= 10) else 1
        lat = lon = None; lugar, metodo = "", "sin ubicar"
        if geo:
            lat, lon, lugar, metodo = busqueda.ubicar_nota(geo, tit, det)
        tipo = busqueda.tipo_por_texto(tit + " " + det)
        if tipo == "otra" and tipo_m:
            tipo = tipo_m                      # las palabras clave no lo ven; el modelo sí (lo confirma después el clasificador del motor)
        e = {"id": "noticia:vivo:" + hashlib.md5(link.encode()).hexdigest()[:12], "ts": ts, "fuente": c["portal"], "tipo": tipo,
             "nivel": nivel, "titulo": tit, "detalle": det, "url": link, "fall": fa, "her": he, "lat": lat, "lon": lon, "lugar": lugar, "metodo": metodo,
             "canal": CATEGORIA.get(c["portal"], ""), "filtro": via_f}
        if c["via"]:
            e["via"] = c["via"]
        eventos.append(e)
        nuevas[c["portal"]] = nuevas.get(c["portal"], 0) + 1
        if via_f == "modelo":
            rescat[c["portal"]] = rescat.get(c["portal"], 0) + 1; n_modelo += 1
        else:
            n_regla += 1
    for nombre, L, met, seg, err in res:
        p = _vigente(previo.get(nombre), allp.get(nombre))
        omitido = err.startswith("omitido")
        ok = bool(L)
        estado[nombre] = {"categoria": CATEGORIA.get(nombre, "prensa"), "url": allp.get(nombre, ""), "metodo": met or "ninguno", "leidas": len(L), "con_peligro": nuevas.get(nombre, 0),
                          "por_modelo": rescat.get(nombre, 0), "segundos": seg, "error": err,
                          "ultima": p.get("ultima", 0) if omitido else ahora, "ultima_ok": ahora if ok else p.get("ultima_ok", 0),
                          "fallos": p.get("fallos", 0) if omitido else (0 if ok else (p.get("fallos") or 0) + 1),
                          "lec": p.get("lec", 0) if omitido else round((p.get("lec") or 0) * DECAIMIENTO + 1, 3),                      # lecturas y notas relevantes con memoria que decae:
                          "pel": p.get("pel", 0) if omitido else round((p.get("pel") or 0) * DECAIMIENTO + nuevas.get(nombre, 0), 3)}   # base de la lectura adaptativa
    for nombre, p in previo.items():                     # los portales que no tocaron turno conservan su última lectura
        if nombre in allp and nombre not in estado:
            estado[nombre] = dict(p, categoria=CATEGORIA.get(nombre, p.get("categoria", "prensa")), en_turno=False)
    redes_estado = {}
    try:
        redes_estado = json.load(open(os.path.join(docs, "captacion_estado.json"), encoding="utf-8")).get("redes") or {}
    except Exception:
        pass
    for nombre, L, redes, est in rr:
        if redes or est:
            redes_estado[nombre] = {"cuentas": redes, "lectura": est}
    seg_total = round(time.time() - t_ini, 1)
    ejec = {"portales_en_turno": len(P), "portales_registrados": len(allp), "notas_leidas": sum(leidas_por.values()), "publicaciones_redes": sum(len(r[1]) for r in rr),
            "pasan_por_palabras": n_regla, "rescatadas_por_modelo": n_modelo, "sin_fecha_comprobable": sin_fecha, "viejas_descartadas": viejas, "dominios_descubiertos": nuevos_dom, "dominios_descubiertos_total": len(desc.get("urls") or {}), "medios_descubiertos": nuevos_med, "medios_descubiertos_total": len(desc.get("nuevos") or {}), "umbral_modelo": UMBRAL_MODELO,
            "modelo": ("entrenado con %d ejemplos" % _MODELO.get("n", 0)) if modelo is not None else ("sin modelo: " + _MODELO.get("err", "no disponible")), "segundos": seg_total}
    try:
        json.dump({"generado": ahora, "ejecucion": ejec, "portales": estado, "redes": redes_estado}, open(os.path.join(docs, "captacion_estado.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    except Exception:
        pass
    ok = sum(1 for v in estado.values() if v.get("metodo") not in (None, "ninguno"))
    return eventos, (f"{len(eventos)} notas de peligros ({n_regla} por palabras clave, {n_modelo} rescatadas por el modelo; {viejas} viejas descartadas, {sin_fecha} esperan fecha) · {len(P)} portales leídos en esta ejecución "
                     f"({ok}/{len(estado)} con lectura vigente) de {len(allp)} registrados · {seg_total}s")


def evaluar_puerta(k=5, semilla=7):
    """Qué tanto mejora la puerta (palabras clave O modelo) sobre las palabras clave solas, medido con validación cruzada sobre los titulares revisados:
    sensibilidad = proporción de peligros reales que pasan; falsos positivos = proporción de no-peligros que pasan. Los «no peligro» del conjunto revisado son casos difíciles
    (titulares cercanos a un peligro), por eso los falsos positivos de esta medida son más altos que en el flujo real de noticias."""
    import random
    import clasificador as C
    rev = C.cargar_gold() + C.cargar_correcciones()
    if len(rev) < 50:
        return {}
    idx = list(range(len(rev))); random.Random(semilla).shuffle(idx)
    pos = neg = rp = rg = fp = fg = 0
    for f in range(k):
        prueba = [rev[i] for i in idx[f::k]]
        m = C.Clasificador().entrenar([], excluir={C.norm(r["titulo"]) for r in prueba})
        g = puerta([r["titulo"] for r in prueba], [r["titulo"] for r in prueba], m)
        for r, (ok, _, _) in zip(prueba, g):
            kw = bool(PELIGRO.search(r["titulo"]))
            if r["tipo"] != "ninguno":
                pos += 1; rp += kw; rg += ok
            else:
                neg += 1; fp += kw; fg += ok
    return {"n_revisados": len(rev), "umbral": UMBRAL_MODELO, "sensibilidad_palabras": round(rp / pos, 3), "sensibilidad_puerta": round(rg / pos, 3),
            "falsos_positivos_palabras": round(fp / neg, 3), "falsos_positivos_puerta": round(fg / neg, 3), "peligros": pos, "no_peligros": neg,
            "nota": "Validación cruzada de 5 vueltas con titulares etiquetados por Claude (no validados por el CCES)."}
