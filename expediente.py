# -*- coding: utf-8 -*-
"""Expediente de un suceso, llevado por IA: qué notas son de ese suceso, qué dato dio cada medio y cuándo, qué choca, qué quedó viejo, y UN solo informe.

En cada ciclo trabaja solo con las notas que el expediente todavía no vio:
  1. CAPTAR      red amplia: notas del sistema del mismo departamento y fechas + búsqueda dirigida. No decide nada.
  2. DECIDIR     el modelo lee cada nota nueva y dice: del suceso, antecedente u otro suceso (con el motivo). No se agrupa por municipio.
  3. ANOTAR      de las notas del suceso, cada cifra con quién la dice y la frase literal. El código descarta la frase que no está en la nota o no contiene la cifra.
     ORDENAR     el modelo asigna cada cifra a su alcance (toda la emergencia o una parte, p. ej. una mina): cifras de alcances distintos no se comparan.
  4. TRIANGULAR  código, no IA: por alcance y dato, qué dijo cada medio y a qué hora, cuál es la cifra vigente, cuáles chocan y cómo cambió.
  5. REDACTAR    un informe con las notas del suceso, verificado afirmación por afirmación (informe_ia.verificar).

Salida: docs/expedientes.json. Sin clave de IA no hace nada. Uso manual: python expediente.py [--hecho ID]"""
import os, re, json, time, collections, datetime as dt
import concurrent.futures as cf
import informe_ia as IA
import alcance

DIA = 86400000
MAX_POR_CICLO = int(os.environ.get("EXPEDIENTE_MAX", "1") or 1)
TOPE_S = int(os.environ.get("EXPEDIENTE_TOPE_S", "230") or 230)
VERSION = 2               # cambia cuando cambia lo que se anota: los expedientes anteriores se rehacen
LOTE = 10                 # notas por llamada al decidir
MAX_NUEVAS = int(os.environ.get("EXPEDIENTE_NOTAS", "40") or 40)   # notas nuevas que se leen por expediente y ciclo (el resto, en el siguiente)
RAPIDOS = ["gemini-flash-lite-latest", "gemini-2.5-flash-lite", "gemini-flash-latest"]   # decidir y ordenar son muchas llamadas: modelos rápidos y de cuota amplia
TOTAL = "Toda la emergencia"
PERIODO_MIN = 30
REDACCION = 2            # al subir este número, los informes ya escritos se vuelven a redactar solos
ACTIVO_H = 72             # un expediente se sigue mientras haya notas del suceso en este plazo
GUARDA_DIAS = 30
MAX_EXPEDIENTES = 30
DATOS = ["fallecidos", "heridos", "desaparecidos", "atrapados", "siguen_atrapados", "rescatados", "evacuados", "familias", "viviendas"]
OFICIAL = re.compile(r"\b(ministr|viceministr|gobernador|gobernacion|alcald|defensa civil|vidreci|polic|bombero|felcc|senamhi|director|secretari|comandante|sedes|coed|gobierno|presidente|vocero|fiscal|concejo|alcaldia|asamblea)|^(el )?(gobierno autonomo )?municipio")
AGUA = ("hidrológica", "meteorológica", "geológica", "tecnológica")

SIS_GESTOR = ("Eres el analista que lleva el expediente de UN suceso en la Sala de Situación de Bolivia. Decides qué notas de prensa informan de ese suceso y anotas sus datos "
              "con la frase literal que los dice. Usa solo lo que dicen las notas. Responde SOLO con el objeto JSON pedido.")
REGLAS = """Para CADA nota numerada responde un objeto:
 "i": número de la nota.
 "d": "mismo" si informa de ESTE suceso (también sus víctimas, rescates, atención médica, daños, balances, causas y lo que hacen las autoridades por él); "antecedente" si trata de algo anterior relacionado (alertas previas, episodios de semanas atrás, obras o pedidos antiguos); "otro" si es un suceso distinto, aunque sea en el mismo lugar (un delito, un choque, otra inundación de otra fecha, un incendio en otra zona).
 "por": el motivo, en menos de 15 palabras.
 "datos": solo si d es "mismo". Cada cifra que la nota da SOBRE ESTE SUCESO: {"k": "fallecidos|heridos|desaparecidos|atrapados|siguen_atrapados|rescatados|evacuados|familias|viviendas", "v": entero, "alcance": a qué se refiere la cifra según la nota: "toda la emergencia" (balance de toda la zona) o el sitio concreto ("mina San Lorenzo", "Mapiri"…), "quien": quién lo dice según la nota (nombre y cargo o institución; "el medio" si no lo atribuye), "cita": frase LITERAL de la nota, de máximo 200 caracteres, que contiene la cifra}. No sumes ni calcules. Sin cifras: [].
 "atrapados" es el total de personas que quedaron atrapadas; "siguen_atrapados" son las que aún no salen según la nota.
Formato de la respuesta: {"notas": [{"i": 1, "d": "mismo", "por": "...", "datos": []}]}"""


# ------------------------------------------------------------------ CAPTAR
def _vistas(notas):
    """Enlaces por los que se reconoce una nota: el que llegó (u0, p. ej. el de Google Noticias) y el real al que lleva (u)."""
    return {x for n in notas for x in (n.get("u"), n.get("u0")) if x}


def _urls_del_hecho(h, idx):
    return {n["url"] for n in IA.conocidas(h, idx[0], idx[1])[0]}


def captar(h, exp, idx, ahora, buscar_fn=IA.buscar, rss=None, log=print):
    """Candidatas nuevas (las que el expediente no vio), las más probables primero. La red es amplia a propósito: quien decide es el modelo."""
    notas_i, ev_i = idx
    vistas = _vistas(exp["notas"])
    cand, errores = buscar_fn(h, notas_i, ev_i, ahora, rss=rss, log=log)
    out, urls = [], set()

    def pon(n, orden):
        if n["url"] not in vistas and n["url"] not in urls:
            urls.add(n["url"]); out.append((orden, -(n.get("ts") or 0), len(out), n))
    for n in cand:
        pon(n, 0 if n.get("origen") == "sistema" else 1)
    nombres = {IA.norm(x.split(",")[0]) for x in (exp.get("lugares") or []) if x}
    nombres = {x for x in nombres if len(x) >= 5 and x not in {IA.norm(d) for d in h.get("d") or []}}
    desde = (exp.get("inicio") or h.get("ts") or ahora) - DIA
    for e in ev_i.values():
        if not set(e.get("departamentos") or []) & set(h.get("d") or []) or (e.get("ts_ult") or e.get("ts") or 0) < desde:
            continue
        texto = IA.norm((e.get("titulo") or "") + " " + " ".join(x[2] for x in e.get("notas") or [] if len(x) > 2 and isinstance(x[2], str)))
        nombra = any(f" {m} " in f" {texto} " for m in nombres)
        if not (nombra or (h.get("t") in AGUA and e.get("categoria") in AGUA[:3])):
            continue
        for j in [e["id"]] + list(e.get("alias") or []):
            n = notas_i.get(j)
            if n:
                pon(dict(n, origen="sistema"), 2 if nombra else 3)
    claves = _claves(exp)                     # suceso grande: también notas que hablan de lo mismo aunque se hayan ubicado mal
    for e in ev_i.values() if claves else ():
        if (e.get("ts_ult") or e.get("ts") or 0) >= desde and len(claves & set(IA.norm(e.get("titulo") or "").split())) >= 2:
            for j in [e["id"]] + list(e.get("alias") or []):
                if j in notas_i:
                    pon(dict(notas_i[j], origen="sistema"), 4)
    out.sort(key=lambda x: x[:3])
    return [x[3] for x in out], errores


COMUNES = frozenset("bolivia paz departamento municipio nacional gobierno autoridades personas tras sobre entre desde hasta este esta estos".split())


def _claves(exp):
    """Palabras propias de un suceso grande: las que repiten al menos uno de cada diez titulares suyos."""
    tits = [set(IA.norm(n.get("t") or "").split()) for n in exp["notas"] if n.get("d") == "mismo"]
    if len(tits) < 30:
        return set()
    n = collections.Counter(w for t in tits for w in t)
    return {w for w, c in n.items() if c >= len(tits) / 10 and len(w) >= 5 and w not in COMUNES}


def leer_todas(notas, fin, leer_fn=IA.leer, workers=8):
    out = []
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        for u0, f in [(n["url"], ex.submit(leer_fn, n, fin)) for n in notas]:
            try:
                r = f.result()
            except Exception:
                continue
            if r.get("texto") or r.get("titulo"):
                out.append(dict(r, u0=u0))
    out.sort(key=lambda r: (r.get("ts_pub") or r.get("ts") or 0, r.get("url") or ""))
    return out


# ------------------------------------------------------------------ DECIDIR y ANOTAR
def _modelo(prompt_g, prompt_gh, sis, fin, llamar=None, clave=None, salida=6000, modelos=None):
    """Gemini; GitHub Models de respaldo. Devuelve (texto, modelo, error)."""
    if llamar:
        return llamar(prompt_g, prompt_gh, sis)
    import agente_ia as A
    err = ""
    if clave:
        for lista in ([modelos, None] if modelos else [None]):     # si los rápidos están saturados (503), se prueban los demás
            if time.time() > fin - 20:
                break
            t, m, e = A._llamar(clave, prompt_g, modelos=lista, t=60, fin=fin, sis=sis, salida=salida)
            if t:
                return t, m, ""
            err = e
    tok = A._token_github()
    if tok and time.time() < fin:
        t, m, e = A._llamar_github(tok, prompt_gh, t=75, fin=fin, sis=sis, salida=3500)
        if t:
            return t, m, ""
        err = " · ".join(x for x in (err, e) if x)
    return "", "", err or "sin proveedor de IA"


def _sabido(exp):
    c = exp.get("cifras") or {}
    s = "; ".join(f"{k} ({a}): {v['v']}" for a, cs in c.items() for k, v in cs.items())
    r = " ".join(x["t"] for x in ((exp.get("informe") or {}).get("resumen") or [])[:2])
    return ("Lo que el expediente ya sabe: " + " ".join(x for x in (s + "." if s else "", r) if x)) if (s or r) else ""


def prompt_gestor(exp, lote, por_nota):
    partes = []
    for i, n in enumerate(lote, 1):
        cuerpo = IA.extracto(n["texto"], por_nota, cabeza=por_nota // 2) if n.get("texto") else "(solo se conoce el titular)"
        partes.append(f"[{i}] {n.get('medio') or 'medio'} · {IA._local(n.get('ts_pub') or n.get('ts'))} · «{n.get('titulo') or ''}»\n{cuerpo}")
    return (f"SUCESO DEL EXPEDIENTE: {exp['titulo']}\nTipo: {exp.get('tipo')} · Lugares: {', '.join(exp.get('lugares') or [])} · Departamento: {', '.join(exp.get('deps') or [])} · "
            f"Inicio aproximado: {IA._local(exp.get('inicio'))}\n{_sabido(exp)}\n\n{REGLAS}\n\nNOTAS (hora de Bolivia):\n\n" + "\n\n".join(partes))


def cita_valida(cita, v, n):
    """La frase está en la nota (titular o texto) y contiene la cifra."""
    fuente = f" {IA.norm((n.get('titulo') or '') + ' . ' + (n.get('texto') or ''))} "
    trozos = [IA.norm(x) for x in re.split(r"\.\.\.|…|\[\.\.\.\]", cita or "")]
    trozos = [x for x in trozos if len(x) >= 8]
    return bool(trozos) and all(x in fuente for x in trozos) and str(v) in IA.numeros(cita, fuente=True)


def anotar(exp, lote, respuesta, adv):
    """Aplica la decisión del modelo sobre un lote: guarda cada nota y las cifras cuya frase se comprueba. Devuelve cuántas notas quedaron decididas."""
    hechas = 0
    for r in (respuesta or {}).get("notas") or []:
        try:
            n = lote[int(r["i"]) - 1]
        except (KeyError, ValueError, TypeError, IndexError):
            continue
        d = IA.norm(str(r.get("d") or ""))
        if d not in ("mismo", "antecedente", "otro") or n["url"] in _vistas(exp["notas"]):
            continue
        ts = n.get("ts_pub") or n.get("ts") or 0
        exp["notas"].append({"u": n["url"], "u0": n.get("u0") or n["url"], "m": n.get("medio") or "", "t": (n.get("titulo") or "")[:200], "ts": ts, "d": d,
                             "por": str(r.get("por") or "")[:120], "texto": bool(n.get("texto"))})
        hechas += 1
        if d != "mismo":
            continue
        for x in (r.get("datos") or [])[:12]:
            if not isinstance(x, dict) or x.get("k") not in DATOS:
                continue
            v = x.get("v")
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v) or v < 0 or v > 1000000:
                continue
            v, cita = int(v), re.sub(r"\s+", " ", str(x.get("cita") or "")).strip().strip("«»\"“”")[:260]
            if not cita_valida(cita, v, n):
                adv.append(f"{x['k']} = {v} descartado ({n.get('medio')}): la frase no está en la nota o no dice la cifra")
                continue
            quien = str(x.get("quien") or "el medio")[:100]
            if not any(o["k"] == x["k"] and o["v"] == v and o["u"] == n["url"] for o in exp["datos"]):
                exp["datos"].append({"k": x["k"], "v": v, "u": n["url"], "m": n.get("medio") or "", "ts": ts, "quien": quien, "cita": cita,
                                     "dicho": str(x.get("alcance") or "")[:60], "oficial": bool(OFICIAL.search(IA.norm(quien)))})
    return hechas


# ------------------------------------------------------------------ ORDENAR
SIS_ORDEN = ("Eres el analista que ordena las cifras de un expediente de emergencia. Agrupas cada cifra según a qué se refiere. Responde SOLO con el objeto JSON pedido.")


def _plan_b(d):
    """Sin respuesta del modelo: el alcance que la nota dio al leerla."""
    a = re.sub(r"\s+", " ", d.get("dicho") or "").strip()
    return TOTAL if not a or "toda" in IA.norm(a) or "total" in IA.norm(a) else a[0].upper() + a[1:]


def ordenar(exp, fin, llamar=None, clave=None):
    """Asigna a cada cifra su alcance con nombres estables, para no comparar (por ejemplo) el muerto de una mina con los muertos de toda la riada."""
    for _ in range(3):                         # en tandas: una sola respuesta no alcanza para cientos de cifras
        if fin and fin - time.time() < 60 or not _ordenar_tanda(exp, fin, llamar, clave):
            return


def _ordenar_tanda(exp, fin, llamar, clave):
    datos = exp["datos"]
    pend = [(i, d) for i, d in enumerate(datos, 1) if not d.get("alcance")][:40]
    if not pend:
        return False
    sabidos = [a for a, _ in collections.Counter(d["alcance"] for d in datos if d.get("alcance")).most_common(12)]
    filas = "\n".join(f"{i}. {d['k']} = {d['v']} · dicho: «{d.get('dicho') or ''}» · {d['cita'][:170]}" for i, d in pend)
    prompt = (f"EMERGENCIA: {exp['titulo']}\nAlcances ya usados: {', '.join(sabidos) or 'ninguno'}\n\nPara cada cifra numerada indica su alcance: «{TOTAL}» si es el balance de toda la zona afectada, "
              "o el nombre corto de la parte concreta a la que se refiere (una mina, un municipio). Usa el mismo nombre, letra por letra, para la misma parte y los menos alcances posibles. "
              "Un balance que habla de «las lluvias», «las riadas» o «el norte de La Paz» es de toda la emergencia. Una cifra sobre mineros o trabajadores de una mina es de esa mina, "
              "aunque la nota solo diga el municipio.\n"
              'Formato: {"alcances": [{"i": 1, "a": "..."}]}\n\nCIFRAS:\n' + filas)
    txt = _modelo(prompt, prompt[:12000], SIS_ORDEN, fin, llamar=llamar, clave=clave, salida=4000, modelos=RAPIDOS)[0]
    for r in (IA.parsear(txt) or {}).get("alcances") or []:
        try:
            d, a = datos[int(r["i"]) - 1], re.sub(r"\s+", " ", str(r["a"])).strip()[:80]
        except (KeyError, ValueError, TypeError, IndexError):
            continue
        if a and not d.get("alcance"):
            d["alcance"] = TOTAL if IA.norm(a) == IA.norm(TOTAL) else a
    return any(d.get("alcance") for _, d in pend)


# Red de seguridad: el mismo sitio dicho de cinco maneras es un solo alcance, responda o no el modelo.
MINERA = re.compile(r"\b(mina|minas|minero|mineros|minera|yacimiento|socavon)\b")
DE_MINA = re.compile(r"\b(mina|minas|minero|mineros|socavon|trabajador|trabajadores|cooperativista|cooperativistas|companero|companeros)\b")
VARIAS_ZONAS = re.compile(r"\b(diferentes (zonas|poblados)|distintos (puntos|poblados)|distintas poblaciones|no solamente|no solo en|varios municipios)\b")
BALANCE = ("fallecidos", "desaparecidos", "familias")          # «seis muertos y 35 atrapados» es un balance general, no de un lugar
ACUMULADOS = ("fallecidos", "heridos", "rescatados", "familias", "viviendas")     # los únicos con historial «por día»
SOLO_SUBE = ("fallecidos", "heridos", "rescatados")
CLIMA = re.compile(r"\b(lluvia|lluvias|riada|riadas|inundacion|inundaciones|norte)\b")
VARIOS = re.compile(r"\b(toda|total|general|region|departamento|norte|emergencia|bolivia|diferentes|varias|varios|zonas|municipios)\b")
ENCERRADOS = ("atrapados", "siguen_atrapados", "rescatados")
GENERICAS = frozenset("mina minas minero mineros minera centro yacimiento socavon cooperativa comunidad localidad municipio paceno pacena zona sector interior cerca donde "
                      "inundada anegada colapsada afectada trabajadores una un de del en la el los las norte sur paz".split())


def _palabras(a, lugares):
    """Palabras propias de una etiqueta («san lorenzo luriacani»), sin las genéricas ni los municipios del suceso."""
    fuera = set(GENERICAS)
    for x in lugares:
        fuera |= set(IA.norm(x.split(",")[0]).split())
    return frozenset(w for w in IA.norm(a).split() if w not in fuera and len(w) >= 4)


def _es_de_mina(d, a, lugar, cita, titulo, de_minas, con_mina):
    """Una cifra sin nombre de mina ¿es de la mina? Un balance general que menciona mineros NO lo es."""
    if a in de_minas or d["k"] in ENCERRADOS:
        return True
    if d["k"] == "evacuados":
        return not re.search(r"\b(familia|persona|vecino|habitante|poblador|comunidad)", cita)
    if d["k"] not in ("fallecidos", "heridos", "desaparecidos") or d["v"] > 2:
        return False
    if not (lugar in con_mina or lugar in ("", "la paz") or VARIOS.search(lugar)):
        return False                                   # otra localidad: es de esa localidad
    return bool(DE_MINA.search(cita) or (d["k"] == "fallecidos" and DE_MINA.search(titulo)))


def canonizar(datos, lugares, titulos=None):
    """Grupo de cada cifra. No cambia lo que dijo el modelo y se recalcula siempre."""
    muni = {IA.norm(x.split(",")[0]) for x in lugares if x}
    crudos = [d.get("alcance") or _plan_b(d) for d in datos]
    uso = collections.Counter(crudos)
    de_minas = [a for a in uso if MINERA.search(IA.norm(a))]
    racimos = []                                   # una mina con nombre = un racimo de palabras propias
    for a in sorted(de_minas, key=lambda a: -uso[a]):
        n = set(_palabras(a, lugares))
        if not n:
            continue
        for c in racimos:
            if n & c:
                c |= n
                break
        else:
            racimos.append(n)

    def cual(a):
        n = _palabras(a, lugares)
        return next((i for i, c in enumerate(racimos) if any(len(w) >= 5 for w in n & c)), None)

    def rotulo(i):
        a = max((a for a in de_minas if cual(a) == i), key=lambda a: (uso[a], len(a)), default=None)
        if not a:
            return "Mina"
        m = re.search(r"(?i)\b(?:mina|yacimiento|socav[oó]n|cooperativa)\s+(?:de\s+)?(.+)", a)
        return "Mina " + re.split(r"(?i),|\(|\s+(?:del|en)\s+", m.group(1) if m else a)[0].strip()
    peso = {i: sum(uso[a] for a in uso if cual(a) == i) for i in range(len(racimos))}
    principal = max(peso, key=peso.get, default=None)
    unica = rotulo(principal) if principal is not None and peso[principal] >= 0.8 * sum(peso.values()) else ("La mina" if de_minas and not racimos else None)
    de_minas_txt = [IA.norm(a) for a in de_minas] + [IA.norm(d.get("cita") or "") for d, a in zip(datos, crudos) if a in de_minas]
    con_mina = {m for m in muni if any(f" {m} " in f" {x} " for x in de_minas_txt)}
    titulos = titulos or {}
    otros = {}
    for d, a in zip(datos, crudos):
        na, cita = IA.norm(a), IA.norm(d.get("cita") or "")
        i = cual(a) if racimos else None
        lugar = re.sub(r"^(municipio|localidad|comunidad)( pace[nñ]o)?( de)? ", "", na)
        if d["k"] in BALANCE and d["v"] > 2 and re.search(r"\batrapad", cita) and (i is not None or lugar in muni or lugar in ("", "la paz") or MINERA.search(na)):
            d["grupo"] = TOTAL
        elif i is not None:
            d["grupo"] = rotulo(i)
        elif unica and _es_de_mina(d, a, lugar, cita, IA.norm(titulos.get(d["u"]) or ""), de_minas, con_mina):
            d["grupo"] = unica
        elif VARIAS_ZONAS.search(cita) or VARIOS.search(na) or sum(1 for m in muni if f" {m} " in f" {na} ") >= 2 or na in ("la paz", "", "zona", "la zona"):
            d["grupo"] = TOTAL
        else:
            limpio = re.sub(r"(?i)^(?:municipio|localidad|comunidad)(?:\s+pace[ñn][oa])?(?:\s+de)?\s+|,\s*(?:La Paz|Bolivia)$", "", a).strip() or a
            clave = frozenset(w for w in IA.norm(limpio).split() if w not in ("la", "el", "de")) or frozenset([na])
            nombre = limpio[0].upper() + limpio[1:]
            if len(nombre) > len(otros.get(clave, "")):
                otros[clave] = nombre                    # la forma más completa del nombre («La Joya», no «Joya»)
            d["grupo"], d["_c"] = "", clave
    for d in datos:
        if "_c" in d:
            d["grupo"] = otros[d.pop("_c")]


# ------------------------------------------------------------------ TRIANGULAR
def _evolucion(k, ds):
    """Cómo creció un acumulado: cada día, la cifra que más medios atribuyen (de autoridades si las hay); solo cuando cambia."""
    if k not in ACUMULADOS:
        return []
    dias = {}
    for d in ([x for x in ds if x["oficial"]] or ds):
        dias.setdefault((d["ts"] - 4 * 3600000) // DIA, []).append(d)
    out = []
    for dia in sorted(dias):
        medios = {}
        for d in dias[dia]:
            medios.setdefault(d["v"], set()).add(IA.clave_medio(d["m"]))
        v = max(medios, key=lambda x: (len(medios[x]), x))
        d = [x for x in dias[dia] if x["v"] == v][-1]
        if not out or (v > out[-1]["v"] if k in SOLO_SUBE else v != out[-1]["v"]):
            out.append({"v": v, "ts": d["ts"], "m": d["m"]})
    return out[-6:]


def _triangula(ds):
    sube, ultimo = ds[0]["k"] in SOLO_SUBE, {}
    for d in ds:
        m = IA.clave_medio(d["m"])
        if d["ts"] >= ds[-1]["ts"] - DIA and (not sube or m not in ultimo or d["v"] >= ultimo[m]["v"]):
            ultimo[m] = d                                  # un acumulado no baja porque el mismo medio cuente después otro caso
    vals = sorted(ultimo.values(), key=lambda d: d["ts"])
    vig = ([d for d in vals if d["oficial"]] or vals)[-1]
    of = [d for d in ds if d["oficial"]]
    if sube and of and not vig["oficial"]:                 # sin autoridad en 24 h vale la última oficial, salvo que dos medios den una cifra mayor
        altas = [d for d in vals if d["v"] > of[-1]["v"] and d["ts"] > of[-1]["ts"]]
        vig = altas[-1] if len({IA.clave_medio(d["m"]) for d in altas}) >= 2 else of[-1]
    if ds[0]["k"] == "fallecidos":    # el saldo no baja porque después se cuente una sola zona: vale el mayor que repiten tres medios, salvo una corrección cercana
        apoyo = lambda v: len({IA.clave_medio(x["m"]) for x in ds if x["v"] == v})
        tope = max((d["v"] for d in ds if apoyo(d["v"]) >= 3), default=0)
        if vig["v"] * 3 < tope * 2:
            grandes = [d for d in ds if d["v"] == tope]
            vig = ([d for d in grandes if d["oficial"]] or grandes)[-1]
    if ds[0]["k"] in ("familias", "viviendas"):    # un parte parcial («casi 60 familias») no reemplaza al total que repiten varios medios
        apoyo = lambda v: len({IA.clave_medio(x["m"]) for x in ds if x["v"] == v})
        tope = max((d["v"] for d in vals if apoyo(d["v"]) >= 3), default=0)
        if vig["v"] * 3 < tope:
            grandes = [d for d in vals if d["v"] * 3 >= tope]
            vig = ([d for d in grandes if d["oficial"]] or grandes)[-1]
    campos = ("v", "m", "ts", "u", "quien", "cita", "oficial")
    otras = {}
    for d in reversed(vals):                       # una línea por cifra distinta, con cuántos medios la dicen
        if d["v"] != vig["v"]:
            o = otras.setdefault(d["v"], dict({c: d[c] for c in campos}, respaldo=0))
            o["respaldo"] += 1
    return dict({c: vig[c] for c in campos}, respaldo=len({IA.clave_medio(d["m"]) for d in ds if d["v"] == vig["v"]}),
                otras=list(otras.values())[:6], cambios=_evolucion(ds[0]["k"], ds))


def fecha_creible(url, ts, inicio, ahora):
    """Algunas páginas publican mal su fecha (3 de mayo, o una hora futura): vale la del enlace, o el inicio del suceso."""
    m = re.search(r"/(20\d\d)[-/](\d\d)[-/](\d\d)(?=[/_-]|$)", url or "")
    if m:
        try:
            u = int(dt.datetime(int(m[1]), int(m[2]), int(m[3]), 12, tzinfo=IA.TZ).timestamp() * 1000)
        except ValueError:
            u = 0
        if u and abs(ts - u) > 2 * DIA:
            ts = u
    if inicio and ts < inicio - 2 * DIA:
        ts = inicio
    return min(ts, ahora)


def fechar(exp, ahora):
    """Corrige las fechas imposibles de las notas del suceso y de sus cifras (también las ya guardadas)."""
    ts = {}
    for n in exp["notas"]:
        if n["d"] == "mismo":
            n["ts"] = ts[n["u"]] = fecha_creible(n["u"], n["ts"], exp.get("inicio"), ahora)
    for d in exp["datos"]:
        d["ts"] = ts.get(d["u"], d["ts"])


_CORTADAS = re.compile(r"\bfamilias?\s+(?:\w+\s+){0,3}?(?:incomunicad|aislad)\w*")
_AYUDA = re.compile(r"\b(paquetes?|viveres|vituallas|raciones|kits?|carpas|colchones|frazadas|ayuda)\b[^;]{0,90}\b(para|a)\s+(las\s+|unas\s+)?[\d.]+\s+familias?\b")


def _otra_cosa(d):
    """«4.000 familias incomunicadas» o «víveres para 190 familias» no son familias afectadas."""
    x = IA.norm(d.get("cita") or "")
    return d["k"] == "familias" and not re.search(r"damnificad|afectad", x) and bool(_CORTADAS.search(x) or _AYUDA.search(x))


def triangular(datos, lugares=(), titulos=None):
    """Por alcance y dato: cifra vigente (la oficial más reciente; si no hay oficial, la más reciente), cuántos medios la respaldan, qué otras se dicen y cómo cambió."""
    canonizar(datos, lugares, titulos)
    datos = [d for d in datos if not (d["k"] == "evacuados" and re.search(r"\bfamilias?\b", IA.norm(d.get("cita") or "")))]     # familias no son personas
    datos = [d for d in datos if not _otra_cosa(d)]
    out = {}
    for a in sorted({d["grupo"] for d in datos}, key=lambda a: (a != TOTAL, -sum(1 for d in datos if d["grupo"] == a), a)):
        for k in DATOS:
            ds = sorted((d for d in datos if d["k"] == k and d["grupo"] == a), key=lambda d: (d["ts"], d["v"]))
            if ds:
                out.setdefault(a, {})[k] = _triangula(ds)
        c = out.get(a) or {}
        for k in ("siguen_atrapados", "desaparecidos") if a != TOTAL and "rescatados" in c else ():
            if k in c and c[k]["ts"] < c["rescatados"]["ts"]:
                c[k]["antiguo"] = True            # se dijo antes del último parte de rescate: ya no vale como situación actual
    return out


# ---- alcance de cada cifra: el total del país no es la cifra de un suceso de un departamento
NACIONAL = re.compile(r"\b(en (todo )?(el )?pais|a nivel nacional|en (toda )?bolivia|bolivia (suma|registra|reporta|contabiliza)|(informe|balance|reporte|recuento) nacional|en todo el territorio)\b")
# «solo una muerte confirmada con certificado» es otro indicador (los confirmados), no el saldo del suceso
SUBCONJUNTO = re.compile(r"\b(certificado de defuncion|solo se (?:habia |ha )?confirmado)\b")
_CALOR = re.compile(r"\b(altas temperaturas|ola de calor|golpes? de calor|calor extremo)\b")
_AGUA = re.compile(r"\b(riadas?|inundacion\w*|lluvias?|desbordes?|mazamorras?)\b")


def _trozo(d):
    """La parte de la frase que dice la cifra."""
    cita = d.get("cita") or ""
    return next((t for t in re.split(r"[;:]\s|,\s|\.\s", cita) if str(d["v"]) in IA.numeros(t, fuente=True)), cita)


def del_suceso(datos, exp):
    """Quita las cifras que no pueden ser del suceso (más familias que hogares) y, si es de un solo departamento, las del país o las que
    suman otra causa (lluvias y calor juntos)."""
    tope = alcance.hogares(exp.get("lugares"))
    datos = [d for d in datos if not alcance.lugar_ajeno(d.get("alcance"), exp.get("lugares"), exp.get("deps"))]      # Camiri no es de Sorata
    datos = [d for d in datos if not (tope and d["k"] == "familias" and d["v"] > tope) and not alcance.ajena(_trozo(d), exp.get("lugares"), exp.get("deps"))
             and not (d["k"] == "fallecidos" and SUBCONJUNTO.search(IA.norm(d.get("cita") or "")))]
    if len(exp.get("deps") or []) > 1:
        return datos
    mixta = lambda d: bool(_CALOR.search(IA.norm(d.get("cita") or "")) and _AGUA.search(IA.norm(d.get("cita") or "")))
    sitios = [IA.norm(x) for x in (exp.get("lugares") or []) + (exp.get("deps") or []) if x] + ["paceno"]
    local = lambda d: any(x in IA.norm(_trozo(d)) for x in sitios)
    titulos = {n.get("u"): n.get("t") or "" for n in exp.get("notas") or []}
    amplio = lambda d: bool(alcance.AMPLIO.search(alcance.norm(d.get("cita")))) or d["v"] >= 1000 and bool(alcance.AMPLIO.search(alcance.norm(titulos.get(d.get("u")))))
    pais = lambda d: IA.norm(d.get("alcance") or "") == "bolivia" and not any(x in IA.norm(d.get("cita") or "") for x in sitios[:-1] if x not in deps_n)
    deps_n = [IA.norm(x) for x in exp.get("deps") or []]
    nac = lambda d: mixta(d) or pais(d) or bool(NACIONAL.search(IA.norm(_trozo(d)))) or amplio(d) and not alcance.nombra(_trozo(d), exp.get("lugares"))
    del_pais = {(d["k"], d["v"]) for d in datos if nac(d)}
    return [d for d in datos if not nac(d) and ((d["k"], d["v"]) not in del_pais or local(d))]


def calcular(exp, ahora):
    fechar(exp, ahora)
    if exp.get("ultima"):
        exp["ultima"] = min(exp["ultima"], ahora)
    for d in exp["datos"]:
        d["oficial"] = bool(OFICIAL.search(IA.norm(d.get("quien") or "")))
    exp["cifras"] = triangular(del_suceso(exp["datos"], exp), exp.get("lugares") or [], {n["u"]: n["t"] for n in exp["notas"]})


# ------------------------------------------------------------------ REDACTAR
def elegir(exp):
    """Las notas del suceso que lee el redactor: una por medio, primero las que aportan cifras y las más recientes."""
    con_dato = {d["u"] for d in exp["datos"]}
    vigentes = {u: i for i, u in enumerate(c["u"] for cs in (exp.get("cifras") or {}).values() for c in cs.values())}
    mismas = sorted((n for n in exp["notas"] if n["d"] == "mismo" and n["texto"]), key=lambda n: (vigentes.get(n["u"], 999), n["u"] not in con_dato, -n["ts"]))
    out, medios = [], set()
    for n in mismas:
        k = IA.clave_medio(n["m"])
        if k not in medios:
            medios.add(k); out.append(n)
    return out[:IA.MAX_NOTAS]


def _h(exp):
    return {"ti": exp["titulo"], "t": exp.get("tipo"), "s": exp.get("sub"), "lu": ", ".join(exp.get("lugares") or []), "d": exp.get("deps") or [],
            "ts": exp.get("inicio"), "tu": exp.get("ultima")}


def redactar(exp, leidas, ahora, fin, llamar=None, clave=None):
    cifras = "\n".join(f"- [{a}] {k}: {c['v']} ({c['quien']}, {c['m']}, {IA._local(c['ts'])})" + (" · otras: " + ", ".join(f"{o['v']} ({o['m']})" for o in c["otras"]) if c["otras"] else "")
                       for a, cs in exp["cifras"].items() for k, c in cs.items())
    extra = ("\n\nEl informe cubre TODA la emergencia y cada una de sus partes; el título nombra la emergencia completa, no solo una parte. No mezcles cifras de alcances distintos.\n"
             f"CIFRAS YA COMPROBADAS DEL EXPEDIENTE, por alcance (usa la vigente y anota en «discrepancias» las otras):\n{cifras}") if cifras else ""
    h = _h(exp)
    txt, modelo, err = _modelo(IA.armar_prompt(h, leidas, IA.EVIDENCIA_GEMINI, ahora) + extra, IA.armar_prompt(h, leidas, IA.EVIDENCIA_GITHUB, ahora) + extra,
                               IA.SISTEMA, fin, llamar=llamar, clave=clave, salida=5000)
    if not txt:
        return None, "el redactor no respondió: " + err[:160]
    j = IA.parsear(txt)
    if not j:
        return None, "la respuesta del redactor no es JSON"
    inf, adv, (ac, tot) = IA.verificar(j, leidas, h)
    if not inf["resumen"]:
        return None, "ninguna afirmación del resumen pasó la verificación: " + "; ".join(adv[:3])[:300]
    inf.update({"red": REDACCION, "generado": ahora, "modelo": modelo, "verificacion": {"afirmaciones": tot, "aceptadas": ac}, "advertencias": adv[:12], "imagenes": IA.imagenes(leidas),
                "notas": [{"n": i, "medio": n.get("medio") or "", "titulo": (n.get("titulo") or "")[:200], "url": n["url"], "ts": n.get("ts_pub") or n.get("ts") or 0}
                          for i, n in enumerate(leidas, 1)]})
    return inf, ""


# ------------------------------------------------------------------ EXPEDIENTE
def nuevo(h, ahora):
    return {"v": VERSION, "id": h["id"], "titulo": h.get("ti") or "", "tipo": h.get("t"), "sub": h.get("s"), "deps": list(h.get("d") or []),
            "lugares": list(h.get("lus") or [h.get("lu")]), "inicio": h.get("ts") or ahora, "ultima": h.get("tu") or ahora, "abierto": ahora, "actualizado": 0,
            "hechos": [h["id"]], "notas": [], "datos": [], "cifras": {}, "informe": None}


def procesar(h, exp, idx, ahora, fin, buscar_fn=IA.buscar, leer_fn=IA.leer, llamar=None, rss=None, clave=None, log=print):
    """Un ciclo de gestión sobre un expediente. Devuelve el diagnóstico; el expediente se actualiza en el sitio."""
    diag = {"id": exp["id"], "titulo": exp["titulo"][:90]}
    cand, errores = captar(h, exp, idx, ahora, buscar_fn=buscar_fn, rss=rss, log=log)
    diag["candidatas"] = len(cand)
    if errores:
        diag["errores_busqueda"] = errores[:3]
    leidas = leer_todas(cand[:MAX_NUEVAS], min(fin, time.time() + max(90, MAX_NUEVAS * 2)), leer_fn=leer_fn)
    leidas = [n for n in leidas if not str(n.get("estado") or "").startswith("sin leer")]     # las que no dio tiempo de abrir quedan para el siguiente ciclo
    diag["leidas_con_texto"] = sum(1 for n in leidas if n.get("texto"))
    adv, antes, decididas = [], len([n for n in exp["notas"] if n["d"] == "mismo"]), 0
    # primero las del propio hecho: fijan de qué suceso se trata antes de juzgar las demás
    orden = {n["url"]: i for i, n in enumerate(cand)}
    leidas.sort(key=lambda n: orden.get(n.get("u0"), 999))
    fallos = 0
    for i in range(0, len(leidas), LOTE):
        if fin - time.time() < 100:
            diag["cortado"] = "tiempo agotado: el resto se decide en el siguiente ciclo"; break
        lote = leidas[i:i + LOTE]
        txt, modelo, err = _modelo(prompt_gestor(exp, lote, 1400), prompt_gestor(exp, lote, 500), SIS_GESTOR, fin, llamar=llamar, clave=clave, modelos=RAPIDOS)
        if not txt:
            diag["error"] = "el modelo no respondió al decidir: " + (err or "")[:400]
            fallos += 1
            if fallos >= 3:
                break
            if not llamar:
                time.sleep(20)
            continue
        fallos = 0
        diag["modelo"] = modelo
        decididas += anotar(exp, lote, IA.parsear(txt), adv)
    ordenar(exp, fin, llamar=llamar, clave=clave)
    calcular(exp, ahora)
    mismas = [n for n in exp["notas"] if n["d"] == "mismo"]
    exp["ultima"] = min(ahora, max([exp.get("ultima") or 0] + [n["ts"] for n in mismas]))
    diag.update({"decididas": decididas, "del_suceso": len(mismas), "antecedentes": sum(1 for n in exp["notas"] if n["d"] == "antecedente"),
                 "otros": sum(1 for n in exp["notas"] if n["d"] == "otro"), "descartados": len(adv)})
    exp["descartes"] = (adv + (exp.get("descartes") or []))[:20]
    if decididas:
        exp["actualizado"] = ahora
    if exp.get("pendiente_informe") or _viejo(exp) or len(mismas) > antes or (not exp.get("informe") and mismas):
        elegidas = elegir(exp)
        ya = {n.get("url"): n for n in leidas}
        faltan = [{"url": n["u"], "medio": n["m"], "titulo": n["t"], "ts": n["ts"]} for n in elegidas if n["u"] not in ya]
        ya.update({n.get("url"): n for n in leer_todas(faltan, min(fin, time.time() + 45), leer_fn=leer_fn)})
        para = [ya[n["u"]] for n in elegidas if n["u"] in ya and ya[n["u"]].get("texto")]
        para.sort(key=lambda n: n.get("ts_pub") or n.get("ts") or 0)
        if len(para) >= 2 and fin - time.time() > 30:
            inf, err = redactar(exp, para, ahora, fin, llamar=llamar, clave=clave)
            if inf:
                exp.pop("pendiente_informe", None)
                exp["informe"] = inf
                if inf.get("titulo"):
                    exp["titulo_informe"] = inf["titulo"]
                diag["informe"] = f"{inf['verificacion']['aceptadas']}/{inf['verificacion']['afirmaciones']} afirmaciones verificadas"
            else:
                diag["error"] = err
        else:
            diag.setdefault("error", f"solo {len(para)} nota(s) del suceso con texto: aún no hay informe")
    return diag


def enlazar(exps, hechos, idx):
    """Qué hechos del sistema pertenecen a cada expediente (por sus notas). Evita abrir dos expedientes del mismo suceso."""
    mismas = {i: _vistas([n for n in e["notas"] if n["d"] == "mismo"]) for i, e in exps.items()}
    urls = {h["id"]: _urls_del_hecho(h, idx) for h in hechos}
    for e in exps.values():
        e["hechos"] = [i for i in [e["id"]] if i in urls]
    for h in hechos:
        u = urls[h["id"]]
        mejor = max(exps, key=lambda i: len(u & mismas[i]), default=None)
        comun = len(u & mismas[mejor]) if mejor else 0
        if mejor and u and (comun * 2 >= len(u) or (comun >= 3 and comun * 2 >= len(mismas[mejor]))) and h["id"] not in exps[mejor]["hechos"]:
            exps[mejor]["hechos"].append(h["id"])


def _absorber(a, b):
    """El expediente b es el mismo suceso que a: sus notas y cifras pasan a a."""
    mias = {x: n for n in a["notas"] for x in (n.get("u"), n.get("u0")) if x}
    for n in b["notas"]:
        m = mias.get(n.get("u")) or mias.get(n.get("u0"))
        if m is None:
            a["notas"].append(n)
        elif n["d"] == "mismo":
            m["d"] = "mismo"
    ya = {(d["k"], d["v"], d["u"]) for d in a["datos"]}
    a["datos"] += [d for d in b["datos"] if (d["k"], d["v"], d["u"]) not in ya]
    a["hechos"] = list(dict.fromkeys((a.get("hechos") or []) + (b.get("hechos") or [])))
    if set(a.get("deps") or []) & set(b.get("deps") or []):        # un lugar mal puesto (p. ej. el del diario) no se hereda
        a["lugares"] = list(dict.fromkeys((a.get("lugares") or []) + (b.get("lugares") or [])))[:8]
    a["inicio"] = min(x for x in (a.get("inicio"), b.get("inicio")) if x)
    a["ultima"] = max(a.get("ultima") or 0, b.get("ultima") or 0)
    a["pendiente_informe"] = True


def _mismas(e):
    return _vistas([n for n in e["notas"] if n["d"] == "mismo"])


SIS_FUSION = ("Eres el analista que evita expedientes repetidos en una Sala de Situación. Dos expedientes son el mismo suceso si hablan de la misma emergencia real "
              "(mismas lluvias o mismo incidente, mismos días y zona), aunque uno se centre en una parte. El lugar anotado puede estar mal: manda lo que dicen los titulares. Responde SOLO con el objeto JSON pedido.")


def fundir(exps, fin=0, llamar=None, clave=None, log=print):
    """Un solo expediente por suceso: primero por las notas que comparten; lo dudoso lo decide el modelo. Devuelve cuántos se unieron."""
    unidos = 0
    orden = sorted(exps, key=lambda i: -len(_mismas(exps[i])))
    for x, a in enumerate(orden):
        for b in orden[x + 1:]:
            if a in exps and b in exps:
                ma, mb = _mismas(exps[a]), _mismas(exps[b])
                if mb and len(ma & mb) >= 3 and len(ma & mb) * 2 >= len(mb):
                    _absorber(exps[a], exps.pop(b)); unidos += 1
    cand = [e for e in exps.values() if any(n["d"] == "mismo" for n in e["notas"])]
    def cerca(p, q):       # el lugar asignado puede estar mal: las notas compartidas también acercan
        return abs((p.get("inicio") or 0) - (q.get("inicio") or 0)) <= 4 * DIA and bool(set(p.get("deps") or []) & set(q.get("deps") or []) or len(_mismas(p) & _mismas(q)) >= 3)
    dudosos = [e for e in cand if any(o is not e and cerca(e, o) and o["id"] not in (e.get("distinto_de") or []) for o in cand)]
    if len(dudosos) < 2 or (fin and fin - time.time() < 90):
        return unidos
    dudosos = sorted(dudosos, key=lambda e: -len(e["notas"]))[:12]
    filas = []
    for i, e in enumerate(dudosos, 1):
        tit = [n["t"] for n in e["notas"] if n["d"] == "mismo"][:5]
        filas.append(f"{i}. {e.get('titulo_informe') or e['titulo']} · {', '.join(e.get('lugares') or [])} · {', '.join(e.get('deps') or [])} · desde {IA._local(e.get('inicio'))}\n   titulares: " + " | ".join(t[:90] for t in tit))
    prompt = ('Expedientes abiertos:\n' + "\n".join(filas) + '\n\n¿Cuáles son el mismo suceso? Formato: {"grupos": [[1, 3]]} (solo los grupos de dos o más; si todos son distintos, {"grupos": []}).')
    txt = _modelo(prompt, prompt[:12000], SIS_FUSION, fin, llamar=llamar, clave=clave, salida=1000, modelos=RAPIDOS)[0]
    j = IA.parsear(txt) if txt else None
    if not isinstance(j, dict) or "grupos" not in j:
        return unidos
    juntos = set()
    for g in j.get("grupos") or []:
        try:
            es = [dudosos[int(i) - 1] for i in g]
        except (ValueError, TypeError, IndexError):
            continue
        es = [e for e in es if e["id"] in exps]
        if len(es) < 2:
            continue
        a = max(es, key=lambda e: len(_mismas(e)))
        for b in es:
            if b is not a and b["id"] in exps and cerca(a, b):
                log(f"  mismo suceso: «{b['titulo'][:50]}» pasa a «{a['titulo'][:50]}»")
                _absorber(a, exps.pop(b["id"])); unidos += 1; juntos.add(b["id"])
    for e in dudosos:
        if e["id"] in exps:
            e["distinto_de"] = sorted(set(e.get("distinto_de") or []) | {o["id"] for o in dudosos if o is not e and o["id"] in exps})[-40:]
    return unidos


def _puntos(h, ahora):
    return h.get("m", 0) * 3 + min(h.get("n", 0), 60) + h.get("fal", 0) * 6 + h.get("her", 0) * 2 + (4 if h.get("dec") else 0) - (ahora - h["tu"]) / 3600000 / 6


def _viejo(exp):
    return bool(exp.get("informe")) and exp["informe"].get("red") != REDACCION


def trabajo(hechos, exps, ahora, solo=None):
    """Lista (hecho, expediente) a gestionar en este ciclo, lo más importante primero."""
    por_id = {h["id"]: h for h in hechos}
    cubierto = {i for e in exps.values() for i in e["hechos"]} | set(exps)
    out = []
    for e in exps.values():
        hs = [por_id[i] for i in e["hechos"] if i in por_id]
        if not hs:
            continue
        h = max(hs, key=lambda h: (h["id"] == e["id"], h.get("m", 0)))
        if solo:
            if solo in e["hechos"] or solo == e["id"]:
                return [(h, e)]
        elif ahora - e.get("revisado", 0) >= PERIODO_MIN * 60000 and _viejo(e):
            out.append((_puntos(h, ahora) + 1000, h, e))        # su informe es de un formato anterior: primero
        elif e["ultima"] >= ahora - ACTIVO_H * 3600000 and ahora - e.get("revisado", 0) >= PERIODO_MIN * 60000:
            out.append((_puntos(h, ahora) - 20 + (ahora - e.get("revisado", 0)) / 3600000 * 5, h, e))
    for h in hechos:
        if h["id"] in cubierto:
            continue
        if solo:
            if h["id"] == solo:
                return [(h, nuevo(h, ahora))]
        elif h["tu"] >= ahora - ACTIVO_H * 3600000 and (h.get("m", 0) >= 5 or h.get("fal", 0) > 0 or h.get("her", 0) >= 3):
            out.append((_puntos(h, ahora), h, None))
    out.sort(key=lambda x: -x[0])
    return [(h, e or nuevo(h, ahora)) for _, h, e in out]


def actualizar(docs, log=print, ahora=None, solo=None, clave=None, llamar=None, buscar_fn=IA.buscar, leer_fn=IA.leer, rss=None):
    t0 = time.time()
    ahora = ahora or int(time.time() * 1000)
    ruta = os.path.join(docs, "expedientes.json")
    previo = IA._j(ruta, {})
    exps = {k: e for k, e in (previo.get("expedientes") or {}).items() if e.get("v") == VERSION}
    import agente_ia as A
    clave = clave if clave is not None else os.environ.get("GEMINI_API_KEY", "").strip()
    if not (clave or A._token_github() or llamar):
        return "sin clave de IA: los expedientes no se actualizan"
    hechos = IA._j(os.path.join(docs, "hechos.json"), {}).get("hechos", [])
    if not hechos:
        return "sin hechos"
    idx = IA._indices(docs)
    fin = t0 + TOPE_S
    est = {"clave": bool(clave), "github_models": bool(A._token_github()), "diagnostico": []}
    est["unidos"] = fundir(exps, fin=fin, llamar=llamar, clave=clave, log=log)
    enlazar(exps, hechos, idx)
    n = 0
    tope = 1 if solo else max(MAX_POR_CICLO, min(3, sum(map(_viejo, exps.values()))))     # el tope de tiempo manda igual
    for h, exp in trabajo(hechos, exps, ahora, solo=solo)[:tope]:
        if fin - time.time() < 100:
            break
        if solo and exp.get("informe"):
            exp["pendiente_informe"] = True          # pedido a mano: se vuelve a redactar
        try:
            diag = procesar(h, exp, idx, ahora, fin, buscar_fn=buscar_fn, leer_fn=leer_fn, llamar=llamar, rss=rss, clave=clave, log=log)
        except Exception as e:
            diag = {"id": exp["id"], "error": f"{type(e).__name__} {str(e)[:160]}"}
        exp["revisado"] = ahora
        if exp["notas"]:
            exps[exp["id"]] = exp
            n += 1
        est["diagnostico"].append(diag)
        log("  expediente «%s»: %s" % (exp["titulo"][:60], ", ".join(f"{k}={v}" for k, v in diag.items() if k not in ("id", "titulo"))))
    fundir(exps, fin=0, llamar=lambda *a: ("", "", ""), log=log)     # lo recién creado que comparte notas con otro (sin consultar al modelo)
    enlazar(exps, hechos, idx)
    for e in exps.values():
        calcular(e, ahora)                                              # las mejoras del cálculo llegan a todos sin volver a leer
    vivos = sorted((e for e in exps.values() if e["ultima"] >= ahora - GUARDA_DIAS * DIA), key=lambda e: -e["ultima"])[:MAX_EXPEDIENTES]
    est["segundos"] = round(time.time() - t0)
    IA._escribir(ruta, {"generado": ahora, "estado": est, "expedientes": {e["id"]: e for e in vivos}})
    IA._escribir(os.path.join(docs, "expedientes_indice.json"), {i: e["id"] for e in vivos if e.get("informe") for i in e.get("hechos") or []})     # lo ligero que lee la lista de hechos
    return f"{n} expediente(s) gestionado(s), {len(vivos)} abierto(s)"


def actualizar_seguro(docs, log=print, **kw):
    """Como actualizar(), con tope duro de tiempo y sin dejar que un fallo detenga el ciclo."""
    import threading
    res = {}

    def corre():
        try:
            res["r"] = actualizar(docs, log=log, **kw)
        except Exception as e:
            res["r"] = f"error {type(e).__name__} {str(e)[:120]}"
    th = threading.Thread(target=corre, daemon=True)
    th.start(); th.join(TOPE_S + 90)
    return res.get("r", "sin respuesta a tiempo (se conserva lo anterior)")


if __name__ == "__main__":
    import sys
    a = sys.argv[1:]
    solo = a[a.index("--hecho") + 1] if "--hecho" in a else None
    print(actualizar(os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs"), solo=solo))
