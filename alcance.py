"""Alcance de una cifra: ¿es del suceso o es un balance del país?

Dos comprobaciones sin IA:
1. lo que dice la frase («125 municipios», «en todo el país», «los nueve departamentos», «en Bolivia»);
2. un tope físico para las familias: en los municipios de un suceso no puede haber más familias afectadas que hogares
   (población municipal INE proyectada a 2026, entre 3 personas por hogar).
"""
import json
import os
import re
import unicodedata

# marcas que por sí solas dicen «esto es un total de todo el país o de decenas de municipios»
AMPLIO = re.compile(r"\b(?:en todo el pais|a nivel nacional|en toda bolivia|en todo el territorio|(?:informe|balance|reporte|recuento) nacional|"
                    r"(?:los )?(?:cinco|seis|siete|ocho|nueve|[5-9]) departamentos|(?:sur|resto|oriente|occidente) del pais|(?:distintas|varias|otras) regiones (?:del pais|de bolivia)|(?:[4-9]\d|[12]\d\d|3[0-4]\d) municipios)\b")
PAIS = re.compile(r"\b(?:bolivia|pais)\b")
# cómo nombra una frase a cada departamento
DEPARTAMENTOS = {"la paz": r"la paz|pacen[oa]s?", "santa cruz": r"santa cruz|crucen[oa]s?", "cochabamba": r"cochabamba|cochabambin[oa]s?", "oruro": r"oruro|orureni?[oa]s?",
                 "potosi": r"potosi|potosin[oa]s?", "chuquisaca": r"chuquisaca|chuquisaquen[oa]s?", "tarija": r"tarija|tarijen[oa]s?", "beni": r"beni|benian[oa]s?", "pando": r"pando|pandin[oa]s?"}
_AQUI = os.path.dirname(os.path.abspath(__file__))
_POB = {}


def norm(t):
    s = unicodedata.normalize("NFD", str(t or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def _poblacion():
    if "v" not in _POB:
        try:
            with open(os.path.join(_AQUI, "docs", "poblacion_mun.json"), encoding="utf-8") as f:
                muns = json.load(f)["municipios"]
        except (OSError, ValueError, KeyError):
            muns = {}
        _POB["v"] = {}
        for k, v in muns.items():
            if "|" in k:
                dep, mun = k.split("|", 1)
                for nombre in {mun, mun.split(" - ")[-1]}:           # «Villa Ricardo Mugia - Icla» también es «Icla»
                    _POB["v"][(norm(dep).replace(" ", ""), norm(nombre).replace(" ", ""))] = v.get("p2026") or 0
    return _POB["v"]


def municipios(lugares):
    """De «Sorata, La Paz», «La Paz (departamento)»… quedan los lugares que son un municipio."""
    return [l for l in (lugares or []) if "," in l and "(" not in l]


def hogares(lugares):
    """Hogares (aprox.) de los municipios nombrados; None si no hay municipios o alguno no está en la tabla del INE."""
    total = 0
    for l in municipios(lugares):
        mun, dep = (norm(x).replace(" ", "") for x in l.rsplit(",", 1))
        p = _poblacion().get((dep, mun))
        if not p:
            return None
        total += p
    return int(total / 3) if total else None


def nombra(texto, lugares, deps=()):
    """¿La frase nombra alguno de los municipios o departamentos del suceso?"""
    s = " " + norm(texto) + " "
    sitios = [norm(l.rsplit(",", 1)[0]) for l in municipios(lugares)] + [norm(d) for d in (deps or [])]
    if "la paz" in sitios:
        sitios += ["paz", "paceno", "pacena"]      # los titulares condensados pierden el «La»
    return any(" " + x + " " in s for x in sitios if x)


def ajena(texto, lugares, deps=()):
    """¿La frase habla de otro departamento y no nombra un municipio del suceso? («Diez decesos en La Paz» o «14 entre La Paz y Tarija» no son de Tarija)."""
    propios = {norm(d) for d in (deps or [])}
    if not propios:
        return False
    s = norm(texto)
    return any(d not in propios and re.search(r"\b(?:" + rx + r")\b", s) for d, rx in DEPARTAMENTOS.items()) and not nombra(s, lugares)


def lugar_ajeno(nombre, lugares, deps=()):
    """¿El lugar al que se atribuye una cifra es de otro departamento? («Camiri», «Icla, Chuquisaca», «Chuquisaca y Santa Cruz»)."""
    propios = {norm(d).replace(" ", "") for d in (deps or [])}
    s = norm(nombre)
    if not propios or not s or nombra(s, lugares):
        return False
    if any(d.replace(" ", "") not in propios and re.search(r"\b(?:" + rx + r")\b", s) for d, rx in DEPARTAMENTOS.items()):
        return True
    if re.match(r"(san|santa) ", s):                    # «San José», «Santa María»: nombres que repiten muchas comunidades
        return False
    solo = s.replace(" ", "")
    donde = {dep for dep, mun in _poblacion() if mun == solo}
    return bool(donde) and not donde & propios


def es_balance(texto, lugares, deps=()):
    """¿La cifra de esta frase es un balance más amplio que el suceso?"""
    s = norm(texto)
    if AMPLIO.search(s):
        return True
    return bool(PAIS.search(s)) and not nombra(s, lugares, deps)


def lugar_por_el_medio(lugar, medios, textos):
    """¿El «lugar» salió del nombre de un medio («El Potosí») y lo que se cuenta es de todo el país? Entonces no hay lugar."""
    if "," not in (lugar or ""):
        return False
    mun, dep = (norm(x) for x in lugar.rsplit(",", 1))
    s = [norm(t) for t in textos]
    return (any(mun in norm(m) for m in medios) and not any(nombra(t, [lugar], [dep]) for t in s) and any(AMPLIO.search(t) for t in s))


def otro_departamento(titular, lugar):
    """El titular nombra un solo departamento y el «lugar» está en otro: vale el del titular. «Vía Oruro» o «hacia Cochabamba» no cuentan."""
    if "," not in (lugar or ""):
        return ""
    mun, dep = (norm(x) for x in lugar.rsplit(",", 1))
    s = re.sub(r"\b(?:via|ruta|carretera|camino|tramo|autopista|hacia|rumbo a)\b(?: \w+){0,3}", " ", norm(titular))
    dichos = [d for d, rx in DEPARTAMENTOS.items() if re.search(r"\b(?:" + rx + r")\b", s)]
    return dichos[0] if len(dichos) == 1 and dichos[0] != dep and mun not in norm(titular) else ""


def depura(k, valor, dichos, lugares, deps=()):
    """Devuelve (cifra, dichos_locales). `dichos` = [(indicador, valor, medio, hora, frase)].
    Si la cifra mostrada solo la dicen balances amplios y hay una cifra local, se usa la local. Las familias no pueden superar los hogares."""
    de_k = [d for d in dichos if d[0] == k]
    amplios = [d for d in de_k if es_balance(d[4], lugares, deps) or ajena(d[4], lugares, deps)]
    locales = [d for d in de_k if d not in amplios]
    tope = hogares(lugares) if k == "fam" else None
    if tope:
        locales = [d for d in locales if d[1] <= tope]
    solo_amplio = valor and valor not in [d[1] for d in locales] and valor in [d[1] for d in amplios]
    if tope and valor > tope:
        valor = max((d[1] for d in locales), default=0)
    elif solo_amplio and locales:
        valor = max(d[1] for d in locales)
    fuera = {id(d) for d in amplios} if locales else set()
    if tope:
        fuera |= {id(d) for d in de_k if d[1] > tope}
    return valor, [d for d in dichos if id(d) not in fuera]
