# -*- coding: utf-8 -*-
"""Aprendizaje permanente de la sala: qué medios consolidan, qué variables importan y qué tan bien discrimina el nivel de confianza.

Cuando un hecho se cierra (sin actividad hace CIERRE_DIAS días) el motor mira qué pasó DESPUÉS de las notas de prensa y lo suma, una sola vez, a
contadores acumulados que nunca se reinician (docs/aprendizaje.json):
  · respaldo: ¿lo respaldó otra fuente independiente? ¿una fuente no periodística (oficial, satélite, internacional)?
  · originalidad: ¿el medio publicó una nota propia o repitió el titular de otro?
  · rapidez: cuando hubo dos o más medios independientes, ¿quién lo publicó primero?
De ahí salen, con encogimiento bayesiano hacia el promedio global (un medio con pocos casos se parece al promedio y solo se aleja de él cuando la
evidencia crece):
  · por medio: índice de respaldo con intervalo de Wilson, etapa de consolidación (En prueba / En consolidación / Consolidada) y un multiplicador
    que ajusta su peso en la credibilidad (triangulacion.cargar_pesos);
  · por variable (tipo de peligro, departamento, medios independientes, clase del primer medio, cifras, rapidez de la segunda fuente, fiabilidad
    media de los medios): cuántos hechos terminaron respaldados por una fuente no periodística, y el ranking de variables críticas (información
    mutua; solo se llama «crítica» a la que supera al azar en una prueba G con corrección de Bonferroni: con pocos casos casi toda variable parece útil);
  · calibración del criterio «n medios independientes»: sensibilidad, especificidad y valores predictivos, y el umbral que maximizaría J de Youden;
  · lectura adaptativa de portales (captacion.seleccionar) y descubrimiento de medios que aparecen en las notas pero no están en el registro.
Límite que se declara en la interfaz: no hay verdad de referencia. Las etiquetas son DÉBILES (respaldo posterior, no veracidad); un hecho sin
respaldo no es falso, y un medio que cubre lo local puede parecer poco respaldado por no tener competencia. Los umbrales 3 y 2 de la escala no se
cambian solos: el sistema mide y sugiere; cambiarlos exige validación del CCES."""
import datetime
import json
import math
import os
import time

import triangulacion as TRI

DIA = 86_400_000
CIERRE_DIAS = 7                 # un hecho sin actividad hace tantos días está cerrado
RETENER_DIAS = 60               # cuánto se recuerda qué hechos ya se plegaron (más que la ventana de 30 días de hechos.json)
PRIOR_K = 6                     # fuerza del encogimiento: un medio con 6 casos pesa lo mismo que el promedio global
N_PRUEBA, N_CONSOLIDADA = 8, 25
MULT_MIN, MULT_MAX = 0.75, 1.25
MIN_RESUELTOS = 60              # casos cerrados con canal no periodístico para sugerir un umbral
MIN_POR_CLASE = 15              # y al menos tantos respaldados como no respaldados
MIN_BIN = 15                    # casos mínimos de una categoría para nombrarla en el ranking de variables críticas
MARGEN_J = 0.10                 # un umbral solo se sugiere si mejora el J de Youden del vigente en al menos esto (menos es ruido)
ALFA = 0.05                     # una variable es «crítica» solo si su relación con el respaldo supera al azar (prueba G, corregida por las variables comparadas)
MIN_ESPERADO = 5                # las categorías con menos casos se agrupan en «otras» para que la prueba sea válida
HISTORIA_MAX = 400
CANDIDATOS_MIN_NOTAS = 5
CANDIDATOS_MAX = 40
EXPLORACION_MS = 12 * 3_600_000  # ningún portal queda sin leerse más de 12 horas, valga lo que valga
RUTA = "aprendizaje.json"
NO_PRENSA = ("Oficial nacional", "Satélite", "Internacional")
TIPOS_CON_CANAL = ("geológica", "meteorológica", "hidrológica", "climatológica", "biológica")   # tienen una fuente no periodística que pueda respaldarlos
UMBRALES = (2, 3, 4)
ETAPAS = ("En prueba", "En consolidación", "Consolidada")


# ───────────────────────────── estado ─────────────────────────────
def vacio():
    return {"version": 1, "desde": 0, "actualizado": 0, "plegados": {}, "cuenta": {"cerrados": 0, "con_medios": 0}, "medios": {}, "vars": {}, "calibracion": {}, "historia": [],
            "candidatos": [], "pesos": {}, "resumen": {}}


def cargar(docs):
    try:
        with open(os.path.join(docs, RUTA), encoding="utf-8") as f:
            e = json.load(f)
        base = vacio()
        base.update({k: e[k] for k in base if k in e})
        if "cuenta" not in e:                                       # archivo anterior al contador: parte de lo que ya recuerda
            base["cuenta"] = {"cerrados": len(base["plegados"]), "con_medios": len(base["plegados"])}
        return base
    except Exception:
        return vacio()


def guardar(docs, est):
    ruta = os.path.join(docs, RUTA)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(est, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, ruta)


# ───────────────────────────── estadística ─────────────────────────────
def wilson(k, n, z=1.96):
    """Intervalo de Wilson de una proporción: honesto con pocos casos."""
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - a) / d), min(1.0, (c + a) / d)


def etapa(n):
    return ETAPAS[0] if n < N_PRUEBA else ETAPAS[1] if n < N_CONSOLIDADA else ETAPAS[2]


def _media_global(medios):
    n = sum(m["n"] for m in medios.values())
    return (sum(m["co"] for m in medios.values()) / n) if n else 0.4


def respaldo(m, mu):
    """Índice de respaldo con encogimiento hacia el promedio global mu."""
    return (m["co"] + PRIOR_K * mu) / (m["n"] + PRIOR_K)


def multiplicador(m, mu):
    """Ajuste del peso del medio en la credibilidad: 1 si está en prueba; en torno a 1 ± 0,25 según su respaldo (ya encogido)."""
    if m["n"] < N_PRUEBA:
        return 1.0
    return round(min(MULT_MAX, max(MULT_MIN, 1 + 0.8 * (respaldo(m, mu) - mu))), 3)


def _gammaq(a, x):
    """Función gamma incompleta regularizada superior Q(a, x) (serie o fracción continua; sin scipy)."""
    if x <= 0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1:
        ap, d = a, 1.0 / a
        suma = d
        for _ in range(500):
            ap += 1
            d *= x / ap
            suma += d
            if abs(d) < abs(suma) * 1e-13:
                break
        return max(0.0, min(1.0, 1.0 - suma * math.exp(-x + a * math.log(x) - gln)))
    tiny = 1e-300
    b = x + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 500):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        de = d * c
        h *= de
        if abs(de - 1) < 1e-13:
            break
    return max(0.0, min(1.0, math.exp(-x + a * math.log(x) - gln) * h))


def chi2_sf(x, gl):
    """P(χ² con gl grados de libertad ≥ x)."""
    return 1.0 if gl <= 0 else _gammaq(gl / 2.0, x / 2.0)


def prueba_g(bins):
    """Prueba G de independencia entre la categoría de una variable y el respaldo. bins = {categoría: {n, pos}}.
    Agrupa en «otras» las categorías con pocos casos (si no, la prueba no vale). Devuelve (G, gl, p); p = 1 si no hay nada que probar."""
    grandes = [(b["n"], b["pos"]) for b in bins.values() if b["n"] >= MIN_ESPERADO]
    resto = [(b["n"], b["pos"]) for b in bins.values() if 0 < b["n"] < MIN_ESPERADO]
    if resto:
        grandes.append((sum(n for n, _ in resto), sum(q for _, q in resto)))
    N = sum(n for n, _ in grandes)
    P = sum(q for _, q in grandes)
    if len(grandes) < 2 or N <= 0 or P in (0, N):
        return 0.0, 0, 1.0
    g = 0.0
    for n, q in grandes:
        for obs, tot in ((q, P), (n - q, N - P)):
            esp = n * tot / N
            if obs > 0 and esp > 0:
                g += 2 * obs * math.log(obs / esp)
    gl = len(grandes) - 1
    return max(0.0, g), gl, chi2_sf(max(0.0, g), gl)


# ───────────────────────────── variables de un hecho ─────────────────────────────
def _clase_medio(nombre):
    p = TRI.peso_inicial(nombre)
    return "agencia u oficial" if p >= .9 else "medio principal" if p >= .7 else "otro medio"


def _bin_segunda(origenes):
    ts = sorted(o[2] for o in origenes if o[2])
    if len(origenes) < 2 or len(ts) < 2:
        return "sin segundo medio"
    h = (ts[1] - ts[0]) / 3600.0                # las notas guardan segundos
    return "menos de 2 h" if h < 2 else "2 a 12 h" if h < 12 else "más de 12 h"


def variables_de(h, est):
    """Variables observables de un hecho, categorizadas (se miden ANTES de sumar el hecho al aprendizaje)."""
    o = h.get("_or") or []
    n = len(o)
    mu = _media_global(est["medios"])
    fi = [respaldo(est["medios"][x[0]], mu) for x in o if x[0] in est["medios"] and est["medios"][x[0]]["n"] >= N_PRUEBA]
    media = sum(fi) / len(fi) if fi else None
    d = (h.get("d") or [""])[0] or "sin ubicar"
    return {
        "medios independientes": "1" if n <= 1 else "2" if n == 2 else "3 o más",
        "tipo de peligro": h.get("t") or "sin tipo",
        "departamento": d,
        "primer medio": _clase_medio(o[0][1]) if o else "sin medio",
        "cifras": "con cifras" if (h.get("fam") or h.get("fal") or h.get("her")) else "sin cifras",
        "segunda fuente": _bin_segunda(o),
        "fiabilidad de los medios": "sin historial" if media is None else "baja" if media < mu - .08 else "alta" if media > mu + .08 else "media",
    }


def _info_mutua(bins):
    """Información mutua (bits) entre la categoría y el respaldo: cuánto ayuda conocer la variable. bins = {categoría: {n, pos}}."""
    N = sum(b["n"] for b in bins.values())
    P = sum(b["pos"] for b in bins.values())
    if N <= 0 or P in (0, N):
        return 0.0
    p = P / N
    s = 0.0
    for b in bins.values():
        if not b["n"]:
            continue
        q = (b["pos"] + p) / (b["n"] + 1)                       # suavizado mínimo
        w = b["n"] / N
        s += w * (q * math.log2(q / p) + (1 - q) * math.log2((1 - q) / (1 - p)))
    return max(0.0, s)


# ───────────────────────────── plegar un hecho cerrado ─────────────────────────────
def cerrado(h, ahora):
    return bool(h.get("tu")) and ahora - h["tu"] >= CIERRE_DIAS * DIA


def plegar(est, h, ahora):
    """Suma un hecho cerrado al aprendizaje, una sola vez (por k). Devuelve True si se sumó."""
    k = h.get("k")
    o = h.get("_or") or []
    if not k or k in est["plegados"]:
        return False
    est["plegados"][k] = int(ahora)
    est["cuenta"]["cerrados"] += 1                                 # total acumulado: 'plegados' solo recuerda los últimos RETENER_DIAS
    if not o:
        return False                                              # sin notas de prensa independientes no hay nada que aprender de los medios
    est["cuenta"]["con_medios"] += 1
    fams = {TRI.familia(c.get("o")) for c in (h.get("co") or [])}
    if h.get("of"):
        fams.add("Oficial nacional")
    ext = bool(fams & set(NO_PRENSA))                              # lo respaldó una fuente no periodística
    corrob = len(o) >= 2 or ext                                    # lo consolidó otro medio independiente o una fuente oficial, satelital o internacional (un modelo no confirma)
    if h.get("t") in TIPOS_CON_CANAL:
        for v, b in variables_de(h, est).items():
            c = est["vars"].setdefault(v, {}).setdefault(b, {"n": 0, "pos": 0})
            c["n"] += 1
            c["pos"] += int(ext)
        for u in UMBRALES:
            c = est["calibracion"].setdefault(str(u), {"tp": 0, "fp": 0, "fn": 0, "tn": 0})
            pred = len(o) >= u
            c[("tp" if ext else "fp") if pred else ("fn" if ext else "tn")] += 1
    multi = len(o) >= 2
    primero = bool(multi and o[0][2] and (o[1][2] or 1e18) > o[0][2])
    for i, x in enumerate(o):
        clave, nombre = x[0], x[1]
        m = est["medios"].setdefault(clave, {"nom": nombre, "n": 0, "co": 0, "ex": 0, "m": 0, "pio": 0, "cop": 0, "p1": int(ahora), "p2": int(ahora)})
        m["n"] += 1
        m["co"] += int(corrob)
        m["ex"] += int(ext)
        m["p2"] = int(ahora)
        if multi:
            m["m"] += 1
            if i == 0 and primero:
                m["pio"] += 1
        for c in (x[3] if len(x) > 3 and isinstance(x[3], list) else []):
            ck = TRI.clave_medio(c)
            if ck:
                mc = est["medios"].setdefault(ck, {"nom": TRI.canon_medio(c) or c, "n": 0, "co": 0, "ex": 0, "m": 0, "pio": 0, "cop": 0, "p1": int(ahora), "p2": int(ahora)})
                mc["cop"] += 1
    if not est["desde"]:
        est["desde"] = int(ahora)
    return True


# ───────────────────────────── derivados ─────────────────────────────
def derivar(est, ahora):
    """Índices por medio, pesos, ranking de variables críticas, calibración y resumen. Todo sale de los contadores."""
    med = est["medios"]
    mu = _media_global(med)
    est["pesos"] = {}
    et = {e: 0 for e in ETAPAS}
    for k, m in med.items():
        lo, hi = wilson(m["co"], m["n"])
        m["resp"] = round(respaldo(m, mu), 3)
        m["ic"] = [round(lo, 3), round(hi, 3)]
        m["orig"] = round(m["n"] / (m["n"] + m["cop"]), 3) if (m["n"] + m["cop"]) else None
        m["rap"] = round((m["pio"] + 1) / (m["m"] + 2), 3) if m["m"] >= 5 else None
        m["et"] = etapa(m["n"]) if m["n"] else None
        m["mul"] = multiplicador(m, mu) if m["n"] else 1.0
        if m["n"]:
            et[m["et"]] += 1
            if m["mul"] != 1.0:
                est["pesos"][k] = m["mul"]
    # variables críticas
    ranking = []
    for v, bins in est["vars"].items():
        N = sum(b["n"] for b in bins.values())
        P = sum(b["pos"] for b in bins.values())
        if N < MIN_BIN:
            continue
        cand = [(b["pos"] / b["n"], c, b["n"], b["pos"]) for c, b in bins.items() if b["n"] >= MIN_BIN]
        mejor = max(cand) if cand else None
        peor = min(cand) if cand else None
        _, gl, pv = prueba_g(bins)
        ranking.append({"v": v, "info": round(_info_mutua(bins), 4), "n": N, "base": round(P / N, 3), "gl": gl, "p": pv,
                        "alto": ({"c": mejor[1], "p": round(mejor[0], 3), "n": mejor[2]} if mejor else None),
                        "bajo": ({"c": peor[1], "p": round(peor[0], 3), "n": peor[2]} if peor and peor != mejor else None),
                        "bins": {c: [b["n"], b["pos"]] for c, b in sorted(bins.items(), key=lambda x: -x[1]["n"])[:8]}})
    for r in ranking:                                                # corrección de Bonferroni por las variables comparadas: una sola que parezca crítica por azar no basta
        r["p"] = round(min(1.0, r["p"] * len(ranking)), 4)
        r["sig"] = bool(r["gl"] and r["p"] < ALFA)
    ranking.sort(key=lambda r: (not r["sig"], -r["info"]))
    # calibración del criterio «n medios independientes ≥ u»
    cal = {}
    for u, c in est["calibracion"].items():
        tp, fp, fn, tn = c["tp"], c["fp"], c["fn"], c["tn"]
        pos, neg = tp + fn, fp + tn
        d = {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "n": pos + neg}
        d["sens"] = round(tp / pos, 3) if pos else None
        d["esp"] = round(tn / neg, 3) if neg else None
        d["vpp"] = round(tp / (tp + fp), 3) if (tp + fp) else None
        d["vpn"] = round(tn / (tn + fn), 3) if (tn + fn) else None
        d["j"] = round(d["sens"] + d["esp"] - 1, 3) if (pos and neg) else None
        cal[u] = d
    ok = {int(u): d["j"] for u, d in cal.items() if d["j"] is not None and d["tp"] + d["fn"] >= MIN_POR_CLASE and d["fp"] + d["tn"] >= MIN_POR_CLASE and d["n"] >= MIN_RESUELTOS}
    sug = None
    if TRI.UMBRAL_ALTA in ok:
        mejor = max(ok, key=lambda u: (ok[u], -u))
        if mejor != TRI.UMBRAL_ALTA and ok[mejor] - ok[TRI.UMBRAL_ALTA] >= MARGEN_J:
            sug = mejor
    resueltos = max([d["n"] for d in cal.values()] or [0])
    est["resumen"] = {"mu": round(mu, 3), "medios": sum(1 for m in med.values() if m["n"]), "etapas": et, "resueltos": resueltos, "plegados": len(est["plegados"]), "cerrados": est["cuenta"]["cerrados"], "con_medios": est["cuenta"]["con_medios"],
                      "variables": ranking, "calibracion": cal, "umbral_vigente": TRI.UMBRAL_ALTA, "umbral_sugerido": sug,
                      "suficiente": TRI.UMBRAL_ALTA in ok, "minimos": {"resueltos": MIN_RESUELTOS, "por_clase": MIN_POR_CLASE, "margen_j": MARGEN_J, "alfa": ALFA}}
    return est


# ───────────────────────────── observados y candidatos ─────────────────────────────
def observados(eventos, ahora, dias=30):
    """Medios de prensa vistos en las notas recientes: {clave: {nom, notas}} (cada nota cuenta una vez por medio)."""
    out = {}
    lim = ahora - dias * DIA
    for e in eventos or ():
        if e.get("origen") != "prensa" or (e.get("ts") or 0) < lim:
            continue
        for n in TRI.notas_de(e):
            k, nom = TRI.clave_medio(n[0]), TRI.canon_medio(n[0])
            if k and nom:
                d = out.setdefault(k, {"nom": nom, "notas": 0})
                d["notas"] += 1
    return out


def registrados(docs=None):
    """Claves de los portales que el sistema ya sigue (registro + los descubiertos)."""
    ks = set()
    try:
        import captacion
        for n in captacion.PORTALES:
            ks.add(TRI.clave_medio(n))
        if docs:
            d = captacion._descubiertos(docs)
            for n in list((d.get("urls") or {}).keys()) + list((d.get("nuevos") or {}).keys()):
                ks.add(TRI.clave_medio(n))
    except Exception:
        pass
    ks.discard("")
    return ks


def candidatos(obs, reg, est):
    """Medios que publican notas sobre peligros en Bolivia y no están en el registro: los más productivos primero."""
    out = []
    for k, d in obs.items():
        if k in reg or d["notas"] < CANDIDATOS_MIN_NOTAS:
            continue
        m = est["medios"].get(k) or {}
        out.append({"c": k, "n": d["nom"], "notas": d["notas"], "hechos": m.get("n", 0)})
    out.sort(key=lambda x: (-x["notas"], x["c"]))
    return out[:CANDIDATOS_MAX]


def por_descubrir(docs, ahora, tope=2, semana=7 * DIA, mes=30 * DIA):
    """[(clave, nombre)] de candidatos que toca intentar encontrar: cada uno una vez por semana (tras 3 intentos fallidos, una vez al mes)."""
    est = cargar(docs)
    try:
        import captacion
        desc = captacion._descubiertos(docs)
    except Exception:
        desc = {}
    intentos = desc.get("nuevos_intentos") or {}
    out = []
    for c in est.get("candidatos") or []:
        i = intentos.get(c["c"]) or {}
        espera = mes if (i.get("n") or 0) >= 3 else semana
        if ahora - (i.get("t") or 0) >= espera:
            out.append((c["c"], c["n"]))
    return out[:tope]


# ───────────────────────────── historia diaria ─────────────────────────────
def _fecha(ahora):
    return datetime.datetime.fromtimestamp(ahora / 1000, datetime.timezone(datetime.timedelta(hours=-4))).strftime("%Y-%m-%d")


def _leer(docs, nombre):
    try:
        with open(os.path.join(docs, nombre), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def instantanea(est, docs, ahora):
    """Una foto por día: cómo van la calibración, la consolidación de los medios y la puerta de captación (sensibilidad medida por validación cruzada)."""
    r = est["resumen"]
    c3 = (r.get("calibracion") or {}).get("3") or {}
    c2 = (r.get("calibracion") or {}).get("2") or {}
    pm = _leer(docs, "puerta_metricas.json")
    ml = _leer(docs, "ml_estado.json")
    snap = {"f": _fecha(ahora), "cer": r.get("cerrados", 0), "res": r.get("resueltos", 0), "med": r.get("medios", 0), "cons": (r.get("etapas") or {}).get("Consolidada", 0),
            "sens3": c3.get("sens"), "esp3": c3.get("esp"), "vpp3": c3.get("vpp"), "sens2": c2.get("sens"), "esp2": c2.get("esp"), "vpp2": c2.get("vpp")}
    # claves reales de los archivos del clasificador (puerta_metricas.json y ml_estado.json): sensibilidad y falsos positivos de la puerta, exactitud del tipo
    for a, src, b in (("pu_sens", pm, "sensibilidad_puerta"), ("pu_fp", pm, "falsos_positivos_puerta"), ("ml_tipo", (ml.get("tipo") or {}), "exactitud")):
        v = src.get(b)
        if isinstance(v, (int, float)):
            snap[a] = round(float(v), 3)
    h = [x for x in est["historia"] if x.get("f") != snap["f"]]
    h.append(snap)
    est["historia"] = h[-HISTORIA_MAX:]


# ───────────────────────────── punto de entrada ─────────────────────────────
def actualizar(docs, hechos, eventos, ahora=None):
    """Pliega los hechos cerrados, recalcula los derivados y guarda docs/aprendizaje.json. Devuelve un texto para el registro del ciclo.
    Nunca debe detener el ciclo: quien lo llame lo envuelve en try/except."""
    ahora = int(ahora or time.time() * 1000)
    est = cargar(docs)
    nuevos = 0
    for h in sorted(hechos, key=lambda x: x.get("tu") or 0):
        if cerrado(h, ahora) and plegar(est, h, ahora):
            nuevos += 1
    lim = ahora - RETENER_DIAS * DIA
    est["plegados"] = {k: t for k, t in est["plegados"].items() if t >= lim}
    derivar(est, ahora)
    obs = observados(eventos, ahora)
    est["candidatos"] = candidatos(obs, registrados(docs), est)
    est["resumen"]["observados"] = len(obs)
    est["resumen"]["candidatos"] = len(est["candidatos"])
    est["resumen"]["con_historial"] = est["resumen"]["medios"]
    instantanea(est, docs, ahora)
    est["actualizado"] = ahora
    guardar(docs, est)
    r = est["resumen"]
    return "%d hechos cerrados sumados (%d en total) · %d medios con historial (%s) · %d observados, %d candidatos fuera del registro" % (
        nuevos, r["cerrados"], r["medios"], ", ".join("%d %s" % (v, k.lower()) for k, v in r["etapas"].items()), len(obs), len(est["candidatos"]))


# ───────────────────────────── lo que usan otros módulos ─────────────────────────────
def pesos(docs):
    """{clave de medio: multiplicador} aprendido, para triangulacion.cargar_pesos."""
    return cargar(docs).get("pesos") or {}


def valor_portales(docs, estado, nombres=None):
    """Peso de lectura de cada portal para captacion.seleccionar (0,25–2). Sin datos suficientes vale 1 para todos y la rotación es la de siempre.
    Sube con las notas relevantes que el portal aporta por lectura y con el respaldo que reciben sus notas; baja si lleva muchas lecturas sin aportar nada."""
    est = cargar(docs)
    med = est.get("medios") or {}
    mu = (est.get("resumen") or {}).get("mu", .4)
    rend = {}
    for n, p in (estado or {}).items():
        if (p.get("lec") or 0) >= 6:
            rend[n] = (p.get("pel") or 0) / p["lec"]
    orden = sorted(rend.values())
    out = {}
    for n in (nombres or estado or {}):
        p = (estado or {}).get(n) or {}
        v = 1.0
        if n in rend:
            pct = sum(1 for x in orden if x < rend[n]) / max(1, len(orden) - 1)       # percentil de rendimiento entre los portales con historia
            v = .5 + pct
            if (p.get("pel") or 0) < 0.05 and (p.get("lec") or 0) >= 24:       # muchas lecturas y ninguna nota relevante (la memoria decae: nunca es exactamente 0)
                v = .25
        m = med.get(TRI.clave_medio(n))
        if m and m.get("n", 0) >= N_PRUEBA:
            v *= .85 + .3 * min(1.0, max(0.0, (respaldo(m, mu) - (mu - .2)) / .4))
        out[n] = round(min(2.0, max(.25, v)), 3)
    return out
