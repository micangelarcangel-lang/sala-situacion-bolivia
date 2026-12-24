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
import os, re, json, time, hashlib
import concurrent.futures as cf
import informe_ia as IA

DIA = 86400000
MAX_POR_CICLO = int(os.environ.get("EXPEDIENTE_MAX", "1") or 1)
TOPE_S = int(os.environ.get("EXPEDIENTE_TOPE_S", "230") or 230)
VERSION = 2               # cambia cuando cambia lo que se anota: los expedientes anteriores se rehacen
LOTE = 10                 # notas por llamada al decidir
MAX_NUEVAS = int(os.environ.get("EXPEDIENTE_NOTAS", "40") or 40)   # notas nuevas que se leen por expediente y ciclo (el resto, en el siguiente)
RAPIDOS = ["gemini-flash-lite-latest", "gemini-2.5-flash-lite", "gemini-flash-latest"]   # decidir y ordenar son muchas llamadas: modelos rápidos y de cuota amplia
TOTAL = "Toda la emergencia"
PERIODO_MIN = 30
ACTIVO_H = 72             # un expediente se sigue mientras haya notas del suceso en este plazo
GUARDA_DIAS = 30
MAX_EXPEDIENTES = 30
DATOS = ["fallecidos", "heridos", "desaparecidos", "atrapados", "siguen_atrapados", "rescatados", "evacuados", "familias", "viviendas"]
OFICIAL = re.compile(r"\b(ministr|viceministr|gobernador|gobernacion|alcald|defensa civil|vidreci|polic|bombero|felcc|senamhi|director|secretari|comandante|sedes|coed|gobierno|presidente|vocero|fiscal)")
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
    out.sort(key=lambda x: x[:3])
    return [x[3] for x in out], errores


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
        t, m, e = A._llamar(clave, prompt_g, modelos=modelos, t=75, fin=fin, sis=sis, salida=salida)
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
    datos = exp["datos"]
    if not datos:
        return
    sabidos = sorted({d["alcance"] for d in datos if d.get("alcance")})
    filas = "\n".join(f"{i}. {d['k']} = {d['v']} · dicho: «{d.get('dicho') or ''}» · {d['cita'][:170]}" for i, d in enumerate(datos, 1) if not d.get("alcance"))
    if not filas:
        return
    prompt = (f"EMERGENCIA: {exp['titulo']}\nAlcances ya usados: {', '.join(sabidos) or 'ninguno'}\n\nPara cada cifra numerada indica su alcance: «{TOTAL}» si es el balance de toda la zona afectada, "
              "o el nombre corto de la parte concreta a la que se refiere (una mina, un municipio). Usa el mismo nombre, letra por letra, para la misma parte y los menos alcances posibles. "
              "Un balance que habla de «las lluvias», «las riadas» o «el norte de La Paz» es de toda la emergencia; una cifra sobre los mineros de una mina es de esa mina.\n"
              'Formato: {"alcances": [{"i": 1, "a": "..."}]}\n\nCIFRAS:\n' + filas)
    txt = _modelo(prompt, prompt[:12000], SIS_ORDEN, fin, llamar=llamar, clave=clave, salida=4000, modelos=RAPIDOS)[0]
    for r in (IA.parsear(txt) or {}).get("alcances") or []:
        try:
            d, a = datos[int(r["i"]) - 1], re.sub(r"\s+", " ", str(r["a"])).strip()[:50]
        except (KeyError, ValueError, TypeError, IndexError):
            continue
        if a and not d.get("alcance"):
            d["alcance"] = TOTAL if IA.norm(a) == IA.norm(TOTAL) else a


# ------------------------------------------------------------------ TRIANGULAR
def _triangula(ds):
    ultimo = {}
    for d in ds:
        if d["ts"] >= ds[-1]["ts"] - DIA:
            ultimo[IA.clave_medio(d["m"])] = d
    vals = sorted(ultimo.values(), key=lambda d: d["ts"])
    vig = ([d for d in vals if d["oficial"]] or vals)[-1]
    serie = [d for d in ds if d["oficial"]] or ds
    cambios = []
    for d in serie:
        if not cambios or cambios[-1]["v"] != d["v"]:
            cambios.append({"v": d["v"], "ts": d["ts"], "m": d["m"]})
    campos = ("v", "m", "ts", "u", "quien", "cita", "oficial")
    return dict({c: vig[c] for c in campos}, respaldo=len({IA.clave_medio(d["m"]) for d in ds if d["v"] == vig["v"]}),
                otras=[{c: d[c] for c in campos} for d in reversed(vals) if d["v"] != vig["v"]][:6], cambios=cambios[-8:])


def triangular(datos):
    """Por alcance y dato: cifra vigente (la oficial más reciente; si no hay oficial, la más reciente), cuántos medios la respaldan, qué otras se dicen y cómo cambió."""
    out = {}
    nombres = {d.get("alcance") or _plan_b(d) for d in datos}
    for a in sorted(nombres, key=lambda a: (a != TOTAL, -sum(1 for d in datos if (d.get("alcance") or _plan_b(d)) == a), a)):
        for k in DATOS:
            ds = sorted((d for d in datos if d["k"] == k and (d.get("alcance") or _plan_b(d)) == a), key=lambda d: (d["ts"], d["v"]))
            if ds:
                out.setdefault(a, {})[k] = _triangula(ds)
    return out


# ------------------------------------------------------------------ REDACTAR
def elegir(exp):
    """Las notas del suceso que lee el redactor: una por medio, primero las que aportan cifras y las más recientes."""
    con_dato = {d["u"] for d in exp["datos"]}
    mismas = sorted((n for n in exp["notas"] if n["d"] == "mismo" and n["texto"]), key=lambda n: (n["u"] not in con_dato, -n["ts"]))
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
    inf.update({"generado": ahora, "modelo": modelo, "verificacion": {"afirmaciones": tot, "aceptadas": ac}, "advertencias": adv[:12], "imagenes": IA.imagenes(leidas),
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
    for i in range(0, len(leidas), LOTE):
        if fin - time.time() < 45:
            diag["cortado"] = "tiempo agotado: el resto se decide en el siguiente ciclo"; break
        lote = leidas[i:i + LOTE]
        txt, modelo, err = _modelo(prompt_gestor(exp, lote, 1400), prompt_gestor(exp, lote, 500), SIS_GESTOR, fin, llamar=llamar, clave=clave, modelos=RAPIDOS)
        if not txt:
            diag["error"] = "el modelo no respondió al decidir: " + (err or "")[:160]; break
        diag["modelo"] = modelo
        decididas += anotar(exp, lote, IA.parsear(txt), adv)
    ordenar(exp, fin, llamar=llamar, clave=clave)
    exp["cifras"] = triangular(exp["datos"])
    mismas = [n for n in exp["notas"] if n["d"] == "mismo"]
    exp["ultima"] = max([exp.get("ultima") or 0] + [n["ts"] for n in mismas])
    diag.update({"decididas": decididas, "del_suceso": len(mismas), "antecedentes": sum(1 for n in exp["notas"] if n["d"] == "antecedente"),
                 "otros": sum(1 for n in exp["notas"] if n["d"] == "otro"), "descartados": len(adv)})
    exp["descartes"] = (adv + (exp.get("descartes") or []))[:20]
    if decididas:
        exp["actualizado"] = ahora
    if len(mismas) > antes or (not exp.get("informe") and mismas):
        elegidas = elegir(exp)
        ya = {n.get("url"): n for n in leidas}
        faltan = [{"url": n["u"], "medio": n["m"], "titulo": n["t"], "ts": n["ts"]} for n in elegidas if n["u"] not in ya]
        ya.update({n.get("url"): n for n in leer_todas(faltan, min(fin, time.time() + 45), leer_fn=leer_fn)})
        para = [ya[n["u"]] for n in elegidas if n["u"] in ya and ya[n["u"]].get("texto")]
        para.sort(key=lambda n: n.get("ts_pub") or n.get("ts") or 0)
        if len(para) >= 2 and fin - time.time() > 30:
            inf, err = redactar(exp, para, ahora, fin, llamar=llamar, clave=clave)
            if inf:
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
        if mejor and u and len(u & mismas[mejor]) * 2 >= len(u) and h["id"] not in exps[mejor]["hechos"]:
            exps[mejor]["hechos"].append(h["id"])


def _puntos(h, ahora):
    return h.get("m", 0) * 3 + min(h.get("n", 0), 60) + h.get("fal", 0) * 6 + h.get("her", 0) * 2 + (4 if h.get("dec") else 0) - (ahora - h["tu"]) / 3600000 / 6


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
    enlazar(exps, hechos, idx)
    fin = t0 + TOPE_S
    est = {"clave": bool(clave), "github_models": bool(A._token_github()), "diagnostico": []}
    n = 0
    for h, exp in trabajo(hechos, exps, ahora, solo=solo)[:1 if solo else MAX_POR_CICLO]:
        if fin - time.time() < 100:
            break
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
    enlazar(exps, hechos, idx)
    vivos = sorted((e for e in exps.values() if e["ultima"] >= ahora - GUARDA_DIAS * DIA), key=lambda e: -e["ultima"])[:MAX_EXPEDIENTES]
    est["segundos"] = round(time.time() - t0)
    IA._escribir(ruta, {"generado": ahora, "estado": est, "expedientes": {e["id"]: e for e in vivos}})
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
