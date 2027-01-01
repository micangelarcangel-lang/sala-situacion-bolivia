# -*- coding: utf-8 -*-
"""Motor único de hechos: convierte la base unificada (prensa, reportes oficiales, avisos, satélite, modelos) en la lista de HECHOS
que muestran TODOS los módulos con las mismas reglas.

Un hecho es algo que ya ocurrió o está ocurriendo en Bolivia (no una alerta, un pronóstico, una acción de prevención ni una nota
explicativa). Para cada nota el clasificador (clasificador.py) decide el tipo de peligro y el estado; aquí se hace el resto:
  · se descartan las notas que no son de riesgo, las que no son un hecho ocurrido y las que no tienen lugar en Bolivia;
  · las notas del mismo hecho se agrupan (mismo tipo, mismo lugar, actividad cercana, titulares parecidos);
  · un mismo desastre por lluvias que llega partido (lluvia, riada, derrumbe; varios municipios) queda como UN hecho, y las cifras que no coinciden
    se muestran con la fuente de cada una;
  · se triangula con la regla única de triangulacion.py (Alta ≥ 3 fuentes independientes, Media 2, Baja 1): cada medio distinto y cada familia
    (aviso oficial, satélite, modelo o reporte oficial en la misma zona y fechas) suma una fuente;
  · se calcula la prioridad (0-100): impacto, número de medios, corroboración y actividad reciente;
  · se listan los hechos dudosos para que una persona los revise (así el modelo aprende).
Salida: docs/hechos.json
"""
import os, re, json, math, time, hashlib
import alcance                          # ¿la cifra es del suceso o es un balance del país?
import clasificador as C
import relevancia as REL               # qué entra a la Sala (una sola regla para el motor y para las listas del sitio)
import triangulacion as TRI              # una sola escala (Alta/Media/Baja) y una sola regla para eventos y hechos

DIA = 86400000
DEPS = ["La Paz", "Cochabamba", "Santa Cruz", "Oruro", "Potosí", "Chuquisaca", "Tarija", "Beni", "Pando"]
# qué fuentes no periodísticas corroboran cada tipo de hecho
CORROBORA = {"geológica": ("sismo", "usgs", "gdacs"), "meteorológica": ("senamhi", "modelo", "gdacs"), "hidrológica": ("senamhi", "caudal", "modelo", "gdacs"),
             "climatológica": ("foco", "sequia", "senamhi", "gdacs"), "biológica": ("epidemiologia",), "tecnológica": ("reporte",), "antropogénica": ("reporte",)}
ROT = {"sismo": "Sismo observado", "usgs": "Sismo (USGS)", "gdacs": "GDACS", "senamhi": "Aviso SENAMHI", "modelo": "Pronóstico del modelo", "caudal": "Caudal GloFAS sobre lo normal",
       "foco": "Focos de calor (satélite)", "sequia": "Índice de sequía", "epidemiologia": "Vigilancia epidemiológica", "reporte": "Reporte oficial"}


def _j(ruta, defecto):
    try:
        return json.load(open(ruta, encoding="utf-8"))
    except Exception:
        return defecto


def subtipo(tipo, texto):
    tx = C.cargar_taxonomia().get("tipos", {}).get(tipo, {}).get("subtipos", {})
    n = C.norm(texto)
    for nombre, rx in tx.items():
        if re.search(rx, n):
            return nombre
    return ""


def _basura(t):
    try:
        import depurar
        return depurar.titular_basura(t)
    except Exception:
        return False


def _enlaces(es, n=4):
    """Notas de prensa del hecho con enlace, un enlace por medio: para que la ficha muestre dónde se informó y para buscar la fotografía del medio."""
    out, vistos = [], set()
    for e in sorted(es, key=lambda e: -((e.get("cifras") or {}).get("notas") or 1)):
        u, med = e.get("url") or "", e.get("fuente") or ""
        if e.get("origen") == "prensa" and u.startswith("http") and med not in vistos:
            vistos.add(med); out.append({"m": med, "u": u})
        if len(out) >= n:
            break
    return out


def fotos_hechos(docs, hechos, ahora, presupuesto=70, max_urls=80):
    """Fotografía principal (og:image) del medio que informa cada hecho reciente; solo se enlaza con su crédito, no se copia. Usa el caché de imagenes.json.
    Todos los hechos de los últimos 5 días son candidatos (los más graves primero, luego los más recientes); en cada ciclo se resuelven los enlaces que aún no están
    en el caché, así la cobertura crece ciclo a ciclo en lugar de repetir siempre los mismos 40 hechos."""
    try:
        import transito
        cand = [h for h in hechos if h["tu"] > ahora - 5 * DIA and h.get("en")]
        cand = cand[:20] + sorted(cand[20:], key=lambda h: -h["tu"])
        tmp = [{"enlaces": [{"medio": x["m"], "titulo": "", "url": x["u"]} for x in h["en"][:3]], "_h": h} for h in cand]
        transito.fotos(docs, tmp, presupuesto, max_hechos=len(tmp), max_urls=max_urls, workers=6)
        n = 0
        for t in tmp:
            if t.get("imagen"):
                t["_h"]["im"] = t["imagen"]; t["_h"]["imc"] = t.get("imagen_medio") or ""; n += 1
        return n
    except Exception:
        return 0


def _titulo(t):
    """Titular legible: sin la institución entre paréntesis de los reportes oficiales ni el nombre del medio al final."""
    return C.limpia_titulo(re.sub(r"\s*\((Ministerio|MSyD)[^)]*\)?\s*$", "", re.sub(r"^\s*20\d{6}\s+", "", t or "")))   # sin fecha pegada al inicio


def _tokens(t):
    return set(w for w in C.norm(t).split() if len(w) >= 5)


# países y ciudades extranjeras frecuentes en la prensa; si la nota los nombra y no nombra un lugar de Bolivia, el hecho no es de Bolivia
EXT = re.compile(r"\b(per[uú]|peruan[oa]s?|chile|chilen[oa]s?|argentin[oa]s?|brasil|brasile[ñn][oa]s?|paraguay|paraguay[oa]s?|uruguay|colombia|colombian[oa]s?|ecuador|venezuela|venezolan\w*|funvisis|estado sucre|"
                 r"m[eé]xic[oa]|mexican[oa]s?|estados unidos|ee\.? ?uu|eeuu|cuba|haiti|hait[ií]|espa[ñn]a|italia|francia|alemania|reino unido|rusia|ucrania|china|india|jap[oó]n|filipinas|indonesia|"
                 r"turqu[ií]a|ir[aá]n|israel|gaza|siria|afganist[aá]n|pakist[aá]n|nigeria|sud[aá]n|etiop[ií]a|piura|lima|el cairo|cairo|egipto|bogot[aá]|manizales|buenos aires|santiago de chile|s[aã]o paulo|"
                 r"madrid|barcelona|nueva york|miami|california|texas|florida|el salvador|salvadore[nñ][oa]s?|guatemala|honduras|nicaragua|costa rica|panam[aá]|puerto rico|republica dominicana)\b")
BOL = re.compile(r"\b(bolivia|bolivian[oa]s?|la paz|el alto|cochabamba|santa cruz|oruro|potos[ií]|sucre|chuquisaca|tarija|beni|pando|trinidad|cobija|yacuiba|tipuani|chapare|yungas)\b")


def extranjero(texto):
    n = C.norm(texto)
    return bool(EXT.search(n)) and not BOL.search(n)


# instituciones y términos propios de Bolivia: una nota sin lugar pero con estas marcas es nacional (p. ej. un reporte de Defensa Civil)
INST = re.compile(r"\b(defensa civil|senamhi|sedes|sedeges|gobernaci[oó]n|alcald[ií]a|municipio|municipal|viceminist\w+|ministerio de|ministro de|abc|siniestros|uagrm|asamblea|gobierno|comunidad(es)?|el niño|nacional)\b")


def _tiene_lugar(e):
    """Hecho en Bolivia: nombra un lugar o un departamento de Bolivia, o una institución boliviana; nunca un país o ciudad extranjeros."""
    tit = e.get("titulo") or ""
    if extranjero(tit) or REL.medio_extranjero(e.get("fuente"), tit):
        return False
    if e.get("origen") == "reporte" or e.get("lugar") or BOL.search(C.norm(tit)):
        return bool(e.get("departamentos")) or e.get("lat") is not None
    return bool(e.get("departamentos")) and bool(INST.search(C.norm(tit)))


CALOR = re.compile(r"\b(?:ola de calor|golpes? de calor|calor extremo)\b")
MUERTE = re.compile(r"\b(?:muert|fallec|mueren?\b|decesos?\b)")


def clasifica_eventos(eventos, preds):
    """Para cada nota de prensa o reporte: (tipo, estado, p_tipo, p_estado). Los reportes oficiales se toman tal cual."""
    out = {}
    for e in eventos:
        if e.get("origen") == "reporte":
            out[e["id"]] = (e.get("categoria") or "ninguno", "ocurrido", 1., 1.)
        elif e.get("origen") == "prensa":
            p = preds.get(e["id"])
            if not p:
                continue
            tipo, pt = p["tipo"], p["p_tipo"]
            if pt < .5 and (e.get("categoria") in C.TIPOS and e.get("categoria") != "otra"):
                tipo = e["categoria"]          # el modelo duda: se conserva la categoría de las reglas
            est, pe = p["estado"], p["p_estado"]
            if pe < .5:
                est = C.estado_regla(e.get("titulo"))[0]
            cf = e.get("cifras") or {}
            if est != "ocurrido" and ((cf.get("fallecidos") or 0) > 0 or (cf.get("heridos") or 0) > 0) and p["estado"] != "prevencion" and pe < .8:
                est = "ocurrido"                # con víctimas informadas no es solo una alerta
            n = C.norm(e.get("titulo"))
            if CALOR.search(n) and "incendio" not in n and (tipo != "ninguno" or MUERTE.search(n)):
                tipo, pt = "meteorológica", max(pt, .9)          # el modelo solía tomarla por sequía o incendio
                if MUERTE.search(n):
                    est = "ocurrido"
            out[e["id"]] = (tipo, est, pt, pe)
    return out


# Un balance («siete muertos en cuatro accidentes») no es un hecho: si se mezcla con uno, le presta todas sus víctimas.
SALDO_VIAL = re.compile(r"\ben (?:dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|varios|\d+) (?:accidentes|hechos de transito)\b|\ben hechos de transito\b|"
                        r"\b(?:dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|\d+) accidentes\b.{0,40}\b(?:vidas|muertos|fallecidos|saldo)\b")


# Un accidente o un incendio ocurre un día: sin un titular casi igual, lo publicado días después es otro. (Si se encadenan, un
# hecho de hace semanas aparece como «de hace horas».) Quedan fuera de la regla los rescates en mina y los incendios forestales.
PUNTUALES = ("antropogénica", "tecnológica")
DURA_DIAS = re.compile(r"\b(?:atrapad|sepultad)[oa]s?\b|\bminer[oa]s?\b|\bsocavon|\bforestal")


def _agrupa(cand):
    """Une notas del mismo hecho: mismo tipo, mismo lugar (municipio o, si no hay, departamento), actividad a menos de 4 días y titulares parecidos.
    Un reporte oficial se une a las notas del mismo lugar y tipo sin exigir parecido de titulares."""
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
        V = TfidfVectorizer(preprocessor=C.norm, sublinear_tf=True).fit([c["e"].get("titulo", "") for c in cand])
        M = cosine_similarity(V.transform([c["e"].get("titulo", "") for c in cand]))
    except Exception:
        M = None
    cand = sorted(range(len(cand)), key=lambda i: cand[i]["e"]["ts"]), cand
    orden, cand = cand
    grupos = []   # cada grupo: {"idx": [...], "tipo", "lug", "t0", "t1"}
    for i in orden:
        c = cand[i]; e = c["e"]
        lug = e.get("lugar") or (e.get("departamentos") or [""])[0]
        mejor = None
        tn = C.norm(e.get("titulo") or "")
        clase = "saldo" if SALDO_VIAL.search(tn) else "calor" if c["tipo"] == "meteorológica" and CALOR.search(tn) else ""
        agua = c["tipo"] in AGUA
        varios_m = agua and len(_nombrados(tn, _municipios())) >= 2
        if varios_m:
            lug = ""
        for g in grupos:
            if g["tipo"] != c["tipo"] or g["clase"] != clase:
                continue
            # cada municipio tiene su propia dinámica: lo de uno no se une con lo de otro, ni con un balance de varios
            if agua and not clase and ((_propio(lug) and _propio(g["lug"]) and lug != g["lug"]) or (varios_m and _propio(g["lug"])) or (g["varios"] and _propio(lug))):
                continue
            ult = max(cand[j]["e"].get("ts_ult", cand[j]["e"]["ts"]) for j in g["idx"]); ini = min(cand[j]["e"]["ts"] for j in g["idx"])
            if max(0, max(e["ts"], ini) - min(e.get("ts_ult", e["ts"]), ult)) > 4 * DIA:
                continue
            mismo_lugar = bool(lug) and lug == g["lug"]
            dep_ig = bool(set(e.get("departamentos") or []) & g["deps"])
            if clase:           # calor y balances viales: un solo hecho por departamento, el que tuvo actividad más reciente
                m = (e.get("cifras") or {}).get("fallecidos") or 0     # calor: el mismo saldo de muertes es el mismo suceso aunque la nota se haya ubicado en otro departamento
                mismo_saldo = clase == "calor" and m >= 3 and any(((cand[j]["e"].get("cifras") or {}).get("fallecidos") or 0) == m for j in g["idx"])
                if (dep_ig or mismo_saldo) and e["ts"] - ult <= 2 * DIA and (mejor is None or ult > reciente):
                    mejor, reciente = g, ult
                continue
            sim = max((M[i][j] for j in g["idx"]), default=0) if M is not None else 0
            if c["tipo"] in PUNTUALES and e["ts"] - ini > 2 * DIA and sim < .45 and not DURA_DIAS.search(tn):
                continue
            oficial = e.get("origen") == "reporte" or g["oficial"]
            if (mismo_lugar and (sim >= .18 or oficial)) or (dep_ig and sim >= .45):
                mejor = g; break
        if mejor is None:
            mejor = {"idx": [], "tipo": c["tipo"], "lug": lug, "deps": set(), "oficial": False, "clase": clase, "varios": varios_m}; grupos.append(mejor)
        mejor["idx"].append(i); mejor["deps"] |= set(e.get("departamentos") or []); mejor["oficial"] = mejor["oficial"] or e.get("origen") == "reporte"
        if lug and not mejor["lug"] and not mejor["varios"]:
            mejor["lug"] = lug
    return [[cand[i] for i in g["idx"]] for g in grupos]


# ---------------------------------------------------------------- un mismo desastre, un solo hecho
# Las lluvias fuertes llegan a la prensa como «lluvia», «riada», «inundación» o «derrumbe», y desde varios municipios a la vez. Dos grupos de ese tipo
# son el mismo desastre si comparten departamento, tienen actividad a ≤ 48 h, están a ≤ 150 km y además son del mismo municipio o algún titular
# nombra juntos a los dos municipios. No se unen por «mismo departamento» a secas: eso mezclaría hechos distintos.
AGUA = {"hidrológica": None, "meteorológica": ("", "lluvia", "granizo"), "geológica": ("", "derrumbe")}
HUECO_MS, RADIO_KM = 48 * 3600000, 150
ATRAPADOS = re.compile(r"\b(?:atrapad|sepultad)[oa]s?\b")
MINA = re.compile(r"\b(?:minas?|miner[oa]s?|socav[oó]n(?:es)?)\b")
NOMBRE_AMENAZA = (("lluvia", "lluvias"), ("granizo", "granizo"), ("riada", "riadas"), ("inundación", "inundaciones"), ("derrumbe", "derrumbes"))
_MUN = {}


def _municipios():
    """Nombres de municipio que sirven para saber si un titular los nombra: únicos, de 5 letras o más y que no sean además un departamento o una palabra común."""
    if "v" not in _MUN:
        g = _j(os.path.join(os.path.dirname(os.path.abspath(__file__)), "geo.json"), {})
        nombres = [C.norm(u["n"]) for u in g.get("mun", [])]
        try:
            from busqueda import COMUNES
        except Exception:
            COMUNES = {"mineros", "presto"}
        fuera = {C.norm(d) for d in DEPS} | set(COMUNES)
        _MUN["v"] = {n for n in nombres if len(n) >= 5 and nombres.count(n) == 1 and n not in fuera}
    return _MUN["v"]


CAPITAL = {"La Paz": "Nuestra Señora de La Paz", "Santa Cruz": "Santa Cruz de la Sierra", "Cochabamba": "Cochabamba", "Oruro": "Oruro", "Potosí": "Potosí", "Chuquisaca": "Sucre",
           "Tarija": "Tarija", "Beni": "Trinidad", "Pando": "Cobija"}


def _centro(lugar):
    """Punto de un municipio («Villa Montes, Tarija»), tomado de su polígono; {} si no está."""
    if "c" not in _MUN:
        g = _j(os.path.join(os.path.dirname(os.path.abspath(__file__)), "geo.json"), {})
        _MUN["c"] = {}
        for u in g.get("mun", []):
            partes = u.get("g") or []
            if u.get("t") == "MultiPolygon":
                partes = [p[0] for p in partes if p]
            else:
                partes = partes[:1]
            if partes:
                anillo = max(partes, key=len)
                _MUN["c"][(C.norm(u["n"]), C.norm(u.get("d") or ""))] = {"lat": round(sum(p[1] for p in anillo) / len(anillo), 3), "lon": round(sum(p[0] for p in anillo) / len(anillo), 3)}
    if "," not in (lugar or ""):
        return {}
    mun, dep = lugar.rsplit(",", 1)
    return _MUN["c"].get((C.norm(mun), C.norm(dep)), {})


def _titulares(es):
    for e in es:
        yield e.get("titulo") or ""
        for n in e.get("notas") or []:
            if len(n) > 2:
                yield n[2]


def _nombrados(texto, nombres):
    s = " " + C.norm(texto) + " "
    return frozenset(n for n in nombres if " " + n + " " in s)


def _muni(lugar):
    return C.norm(lugar.rsplit(",", 1)[0]) if "," in (lugar or "") else ""


def _propio(lugar):
    """¿Es un municipio concreto? «La Paz (departamento)» o «La Paz, La Paz» (el nombre del departamento usado como lugar) no lo son."""
    return "," in (lugar or "") and C.norm(lugar.rsplit(",", 1)[0]) != C.norm(lugar.rsplit(",", 1)[1])


REGION = re.compile(r"(?<!zona )\b(norte|sur|este|oeste) (?:de )?(?:la )?(paz|pacen[oa]|cochabamb\w*|santa cruz|crucen[oa]|oruro|orurenn?[oa]|potosi\w*|chuquisa\w*|tarij\w*|beni\w*|pand\w*)\b")


def _regiones(es):
    """Zonas nombradas en los titulares («norte paceño»): así un reporte que no nombra municipios se reconoce como del mismo desastre."""
    fam = {"pace": "paz", "cruc": "santa cruz", "oror": "oruro"}
    out = set()
    for t in _titulares(es):
        for d, z in REGION.findall(C.norm(t)):
            out.add((d, fam.get(z[:4], z[:5])))
    return out


def _familias(es):
    return {v for v in (((e.get("cifras") or {}).get("familias") or 0) for e in es) if v >= 100}


def _km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def _notas_de_grupo(g):
    return sum(((c["e"].get("cifras") or {}).get("notas") or 1) for c in g)


def _une_desastres(grupos):
    """Funde los grupos que son el mismo desastre. Devuelve [{"g": notas, "base": grupo principal, "lugares": [municipios], "amenazas": {subtipos}}]."""
    info = []
    for g in grupos:
        es = [c["e"] for c in g]; tipo = g[0]["tipo"]
        sub = subtipo(tipo, " ".join(e.get("titulo", "") for e in es))
        info.append({"sub": sub, "tipo": tipo, "agua": tipo in AGUA and (AGUA[tipo] is None or sub in AGUA[tipo]),
                     "deps": {d for e in es for d in (e.get("departamentos") or [])},
                     "lugares": {e["lugar"] for e in es if _propio(e.get("lugar")) and len(_nombrados(e.get("titulo") or "", _municipios())) < 2},
                     "t0": min(e["ts"] for e in es), "t1": max(e.get("ts_ult") or e["ts"] for e in es),
                     "pts": [(e["lat"], e["lon"]) for e in es if e.get("lat") is not None and e.get("lon") is not None and _propio(e.get("lugar"))],
                     "regiones": _regiones(es), "familias": _familias(es)})
    nombres = {_muni(l) for i in info if i["agua"] for l in i["lugares"]} & _municipios()
    for i, g in zip(info, grupos):
        es = [c["e"] for c in g]
        i["juntos"] = {m for m in (_nombrados(t, nombres) for t in _titulares(es)) if 2 <= len(m) <= 5} if i["agua"] else set()     # > 5: es un resumen nacional
        i["mun"] = {_muni(l) for l in i["lugares"]} & nombres

    padre = list(range(len(grupos)))

    def raiz(x):
        while padre[x] != x:
            padre[x] = padre[padre[x]]; x = padre[x]
        return x

    def cerca_en_tiempo(a, b):
        return max(0, max(a["t0"], b["t0"]) - min(a["t1"], b["t1"])) <= HUECO_MS

    agua = [n for n, i in enumerate(info) if i["agua"]]
    for x, n in enumerate(agua):
        for m in agua[x + 1:]:
            a, b = info[n], info[m]
            if not (a["deps"] & b["deps"]) or not cerca_en_tiempo(a, b):
                continue
            if a["pts"] and b["pts"] and min(_km(p, q) for p in a["pts"] for q in b["pts"]) > RADIO_KM:
                continue
            if (a["lugares"] & b["lugares"]) or (not a["lugares"] and not b["lugares"]):
                padre[raiz(m)] = raiz(n)
    # consecuencia dentro de la zona del desastre: personas atrapadas que el modelo archivó como hecho tecnológico (p. ej. una mina anegada)
    tit = [[C.norm(t) for t in _titulares([c["e"] for c in g])] for g in grupos]
    atrapa = [any(ATRAPADOS.search(t) for t in ts) for ts in tit]
    mina = [any(MINA.search(t) for t in ts) for ts in tit]
    for n, i in enumerate(info):
        if i["tipo"] != "tecnológica" or not (atrapa[n] or mina[n]):
            continue
        for m in agua:
            # un muerto «en mina» del mismo municipio es del desastre si este tiene mineros atrapados
            if atrapa[m] and (atrapa[n] or mina[m]) and (i["lugares"] & info[m]["lugares"]) and cerca_en_tiempo(i, info[m]):
                padre[raiz(n)] = raiz(m)
                break

    juntos = {}
    for n in range(len(grupos)):
        juntos.setdefault(raiz(n), []).append(n)
    out = []
    for miembros in juntos.values():
        miembros.sort(key=lambda n: (not info[n]["agua"], not info[n]["lugares"], -_notas_de_grupo(grupos[n])))
        peso = {}
        for n in miembros:
            for c in grupos[n]:
                lu = c["e"].get("lugar") or ""
                if _propio(lu) and not (info[n]["agua"] and len(_nombrados(c["e"].get("titulo") or "", _municipios())) >= 2):
                    peso[lu] = peso.get(lu, 0) + ((c["e"].get("cifras") or {}).get("notas") or 1)
        out.append({"g": [c for n in miembros for c in grupos[n]], "base": grupos[miembros[0]], "lugares": sorted(peso, key=lambda l: -peso[l]), "unido": len(miembros) > 1,
                    "amenazas": {info[n]["sub"] for n in miembros if info[n]["agua"]}})
    return out


SUCESO_GRANDE = 30       # notas que el agente de IA juzgó del mismo suceso para que mande sobre las reglas de titulares


def _une_por_expediente(grupos, exps):
    """El agente de IA ya juzgó nota por nota qué es de cada suceso grande: esos grupos son un solo hecho,
    aunque algún titular se haya ubicado mal (un medio tomado por lugar, «Bolivia» sin más)."""
    for x in exps:
        notas = [n for n in x.get("notas") or [] if n.get("d") == "mismo"]
        if len(notas) < SUCESO_GRANDE:
            continue
        urls = {u for n in notas for u in (n.get("u"), n.get("u0")) if u}
        ids = set(x.get("hechos") or [])

        def suyo(d_):
            us = [c["e"].get("url") for c in d_["g"] if c["e"].get("url")]
            return any(c["e"]["id"] in ids for c in d_["g"]) or bool(us) and 2 * sum(u in urls for u in us) >= len(us)
        suyos = [d_ for d_ in grupos if suyo(d_)]
        if not suyos:
            continue
        p = next((d_ for d_ in suyos if any(c["e"]["id"] == x.get("id") for c in d_["g"])), max(suyos, key=lambda d_: len(d_["g"])))
        lugares = [l for l in x.get("lugares") or [] if "," in l and "(" not in l] or p["lugares"]
        calor = any(CALOR.search(C.norm(c["e"].get("titulo"))) for c in p["base"])
        if len(lugares) >= 2 and not calor:
            nuevos, absorbidos = _por_municipio(suyos, lugares, x.get("cifras") or {})
            grupos = [d_ for d_ in grupos if not any(d_ is s for s in absorbidos)] + nuevos
            continue
        uno = dict(p, g=[c for d_ in suyos for c in d_["g"]], unido=True, lugares=lugares, sitios=alcance.municipios(x.get("lugares")),
                   amenazas=set().union(*(d_["amenazas"] for d_ in suyos)), cifras=(x.get("cifras") or {}).get("Toda la emergencia") or {})
        if calor:       # la ola de calor es de una región, no de un municipio: un hecho del departamento con el balance del suceso
            uno.update(lugares=[], sitios=[], balance=True, departamentos=sorted({l.rsplit(",", 1)[1].strip() for l in lugares if "," in l}))
        grupos = [d_ for d_ in grupos if not any(d_ is s for s in suyos)] + [uno]
    return grupos


def _junta(ds, **extra):
    p = max(ds, key=lambda d_: (not _mal_puesto(d_), _notas_de_grupo(d_["g"])))
    return dict(p, g=[c for d_ in ds for c in d_["g"]], unido=p["unido"] or len(ds) > 1, amenazas=set().union(*(d_["amenazas"] for d_ in ds)), **extra)


def _mal_puesto(d_):
    """¿El grupo está en un municipio que ninguno de sus titulares nombra? (ubicador confundido: un medio, «en Bolivia»)."""
    muns = {_muni(l) for l in d_["lugares"]}
    return bool(muns) and not any(_nombrados(t, muns) for t in _titulares([c["e"] for c in d_["g"]]))


def _por_municipio(suyos, lugares, cifras):
    """Los grupos de un suceso que abarca varios municipios: cada municipio conserva sus notas; lo general de su departamento queda como balance aparte.
    Devuelve (nuevos, absorbidos): lo de otros departamentos o municipios se deja como estaba."""
    out, usados = [], set()
    for lug in lugares:
        propios = [d_ for d_ in suyos if id(d_) not in usados and d_["lugares"][:1] == [lug]]
        if propios:
            usados.update(id(d_) for d_ in propios)
            out.append(_junta(propios, lugares=[lug], sitios=[lug], cifras=cifras.get(lug.rsplit(",", 1)[0]) or {}))
    deps = {l.rsplit(",", 1)[1].strip() for l in lugares}
    resto = [d_ for d_ in suyos if id(d_) not in usados
             and (_mal_puesto(d_) or not d_["lugares"] and {x for c in d_["g"] for x in c["e"].get("departamentos") or []} <= deps)]
    if resto:
        usados.update(id(d_) for d_ in resto)
        out.append(_junta(resto, lugares=[], sitios=[], balance=True, departamentos=sorted(deps), cifras=cifras.get("Toda la emergencia") or {}))
    return out, [d_ for d_ in suyos if id(d_) in usados]


def _lista(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


def _titulo_desastre(amenazas, lugares):
    """«Riadas y derrumbes en Mapiri, Tipuani y Sorata (La Paz)»: dice qué pasa y dónde, no solo el titular de un medio."""
    que = [p for s, p in NOMBRE_AMENAZA if s in amenazas] or ["lluvias"]
    muns = [l.rsplit(",", 1)[0].strip() for l in lugares]
    donde = _lista(muns) if len(muns) <= 3 else f"{', '.join(muns[:3])} y {len(muns) - 3} municipio{'s' if len(muns) > 4 else ''} más"
    t = f"{_lista(que)} en {donde} ({lugares[0].rsplit(',', 1)[1].strip()})"
    return t[0].upper() + t[1:]


REDES = {"instagram", "facebook", "tiktok", "youtube", "twitter", "x", "whatsapp", "telegram"}
NOMNIV = ["Verde", "Amarilla", "Naranja", "Roja"]


def _dichos(es):
    """Cada cifra que dice un titular: (indicador, valor, medio, hora_ms, titular). Las redes sociales no cuentan como fuente de una cifra."""
    try:
        import informe_hecho as ih
    except Exception:
        return []
    num = r"(\d{1,4}|" + "|".join(sorted(ih.NUM, key=len, reverse=True)) + r")"
    rx_atr = re.compile(r"\b" + num + r" (?:(?:mineros|personas|trabajadores|cooperativistas|obreros|comunarios|pasajeros) )?(?:(?:siguen|estan|permanecen|quedan|quedaron) )?atrapad")
    out = []
    for e in es:
        if e.get("origen") != "prensa":
            continue
        for n in e.get("notas") or []:
            medio = TRI.canon_medio(n[0]) if len(n) > 2 else ""
            if not medio or C.norm(medio) in REDES or not n[1]:
                continue
            texto, ms = n[2], n[1] * 1000 if n[1] < 1e11 else n[1]
            f, h = ih.cifras(texto)
            for k, v in (("fal", f), ("her", h), ("fam", ih.afectacion(texto)[0])):
                if v:
                    out.append((k, v, medio, ms, texto))
            m = rx_atr.search(C.norm(texto))
            if m:
                v = int(m.group(1)) if m.group(1).isdigit() else ih.NUM[m.group(1)]
                if v > 1:
                    out.append(("atr", v, medio, ms, texto))
    return out


def _resume(dichos, ficha):
    """(discrepancias, atrapados). Cuenta lo último que dijo cada medio en las últimas 24 h (las cifras crecen con las horas) más la fuente de la cifra
    que muestra la ficha, para que se pueda rastrear."""
    dif, atr = {}, 0
    for k in ("fal", "her", "fam", "atr"):
        de_k = sorted((d for d in dichos if d[0] == k), key=lambda d: d[3])
        if not de_k:
            continue
        lim = de_k[-1][3] - DIA
        ultimo = {}
        for d in de_k:
            if d[3] >= lim:
                ultimo[d[2]] = (d[1], d[3])
        por_valor = {}
        for medio, (v, ms) in sorted(ultimo.items(), key=lambda x: x[1][1]):
            por_valor[v] = [v, medio, ms]
        visto = ficha.get(k) or 0
        if visto and visto not in por_valor:
            de = [d for d in de_k if d[1] == visto]
            if de:
                por_valor[visto] = [visto, de[-1][2], de[-1][3]]
        if k == "atr":
            atr = de_k[-1][1]
        if len(por_valor) > 1:
            dif[k] = sorted(por_valor.values(), key=lambda x: -x[0])[:6]
    return dif, atr


def _regional(texto, mun):
    """¿La frase habla de una zona, del país o de otros municipios?"""
    t = C.norm(texto)
    return bool(REGION.search(t) or alcance.AMPLIO.search(alcance.norm(texto)) or _nombrados(t, _municipios()) - {mun})


def _devuelve_prestadas(hechos, dichos, ahora):
    """Un municipio no se queda con una cifra que ningún titular que lo nombre dice, si es la del desastre mayor o solo la da una nota regional."""
    grandes = [h for h in hechos if h.get("lus")]
    for h in hechos:
        if h.get("lus") or not _propio(h["lu"]) or h["t"] not in AGUA:
            continue
        mun = _muni(h["lu"])
        propios = [d for d in dichos[h["id"]] if " " + mun + " " in " " + C.norm(d[4]) + " "]
        del_grande = {(d[0], d[1]) for g in grandes if set(h["d"]) & set(g["d"]) and max(0, max(h["ts"], g["ts"]) - min(h["tu"], g["tu"])) <= HUECO_MS for d in dichos[g["id"]]}
        cambio = False
        for k in ("fal", "fam"):
            if not h[k] or any(d[0] == k and d[1] == h[k] for d in propios):
                continue
            apoyos = [d for d in dichos[h["id"]] if d[0] == k and d[1] == h[k]]
            if (k, h[k]) in del_grande or apoyos and all(_regional(d[4], mun) for d in apoyos):
                h[k] = max((d[1] for d in propios if d[0] == k), default=0)
                cambio = True
        if not cambio:
            continue
        if h["fal"] < 3 and h["fam"] < 100 and not h["dec"]:
            h["nv"] = min(h["nv"], 1)
        if h["nt"]:
            h["nt"] = NOMNIV[min(h["nv"], 3)] + " (preliminar)"
        dif, atr = _resume(propios, h)
        h.pop("cx", None); h.pop("atr", None)
        if dif:
            h["cx"] = dif
        if atr:
            h["atr"] = atr
        h["pr"] = prioridad(h, ahora)


def _corrobora(g_tipo, deps, t0, t1, otros):
    """Fuentes no periodísticas del mismo tipo, en el mismo departamento (o nacionales) y en fechas cercanas."""
    res, vistos = [], set()
    ori = CORROBORA.get(g_tipo, ())
    for o in otros:
        if o["origen"] not in ori or (o.get("categoria") != g_tipo and o["origen"] not in ("gdacs", "modelo")):
            continue
        od = set(o.get("departamentos") or [])
        if od and deps and not (od & deps):
            continue
        ventana = 15 * DIA if o["origen"] in ("sequia", "caudal") else 3 * DIA
        if o.get("origen") == "senamhi":
            c = o.get("cifras") or {}
            if not (o["ts"] - ventana <= t1 and (o.get("ts_ult") or o["ts"]) + ventana >= t0):
                continue
        elif not (o["ts"] - ventana <= t1 and o["ts"] + ventana >= t0):
            continue
        if o["origen"] in vistos:
            continue
        vistos.add(o["origen"]); res.append({"o": o["origen"], "r": ROT.get(o["origen"], o["origen"]), "t": (o.get("titulo") or "")[:90]})
    return res


# icono de mapa según tipo y subtipo (claves de MAPAZ.ICO)
ICONO = {"geológica": {"sismo": "sis", "derrumbe": "der", "volcán": "der", "": "der"}, "meteorológica": {"lluvia": "llu", "granizo": "gra", "viento": "vie", "frío": "fri", "calor": "cal", "": "otr"},
         "hidrológica": {"": "inu"}, "climatológica": {"incendio forestal": "fue", "sequía": "seq", "": "seq"}, "biológica": {"": "bio"},
         "tecnológica": {"explosión": "exp", "incendio": "inc", "colapso": "col", "derrame": "dre", "industrial": "ind", "": "ind"}, "antropogénica": {"": "tra"}}


def icono(tipo, sub):
    d = ICONO.get(tipo, {})
    return d.get(sub) or d.get("") or "otr"


def prioridad(h, ahora):
    horas = max(0, (ahora - h["tu"]) / 3600000)
    rec = 1. if horas < 12 else .75 if horas < 48 else .4 if horas < 24 * 7 else .1
    s = 22 * (h["nv"] / 3.) + 22 * min(1., h["m"] / 6.) + 14 * min(1., (h["fam"] or 0) / 200.) + 12 * min(1., ((h["fal"] or 0) * 3 + (h["her"] or 0)) / 10.) + (10 if h["of"] else 0) + 10 * min(1., len(h["co"]) / 2.) + 10 * rec
    return int(round(min(100, s)))


def construir(eventos, preds, ahora=None, dias=30, expedientes=()):
    ahora = ahora or int(time.time() * 1000)
    cls = clasifica_eventos(eventos, preds)
    otros = [e for e in eventos if e.get("origen") not in ("prensa", "reporte")]
    cand = []
    for e in eventos:
        if e["id"] not in cls or e["ts"] < ahora - dias * DIA * 2:
            continue
        tipo, est, pt, pe = cls[e["id"]]
        if e.get("origen") == "prensa" and _basura(e.get("titulo")):
            continue                        # texto de menú, dirección, clima o botón «en vivo»: no es una noticia
        if e.get("origen") == "prensa" and len(re.findall(r"\w+", e.get("titulo") or "")) <= 4 and not subtipo(tipo, e.get("titulo") or ""):
            continue                        # rótulo de 4 palabras o menos sin nada que lo identifique como hecho («Concejo de la paz»): no es un titular
        if tipo == "ninguno" or est != "ocurrido" or not _tiene_lugar(e) or (e.get("ts_ult") or e["ts"]) < ahora - dias * DIA:
            continue
        cf = e.get("cifras") or {}
        if e.get("origen") == "prensa" and REL.es_delito(e.get("titulo"), tipo, cf.get("fallecidos"), cf.get("heridos")):
            continue                        # un crimen de la misma ciudad no es parte del accidente, ni le suma muertos, ni lo vuelve reciente
        cand.append({"e": e, "tipo": tipo, "pt": pt, "pe": pe})
    hechos, dichos = [], {}
    for d_ in _une_por_expediente(_une_desastres(_agrupa(cand)), expedientes):
        g = d_["g"]; es = [c["e"] for c in g]; tipo = d_["base"][0]["tipo"]
        principal = [c["e"] for c in d_["base"]]                 # el grupo con más notas da identidad, ubicación y tipo (así el hecho no cambia de clave al sumar otros)
        calor = tipo == "meteorológica" and any(CALOR.search(C.norm(e.get("titulo"))) for e in principal)
        varios = d_["unido"] and len(d_["lugares"]) > 1
        rep = [e for e in es if e.get("origen") == "reporte"]
        base = (rep or sorted(principal, key=lambda e: -((e.get("cifras") or {}).get("notas") or 1)))[0]
        deps = set(d_.get("departamentos") or [d for e in es for d in (e.get("departamentos") or [])])
        if "cifras" in d_ and d_["lugares"]:    # unido por el agente: el lugar y las cifras salen de su expediente, no de un titular mal ubicado
            deps = {l.rsplit(",", 1)[1].strip() for l in d_["lugares"] if "," in l} or deps
        prensa = [e for e in es if e.get("origen") == "prensa"]
        nombres = {}
        for e in prensa:                    # medios de prensa distintos (un medio con dos nombres cuenta una vez); la fuente oficial no es un «medio»
            for m in (e.get("medios") or [e.get("fuente")]):
                if m and TRI.canon_medio(m):
                    nombres.setdefault(TRI.clave_medio(m), TRI.canon_medio(m))
        medios = sorted(nombres.values())
        md_todos = [n[0] for e in prensa for n in e.get("notas") or [] if n] + medios
        t0, t1 = min(e["ts"] for e in es), max(e.get("ts_ult") or e["ts"] for e in es)
        cf = lambda k: max(((e.get("cifras") or {}).get(k) or 0) for e in es)
        con_lat = [e for e in principal if e.get("lat") is not None]
        loc = (rep or con_lat or principal)[0]
        sitios = d_.get("sitios") or (d_["lugares"] if tipo in AGUA and d_["unido"] and len(d_["lugares"]) == 1 else [])
        if sitios and not rep and loc.get("lugar") not in sitios:     # el expediente dice dónde fue: el punto va ahí, no donde lo puso un titular
            loc = next((e for e in es if e.get("lugar") == sitios[0] and e.get("lat") is not None), None) or dict(_centro(sitios[0]), lugar=sitios[0])
        nivel = max((e.get("nivel") or 0) for e in es)
        notas = sum(((e.get("cifras") or {}).get("notas") or 1) for e in es if e.get("origen") != "reporte")
        if calor:                                    # el titular más grave encabeza; «lluvia» de un pronóstico no le cambia el subtipo
            base = max(principal, key=lambda e: ((e.get("cifras") or {}).get("fallecidos") or 0, (e.get("cifras") or {}).get("notas") or 1))
            if base.get("lat") is not None and not sitios:
                loc = base                           # el punto del mapa es el del titular que encabeza
        h = {"id": base["id"], "t": tipo, "s": "calor" if calor else subtipo(tipo, " ".join(e.get("titulo", "") for e in principal)),
             "ti": _titulo_desastre(d_["amenazas"], d_["lugares"]) if d_["unido"] and len(d_["amenazas"] - {""}) >= 2 and d_["lugares"] and not calor else _titulo(base.get("titulo")),   # en la ola de calor encabeza el titular más grave, no «Lluvias»
             "lu": loc.get("lugar") or "", "d": sorted(deps), "la": loc.get("lat"), "lo": loc.get("lon"), "ts": t0, "tu": t1, "n": notas, "m": len(medios), "md": medios[:8],
             "of": bool(rep), "nv": nivel, "nt": base.get("nivel_txt") or "", "fam": cf("familias"), "fal": cf("fallecidos"), "her": cf("heridos"), "dec": any((e.get("cifras") or {}).get("declaratoria") for e in es),
             "p": [round(min(c["pt"] for c in g), 2), round(min(c["pe"] for c in g), 2)], "u": next((e.get("url") for e in es if e.get("url") and e.get("origen") == "prensa"), ""),
             "fr": (rep[0].get("fuente_citada") if rep else ""), "ids": [e["id"] for e in es][:40], "ia": any(e.get("ia") for e in es), "en": _enlaces(es)}
        if varios:
            h["lus"] = d_["lugares"]
        if d_.get("balance"):
            h["bal"] = 1
        for k, c in (("fal", "fallecidos"), ("her", "heridos"), ("fam", "familias")):
            if (d_.get("cifras") or {}).get(c):
                h[k] = d_["cifras"][c]["v"]                  # cifra triangulada, con su fuente en el informe
        dichos[h["id"]] = dd = _dichos(es)
        if varios:                                               # no se compara la cifra de un solo municipio con el total del desastre
            nombres = {_muni(l) for l in d_["lugares"]} & _municipios()
            dd = [d for d in dd if d[0] == "atr" or len(_nombrados(d[4], nombres)) != 1]
        if not sitios and not rep:      # balance del país o lugar mal puesto: el titular manda sobre el punto que puso el ubicador
            otro = alcance.otro_departamento(h["ti"], h["lu"])
            if alcance.AMPLIO.search(alcance.norm(h["ti"])) or alcance.lugar_por_el_medio(h["lu"], md_todos, [n[2] for e in prensa for n in e.get("notas") or [] if len(n) > 2]):
                h["lu"], h["la"], h["lo"], h["d"], deps = "", None, None, [], set()
            elif otro:
                real = next(d for d in DEPS if alcance.norm(d) == otro)
                h["lu"], h["d"], deps = real + " (departamento)", [real], {real}
                h.update(_centro(f"{CAPITAL[real]}, {real}") or {"lat": None, "lon": None})
                h["la"], h["lo"] = h.pop("lat"), h.pop("lon")
        if tipo in AGUA and not sitios and not rep and len(deps) == 1 and (
                not d_["lugares"] and (d_.get("balance") or _propio(h["lu"]) or len(_nombrados(h["ti"], _municipios())) >= 2 or "departament" in C.norm(h["ti"]))
                or calor and _propio(h["lu"]) and not _nombrados(h["ti"], {_muni(h["lu"])})):
            real = next(iter(deps))                  # balance de varios municipios: es del departamento, no del primero que nombra el titular
            if real in CAPITAL:
                c_ = _centro(f"{CAPITAL[real]}, {real}")
                h["lu"], h["la"], h["lo"] = real + " (departamento)", c_.get("lat"), c_.get("lon")
        elif tipo in AGUA and len(d_["lugares"]) == 1:
            suyo = {_muni(d_["lugares"][0])}         # las cifras de un titular que nombra otros municipios no son de este
            dd = dichos[h["id"]] = [d for d in dd if d[0] == "atr" or _nombrados(d[4], _municipios()) <= suyo]
        donde = h.get("lus") or ([h["lu"]] if h["lu"] else [])
        for k in ("fal", "her", "fam"):                      # un balance del país no es la cifra del suceso
            h[k], dd = alcance.depura(k, h[k], dd, donde, h["d"])
        dif, atr = _resume(dd, h)
        if dif:
            h["cx"] = dif                                        # cifras que no coinciden entre fuentes: [valor, medio, hora]
        if atr:
            h["atr"] = atr
        h["co"] = _corrobora(tipo, deps, t0, t1, otros)
        orig = TRI.origenes([n for e in prensa for n in TRI.notas_de(e)], medios)
        fams = {TRI.familia(c["o"]) for c in h["co"]} | ({"Oficial nacional"} if rep else set())
        tri = TRI.evaluar(len(orig), fams)
        h["fi"] = tri["fuentes"]; h["nc"] = tri["nivel"]; h["pu"] = TRI.puntaje(fams, orig)      # fuentes independientes · nivel (Alta/Media/Baja) · credibilidad 0–100
        h["_or"] = [[o["clave"], o["medio"], o["ts"], list(o["copias"])] for o in orig]          # privado: lo usa aprendizaje.py (quién publicó primero y quién copió) y no se publica
        if not rep and es_balance(h):
            continue                                       # total del país o del año: no es un hecho de ahora
        h["ic"] = icono(tipo, h["s"])
        h["k"] = hashlib.sha1(f'{tipo}|{C.norm(h["lu"] or (h["d"] or [""])[0])}|{time.strftime("%Y-%m-%d", time.gmtime(min(e["ts"] for e in principal) / 1000 - 4 * 3600))}'.encode()).hexdigest()[:10]
        h["pr"] = prioridad(h, ahora)
        if REL.es_de_sala(h["ti"], h["t"], h.get("fal"), h.get("her"), h.get("fam")):
            hechos.append(h)
    _devuelve_prestadas(hechos, dichos, ahora)
    hechos.sort(key=lambda h: (-h["pr"], -h["tu"]))
    return hechos


# totales del año o de todo el país: sirven de contexto, no son un hecho que esté ocurriendo
ANUAL = re.compile(r"\ben lo que va\b|\bgestion 20\d\d\b|\bacumulad|\bbalance anual\b|\b(?:efectos?|eventos?) (?:del?|por) (?:el )?(?:super )?(?:fenomeno (?:de )?)?(?:el )?nino\b")
NACIONAL = re.compile(r"\ben bolivia\b|\bpais\b|\b\d{2,3} municipios\b")
# llevar o prometer ayuda es respuesta, no un hecho nuevo
AYUDA = re.compile(r"\b(?:entrega|envia|distribuye|reparte)\w* (?:un |una |los |las )?(?:camion|cisterna|alimentos|ayuda|viveres|vituallas|agua)|\bayuda humanitaria\b")
PROMESA = re.compile(r"\bcompromete\w* (?:ayuda|apoyo)\b")
INSTITUCION = re.compile(r"^(?:el |la )?(?:gobernacion|defensa civil|salud|gobierno|viceminist\w+|ministr\w+|sedes|sinager)\b.{0,60}\breport")
ALGUN_DEP = re.compile(r"\b(la paz|pacen\w+|santa cruz|crucen\w+|cochabamb\w+|oruro|potos\w+|chuquisa\w+|tarij\w+|beni\w*|pando)\b")
MUERTE = re.compile(r"fallec|muert|muri|deceso|victima|sin vida|cuerpo")


def es_balance(h):
    """¿Es un total (del año, del país, o el parte de una institución sin lugar) o solo reparto de ayuda?"""
    t = C.norm(h.get("ti") or "")
    if ANUAL.search(t) or PROMESA.search(t) or (h.get("fam") or 0) >= 10000:
        return True
    if len(h.get("d") or []) != 1 and (alcance.AMPLIO.search(alcance.norm(h.get("ti") or "")) or NACIONAL.search(t)):
        return True
    if INSTITUCION.search(t) and not ALGUN_DEP.search(t) and not _nombrados(t, _municipios()):
        return True
    return bool(AYUDA.search(t) and not h.get("fal") and not h.get("her"))


def cifras_por_municipio(hechos, docs, ahora):
    """Las cifras del hecho de un municipio salen de lo que las notas dicen de ESE municipio (lugares.py), no del total del suceso.
    En un hecho de todo un departamento solo quedan las cifras que dice su propio titular (o el balance del expediente)."""
    import lugares as LG
    import informe_hecho as ih
    por = {r["clave"]: r for r in LG.construir(docs, ahora)["lugares"] if r["tipo"] == "municipio"}
    n = 0
    for h in hechos:
        t = C.norm(h.get("ti") or "")
        if h["t"] == "climatológica" and h.get("s") != "calor" and h.get("fal") and not MUERTE.search(t):
            h["fal"] = 0                                   # una sequía o una quema no heredan los muertos de la ola de calor
            (h.get("cx") or {}).pop("fal", None)
        if h["t"] not in AGUA or h.get("s") not in ("", "lluvia", "riada", "inundación", "derrumbe", "granizo") or h.get("of") or h.get("lus") or h.get("bal") or re.search(r"sismo|temblor", t):
            continue
        lu = h.get("lu") or ""
        if "(departamento)" in lu:
            f, her = ih.cifras(h.get("ti") or "")
            h["fal"], h["her"] = min(h.get("fal") or 0, f), min(h.get("her") or 0, her)
            if "familias" not in t:
                h["fam"] = 0
            h.pop("cx", None)
        elif _propio(lu):
            mun, dep = [x.strip() for x in lu.rsplit(",", 1)]
            r = por.get(dep + "|" + mun)
            if not r:
                continue
            cx = {}
            del_titulo = dict(zip(("fal", "her"), ih.cifras(h.get("ti") or "")), fam=ih.afectacion(h.get("ti") or "")[0])
            if not _nombrados(h.get("ti") or "", {C.norm(mun)}):
                del_titulo = {}
            for k, c in (("fal", "fallecidos"), ("her", "heridos"), ("fam", "familias")):
                d = r["cifras"].get(c)
                h[k] = d["v"] if d else del_titulo.get(k, 0)
                if d and d["otras"]:
                    cx[k] = [[d["v"], d["m"], d["ts"]]] + [[o["v"], o["m"], o["ts"]] for o in d["otras"]]
            h.pop("cx", None); h.pop("atr", None)
            if cx:
                h["cx"] = cx
        else:
            continue
        h["pr"] = prioridad(h, ahora)
        n += 1
    if n:
        hechos.sort(key=lambda h: (-h["pr"], -h["tu"]))
    return n


def revisar(eventos, preds, ahora, n=40):
    """Notas recientes en las que el modelo duda (entre dos tipos o entre hecho y alerta): una persona las corrige y el modelo aprende."""
    cand = []
    for e in eventos:
        p = preds.get(e["id"])
        if not p or e["ts"] < ahora - 10 * DIA or not _tiene_lugar(e):
            continue
        if p["tipo"] == "ninguno" and p["alt"] == "ninguno":
            continue
        duda = min(p["p_tipo"], p["p_estado"]) if p["tipo"] != "ninguno" else p["p_tipo"] + .15
        if duda < .62:
            cand.append((duda, {"id": e["id"], "ti": C.limpia_titulo(e.get("titulo"))[:140], "t": p["tipo"], "alt": p["alt"], "e": p["estado"], "pt": round(p["p_tipo"], 2), "pe": round(p["p_estado"], 2)}))
    cand.sort(key=lambda x: x[0])
    return [c[1] for c in cand[:n]]


def generar(docs, ahora=None, log=print):
    """Lee docs/eventos_unificados.json, entrena el clasificador y escribe docs/hechos.json."""
    ahora = ahora or int(time.time() * 1000)
    ev = _j(os.path.join(docs, "eventos_unificados.json"), {}).get("eventos", [])
    if not ev:
        return "sin eventos"
    modelo = C.Clasificador().entrenar(ev)
    preds = C.aplicar(ev, modelo)
    ia = ""
    try:   # agente de IA: segunda lectura de las notas dudosas (solo con GEMINI_API_KEY; si falla, el sistema sigue con el modelo)
        import agente_ia, threading
        _r = {}
        _th = threading.Thread(target=lambda: _r.update(j=agente_ia.juzgar(docs, ev, preds, ahora)), daemon=True)
        _th.start(); _th.join(agente_ia.TOPE_S + 40)      # tope duro: si Google se cuelga, el sistema sigue sin el agente
        jui = _r.get("j")
        if jui is None:
            jui = agente_ia._cargar(docs).get("juicios") or {}
            ia = " · agente IA: sin respuesta a tiempo"
        ia = (ia or "") + (f" · IA revisó {len(jui)} notas, cambió {agente_ia.aplicar(ev, preds, jui)}" if jui else "")
    except Exception as e:
        ia = " · agente IA: " + type(e).__name__
    TRI.cargar_aprendizaje(docs)            # el peso de cada medio en la credibilidad lo ajusta lo aprendido (aprendizaje.py); sin archivo, los pesos iniciales
    exps = list((_j(os.path.join(docs, "expedientes.json"), {}).get("expedientes") or {}).values())
    hechos = construir(ev, preds, ahora, expedientes=exps)
    try:    # cada municipio con sus propias cifras
        ia += f" · {cifras_por_municipio(hechos, docs, ahora)} hechos con cifras de su municipio"
    except Exception as e:
        ia += " · cifras por municipio: " + type(e).__name__ + " " + str(e)[:80]
    try:    # aprendizaje permanente: los hechos cerrados se suman una sola vez a los contadores por medio y por variable
        import aprendizaje
        ia += " · aprendizaje: " + aprendizaje.actualizar(docs, hechos, ev, ahora)
    except Exception as e:
        ia += " · aprendizaje: " + type(e).__name__ + " " + str(e)[:80]
    try:
        nf = fotos_hechos(docs, hechos, ahora)
        ia += f" · {nf} hechos con fotografía del medio"
    except Exception:
        pass
    est = _j(os.path.join(docs, "ml_estado.json"), {})
    meta = {"generado": ahora, "version_modelo": C.VERSION, "entrenamiento": modelo.n, "calidad": {k: est.get(k) for k in ("generado", "n_revisados", "tipo", "estado") if est.get(k) is not None}}
    publicos = [{k: v for k, v in h.items() if k != "_or"} for h in hechos]
    json.dump({"generado": ahora, "modelo": meta, "hechos": publicos, "revisar": revisar(ev, preds, ahora)}, open(os.path.join(docs, "hechos.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    por = {}
    for h in hechos:
        por[h["t"]] = por.get(h["t"], 0) + 1
    return f"{len(hechos)} hechos ({', '.join(f'{k} {v}' for k, v in sorted(por.items()))}){ia}"


if __name__ == "__main__":
    import sys
    print(generar(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs")))
