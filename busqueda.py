# -*- coding: utf-8 -*-
"""Búsqueda en vivo de un hecho en Google Noticias (cuando el sistema no lo captó solo)
y ubicación por nombre de municipio/departamento usando los límites oficiales (geoBoundaries)."""
import re, math, time, hashlib, urllib.request, urllib.parse, email.utils, unicodedata
import xml.etree.ElementTree as ET

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def norm(t):
    t = "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


REGLAS_TIPO = [
    ("geológica", r"sismo|terremoto|temblor|derrumbe|deslizamiento|desprendimiento|volcan|socavon"),
    ("hidrológica", r"inundaci|desborde|riada|crecida|anegamiento|mazamorra|rebalse"),
    ("tecnológica", r"explosi|fuga de gas|derrame|colapso|explot"),
    ("biológica", r"brote|epidemia|dengue|sarampi|fiebre amarilla|rabia|intoxicad|intoxicaci|influenza|gripe aviar|aftosa|malaria|chikungunya|casos de"),
    ("meteorológica", r"lluvia|tormenta|granizo|granizada|viento|ventarr|helada|nevada|tornado|surazo|rayo|alerta naranja|alerta roja"),
    ("climatológica", r"sequia|ola de calor|el nino|la nina|incendio forestal|chaqueo|quema"),
    ("antropogénica", r"incendio|bloqueo|accidente|choque|vuelco|colisi|atropell|embarranc|despen|precipit|barranco|minibus|enfrentamiento|ahog|asesin|homicid|feminicid"),
]


def tipo_por_texto(t):
    n = norm(t)
    for nombre, rx in REGLAS_TIPO:
        if re.search(rx, n):
            return nombre
    return "otra"


# ------------------------------------------------------------------ ubicación por nombre
_IDX = {}
# gentilicio → departamento; solo se usa cuando el titular no nombra ningún municipio ni departamento. Referido a lugares (la capital cruceña), no a personas ni equipos de fútbol
GENTILICIOS = [(re.compile(r"\b(?:capital|ciudad|zona|region|valle|barrio|municipio|provincia|departamento|carretera|ruta|sector|comunidades|poblaciones)\s+(?:de\s+)?(?:la\s+|el\s+)?" + g + r"\b"), n) for g, n in (
    (r"crucen[oa]s?", "Santa Cruz"), (r"pacen[oa]s?", "La Paz"), (r"cochabambin[oa]s?", "Cochabamba"), (r"orurens[ea]s?|oruren[oa]s?", "Oruro"), (r"potosin[oa]s?", "Potosí"),
    (r"chuquisaquen[oa]s?", "Chuquisaca"), (r"tarijen[oa]s?", "Tarija"), (r"benian[oa]s?", "Beni"), (r"pandin[oa]s?", "Pando"))]


# La prensa no siempre usa el nombre oficial del municipio del mapa: «Nuestra Señora de La Paz» es «la ciudad de La Paz» y «Santa Cruz de la Sierra» es «la ciudad de Santa Cruz».
# Sin esta tabla ningún «ciudad de La Paz» se ubicaba en la ciudad: caía al centro del departamento (~170 km). Solo se usan pistas de ciudad o de barrio: «La Paz» a secas
# puede ser el departamento, una carretera (La Paz–Oruro) o una institución.
_BARRIOS_LP = r"seguencoma|sequencoma|sopocachi|obrajes|calacoto|achumani|irpavi|cota cota|chuquiaguillo|llojeta|munaypata|villa copacabana|pura pura|mallasa|hampaturi"
ALIAS_MUNICIPIO = [(re.compile(rx), nombre) for rx, nombre in (
    (r"\b(?:ciudad|urbe|hoyada|sede de gobierno)(?: de)?(?: la)? paz\b|\bsede de gobierno\b|\bzona (?:sur|norte|central|este|oeste) de(?: la ciudad de)? la paz\b|\b(?:" + _BARRIOS_LP + r")\b", "Nuestra Señora de La Paz"),
    (r"\bciudad de santa cruz\b|\bcapital crucen[oa]\b", "Santa Cruz de la Sierra"))]


def _por_alias(t, mun):
    """Municipio nombrado por su nombre de prensa (ver ALIAS_MUNICIPIO), o None. `t` ya está normalizado."""
    for rx, nombre in ALIAS_MUNICIPIO:
        if rx.search(t):
            for nn, lat, lon, nom, d in mun:
                if nom == nombre:
                    return lat, lon, f"{nom}, {d}", "nombre de ciudad o barrio en el titular"
    return None


# El punto representativo del polígono no siempre cae en la ciudad: el municipio de La Paz llega ~60 km al norte (Zongo) y su punto quedaba en (-16,17; -68,09). Para las ciudades
# cuyo nombre la prensa usa como lugar del hecho se fija el centro urbano.
CENTRO_URBANO = {"Nuestra Señora de La Paz": (-16.4957, -68.1336), "Santa Cruz de la Sierra": (-17.7834, -63.1821)}


def _indice(geo):
    k = id(geo)
    if k in _IDX:
        return _IDX[k]
    conteo = {}
    for u in geo["mun"]:
        conteo[norm(u["n"])] = conteo.get(norm(u["n"]), 0) + 1
    mun = []
    for u in geo["mun"]:
        nn = norm(u["n"])
        if len(nn) >= 5 and conteo[nn] == 1:  # solo nombres únicos y no demasiado cortos
            p = u["_s"].representative_point()
            la, lo = CENTRO_URBANO.get(u["n"], (p.y, p.x))
            mun.append((nn, la, lo, u["n"], u["d"]))
    dep = []
    for u in geo["dep"]:
        p = u["_s"].representative_point()
        dep.append((norm(u["n"]), p.y, p.x, u["n"]))
    _IDX[k] = (mun, dep)
    return _IDX[k]


# Hay municipios cuyo nombre es también una palabra corriente o un apellido: «36 mineros atrapados», «mueren 50 vacas», «en una curva», «Reyes Villa declaró». Esos nombres solo
# cuentan como lugar si el texto los presenta como lugar («municipio de Mineros», «en Mineros», «Mineros: …»). Antes, «36 mineros atrapados en Sorata» caía en Mineros, Santa Cruz.
COMUNES = {"mineros", "presto", "vacas", "curva", "cabezas", "trigal", "batallas", "malla", "paria", "turco", "escara", "mojinete", "reyes", "porvenir", "magdalena",
           "esmeralda", "exaltacion", "bolivar", "gutierrez", "padilla", "toledo", "el choro", "las carreras", "la guardia", "todos santos"}
_CUE_FUERTE = {"municipio", "localidad", "poblacion", "provincia", "canton", "distrito", "alcaldia", "alcalde", "alcaldesa", "ciudad", "comunidad"}
# «la vía Cochabamba-Santa Cruz», «la carretera entre La Paz y Oruro»: son el nombre de un camino, no el lugar del hecho
_PROPIO = r"[A-ZÁÉÍÓÚÑ][\wáéíóúñü]*(?:\s+(?:(?:de|del)\s+(?:la\s+)?)?[A-ZÁÉÍÓÚÑ][\wáéíóúñü]*)*"
_VIA = re.compile(r"\b(?:[Dd]oble [Vv]ía|[Vv]ías?|[Cc]arreteras?|[Rr]utas?|[Cc]aminos?|[Tt]ramos?|[Aa]utopista)\s+(?:(?:antigua|nueva|troncal|principal|internacional|interdepartamental)\s+)?"
                  r"(?:(?:entre\s+" + _PROPIO + r"\s+y\s+" + _PROPIO + r")|(?:(?:a|al)\s+)?" + _PROPIO + r"(?:\s*[-–—]\s*" + _PROPIO + r")+)")


def _con_mayuscula(nn, texto):
    """Un nombre propio lleva mayúscula: «El Alto» es la ciudad; «el alto riesgo», no. En un texto escrito todo en minúsculas (una búsqueda tecleada) no se puede exigir."""
    if texto == texto.lower():
        return True
    toks = re.findall(r"[^\W\d_]+", texto)
    rn = [norm(w) for w in toks]
    nt = nn.split()
    visto = False
    for i in range(len(rn) - len(nt) + 1):
        if rn[i:i + len(nt)] == nt:
            visto = True
            if toks[i + len(nt) - 1][0].isupper():
                return True
    return not visto          # si el texto no permite comparar palabra a palabra, no se descarta


def norm_con_signos(t):
    """Sin acentos y en minúsculas, conservando los signos (para reconocer «Montero: …»)."""
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")


def _presentado_como_lugar(nn, t, texto):
    """¿El titular presenta `nn` como lugar? Lo introduce una palabra que solo se usa para lugares («municipio de Mineros») o va tras «en» escrito con mayúscula inicial dentro de la frase.
    `t` es el texto normalizado con un espacio a cada lado."""
    toks = [(m.start(), m.group(0)) for m in re.finditer(r"[^\W\d_]+", texto)]
    rn = [norm(w) for _, w in toks]
    nt = nn.split()
    cap = any(rn[i:i + len(nt)] == nt and i > 0 and toks[i][1][0].isupper() and not toks[i][1].isupper() for i in range(len(rn) - len(nt) + 1))
    if re.match(r"\s*" + r"\s+".join(nt) + r"\s*:", norm_con_signos(texto)):
        return True
    pos = t.find(" " + nn + " ")
    while pos >= 0:
        ant = t[:pos].split()[-2:]
        prev = ant[-1] if ant else ""
        prev2 = ant[-2] if len(ant) > 1 else ""
        if prev in _CUE_FUERTE or (prev in ("de", "del") and prev2 in _CUE_FUERTE) or (prev == "en" and cap) or (cap and prev in ("a", "hacia") and prev2 in ("via", "carretera", "camino", "ruta")) or (cap and prev == "via" and nt[0] == "la"):
            return True
        pos = t.find(" " + nn + " ", pos + 1)
    return False


def ubicar_por_nombre(geo, texto):
    """Devuelve (lat, lon, lugar, metodo). Prefiere municipio; si no, departamento (aproximado). Un nombre de municipio que también es palabra común («mineros») solo cuenta si el
    titular lo presenta como lugar."""
    # el nombre del medio que Google Noticias pega al titular («… - El Potosí») no es un lugar del hecho
    texto = re.sub(r"\s[-–—|]\s(?:el potos[ií]|el alte[nñ]o|la patria|opini[oó]n|el diario|el d[ií]a|el deber|red uno|unitel|eju\.?\s?tv|br[uú]jula digital|la raz[oó]n|los tiempos|correo del sur|anf|fides|erbol|visi[oó]n 360|ox[ií]geno|atb|el mundo|p[aá]gina siete|urgente\.bo)\b", " ", str(texto or ""), flags=re.I)
    return _ubicar(geo, _texto_util(geo, texto))


def _texto_util(geo, texto):
    """El texto sin los nombres de camino, si así queda otro lugar. Si lo que queda es solo un departamento y el camino nombra un municipio de ese departamento, se usa entero."""
    sin_via = _VIA.sub(" ", texto)
    if sin_via == texto:
        return texto
    r = _ubicar(geo, sin_via)
    if r[0] is None:
        return texto
    if not preciso(r[3]):
        entero = _ubicar(geo, texto)
        if preciso(entero[3]) and entero[2].endswith(", " + r[2].replace(" (departamento)", "")):
            return texto
    return sin_via


# «el alto riesgo», «el alto de Etzegarate»: ahí «alto» no es la ciudad
_ALTO_OTRA = re.compile(r"\bel alto (?:riesgo|costo|precio|numero|indice|nivel|mando|porcentaje|grado|consumo|potencial|valor|peligro|flujo|volumen|trafico|rendimiento|contenido|impacto|caudal|oleaje|de)\b")


def _es_el_alto(t, texto):
    """¿«el alto» es la ciudad? No, si es «el alto riesgo»; sí, si lleva mayúscula o (escrito en minúsculas) va al inicio o tras «en», «de»…"""
    if not re.search(r"\bel alto\b", _ALTO_OTRA.sub(" ", t)):
        return False
    return _con_mayuscula("el alto", texto) or bool(re.search(r"(?:^ |\b(?:en|de|desde|hacia|la paz y) )el alto\b", t))


def _municipios(geo, texto):
    """Los municipios que el texto nombra como lugar: (largo del nombre, posición, lat, lon, nombre, departamento)."""
    t = " " + norm(texto) + " "
    mun, _dep = _indice(geo)
    t_mun = t.replace(" villa copacabana ", " ")          # barrio de La Paz, no el municipio de Copacabana
    out = []
    for nn, lat, lon, nombre, d in mun:
        k = t_mun.find(" " + nn + " ")
        if k < 0:
            continue
        if nn == "el alto" and not _es_el_alto(t_mun, texto):
            continue
        if nn in COMUNES and not _presentado_como_lugar(nn, t_mun, texto):
            continue                                    # «36 mineros atrapados»: es la palabra, no el municipio
        if nn != "el alto" and nn.split()[0] in ("el", "la", "las", "los") and not _con_mayuscula(nn, texto):
            continue
        if nn == "ingavi" and " provincia ingavi " in t_mun:
            continue                                    # la provincia Ingavi está en La Paz; el municipio Ingavi, en Pando
        out.append((len(nn), k, lat, lon, nombre, d))
    return out


def candidatos(geo, texto):
    """Los lugares «Municipio, Departamento» que el texto sostiene con las reglas de hoy."""
    texto = _texto_util(geo, str(texto or ""))
    out = {f"{n}, {d}" for _l, _k, _la, _lo, n, d in _municipios(geo, texto)}
    alias = _por_alias(" " + norm(texto) + " ", _indice(geo)[0])
    return out | ({alias[2]} if alias else set())


def _ubicar(geo, texto):
    t = " " + norm(texto) + " "
    mun, dep = _indice(geo)
    mejor = None
    for largo, k, lat, lon, nombre, d in _municipios(geo, texto):
        if mejor is None or largo > mejor[0] or (largo == mejor[0] and k < mejor[1]):
            mejor = (largo, k, lat, lon, nombre, d)
    if mejor:
        return mejor[2], mejor[3], f"{mejor[4]}, {mejor[5]}", "nombre de municipio en el titular"
    alias = _por_alias(t, mun)
    if alias:
        return alias
    for nn, lat, lon, nombre in dep:
        if " " + nn + " " in t:
            return lat, lon, nombre + " (departamento)", "nombre de departamento en el titular (aprox.)"
    for rx, nombre in GENTILICIOS:      # «la capital cruceña», «el valle paceño»…: el titular nombra el lugar por su gentilicio
        if rx.search(t):
            for nn, lat, lon, nom in dep:
                if nom == nombre:
                    return lat, lon, nombre + " (departamento)", "gentilicio en el titular (aprox.)"
    return None, None, "", "sin ubicar"


def preciso(metodo):
    """¿El lugar es un municipio, ciudad o barrio (no solo un departamento)?"""
    return "municipio" in (metodo or "") or "ciudad o barrio" in (metodo or "")


def ubicar_nota(geo, titulo, resumen=""):
    """El titular manda. El resumen solo afina: puede dar el municipio cuando el titular no lo dice, pero no lleva el hecho fuera del departamento que nombra el titular."""
    a = ubicar_por_nombre(geo, titulo)
    if preciso(a[3]) or not str(resumen or "").strip():
        return a
    b = ubicar_por_nombre(geo, f"{titulo}. {resumen}")
    if b[0] is None:
        return a
    if a[0] is not None:
        dep = a[2].replace(" (departamento)", "")
        if not (preciso(b[3]) and b[2].endswith(", " + dep)):
            return a
    return b


# ------------------------------------------------------------------ búsqueda en vivo
def buscar_en_vivo(q, horas, geo=None, max_items=40):
    """Busca q en Google Noticias (últimas `horas` h). Devuelve (eventos, mensaje). Nunca lanza excepción."""
    try:
        import informe_hecho as ih
        dias = max(1, math.ceil(horas / 24))
        url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(f"{q} Bolivia when:{dias}d") + "&hl=es-419&gl=BO&ceid=BO:es-419")
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            xml = r.read()
        raiz = ET.fromstring(xml)
        lim = (time.time() - horas * 3600) * 1000
        out = []
        for it in raiz.iter("item"):
            titulo = (it.findtext("title") or "").strip()
            link = (it.findtext("link") or "").strip()
            if not titulo or not link:
                continue
            fuente = ""
            s = it.find("source")
            if s is not None and (s.text or "").strip():
                fuente = s.text.strip()
            elif " - " in titulo:
                fuente = titulo.rsplit(" - ", 1)[1].strip()
            try:
                ts = int(email.utils.parsedate_to_datetime(it.findtext("pubDate")).timestamp() * 1000)
            except Exception:
                import fecha_nota
                ts = fecha_nota.en_url(link)          # sin fecha en el feed: la de la dirección; si tampoco hay, la nota se omite (no se sella «ahora»)
            if not ts or ts < lim:
                continue
            f, h = ih.cifras(re.sub(r" - [^-]+$", "", titulo))
            nivel = 3 if (f >= 10 or h >= 30) else 2 if (f >= 3 or h >= 10) else 1
            lat = lon = None
            lugar, metodo = "", "sin ubicar"
            if geo:
                lat, lon, lugar, metodo = ubicar_por_nombre(geo, titulo)
            out.append({"id": "noticia:vivo:" + hashlib.md5(link.encode()).hexdigest()[:12], "ts": ts, "fuente": fuente or "Google Noticias",
                        "tipo": tipo_por_texto(titulo), "nivel": nivel, "titulo": titulo, "detalle": "", "url": link, "fall": f, "her": h,
                        "lat": lat, "lon": lon, "lugar": lugar, "metodo": metodo})
            if len(out) >= max_items:
                break
        return out, f"{len(out)} nota(s) encontradas en Google Noticias"
    except Exception as e:
        return [], "búsqueda en vivo no disponible (" + type(e).__name__ + ": " + str(e)[:80] + ")"
