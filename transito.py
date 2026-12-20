# -*- coding: utf-8 -*-
"""Tránsito y accidentes: detecta hechos viales en la prensa, une las notas que cuentan el MISMO hecho
y le asigna un nivel de confianza según cuántas fuentes independientes lo respaldan (regla única de triangulacion.py).
Salida: docs/transito.json (acumulativo) y docs/datos/transito_hechos.csv
Confianza: Alta = 3 o más fuentes independientes · Media = 2 · Baja = 1; varios medios con el mismo titular suman una sola (siempre 'preliminar': no hay fuente oficial abierta de Policía/ABC/SUMA)."""
import re, os, csv, json, time, hashlib, unicodedata, datetime as dt
import triangulacion as TRI          # escala, regla y peso de cada medio: una sola vez para todo el sistema

TZ = dt.timezone(dt.timedelta(hours=-4))
DEPS = ["La Paz", "Cochabamba", "Santa Cruz", "Oruro", "Potosí", "Chuquisaca", "Tarija", "Beni", "Pando"]

_CHOQUE = r"accident|colisi|choqu|chocar|choco|vuelc|volcad|volco|embarranc|atropell|despist|despen|precipit|cayo a|cae a|cayeron a|siniestro vial|siniestro de transito|rodo"
_VIA = r"carretera|ruta|camino|\bvia\b|\bvias\b|transito|\bbus\b|omnibus|flota|minibus|micro\b|microbus|camion|cisterna|vehicul|motociclet|\bmoto\b|\bauto\b|automovil|volqueta|taxi|trufi|trailer|avenida|puente|conductor|chofer|pasajeros|autopista|curva|yungas|camioneta|vagoneta|motorizado|ciclista|peaton"
_EXCL = r"aeronave|avion|avioneta|helicopter|aereo|\btren\b|accidente cerebro|accidente laboral|accidente de trabajo|\bmina\b|minero|\bbote\b|lancha|barco|naufrag|getafe|toledo|madrid|espana|accidente nuclear|fuga|derrame|incendio de"


def norm(t):
    t = "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


def clasificar(titulo, detalle=""):
    """Devuelve {'tipo','vehiculo','tramo'} si el texto describe un hecho de tránsito; si no, None."""
    t = norm(titulo)
    if not re.search(_CHOQUE, t) or not re.search(_VIA, t) or re.search(_EXCL, t):
        return None
    if re.search(r"vuelc|volcad|volco", t):
        tipo = "Vuelco"
    elif re.search(r"embarranc|barranco|despen|precipit|cayo a|cae a|cayeron a|rodo", t):
        tipo = "Caída a barranco / embarrancamiento"
    elif re.search(r"atropell", t):
        tipo = "Atropello"
    elif re.search(r"choqu|chocar|choco|colisi", t):
        tipo = "Choque / colisión"
    else:
        tipo = "Accidente (sin precisar)"
    if re.search(r"minibus|trufi|microbus|\bmicro\b", t):
        veh = "Minibús / micro"
    elif re.search(r"\bbus\b|omnibus|flota|pasajeros", t):
        veh = "Bus / flota"
    elif re.search(r"camion|cisterna|volqueta|trailer", t):
        veh = "Camión / carga"
    elif re.search(r"motociclet|\bmoto\b|motorizado", t):
        veh = "Motocicleta"
    elif re.search(r"ciclista|peaton", t):
        veh = "Peatón / ciclista"
    elif re.search(r"\bauto\b|automovil|camioneta|vagoneta|taxi|vehicul", t):
        veh = "Auto / camioneta"
    else:
        veh = "No precisado"
    m = re.search(r"(?:ruta|carretera|v[ií]a|camino)\s+(?:a|al|de|del|entre)?\s*((?:[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)(?:\s*[-–a]\s*(?:[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+))?)", str(titulo or ""))
    return {"tipo": tipo, "vehiculo": veh, "tramo": m.group(1).strip() if m else ""}


_STOP = set("accidente accidentes deja dejan dejo heridos herido herida muertos muerto fallecidos fallecido carretera ruta camino bolivia una unos las los del por con tras entre sobre para como esta este que sus mas hay luego cinco cuatro tres dos graves grave persona personas video foto fotos ultima hora urgente atencion reportan reporta reportaron informa informan vehiculo vehiculos conductor chofer pasajeros".split())
# palabras que describen el MISMO hecho aunque el titular use otra palabra: se reducen a un concepto
_SINON = {"colision": "choque", "chocan": "choque", "choca": "choque", "choco": "choque", "chocaron": "choque", "triple": "choque", "frontal": "choque", "volcado": "vuelco", "volco": "vuelco", "volcadura": "vuelco",
          "quemado": "quemadura", "quemaduras": "quemadura", "quemaron": "quemadura", "incendio": "fuego", "llamas": "fuego", "cisternas": "cisterna", "camiones": "camion", "buses": "bus", "omnibus": "bus", "flota": "bus"}
_GEN = {"oruro", "potosi", "paz", "cruz", "santa", "cochabamba", "tarija", "beni", "pando", "chuquisaca", "bolivia", "carret", "ruta", "choque", "vuelco", "fuego", "bus", "camion", "cisterna", "quemadura", "terapia", "intensiva", "evacuan", "bomberos", "controlan", "complica", "circulacion", "congestionamiento", "tercer", "grado", "cuerpo", "lucha", "vida"}


_PREF = (("colisi", "choque"), ("choqu", "choque"), ("chocar", "choque"), ("volc", "vuelco"), ("vuelc", "vuelco"), ("quemad", "quemadura"), ("quemar", "quemadura"), ("quemadur", "quemadura"),
         ("incendi", "fuego"), ("cistern", "cisterna"), ("camion", "camion"), ("omnibus", "bus"))


def _stem(w):
    w = _SINON.get(w, w)
    for p, r in _PREF:
        if w.startswith(p):
            return r
    return w[:6] if len(w) > 6 else w


def _toks(t):
    return {_stem(w) for w in norm(t).split() if len(w) >= 4 and w not in _STOP}


def _ents(t):
    """Nombres propios / lugares del titular (palabras con mayúscula que no están al inicio): sirven para decir 'es el mismo hecho'."""
    out = set()
    for i, w in enumerate(re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{4,}", str(t or ""))):
        if w[0].isupper() and norm(w) not in _STOP and norm(w) not in {"santa", "cruz", "paz", "oruro", "potosi", "cochabamba", "tarija", "beni", "pando", "chuquisaca", "bolivia", "carretera", "accidente", "choque", "atencion", "video", "muere", "mueren"}:
            out.add(_stem(norm(w)))
    return out


def _sim(a, b):
    if not a or not b:
        return 0
    return len(a & b) / min(len(a), len(b))


def _compat(da, db):
    """Departamentos compatibles: comparten alguno, o alguno de los dos no está identificado."""
    return not da or not db or bool(da & db)


def _tramo(t):
    m = re.search(r"([A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)\s*[-–]\s*([A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)", str(t or ""))
    return frozenset({norm(m.group(1)), norm(m.group(2))}) if m else frozenset()


_TIPOS_FUERTES = ("vuelc", "volcad", "atropell", "barranco", "embarranc")


def norm_tit_igual(g, tk):
    return any(tk == t for t in g.get("tks", []))


def _mismo(g, n, tk, es, dp, tr=frozenset()):
    """¿La nota n cuenta el mismo hecho que el grupo g? Palabras, nombres propios, tramo, consecuencias, departamento y tiempo."""
    dt_ = abs(g["ts"] - n["ts"])
    if dt_ > 72 * 3600000 or not _compat(g["dep"], dp):
        return False
    if tr and g["trs"] and tr not in g["trs"]:                       # tramos de carretera distintos: son hechos distintos
        return False
    # mismas víctimas (mismo número de fallecidos y de heridos), ≤ 24 h, departamento compatible: es el mismo hecho contado con otras palabras
    if dt_ <= 24 * 3600000:
        f_, h_ = n.get("fall") or 0, n.get("her") or 0
        if f_ >= 1 and (f_ >= 2 or h_ >= 1) and any((m.get("fall") or 0) == f_ and (m.get("her") or 0) == h_ for m in g["notas"]):
            return True
    comun = g["tk"] & tk
    esp = {w for w in comun if w not in _GEN}          # palabras en común que NO son genéricas
    distintos = bool(g["es"] and es and not (g["es"] & es))   # nombres propios distintos (p. ej. Diablada vs Pisiga)
    ent = g["es"] & es                                 # nombres propios en común (no lugares)
    s = _sim(g["tk"] - _GEN, tk - _GEN)
    if ent and (len(comun) >= 2 or s >= 0.3):
        return True
    if not distintos and dt_ <= 30 * 3600000 and len(comun - _GEN) >= 2 and _sim(g["tk"], tk) >= 0.8:      # titulares casi idénticos
        return True
    if not distintos and dt_ <= 30 * 3600000 and len(comun) >= 3 and norm_tit_igual(g, tk):
        return True
    if not distintos and s >= 0.5 and len(esp) >= 2:
        return True
    # mismo departamento (nombrado en ambos titulares), ≤ 36 h y al menos 2 palabras específicas en común
    if not distintos and g["dep"] and dp and (g["dep"] & dp) and dt_ <= 36 * 3600000 and len(esp) >= 2 and s >= 0.3:
        return True
    # mismo suceso narrado con otras palabras: misma consecuencia característica (cisterna / quemaduras / fuego)
    if len(comun & {"cisterna", "quemadura", "fuego"}) >= 2:
        return True
    # mismo vehículo distintivo (cisterna; camión + ómnibus) el mismo día y departamento compatible
    if dt_ <= 36 * 3600000 and ("cisterna" in comun or {"camion", "bus"} <= comun):
        return True
    # mismo tramo de carretera, mismo día y sin tipos de accidente contradictorios
    if dt_ <= 24 * 3600000 and tr and tr in g["trs"]:
        return True
    return False


def _deps(e):
    """Departamentos que menciona el TITULAR (sin el nombre del medio: 'El Potosí' no es Potosí; 'Alto Beni' es de La Paz)."""
    t = re.sub(r"alto beni", " ", _limpio(e.get("titulo")).lower())
    return {d for d in DEPS if d.lower() in t}


def _deps_blando(e):
    return {d for d in DEPS if d.lower() in str(e.get("lugar") or "").lower()}


def _limpio(t):
    return re.sub(r" - [^-]+$", "", str(t or "")).strip()


def _fmt(ms):
    return dt.datetime.fromtimestamp(ms / 1000, TZ).strftime("%Y-%m-%d %H:%M")


def _firma(n):
    ti = _limpio(n["titulo"])
    return _toks(ti), _ents(ti), _deps(n), _tramo(ti)


def _unir(a, b):
    a["notas"] += b["notas"]; a["tk"] |= b["tk"]; a["es"] |= b["es"]; a["dep"] |= b["dep"]; a["trs"] |= b["trs"]; a["tks"] += b["tks"]; a["ts"] = min(a["ts"], b["ts"])


def agrupar(notas):
    """Une notas del mismo hecho (palabras, nombres propios, tramo, consecuencias, departamento y tiempo) y fusiona los grupos que resultan ser el mismo hecho."""
    grupos = []
    for n in sorted(notas, key=lambda x: x["ts"]):
        tk, es, dp, tr = _firma(n)
        for g in grupos:
            if _mismo(g, n, tk, es, dp, tr):
                g["notas"].append(n); g["tks"].append(tk); g["tk"] |= tk; g["es"] |= es; g["dep"] |= dp
                if tr: g["trs"].add(tr)
                break
        else:
            grupos.append({"ts": n["ts"], "tk": set(tk), "es": set(es), "dep": set(dp), "trs": {tr} if tr else set(), "tks": [tk], "notas": [n]})
    cambio = True
    while cambio:  # segunda pasada: la nota 'puente' llegó después
        cambio = False
        for i in range(len(grupos)):
            for j in range(i + 1, len(grupos)):
                a, b = grupos[i], grupos[j]
                if any(_mismo(a, n, *_firma(n)) for n in b["notas"]):
                    _unir(a, b); del grupos[j]; cambio = True
                    break
            if cambio:
                break
    return grupos



def _victimas(g):
    f = {n.get("fall") or 0 for n in g["notas"] if (n.get("fall") or 0) > 0}
    h = {n.get("her") or 0 for n in g["notas"] if (n.get("her") or 0) > 0}
    return f, h


def _fusion_semantica(grupos, docs=None, umbral=0.75, horas=24):
    """Une hechos que cuentan lo mismo con otras palabras (modelo de lenguaje multilingüe). Condiciones: similitud ≥ umbral, ≤ 24 h, departamento compatible,
    ambos hablan de víctimas y sus cifras no se contradicen. Cada unión queda en docs/triangulacion_transito_log.json para auditarla."""
    if len(grupos) < 2:
        return grupos
    import unificar as U
    textos = [(g["notas"][0].get("titulo") or "")[:250] for g in grupos]
    V, err = U._embed(textos)
    if V is None:
        print("fusión semántica de tránsito no disponible:", err)
        return grupos
    vict = re.compile(r"muert|fallec|herid|v[ií]ctim|sin vida|pierde la vida|mueren|murieron", re.I)
    uniones, absorbido = [], set()
    for i in range(len(grupos)):
        if i in absorbido:
            continue
        for j in range(i + 1, len(grupos)):
            if j in absorbido:
                continue
            a, b = grupos[i], grupos[j]
            if abs(min(n["ts"] for n in a["notas"]) - min(n["ts"] for n in b["notas"])) > horas * 3600000 or not _compat(a["dep"], b["dep"]):
                continue
            s = float(V[i] @ V[j])
            if s < umbral:
                continue
            ta = " ".join((n.get("titulo") or "") for n in a["notas"]); tb = " ".join((n.get("titulo") or "") for n in b["notas"])
            if not (vict.search(ta) and vict.search(tb)):
                continue
            fa, ha = _victimas(a); fb, hb = _victimas(b)
            if (fa and fb and fa != fb) or (ha and hb and ha != hb) or (a["trs"] and b["trs"] and not (a["trs"] & b["trs"])):
                continue
            if a["es"] and b["es"] and not (a["es"] & b["es"]) and s < 0.85:
                continue
            _unir(a, b); a["tks"] = a["tks"]; absorbido.add(j)
            uniones.append({"similitud": round(s, 3), "a": ta[:100], "b": tb[:100]})
    if docs:
        try:
            json.dump({"generado": int(time.time() * 1000), "umbral": umbral, "uniones": uniones[:200]}, open(os.path.join(docs, "triangulacion_transito_log.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        except Exception:
            pass
    return [g for k, g in enumerate(grupos) if k not in absorbido]

def _cred(medio):
    """Peso de un medio en la credibilidad (peso editorial inicial ajustado por lo que el sistema aprende de él; ver triangulacion.py y aprendizaje.py)."""
    return TRI.peso(medio)


def _puntaje(medios):
    """Credibilidad combinada 0–100 de medios distintos: 1 − Π(1 − peso)."""
    return TRI.puntaje((), [{"medio": m} for m in medios])


def confianza_de(notas, medios):
    """Nivel (Alta/Media/Baja), credibilidad y fuentes independientes de un hecho de tránsito con la regla única: varios medios con el mismo titular suman una sola."""
    orig = TRI.origenes([[n.get("fuente") or n.get("medio") or "", int((n.get("ts") or 0) / 1000), TRI.huella(_limpio(n.get("titulo")))] for n in notas], medios)
    no = len(orig) or len(medios)
    return {"nivel": TRI.nivel(no), "puntaje": TRI.puntaje((), orig), "origenes": no}


def _hecho(g):
    ns = sorted(g["notas"], key=lambda x: x["ts"])
    cls = next((c for c in (clasificar(_limpio(n["titulo"])) for n in ns) if c), None) or {"tipo": "", "vehiculo": "", "tramo": ""}
    try:
        from unificar import canon_medio as _cm
    except Exception:
        _cm = lambda m: m
    medios = sorted({_cm((n.get("fuente") or "").strip()) or (n.get("fuente") or "").strip() for n in ns if (n.get("fuente") or "").strip()})   # un medio = una fuente (Unitel = unitel.bo; La Razón = La Razón Digital)
    vf = sorted({n.get("fall") or 0 for n in ns if (n.get("fall") or 0) > 0})
    vh = sorted({n.get("her") or 0 for n in ns if (n.get("her") or 0) > 0})
    rep = max(ns, key=lambda n: ((n.get("lat") is not None), n.get("nivel") or 0, -n["ts"]))
    lat = lon = None
    lugar, metodo = "", "sin ubicar"
    for n in ns:
        if n.get("lat") is not None:
            lat, lon, lugar, metodo = n["lat"], n["lon"], n.get("lugar") or "", n.get("metodo") or ""
            break
    cuenta = {}
    por_titulo = any(_deps(n) for n in ns)
    for n in ns:
        for d in (_deps(n) if por_titulo else _deps_blando(n)):
            cuenta[d] = cuenta.get(d, 0) + 1
    dep_h = max(cuenta, key=lambda d: (cuenta[d], -DEPS.index(d))) if cuenta else ""
    nm = len(medios)
    cc = confianza_de(ns, medios)
    conf, pt, no = cc["nivel"], cc["puntaje"], cc["origenes"]
    razon = (f"{nm} medios distintos cuentan el mismo hecho" if nm > 1 else "Un solo medio lo reporta") + (f" ({no} fuente{'s' if no != 1 else ''} independiente{'s' if no != 1 else ''}: algunos repiten el mismo titular)" if no < nm else "") + "; sin confirmación de Policía/SUMA/ABC (no hay fuente oficial abierta)."
    if len(vf) > 1 or len(vh) > 1:
        razon += " Los medios difieren en las cifras (se muestra el máximo)."
    enl, vistos = [], set()
    for n in ns:
        u = n.get("url") or ""
        k = (n.get("fuente"), _limpio(n["titulo"])[:40])
        if u.startswith("http") and k not in vistos:
            vistos.add(k); enl.append({"medio": n.get("fuente") or "", "titulo": _limpio(n["titulo"]), "url": u, "ts": n["ts"]})
    hid = "transito:" + hashlib.md5(min(str(n["id"]) for n in ns).encode()).hexdigest()[:10]
    return {"id": hid, "ts": ns[0]["ts"], "ultima_nota": ns[-1]["ts"], "titulo": _limpio(rep["titulo"]), "tipo": cls["tipo"], "vehiculo": cls["vehiculo"], "tramo": cls["tramo"],
            "departamento": dep_h, "lugar": lugar or dep_h, "lat": lat, "lon": lon, "metodo_ubicacion": metodo,
            "fallecidos": max(vf) if vf else 0, "heridos": max(vh) if vh else 0, "cifras_discrepantes": len(vf) > 1 or len(vh) > 1,
            "medios": medios, "n_medios": nm, "n_notas": len(ns), "confianza": {"nivel": conf, "razon": razon + f" Puntaje de credibilidad {pt}/100.", "puntaje": pt, "origenes": no}, "enlaces": enl[:8],
            "notas": [{"id": str(n["id"]), "ts": n["ts"], "medio": n.get("fuente") or "", "titulo": _limpio(n["titulo"]), "url": n.get("url") or "", "fall": n.get("fall") or 0, "her": n.get("her") or 0} for n in ns]}


def _og_image(html):
    for pat in (r'<meta[^>]+property=["\']og:image(?::secure_url)?["\'][^>]+content=["\']([^"\']+)', r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)'):
        m = re.search(pat, html, re.I)
        if m and m.group(1).startswith("http"):
            return m.group(1).replace("&amp;", "&")
    return ""


def fotos(docs, hechos, presupuesto=120, max_hechos=30, max_urls=60, workers=4, reintento_h=3, max_intentos=3):
    """Recupera la fotografía principal (og:image) del medio que informa cada hecho reciente. Solo se enlaza la imagen del medio (con su crédito); no se copia.
    Los enlaces ya resueltos salen del caché; los que fallaron se reintentan pasadas `reintento_h` horas (hasta `max_intentos` veces)."""
    import concurrent.futures as cf
    ruta = os.path.join(docs, "imagenes.json")
    try:
        cache = json.load(open(ruta, encoding="utf-8"))
    except Exception:
        cache = {}
    t0 = time.time()

    def pendiente(u):
        c = cache.get(u)
        if c is None:
            return True
        return (not c.get("img")) and c.get("f", 1) < max_intentos and t0 - c.get("t", 0) > reintento_h * 3600

    pend, vistos = [], set()
    for h in hechos[:max_hechos]:
        if any((cache.get(e["url"]) or {}).get("img") for e in h.get("enlaces", [])[:3]):
            continue                                                # este hecho ya tiene foto: no se gasta presupuesto en él
        for e in h.get("enlaces", [])[:3]:
            if e["url"] not in vistos and pendiente(e["url"]):
                vistos.add(e["url"]); pend.append(e)

    def uno(e):
        if time.time() - t0 > presupuesto:
            return
        previo = cache.get(e["url"]) or {}
        fallo = {"img": "", "medio": e.get("medio", ""), "t": int(t0), "f": previo.get("f", 0) + 1}
        try:
            import informe_hecho as ih
            real, _m = ih.resolver(e["url"])
            if not real:
                cache[e["url"]] = fallo; return
            html, final = ih.descargar(real, tiempo=15)
            img = _og_image(html or "")
            cache[e["url"]] = {"img": img, "medio": e.get("medio", ""), "real": final} if img else dict(fallo, real=final)
        except Exception:
            cache[e["url"]] = fallo
    try:
        with cf.ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(uno, pend[:max_urls]))
    except Exception:
        pass
    n = 0
    for h in hechos:                                                # todo hecho con foto en caché la recibe, aunque no haya entrado en el presupuesto de este ciclo
        for e in h.get("enlaces", []):
            c = cache.get(e["url"])
            if c and c.get("img"):
                h["imagen"] = c["img"]; h["imagen_medio"] = c.get("medio") or e.get("medio", ""); h["imagen_url"] = c.get("real") or e["url"]; n += 1
                break
    json.dump(cache, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return n


def actualizar(docs, notas, geo=None):
    """notas: lista de notas de prensa (dict con id, ts, fuente, titulo, url, fall, her, lat, lon, lugar, metodo, nivel)."""
    viales = [n for n in notas if clasificar(_limpio(n.get("titulo"))) and not re.search(r"artistas?|m[uú]sic|cantante|far[aá]ndula|actor|actriz|futbolista|trágicos accidentes\?", _limpio(n.get("titulo")), re.I)]
    ruta = os.path.join(docs, "transito.json")
    try:
        previo = json.load(open(ruta, encoding="utf-8")).get("hechos", [])
    except Exception:
        previo = []
    pool = {str(n["id"]): n for n in viales}
    for h in previo:  # notas de corridas anteriores: se conservan para no perder historial ni medios
        for e in h.get("notas", []):
            if re.search(r"artistas?|m[uú]sic|cantante|far[aá]ndula|actor|actriz|futbolista|trágicos accidentes\?", e.get("titulo") or "", re.I):
                continue
            if e["id"] not in pool:
                pool[e["id"]] = {"id": e["id"], "ts": e["ts"], "fuente": e.get("medio"), "titulo": e.get("titulo"), "url": e.get("url"), "fall": e.get("fall"), "her": e.get("her"),
                                 "lat": h.get("lat"), "lon": h.get("lon"), "lugar": h.get("lugar"), "metodo": h.get("metodo_ubicacion"), "nivel": 1}
    try:   # una nota guardada (o releída) con el sello de LECTURA y no el de publicación vuelve a la fecha que prueba su dirección
        import fecha_nota as FN_
        ahora_, n_fix = int(time.time() * 1000), 0
        reg_ = FN_.Registro(docs, ahora_)
        for n_ in pool.values():
            t_ = FN_.corregir_ts(n_.get("ts"), n_.get("url"), reg_, ahora_)
            if t_ != n_.get("ts"):
                n_["ts"] = t_; n_fix += 1
        if n_fix:
            print(f"tránsito: {n_fix} notas vuelven a su fecha real de publicación")
    except Exception as ex:
        print("fechas de tránsito sin revisar:", type(ex).__name__, str(ex)[:80])
    grupos = agrupar(list(pool.values()))
    try:
        grupos = _fusion_semantica(grupos, docs)
    except Exception as ex:
        print("fusión semántica de tránsito omitida:", type(ex).__name__, str(ex)[:80])
    hechos = [_hecho(g) for g in grupos]
    lim = int(time.time() * 1000) - 400 * 86400000
    hechos = sorted([h for h in hechos if h["ts"] >= lim], key=lambda h: -h["ts"])
    try:
        nf = fotos(docs, hechos)
    except Exception:
        nf = 0
    ahora = int(time.time() * 1000)
    h7 = [h for h in hechos if h["ts"] >= ahora - 7 * 86400000]
    res = {"hechos_24h": sum(1 for h in hechos if h["ts"] >= ahora - 86400000), "hechos_7d": len(h7), "fallecidos_7d": sum(h["fallecidos"] for h in h7), "heridos_7d": sum(h["heridos"] for h in h7),
           "alta_7d": sum(1 for h in h7 if h["confianza"]["nivel"] == "Alta")}
    json.dump({"generado": ahora, "n": len(hechos), "resumen": res, "metodo": "Detección por palabras clave en titulares de prensa boliviana; agrupación de notas del mismo hecho; confianza = número de medios distintos.", "hechos": hechos},
              open(ruta, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    os.makedirs(os.path.join(docs, "datos"), exist_ok=True)
    with open(os.path.join(docs, "datos", "transito_hechos.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "fecha_hora_La_Paz", "titulo", "tipo", "vehiculo", "tramo", "departamento", "lugar", "lat", "lon", "fallecidos", "heridos", "cifras_discrepantes", "confianza", "n_medios", "medios", "n_notas", "enlaces"])
        for h in hechos:
            w.writerow([h["id"], _fmt(h["ts"]), h["titulo"], h["tipo"], h["vehiculo"], h["tramo"], h["departamento"], h["lugar"], h["lat"] if h["lat"] is not None else "", h["lon"] if h["lon"] is not None else "",
                        h["fallecidos"], h["heridos"], "sí" if h["cifras_discrepantes"] else "no", h["confianza"]["nivel"], h["n_medios"], "; ".join(h["medios"]), h["n_notas"], " | ".join(e["url"] for e in h["enlaces"])])
    return f"{len(hechos)} hechos de tránsito ({res['hechos_24h']} en 24 h, {res['hechos_7d']} en 7 días; {res['alta_7d']} con confianza alta; {nf} con fotografía)"
