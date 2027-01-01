# -*- coding: utf-8 -*-
"""Situación por municipio y comunidad: qué se reporta de cada lugar, cifra por cifra, con quién lo dijo y cuándo.

Se leen las frases de las notas de lluvias, riadas, inundaciones, deslizamientos, granizo, viento, sequía y temperaturas extremas.
Una cifra solo se atribuye a un lugar cuando la frase habla de ese lugar solo o lo empareja («450 en Tipuani, 300 en Sorata»);
los balances del país o del departamento no se reparten entre municipios. Cada lugar se triangula por separado.
"""
import collections
import datetime as dt
import json
import os
import re
import unicodedata

import alcance
import busqueda
import expediente
import informe_hecho as ih

_AQUI = os.path.dirname(os.path.abspath(__file__))
TZ = dt.timezone(dt.timedelta(hours=-4))
DIA = 86400000
VENTANA_DIAS = 10


def norm(t):
    s = unicodedata.normalize("NFD", str(t or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def plano(t):
    """Sin acentos y en minúsculas, conservando signos y largo aproximado (para expresiones sobre la frase)."""
    s = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


AMENAZAS = [("riada", r"\briada|crecida|desborde|mazamorra"), ("inundación", r"inundac|anega|se inund"),
            ("deslizamiento", r"derrumbe|deslizamiento|desprendimiento|talud"), ("granizada", r"graniz"), ("viento", r"vientos? (fuertes|huracanad)|vendaval|ventarron|tornado"),
            ("lluvia", r"lluvia|precipitac|tormenta"), ("sequía", r"sequia|deficit hidrico|falta de lluvia"), ("helada", r"helada|nevada|surazo"),
            ("calor", r"ola de calor|temperaturas? (extremas?|record|altas)|golpe de calor"), ("incendio forestal", r"incendio forestal|incendios forestales|chaqueo")]
_AMENAZA = re.compile("|".join(r for _n, r in AMENAZAS))
# un pronóstico, un aviso o un plan no es un daño ocurrido
_PREVISTO = re.compile(r"se alista|se prepara|pronostic|se (espera|preve|prevé|anuncia)|\bpreve\b|podria|alerta (naranja|roja|amarilla)|\baviso\b|riesgo de|posibles?\b|en caso de|simulacro|capacitac|plan de contingencia|para prevenir|para evitar")
_PASADO = re.compile(r"\b(19\d\d|20[01]\d|202[0-5])\b|ano pasado|gestion pasada|temporada pasada|en enero pasado|hace un ano|"
                     r"hace (1[1-9]|[2-9]\d|dos|tres|cuatro|varias?) (semanas|meses)|hace (1[1-9]|[2-9]\d) dias")
_AUTORIDAD = re.compile(r"alcalde(sa)?|gobernador(a)?|gobernacion|alcaldia|defensa civil|viceministr|ministr|concej|comite de emergencia|\bcoe\b|sinager|senamhi|bomberos|subgobernador|secretari[oa] de|director")
_NUM = dict(ih.NUM, dieciseis=16, diecisiete=17, dieciocho=18, diecinueve=19, cuarenta=40, cincuenta=50, sesenta=60, setenta=70, ochenta=80, noventa=90, cien=100, ciento=100,
            doscientos=200, doscientas=200, trescientas=300, trescientos=300, cuatrocientas=400, quinientas=500, mil=1000)
_N = r"(\d{1,3}(?:[.\s]\d{3})+|\d+|" + "|".join(sorted((k for k in _NUM if k not in ("un", "uno", "una", "mil")), key=len, reverse=True)) + r")(\s+mil\b)?"
INDICADORES = [
    ("familias", re.compile(_N + r"\s+(?:\w+\s+){0,1}?(?:familias|hogares)\b")),
    ("viviendas", re.compile(_N + r"\s+(?:viviendas|casas)\b")),
    ("desaparecidos", re.compile(_N + r"\s+(?:personas\s+)?(?:\w+\s+)?desaparecid")),
    ("evacuados", re.compile(_N + r"\s+(?:personas\s+)?evacuad")),
    ("comunidades", re.compile(_N + r"\s+comunidades\b")),
    ("hectáreas", re.compile(_N + r"\s+hectareas\b")),
    ("puentes", re.compile(_N + r"\s+puentes\b")),
    ("animales", re.compile(_N + r"\s+(?:cabezas de ganado|animales|cabezas)\b")),
]
ESTADOS = [("incomunicado", r"incomunicad|aislad[oa]s? (por|tras)|sin acceso (por|terrestre)"),
           ("puente caído", r"puente[^.]{0,30}?(colaps|caid|destru|arrastr|llevad)|(colaps|caida)[^.]{0,20}?puente|se (llevo|cayo)[^.]{0,15}puente"),
           ("camino cortado", r"(camino|carretera|via|ruta|acceso|paso)s?[^.]{0,45}?(cortad|bloquead|interrumpid|destruid|cerrad|restringid|colaps|inhabilitad)|(derrumbe|deslizamiento|mazamorra)[^.]{0,45}?(camino|carretera|ruta)"),
           ("sin energía", r"sin (energia|luz|electricidad)|corte de (energia|luz)"), ("sin agua potable", r"sin agua potable|sin agua\b|falta de agua potable"),
           ("cultivos dañados", r"cultivo|cosecha|sembradi"), ("desastre declarado", r"declar\w+[^.]{0,30}desastre|zona de desastre")]
# cómo escribe la prensa algunos nombres
_ALIAS = {"villamontes": "villa montes", "yacapani": "yapacani", "ckochas": "ckochas"}
# destino o procedencia de un viaje, no el lugar del daño («el bus iba con destino a Sucre»)
_VIAJE = re.compile(r"\b(?:tenia como destino(?: la ciudad de)?|destino a(?: la ciudad de)?|con destino a|con destino|que partio de|que salio de|procedente de|proveniente de|rumbo a|que iba a|que se dirigia a)\s+(?:la\s+)?[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)?", re.I)
# balance del departamento (no es de un municipio) y reparto de ayuda entre varios
_DEPTAL = re.compile(r"(fallec|muert|decesos?|desaparecid|herid)\w*[^.;]{0,45}\ben (el )?departamento|departamento[^.;]{0,40}(registr|report|contabiliz|suma)|\b\d+ municipios\b|(dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez) municipios")
_SALEN = re.compile(r"(familias|hogares)[^.;]{0,60}\bevacu|evacu\w+[^.;]{0,40}\b(familias|hogares)")
_AFECTA = re.compile(r"afectad|damnific|perdi")
_REPARTO = re.compile(r"contempla beneficiar|para beneficiar|beneficiara? a\b|va a beneficiar")     # ayuda prevista, no familias afectadas
_DANO = re.compile(r"inund|desbord|riada|mazamorra|derrumb|desliz|graniz|afectad|damnific|sepult|arrastr|anega|colaps|destru|\bdanos?\b|perdid|perdier|incomunic|aislad|fallec|muert|desaparec|herid|evacua|incendio")
_HALLADO = re.compile(r"(recuper\w+|hall\w+|encontr\w+)[^.]{0,40}(cuerpo|sin vida)")
_YA_NO = re.compile(r"(permanecian|estaban|se encontraban) desaparecid|estaba desaparecid")
_MINA = re.compile(r"\bminer|\bmina\b")
# nombres de municipio que también son otra cosa: exigen que la frase los presente como lugar
_CIUDAD = {"cochabamba", "potosi", "oruro", "tarija"}
_SANTOS = {"san lorenzo", "san jose", "san juan", "santa rosa", "san pedro", "san antonio", "san lucas", "san ramon", "san borja", "san ignacio"}
_NO_LUGAR = {"norte", "sur", "este", "oeste", "rural", "indigena", "indigenas", "campesina", "campesinas", "afectada", "afectadas", "internacional", "nacional", "boliviana",
             "la", "el", "las", "los", "de", "del", "bolivia", "rio", "alto", "bajo", "urbana", "urbanas", "cercanas", "aledanas", "vecinas", "ribereñas", "riberenas",
             "originarias", "isla", "puerto", "villa", "cooperativa", "central", "san", "santa"}


# qué fenómeno causó una cifra: una muerte por calor o en un choque no es de la riada del mismo municipio
_DE_AGUA = re.compile(r"lluvi|riada|inund|desbord|crecida|derrumb|desliz|mazamorra|graniz|torrencial|corriente|arrastr|sepult|socavon|\bmina\b|\bminer")
_DE_OTRA = (("calor", re.compile(r"\bcalor\b|temperaturas? (?:extrema|record|alta|elevada)|sensacion termica")),
            ("transito", re.compile(r"accidente|\bchoque|colision|vuelco|volcamiento|embarranc|de transito")),
            ("incendio", re.compile(r"incendi|chaqueo")))
_CON_CAUSA = ("fallecidos", "heridos", "familias")


def naturaleza(frase, titular="", todo=""):
    """«» si la cifra puede ser de lluvia, riada o derrumbe; si no, el fenómeno del que habla la nota (calor, transito, incendio)."""
    if _DE_AGUA.search(frase):
        return ""
    for n, rx in _DE_OTRA:
        if rx.search(frase) or (rx.search(titular) and not _DE_AGUA.search(titular)):
            return n
    agua = len(_DE_AGUA.findall(todo))
    for n, rx in _DE_OTRA:
        if len(rx.findall(todo)) > agua:
            return n
    return ""


class Lugares:
    """Índice de municipios (geo.json) y reconocimiento de lugares en una frase."""

    def __init__(self, geo=None):
        if geo is None:
            with open(os.path.join(_AQUI, "geo.json"), encoding="utf-8") as f:
                geo = json.load(f)
        self.muni = {}
        self.porn = collections.defaultdict(list)
        for u in geo["mun"]:
            nn = norm(u["n"])
            self.porn[nn].append((u["d"], u["n"]))
            self.muni[(u["d"], u["n"])] = u
        self.porn["santa cruz de la sierra"] = self.porn.get("santa cruz de la sierra") or [("Santa Cruz", "Santa Cruz de la Sierra")]
        self.nombres = sorted((n for n in self.porn if len(n) >= 4), key=len, reverse=True)
        self.deps = {norm(u["n"]): u["n"] for u in geo["dep"]}

    def municipios(self, frase, deps=()):
        """[(departamento, municipio)] que la frase nombra como lugar (no el río, el camino ni la provincia del mismo nombre)."""
        limpio = _VIAJE.sub(" ", busqueda._VIA.sub(" ", str(frase or "")))
        t = " " + norm(limpio) + " "
        for a, b in _ALIAS.items():
            t = t.replace(" " + a + " ", " " + b + " ")
        usado, out = [False] * len(t), []
        for nn in self.nombres:
            i = t.find(" " + nn + " ")
            while i >= 0:
                a, b = i + 1, i + 1 + len(nn)
                previas = t[:i + 1].split()[-2:]
                sigue = t[b:].split()[:1]
                i = t.find(" " + nn + " ", i + 1)
                if any(usado[a:b]):
                    continue
                for x in range(a, b):
                    usado[x] = True
                antes = previas[-1] if previas else ""
                como = antes in ("municipio", "ciudad", "localidad", "alcaldia", "poblacion") or (antes == "de" and len(previas) > 1 and previas[0] in ("municipio", "ciudad", "localidad", "alcalde", "alcaldia", "poblacion"))
                if antes in ("rio", "rios", "provincia", "cuenca", "comunidad", "comunidades", "zona", "barrio") or (antes == "de" and len(previas) > 1 and previas[0] in ("rio", "provincia", "comunidad")):
                    continue
                if nn in _CIUDAD and not como:
                    continue                                        # «en Cochabamba» es el departamento
                if nn in _SANTOS and sigue == ["de"]:
                    continue                                        # «San Lorenzo de Luriacani» es la mina, no el municipio
                if nn in busqueda.COMUNES and not (como or busqueda._presentado_como_lugar(nn, t, limpio)):
                    continue
                if nn in ("el alto", "la paz") or nn == "santa cruz":
                    if not como:
                        continue
                opciones = self.porn[nn]
                if len(opciones) > 1:
                    opciones = [o for o in opciones if o[0] in (deps or [])]
                elif deps and opciones and opciones[0][0] not in deps and not como:
                    continue                                        # una nota de La Paz que nombra «San José» no habla del San José cruceño
                if len(opciones) == 1 and opciones[0] not in out:
                    out.append(opciones[0])
        return out

    def departamentos(self, frase):
        s = " " + norm(frase) + " "
        return [n for k, n in self.deps.items() if re.search(r"\b(?:" + alcance.DEPARTAMENTOS.get(k, k) + r")\b", s)]


_COM = re.compile(r"\b(?:[Cc]omunidad(?:es)?|[Ll]ocalidad(?:es)?|[Cc]ant[oó]n(?:es)?)(?:\s+(?:campesinas?|de|del|como))?\s+"
                  r"((?:[A-ZÁÉÍÓÚÑ][\wáéíóúñü]+)(?:(?:\s+(?:de|del)(?:\s+la)?)?\s+[A-ZÁÉÍÓÚÑ0-9][\wáéíóúñü]*){0,3}"
                  r"(?:(?:\s*,\s*(?:la\s+|el\s+)?|\s+(?:y|e)\s+(?:la\s+|el\s+)?)[A-ZÁÉÍÓÚÑ][\wáéíóúñü]+(?:\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñü]+){0,2}){0,8})")
# «en La Joya se contabilizaron 40 familias; en Yuna, 30» · «450 en Tipuani, 300 en Sorata»
_PROPIO = r"([A-ZÁÉÍÓÚÑ][\wáéíóúñü]+(?:(?:\s+(?:de|del))?\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñü]+){0,2})"
_EN_N = re.compile(r"\b[Ee]n\s+(?:la\s+comunidad\s+(?:de\s+)?)?(?:la\s+comunidad\s+)?" + _PROPIO + r",\s*(\d{1,5})\b(?!\s*(?:%|de\s+\w+bre|horas|metros|mil))")
_N_EN = re.compile(r"\b(\d{1,5})\s+(?:familias\s+)?(?:damnificadas\s+|afectadas\s+)?en\s+(?:la\s+comunidad\s+(?:de\s+)?)?" + _PROPIO)


def clave_com(n):
    """«La Joya», «Joya» y «la comunidad La Joya» son la misma comunidad."""
    return re.sub(r"^(mina |comunidad |la |el |los |las )+", "", norm(n))


def comunidades(frase, L):
    out = []
    for m in _COM.finditer(frase):
        for x in re.split(r"\s*,\s*|\s+(?:y|e)\s+", m.group(1)):
            x = x.strip()
            nx = clave_com(x)
            if not nx or nx in _NO_LUGAR or (nx in L.porn and nx not in _SANTOS) or nx in L.deps or len(nx) < 3 or re.match(r"(san|santa)$", nx):
                continue
            out.append(x)
    return out


def valor(n, mil):
    s = re.sub(r"[.\s]", "", n)
    v = int(s) if s.isdigit() else _NUM.get(s)
    return v * 1000 if v and mil else v


def oraciones(t):
    return [o.strip() for o in re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ«¿¡\"“])|\n+| \| ", str(t or "")) if len(o.strip()) > 15]


def corpus(docs, ahora):
    """[(ts, medio, url, titular, texto, departamentos, quién)] de las notas de los últimos días sobre amenazas naturales."""
    desde = ahora - VENTANA_DIAS * DIA

    def j(n):
        try:
            with open(os.path.join(docs, n), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}
    out = []
    for e in j("eventos_unificados.json").get("eventos", []):
        ts = e.get("ts") or 0
        if ts < desde or ts > ahora + 3600000 or e.get("origen") in ("foco", "aviso", "sismo", "pronostico") or re.search(r"open-meteo|pronostico", plano(e.get("fuente"))):
            continue
        titular = re.sub(r"\s+[-|–—]\s+[^-|–—]{2,40}$", "", str(e.get("titulo") or "")).strip()
        out.append((ts, e.get("fuente") or "", e.get("url") or "", titular, str(e.get("detalle") or ""), e.get("departamentos") or [], ""))
    for v in (j("textos_hechos.json").get("hechos") or {}).values():
        for n in v.get("notas") or []:
            ts = n.get("ts") or 0
            if desde <= ts <= ahora + 3600000:
                out.append((ts, n.get("medio") or "", n.get("url") or "", str(n.get("titulo") or ""), str(n.get("texto") or ""), [], ""))
    for e in expedientes(docs, ahora):
        for d in e["datos"]:
            ts = d.get("ts") or 0
            if desde <= ts <= ahora + 3600000 and d.get("cita"):
                out.append((ts, d.get("m") or "", d.get("u") or "", "", d["cita"], e.get("deps") or [], ""))
    return out


def expedientes(docs, ahora):
    """Expedientes del agente con las reglas de cifras vigentes aplicadas (cada dato ya trae indicador, valor, cita verificada y lugar)."""
    try:
        with open(os.path.join(docs, "expedientes.json"), encoding="utf-8") as f:
            ex = json.load(f).get("expedientes") or []
    except (OSError, ValueError):
        return []
    out = []
    for e in ex.values() if isinstance(ex, dict) else ex:
        if not e.get("datos"):
            continue
        expediente.calcular(e, ahora)
        out.append(dict(e, datos=expediente.del_suceso(e["datos"], e)))
    return out


def del_expediente(docs, ahora, L, casas, ctx):
    """[(sitio, dato)] con el lugar que el agente asignó a cada cifra. Los totales del suceso o del departamento no son de ningún municipio."""
    desde, out = ahora - VENTANA_DIAS * DIA, []
    for e in expedientes(docs, ahora):
        if not _AMENAZA.search(plano("%s %s %s" % (e.get("titulo"), e.get("tipo"), e.get("sub")))):
            continue                                        # asaltos, choques, incendios de casas: no son de esta vista
        deps = e.get("deps") or []
        propios = [m for l in e.get("lugares") or [] for m in L.municipios("municipio de " + l.rsplit(",", 1)[0], deps) if "," in l]
        for d in e["datos"]:
            g = str(d.get("grupo") or "")
            ts = d.get("ts") or 0
            if not g or g == expediente.TOTAL or norm(g) in _CIUDAD or norm(g) in L.deps or not (desde <= ts <= ahora + 3600000) or re.search(r"(?i)ministerio|gobernaci|defensa|\besa |\b y |,", g) and "Mina" not in g:
                continue
            c = c_cita = plano(d.get("cita"))
            if _DEPTAL.search(c) or (d["k"] in ("fallecidos", "desaparecidos", "heridos") and _YA_NO.search(c)) or (d["k"] == "familias" and _REPARTO.search(c)) \
                    or (d["k"] == "evacuados" and re.search(r"\bfamilias?\b", c)) or (d["k"] == "familias" and _SALEN.search(c) and not _AFECTA.search(c)) \
                    or expediente._otra_cosa(d):
                continue
            muni = L.municipios("municipio de " + g, deps) if norm(g) in L.porn else []
            if muni and (not deps or muni[0][0] in deps):
                sitio = (muni[0][0], muni[0][1], "")
            else:
                c = clave_com(g)
                citados = [m for m in L.municipios(d.get("cita"), deps) if m[0] in deps]
                pista = [m for m in ctx.get(d.get("u")) or [] if m[0] in deps]
                casa = casas.get(c) or (citados[0] if len(citados) == 1 else (pista[0] if len(pista) == 1 else (propios[0] if len(propios) == 1 else None)))
                if casa is None and re.search(r"(?i)luriacani", g):
                    casa = next((m for m in propios if m[1] == "Sorata"), None)
                if casa is None:
                    continue
                sitio = (casa[0], casa[1], g)
            q = str(d.get("quien") or "")
            causa = naturaleza(c_cita, plano(e.get("titulo")))
            k = d["k"] + "_" + causa if causa and d["k"] in _CON_CAUSA else d["k"]
            out.append((sitio, {"k": k, "v": d["v"], "ts": ts, "m": d.get("m") or "", "u": d.get("u") or "", "cita": d.get("cita") or "",
                                "quien": "" if norm(q) in ("", "el medio") else q, "oficial": bool(d.get("oficial")), "exp": True}))
    return out


def contexto(docs, ahora, L, notas):
    """{dirección: municipios que nombran el titular, quien habla o la propia dirección de la nota}. Sirve para ubicar frases que no nombran el municipio."""
    pistas = collections.defaultdict(list)
    for ts, medio, url, titular, texto, deps, quien in notas:
        pistas[url].append((titular, deps))
    for e in expedientes(docs, ahora):
        for n in e.get("notas") or []:
            pistas[n.get("u")].append((n.get("t") or "", e.get("deps") or []))
        for d in e["datos"]:
            q = re.search(r"(?i)\b(alcald\w+|municipio)\s+de\s+[^,.;]+", str(d.get("quien") or ""))
            if q:
                pistas[d.get("u")].append((q.group(0), e.get("deps") or []))
    out = {}
    for url, ps in pistas.items():
        hallados = []
        cola = str(url or "").rstrip("/").rsplit("/", 1)[-1]
        if "-" in cola and len(cola) < 220:
            ps = ps + [("municipio de " + " municipio de ".join(c for c in re.findall(r"[a-z]{4,}", cola) if c in L.porn and c not in busqueda.COMUNES), ps[0][1])]
        for t, deps in ps:
            hallados += [m for m in L.municipios(t, deps) if m not in hallados]
        out[url] = hallados
    return out


def leer(docs, ahora, L=None):
    """{clave: registro} de cada municipio («La Paz|Sorata») y comunidad («La Paz|Sorata|yuna») con lo que dicen las notas."""
    L = L or Lugares()
    R = {}
    vistas = set()
    casas = collections.defaultdict(collections.Counter)          # comunidad -> municipios donde las notas la ponen

    def reg(dep, mun, com=""):
        k = "|".join(x for x in (dep, mun, clave_com(com) if com else "") if x)
        if k not in R:
            R[k] = {"clave": k, "tipo": "comunidad" if com else "municipio", "nombres": collections.Counter(), "municipio": mun, "departamento": dep,
                    "datos": [], "estados": {}, "amenazas": collections.Counter(), "frases": [], "medios": set(), "primera": None, "ultima": None}
        R[k]["nombres"][com or mun] += 1
        return R[k]

    def mencion(r, ts, medio):
        r["medios"].add(norm(medio))
        r["ultima"] = max(r["ultima"] or ts, ts)
        r["primera"] = min(r["primera"] or ts, ts)

    notas = sorted(corpus(docs, ahora), key=lambda x: x[0])
    ctx = contexto(docs, ahora, L, notas)
    for ts, medio, url, titular, texto, deps, quien in notas:
        todo = titular + ". " + texto
        if not _AMENAZA.search(plano(todo)):
            continue
        deps_nota = list(deps) or L.departamentos(todo)
        muni_nota = L.municipios(todo, deps_nota)
        muni_tit = L.municipios(titular, deps_nota)
        if not muni_tit and len(ctx.get(url) or []) == 1 and len(muni_nota) <= 1:
            muni_tit = ctx[url]
            muni_nota = muni_nota or ctx[url]
        for frase in ([titular] if titular else []) + oraciones(texto):
            p = plano(frase)
            clave_f = (norm(frase)[:160], norm(medio))
            if _PASADO.search(p) or clave_f in vistas:
                continue
            amenazas = [n for n, r in AMENAZAS if re.search(r, p)]
            munis = L.municipios(frase, deps_nota)
            coms = comunidades(frase, L)
            nacional = bool(alcance.AMPLIO.search(norm(frase)))
            casa = munis[0] if len(munis) == 1 else (muni_nota[0] if not munis and len(muni_nota) == 1 else (muni_tit[0] if not munis and len(muni_tit) == 1 else None))
            sitios = [(m[0], m[1], "") for m in munis]
            if casa:
                for c in coms:
                    casas[clave_com(c)][casa] += 1
                    sitios.append((casa[0], casa[1], c))
            tacito = False                                        # la frase no nombra el lugar: se toma el de una nota que solo habla de uno
            if not sitios and len(muni_nota) == 1 and muni_tit == muni_nota and not nacional and not L.departamentos(frase):
                sitios, tacito = [(muni_nota[0][0], muni_nota[0][1], "")], True
            if not sitios or _PREVISTO.search(p):
                continue
            vistas.add(clave_f)
            solo_uno = len({(x[0], x[1]) for x in sitios}) == 1
            for dep, mun, com in sitios:
                r = reg(dep, mun, com)
                mencion(r, ts, medio)
                r["amenazas"].update(amenazas)
                if not nacional:
                    r["frases"].append({"ts": ts, "t": frase, "m": medio, "u": url, "solo": solo_uno and (bool(com) or not coms)})
            if nacional or _REPARTO.search(p) or re.search(r"\b(\d+|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez) municipios\b", p):
                continue                                          # un total de varios municipios no es de ninguno
            oficial = bool(quien or _AUTORIDAD.search(p))
            causa = naturaleza(p, plano(titular), plano(todo))
            dato = lambda k, v, sit: reg(*sit)["datos"].append({"k": k + "_" + causa if causa and k in _CON_CAUSA else k, "v": v, "ts": ts, "m": medio, "u": url, "cita": frase,
                                                              "quien": quien, "oficial": oficial, "exp": False})
            pares = []                                            # «en Yuna, 30» · «300 en Sorata»
            if re.search(r"familias|damnificad", p):
                for rx, a, b in ((_EN_N, 1, 2), (_N_EN, 2, 1)):
                    for m in rx.finditer(frase):
                        nombre, v = m.group(a), int(m.group(b))
                        muni = L.municipios("municipio de " + nombre, deps_nota)
                        if muni and (not deps_nota or muni[0][0] in deps_nota):
                            pares.append(((muni[0][0], muni[0][1], ""), v))
                        elif casa and clave_com(nombre) not in L.deps and clave_com(nombre) not in _NO_LUGAR and 0 < v < 20000:
                            pares.append(((casa[0], casa[1], nombre), v))
            if len(pares) >= 2 or (pares and solo_uno):
                for sit, v in dict(pares).items():
                    dato("familias", v, sit)
                continue
            if not solo_uno:
                continue                                          # varios municipios y una sola cifra: es de todos, no se reparte
            de_muni = [x for x in sitios if not x[2]]
            de_com = [x for x in sitios if x[2]]
            dueño = de_muni[0] if de_muni else (de_com[0] if len(de_com) == 1 else None)
            if dueño is None:
                continue
            personas = not (tacito or _DEPTAL.search(p) or _MINA.search(p) or _YA_NO.search(p))
            for k, rx in INDICADORES:
                if (k == "desaparecidos" and not personas) or (k == "familias" and _SALEN.search(p) and not _AFECTA.search(p)):
                    continue
                vals = [v for v in (valor(m.group(1), m.group(2)) for m in rx.finditer(p)) if v]
                if vals and not (k == "evacuados" and "familia" in p):
                    dato(k, max(vals), dueño)
            if personas:
                f, h = ih.cifras(frase)
                if f and f < 500 and re.search(r"fallec|muert|muri|perd\w+ la vida|decesos?", p):
                    dato("fallecidos", f, dueño)
                if h and h < 500 and re.search(r"herid|lesionad", p):
                    dato("heridos", h, dueño)
            for est, rx in ESTADOS:
                if re.search(rx, p):
                    reg(*dueño)["estados"][est] = {"ts": ts, "m": medio, "u": url, "cita": frase}

    mayor = {c: n.most_common(1)[0][0] for c, n in casas.items()}
    for sitio, d in del_expediente(docs, ahora, L, mayor, ctx):
        r = reg(*sitio)
        r["datos"].append(d)
        mencion(r, d["ts"], d["m"])
    return R


def triangular(datos):
    """La regla de cifras de la sala para cada indicador del lugar. De una misma nota vale la lectura del agente (cita verificada)."""
    por_k = collections.defaultdict(list)
    for d in datos:
        por_k[d["k"]].append(d)
    out = {}
    for k, ds in por_k.items():
        ya = {d["u"] for d in ds if d.get("exp")}
        ds = sorted([d for d in ds if d.get("exp") or d["u"] not in ya], key=lambda d: (d["ts"], d["v"]))
        for d in ds:
            d["k"] = k
        c = expediente._triangula(ds)
        c["otras"] = [{"v": o["v"], "m": o["m"], "ts": o["ts"], "quien": o["quien"]} for o in c.get("otras") or [] if not (o["v"] > 5 * c["v"] and o.get("respaldo", 1) < 2)][:2]
        out[k] = {x: c[x] for x in ("v", "m", "ts", "u", "quien", "cita", "respaldo", "otras")}
    return out


def unir_comunidades(R):
    """Una misma comunidad asignada a dos municipios vecinos («Río Arriba») queda en el que más la menciona."""
    grupos = collections.defaultdict(list)
    for r in R.values():
        if r["tipo"] == "comunidad":
            grupos[(r["departamento"], r["clave"].rsplit("|", 1)[1])].append(r)
    fuera = set()
    for iguales in grupos.values():
        iguales.sort(key=lambda r: (-len(r["frases"]), -len(r["datos"])))
        base = iguales[0]
        for r in iguales[1:]:
            base["datos"] += r["datos"]
            base["frases"] += r["frases"]
            base["medios"] |= r["medios"]
            base["amenazas"].update(r["amenazas"])
            base["estados"].update(r["estados"])
            fuera.add(r["clave"])
    return [r for k, r in R.items() if k not in fuera]


def gravedad(r):
    c = r["cifras"]
    g = lambda k: (c.get(k) or {}).get("v", 0)
    return ((g("fallecidos") + g("fallecidos_calor") + g("fallecidos_transito") + g("fallecidos_incendio")) * 1000 + g("desaparecidos") * 500 + min(g("familias"), 5000) + min(g("viviendas"), 3000) + g("evacuados")
            + 150 * len(r["estados"]) + 5 * r["medios"])


def construir(docs=None, ahora=None, L=None):
    docs = docs or os.path.join(_AQUI, "docs")
    if ahora is None:
        try:
            with open(os.path.join(docs, "eventos_unificados.json"), encoding="utf-8") as f:
                ahora = json.load(f)["generado"]
        except (OSError, ValueError, KeyError):
            ahora = int(dt.datetime.now(TZ).timestamp() * 1000)
    out = []
    for r in unir_comunidades(leer(docs, ahora, L)):
        hallado = max([f["ts"] for f in r["frases"] if _HALLADO.search(plano(f["t"]))] or [0])
        r["cifras"] = triangular(r.pop("datos"))
        sal, muertos = r["cifras"].get("rescatados"), r["cifras"].get("fallecidos")
        for k in ("atrapados", "siguen_atrapados"):
            a = r["cifras"].get(k)
            libres = max((sal or {}).get("v", 0), 0) + (muertos or {}).get("v", 0)
            if a and libres and (libres >= a["v"] or (sal and sal["ts"] > a["ts"] and k == "siguen_atrapados")):
                del r["cifras"][k]
        d, f_ = r["cifras"].get("desaparecidos"), r["cifras"].get("fallecidos")
        if d and f_ and d["ts"] < hallado and d["v"] <= f_["v"]:
            del r["cifras"]["desaparecidos"]                        # el cuerpo apareció después: ya no se busca
        vistos, frases = [], []
        for f in sorted(r["frases"], key=lambda f: (-f["ts"], not f["solo"])):
            w = set(re.findall(r"[a-z]{4,}", norm(f["t"])))
            if not w or any(len(w & v) >= .6 * len(w) for v in vistos):
                continue
            vistos.append(w)
            frases.append(f)
        nombres = r.pop("nombres")
        r["nombre"] = max(nombres, key=lambda n: (nombres[n], len(n)))
        r["frases"] = frases[:40]
        r["medios"] = len(r["medios"])
        r["amenazas"] = [a for a, _n in r["amenazas"].most_common(3)]
        r["gravedad"] = gravedad(r)
        r["dano"] = bool(r["cifras"] or r["estados"] or any(_DANO.search(plano(f["t"])) for f in r["frases"]))
        if r["dano"]:
            out.append(r)
    out.sort(key=lambda r: -r["gravedad"])
    return {"generado": ahora, "ventana_dias": VENTANA_DIAS, "lugares": out}


if __name__ == "__main__":
    import sys
    docs = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_AQUI, "docs")
    d = construir(docs)
    with open(os.path.join(docs, "lugares.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    mun = [r for r in d["lugares"] if r["tipo"] == "municipio"]
    print("%d municipios y %d comunidades con reportes" % (len(mun), len(d["lugares"]) - len(mun)))
