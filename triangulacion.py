# -*- coding: utf-8 -*-
"""Triangulación: UNA escala, UNA regla y UNA taxonomía de fuentes para todo el sistema (eventos, hechos, módulos, avisos e informes).

Escala (la única): Alta · Media · Baja. Mide cuántas FUENTES INDEPENDIENTES respaldan un hecho. «Alta» no significa «confirmado oficial»:
significa que varias fuentes que no dependen una de otra coinciden. (Las palabras confirmado / probable / sospechoso quedan reservadas para
las definiciones de caso de la vigilancia epidemiológica.)

Regla (la única, automática):
  · Cada medio de prensa distinto suma 1 fuente. Un mismo medio con dos nombres (El Deber / Eldeber Com) cuenta una vez; varios medios que publican
    el mismo titular (copia de una agencia) cuentan una vez.
  · Cada familia no periodística distinta (oficial nacional, satélite, internacional, modelo) con un registro relacionado suma 1.
  · Alta ≥ 3 fuentes independientes · Media 2 · Baja 1.

La usan, sin copiarla, unificar.py (eventos), motor_hechos.py (hechos), notificar.py (avisos) y los informes. El navegador recibe la misma
definición en docs/lib.js (SALA.TRI) y una prueba comprueba que ambas coinciden.
Límite: solo se detectan copias casi literales del titular; una reescritura de la misma gacetilla cuenta como fuente distinta.
"""
import re, unicodedata

NIVELES = ("Alta", "Media", "Baja")
UMBRAL_ALTA, UMBRAL_MEDIA = 3, 2
REGLA = ("Alta: 3 o más fuentes independientes · Media: 2 · Baja: 1. Fuente independiente = un medio distinto (varios medios con el mismo titular de agencia "
         "cuentan una vez, y un medio con dos nombres también) o una familia de fuente distinta (oficial nacional, satélite, internacional, modelo).")

FAMILIAS = ("Oficial nacional", "Satélite", "Internacional", "Modelo", "Prensa")
FAMILIA_DE = {"reporte": "Oficial nacional", "senamhi": "Oficial nacional", "sismo": "Oficial nacional", "epidemiologia": "Oficial nacional",
              "foco": "Satélite", "eonet": "Internacional", "gdacs": "Internacional", "usgs": "Internacional",
              "modelo": "Modelo", "sequia": "Modelo", "caudal": "Modelo", "prensa": "Prensa"}
# peso inicial (criterio editorial) de cada familia no periodística en la credibilidad 0–100; el aprendizaje (aprendizaje.py) ajusta el de cada medio
PESO_FAMILIA = {"Oficial nacional": .95, "Satélite": .85, "Internacional": .8, "Modelo": .5}


def familia(origen):
    return FAMILIA_DE.get(origen, "Otra")


def nivel(n):
    """Nivel de confianza según el número de fuentes independientes."""
    n = int(n or 0)
    return "Alta" if n >= UMBRAL_ALTA else "Media" if n >= UMBRAL_MEDIA else "Baja"


def definicion():
    """Lo que debe coincidir con SALA.TRI de docs/lib.js."""
    return {"niveles": list(NIVELES), "umbral_alta": UMBRAL_ALTA, "umbral_media": UMBRAL_MEDIA, "familias": list(FAMILIAS), "familia_de": dict(FAMILIA_DE)}


# ---------------------------------------------------------------- identidad de los medios
def _norm(t):
    t = "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", t)).strip()


_COLA = {"com", "bo", "digital", "online", "web", "net", "org", "info", "bolivia", "linea", "en"}
# nombres que no se reducen solos a la misma clave
_ALIAS = {"abiagenciabolivianadeinformacion": "abi", "abiagenciaestatal": "abi", "agenciabolivianadeinformacion": "abi",
          "anfagenciadenoticiasfides": "anf", "noticiasfides": "anf", "agenciadenoticiasfides": "anf",
          "fm": "fmbolivia",                                   # «FM Bolivia» pierde «Bolivia» como sufijo y quedaría «fm»
          "urgentebo": "urgente", "hoybolivia": "hoy",         # «Urgente.bo» y «Hoy Bolivia» aparecen también pegados al dominio (hallados en las notas reales)
          "redpat": "pat", "ministeriodesaludydeportes": "minsalud"}   # «Red PAT» es PAT; el Ministerio de Salud figura así en el buscador de noticias
_NOMBRES = ["La Patria", "Opinión", "El Diario", "El Día", "El Deber", "Red Uno", "Unitel", "Eju.tv", "Brújula Digital", "La Razón", "Los Tiempos", "Correo del Sur", "El Potosí",
            "ANF", "Fides", "Erbol", "Visión 360", "Oxígeno", "ATB", "El Mundo", "Página Siete", "El Nuevo Cambio", "FM Bolivia", "ABI", "El Alteño", "Radio Panamericana",
            "Bolivisión", "PAT", "Gigavisión", "Urgente.bo", "Hoy Bolivia", "Bolivia.com"]
_NO_PERIODISTICO = re.compile(r"amazon|vietnam|crprensa|msn|yahoo|google|facebook|youtube|tiktok")


def clave_medio(nombre):
    """Identidad automática de un medio: «Eldeber Com», «El Deber» y «eldeber.com.bo» son el mismo (se quitan sufijos de dominio y se unen las palabras)."""
    n = _norm(nombre)
    n = re.sub(r" noticias de bolivia para el mundo$", "", n)
    t = n.split()
    while len(t) > 1 and t[-1] in _COLA:
        t.pop()
    k = "".join(t)
    return _ALIAS.get(k, k)


_DISPLAY = {}


def _registrar(nombre):
    _DISPLAY.setdefault(clave_medio(nombre), nombre)


for _n in _NOMBRES:
    _registrar(_n)
try:   # los nombres del registro de captación también son nombres oficiales de pantalla
    import medios_bolivia as _MB
    for _cat in _MB.REGISTRO.values():
        for _n in _cat:
            _registrar(_n)
except Exception:
    pass


def canon_medio(nombre):
    """Nombre único del medio para que uno solo no cuente como dos fuentes. Devuelve '' si no es un medio periodístico."""
    n = _norm(nombre)
    if not n or _NO_PERIODISTICO.search(n):
        return ""
    k = clave_medio(nombre)
    if len(k) < 3:
        return ""                    # una letra suelta no es un medio (ruido del lector de portadas)
    if k in _DISPLAY:
        return _DISPLAY[k]
    t = n.split()
    while len(t) > 1 and t[-1] in _COLA:
        t.pop()
    return " ".join(w.capitalize() if len(w) > 2 else w for w in t)


# ---------------------------------------------------------------- copias: varios medios con el mismo titular son una sola fuente
_STOP = {"de", "la", "el", "en", "y", "a", "los", "las", "un", "una", "por", "con", "que", "se", "del", "al", "lo", "su", "sus", "para", "es", "fue", "son"}


def huella(titulo):
    """Primeras palabras significativas del titular (sin «- Medio» final, tildes ni mayúsculas)."""
    t = re.sub(r"\s[-–—|]\s[^-–—|]{2,40}$", "", str(titulo or ""))
    return " ".join([w for w in _norm(t).split() if w not in _STOP][:10])


def misma_nota(h1, h2):
    """Titulares casi literales (una agencia reproducida por varios medios). Las huellas que empiezan con «?» son de registros antiguos sin titular por medio."""
    if not h1 or not h2 or h1.startswith("?") or h2.startswith("?"):
        return False
    if h1 == h2:
        return True
    a, b = set(h1.split()), set(h2.split())
    return min(len(a), len(b)) >= 4 and len(a & b) / len(a | b) >= .8


def notas_de(e):
    """Notas [medio, segundos, huella] de un evento de prensa; si no las guarda (registros antiguos) se reconstruyen sin inventar copias."""
    n = e.get("notas")
    if n:
        return [list(x) for x in n]
    ms = [m for m in (e.get("medios") or []) if m] or ([e["fuente"]] if e.get("fuente") else [])
    ts = int((e.get("ts") or 0) / 1000)
    if len(ms) <= 1:
        return [[ms[0] if ms else "", ts, huella(e.get("titulo"))]]
    return [[m, ts, "?" + clave_medio(m)] for m in ms]


def une_notas(a, r, tope=40):
    """Suma a `a` las notas de `r` (se llama ANTES de tocar los medios de `a`)."""
    vistos, out = set(), []
    for n in notas_de(a) + notas_de(r):
        k = (clave_medio(n[0]), n[2])
        if k not in vistos:
            vistos.add(k); out.append(n)
    a["notas"] = out[:tope]


def compactar(e):
    """Un hecho con un solo medio no necesita guardar sus notas."""
    n = e.get("notas")
    if n and len({clave_medio(x[0]) for x in n}) < 2:
        e.pop("notas", None)


def origenes(notas, medios=()):
    """Orígenes independientes de prensa. Devuelve [{clave, medio, ts, copias:[medios que copian]}] del más antiguo al más reciente."""
    por = {}
    for n in notas or ():
        m, ts, h = (list(n) + ["", 0, ""])[:3]
        k, nom = clave_medio(m), canon_medio(m)
        if not k or not nom:
            continue
        d = por.setdefault(k, {"clave": k, "medio": nom, "ts": 0, "h": []})
        if ts and (not d["ts"] or ts < d["ts"]):
            d["ts"] = ts
        if h and h not in d["h"]:
            d["h"].append(h)
    for m in medios or ():
        k, nom = clave_medio(m), canon_medio(m)
        if k and nom and k not in por:
            por[k] = {"clave": k, "medio": nom, "ts": 0, "h": []}
    claves = sorted(por, key=lambda k: (por[k]["ts"] or 1e18, k))
    padre = {k: k for k in claves}

    def raiz(x):
        while padre[x] != x:
            padre[x] = padre[padre[x]]; x = padre[x]
        return x
    for i, a in enumerate(claves):
        for b in claves[i + 1:]:
            if any(misma_nota(x, y) for x in por[a]["h"] for y in por[b]["h"]):
                padre[raiz(b)] = raiz(a)
    grupos = {}
    for k in claves:
        grupos.setdefault(raiz(k), []).append(k)
    out = [{"clave": por[ks[0]]["clave"], "medio": por[ks[0]]["medio"], "ts": por[ks[0]]["ts"], "copias": [por[k]["medio"] for k in ks[1:]]} for ks in grupos.values()]
    out.sort(key=lambda o: (o["ts"] or 1e18, o["clave"]))
    return out


def evaluar(n_prensa, familias=()):
    """La regla única: fuentes independientes = familias no periodísticas distintas + orígenes de prensa independientes."""
    fams = {f for f in familias if f and f != "Prensa"}
    n = len(fams) + max(0, int(n_prensa or 0))
    return {"fuentes": n, "nivel": nivel(n)}


# ---------------------------------------------------------------- credibilidad 0–100
_MULT = {}


def cargar_pesos(mult):
    """Multiplicadores por medio aprendidos (clave_medio → factor). Sin tabla, rige el peso editorial inicial."""
    _MULT.clear()
    _MULT.update({k: float(v) for k, v in (mult or {}).items()})


def cargar_aprendizaje(docs):
    """Multiplicadores por medio aprendidos (docs/aprendizaje.json). Sin archivo o con un error se usan los pesos iniciales: aprender nunca detiene el ciclo."""
    try:
        import json, os
        with open(os.path.join(docs, "aprendizaje.json"), encoding="utf-8") as f:
            cargar_pesos(json.load(f).get("pesos") or {})
    except Exception:
        cargar_pesos({})


def peso_inicial(medio):
    """Peso editorial de partida de un medio (agencia o fuente oficial .9; medios nacionales de mayor volumen .7; el resto .5)."""
    m = _norm(medio)
    if any(k in m for k in ("abi agencia", "ministerio", "senamhi", "policia", "gobierno")):
        return .9
    if any(k in m for k in ("red uno", "unitel", "el deber", "los tiempos", "opinion", "la razon", "el dia", "pagina siete", "la patria", "correo del sur", "el potosi", "el diario",
                            "brujula", "vision 360", "atb", "bolivision", "eju")):
        return .7
    return .5


def peso(medio):
    return min(.95, max(.30, peso_inicial(medio) * _MULT.get(clave_medio(medio), 1.0)))


def puntaje(familias, orig, prensa_sin_medio=False):
    """Credibilidad combinada 0–100 = 1 − Π(1 − peso) sobre fuentes independientes (una copia no suma)."""
    p = 1.0
    for f in {f for f in familias if f in PESO_FAMILIA}:
        p *= 1 - PESO_FAMILIA[f]
    for o in orig or ():
        p *= 1 - peso(o["medio"])
    if prensa_sin_medio and not orig:
        p *= 1 - .6
    return round(100 * (1 - p))
