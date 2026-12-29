# -*- coding: utf-8 -*-
"""Fecha real de una nota de prensa.

Regla única del sistema: una nota cuyo feed no trae fecha NO se sella con la hora en que se leyó. Eso hacía que notas viejas que siguen
enlazadas en una portada («lo más leído», secciones) reaparecieran en cada ciclo como si fueran de hoy (la muerte de un artista ocurrida
semanas antes figuraba como «hoy»).

Orden para fijar la fecha:
  1. la que trae el feed (si la trae; lo decide quien llama);
  2. la escrita en la dirección de la nota  (…/20261129/…, …/2026/11/29/…);
  3. la ya resuelta antes (docs/fechas_notas.json);
  4. la publicada dentro de la página (meta article:published_time, JSON-LD datePublished, <time datetime>);
  5. la primera vez que el sistema vio la nota (nunca la hora de cada lectura).
Si no se logra fijar, la nota NO se incorpora en ese ciclo: es preferible esperar a inventar una fecha.
Archivo: docs/fechas_notas.json  {clave de la dirección: [fecha_ms, vía, primera_vez_ms, intentos]}  (vía: p = leída en la página, v = primera vez vista, ? = pendiente)."""
import re, os, json, time, hashlib, datetime
from concurrent.futures import ThreadPoolExecutor

LP = datetime.timezone(datetime.timedelta(hours=-4))
HORA, DIA = 3600000, 86400000
ARCHIVO = "fechas_notas.json"
RETENER_DIAS = 60            # lo resuelto se conserva dos meses (más que la ventana de captación)
TOPE_INTENTOS = 3            # lecturas fallidas de la página antes de quedarse con «primera vez vista»
MARGEN_URL_H = 36            # una nota se considera rejuvenecida si su fecha supera en más de 36 h a la de su dirección
MIN_MS = 1420070400000       # 2015-01-01: antes de eso la fecha no es creíble

_RX_BARRAS = re.compile(r"(?<!\d)(20[2-3]\d)[/\-](0?[1-9]|1[0-2])[/\-](0?[1-9]|[12]\d|3[01])(?!\d)")
_RX_COMPACTA = re.compile(r"(?<!\d)(20[2-3]\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)")
_RX_META = re.compile(r"<meta\b[^>]*>", re.I)
_RX_JSONLD = re.compile(r'"datePublished"\s*:\s*"([^"]{8,40})"')
_RX_TIME = re.compile(r"<time\b[^>]*>", re.I)
_CLAVES_META = {"article:published_time", "og:article:published_time", "og:published_time", "datepublished", "pubdate", "publishdate", "publish-date",
                "publication_date", "date", "dc.date.issued", "dc.date", "dcterms.created", "dcterms.date", "parsely-pub-date", "sailthru.date", "article.published"}


def clave(url):
    """Identificador corto de una dirección (sin parámetros ni barra final)."""
    return hashlib.md5((url or "").split("?")[0].split("#")[0].rstrip("/").encode("utf-8")).hexdigest()[:12]


def _ms(a, m, d):
    try:
        return int(datetime.datetime(int(a), int(m), int(d), 12, tzinfo=LP).timestamp() * 1000)
    except ValueError:
        return 0


def en_url(url):
    """Mediodía (hora de La Paz) del día escrito en la dirección, o 0 si la dirección no lleva fecha."""
    u = (url or "").split("?")[0].split("#")[0]
    m = _RX_BARRAS.search(u) or _RX_COMPACTA.search(u)
    return _ms(*m.groups()) if m else 0


def _a_ms(s):
    s = (s or "").strip()
    if not s:
        return 0
    try:
        t = s.replace("Z", "+00:00")
        if re.match(r"\d{4}-\d{2}-\d{2} \d", t):
            t = t.replace(" ", "T", 1)
        t = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", t) if "T" in t else t       # +0000 → +00:00
        d = datetime.datetime.fromisoformat(t)
    except ValueError:
        try:
            import email.utils
            d = email.utils.parsedate_to_datetime(s)
        except Exception:
            return 0
    if d.tzinfo is None:
        d = d.replace(tzinfo=LP)                      # los portales bolivianos dan la hora local sin desfase
    return int(d.timestamp() * 1000)


def _valida(ts, ahora):
    """Fecha creíble: posterior a 2015 y no más de 12 h en el futuro (reloj del portal adelantado); si adelanta, se ajusta a «ahora»."""
    if not ts or ts < MIN_MS or ts > ahora + 12 * HORA:
        return 0
    return min(ts, ahora)


def _atributo(tag, nombre):
    m = re.search(r"\b" + nombre + r"\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", tag, re.I)
    return (m.group(1) if m.group(1) is not None else m.group(2)) if m else ""


def en_pagina(html, ahora=None):
    """Fecha de publicación declarada dentro de la página (cabecera), o 0. Usa solo marcas de PUBLICACIÓN, no de modificación."""
    ahora = ahora or int(time.time() * 1000)
    h = (html or "")[:250000]
    for tag in _RX_META.findall(h):
        nombre = (_atributo(tag, "property") or _atributo(tag, "name") or _atributo(tag, "itemprop")).lower()
        if nombre in _CLAVES_META:
            t = _valida(_a_ms(_atributo(tag, "content")), ahora)
            if t:
                return t
    for v in _RX_JSONLD.findall(h):
        t = _valida(_a_ms(v), ahora)
        if t:
            return t
    for tag in _RX_TIME.findall(h):
        if re.search(r"itemprop\s*=\s*[\"']datePublished|pubdate|class\s*=\s*[\"'][^\"']*(?:published|entry-date)", tag, re.I):
            t = _valida(_a_ms(_atributo(tag, "datetime")), ahora)
            if t:
                return t
    return 0


class Registro:
    """Fechas ya resueltas, guardadas en docs/fechas_notas.json para no volver a leer la misma página."""

    def __init__(self, docs=None, ahora=None):
        self.ahora = ahora or int(time.time() * 1000)
        self.ruta = os.path.join(docs, ARCHIVO) if docs else None
        self.f, self.cambio = {}, False
        if self.ruta and os.path.exists(self.ruta):
            try:
                self.f = json.load(open(self.ruta, encoding="utf-8")).get("fechas", {})
            except Exception:
                self.f = {}

    def get(self, url):
        return self.f.get(clave(url))

    def poner(self, url, ts, via, intentos=0):
        previo = self.get(url)
        self.f[clave(url)] = [ts, via, previo[2] if previo else self.ahora, intentos]
        self.cambio = True

    def fecha(self, url):
        """Fecha fijada para la dirección (leída en la página o primera vez vista), o 0 si sigue pendiente."""
        r = self.get(url)
        return r[0] if r and r[1] in ("p", "v") and r[0] else 0

    def guardar(self):
        if not self.cambio or not self.ruta:
            return
        lim = self.ahora - RETENER_DIAS * DIA
        vivas = {k: v for k, v in self.f.items() if v[2] >= lim}
        os.makedirs(os.path.dirname(self.ruta), exist_ok=True)
        with open(self.ruta, "w", encoding="utf-8") as fh:
            json.dump({"generado": self.ahora, "n": len(vivas), "fechas": vivas}, fh, ensure_ascii=False, separators=(",", ":"))
        self.cambio = False


def fecha_conocida(url, registro=None, ahora=None):
    """Fecha comprobable de una nota ya conocida: la de su dirección o la que el registro ya fijó. 0 si no hay."""
    ahora = ahora or int(time.time() * 1000)
    return _valida(en_url(url), ahora) or (registro.fecha(url) if registro else 0)


# Archivo de la web anterior de Noticias Fides (la dirección termina en número): notas de años atrás que los buscadores vuelven a fechar como recientes.
_RX_ARCHIVO = re.compile(r"noticiasfides\.com/[^?#]*-\d{5,6}/?(?:[?#]|$)", re.I)

_RX_LISTADO = re.compile(r"/(tags?|category|categor[ií]as?|etiquetas?|temas?|author|autor(?:es)?|page|secci[oó]n|secciones|search|buscar|busqueda)(/|$)", re.I)


def es_articulo(url):
    """False para la portada de un sitio y para las páginas de etiqueta, categoría, autor, paginación o búsqueda: listan notas, no son una nota.
    (Una etiqueta como «Municipio San Julián» o la portada de un centro de comunicaciones no es un hecho ocurrido «hoy».)
    Tampoco las notas del archivo antiguo de un medio (ver _RX_ARCHIVO)."""
    if _RX_ARCHIVO.search(url or ""):
        return False
    try:
        from urllib.parse import urlsplit
        u = urlsplit(url or "")
    except Exception:
        return True
    if (u.path or "/") == "/" and not u.query:
        return False
    return not _RX_LISTADO.search(u.path or "")


def corregir_ts(ts, url, registro=None, ahora=None):
    """Fecha de una nota ya guardada: si su dirección (o el registro) prueba que se publicó más de MARGEN_URL_H horas antes de lo
    guardado, vale esa; si no hay prueba, se deja como estaba."""
    f = fecha_conocida(url, registro, ahora)
    return f if f and (ts or 0) - f > MARGEN_URL_H * HORA else ts


def resolver_lote(urls, registro, leer=None, tope=25, hilos=6, hasta=None, estrictas=frozenset()):
    """{dirección: fecha_ms} de las direcciones cuya fecha se logró fijar. Las demás NO aparecen: no se sellan con «ahora»
    (se reintentan en el siguiente ciclo; tras TOPE_INTENTOS lecturas fallidas se queda con la primera vez que se vieron).
    `leer(url)` devuelve el HTML; `tope` limita cuántas páginas se leen por ciclo; `hasta` es el instante (time.time) límite.
    `estrictas`: direcciones cuya fecha solo vino de un buscador o de la fecha de modificación; sin fecha en la dirección o en la página no entran nunca."""
    ahora, out, pend = registro.ahora, {}, []
    for u in dict.fromkeys(urls):
        r = registro.get(u)
        if u in estrictas and r and r[1] == "x":
            continue                                   # ya se leyó: la página no dice cuándo se publicó
        t = _valida(en_url(u), ahora) or (registro.fecha(u) if u not in estrictas else (r[0] if r and r[1] == "p" else 0))
        if t:
            out[u] = t
        else:
            pend.append(u)
    if not pend or leer is None:
        return out

    def una(u):
        if hasta and time.time() > hasta:
            return u, 0, None                          # sin tiempo: ni se intenta ni cuenta como fallo
        try:
            return u, en_pagina(leer(u), ahora), True
        except Exception:
            return u, 0, False

    with ThreadPoolExecutor(hilos) as ex:
        res = list(ex.map(una, pend[:tope]))
    for u, t, leida in res:
        previo = registro.get(u)
        if leida is None:
            continue
        if t:
            registro.poner(u, t, "p"); out[u] = t
        elif u in estrictas:
            n = (previo[3] if previo else 0) + 1
            registro.poner(u, 0, "x" if leida or n >= TOPE_INTENTOS else "?", n)
        elif leida:                                    # la página no declara fecha: vale la primera vez que se la vio
            visto = previo[2] if previo else ahora
            registro.poner(u, visto, "v"); out[u] = visto
        else:                                          # no se pudo leer: se reintenta; al tercer fallo se queda con la primera vez vista
            n = (previo[3] if previo else 0) + 1
            if n >= TOPE_INTENTOS:
                visto = previo[2] if previo else ahora
                registro.poner(u, visto, "v", n); out[u] = visto
            else:
                registro.poner(u, 0, "?", n)
    return out
