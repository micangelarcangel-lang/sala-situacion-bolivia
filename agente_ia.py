# -*- coding: utf-8 -*-
"""Agente de IA (Gemini) que revisa las notas en las que el modelo estadístico duda y las que las palabras clave dejan pasar sin certeza.

Qué hace: para cada nota dudosa (título + medio + detalle) devuelve si es un hecho ocurrido en Bolivia, su tipo según la taxonomía del sistema, su estado
(ocurrido, alerta, prevención, opinión), el departamento y municipio que el TEXTO nombra, y las cifras de víctimas que el TEXTO informa.
Qué NO hace: no inventa lugares ni cifras (si el texto no los dice, devuelve vacío), no sustituye al modelo en las notas donde éste está seguro y no decide solo:
su veredicto queda marcado «ia» con el motivo para que una persona lo pueda revisar, y se mide contra los ejemplos revisados (acuerdo con gold.csv).
Sin la clave GEMINI_API_KEY no hace nada y el sistema sigue igual. Todo resultado se guarda en docs/agente_ia.json (caché por nota + estado + calidad)."""
import os, re, json, time, random, urllib.request, urllib.error

MODELOS = [m for m in [os.environ.get("GEMINI_MODEL", "").strip(), "gemini-2.5-flash", "gemini-2.0-flash"] if m]
URL = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent"
TIPOS = ["geológica", "meteorológica", "hidrológica", "climatológica", "biológica", "tecnológica", "antropogénica", "ninguno"]
ESTADOS = ["ocurrido", "alerta", "prevencion", "opinion"]
DEPS = ["La Paz", "Cochabamba", "Santa Cruz", "Oruro", "Potosí", "Chuquisaca", "Tarija", "Beni", "Pando"]
AQUI = os.path.dirname(os.path.abspath(__file__))
_CACHE_MODELOS = {}
TOPE_S = int(os.environ.get("AGENTE_TOPE_S", "100") or 100)         # tiempo máximo de TODO el agente en una ejecución (si Google está lento o saturado, se sigue sin él)
LOTE = 10            # notas por llamada
MAX_NOTAS = 100      # notas nuevas por ejecución (el resto, en la siguiente)
MAX_CACHE = 4000


def _taxonomia():
    try:
        t = json.load(open(os.path.join(AQUI, "datos_ml", "taxonomia.json"), encoding="utf-8"))["tipos"]
        return "\n".join(f"- {k}: {v.get('definicion', '')}" for k, v in t.items())
    except Exception:
        return ""


def sistema():
    return ("Eres analista de vigilancia de eventos del Centro Coordinador de Emergencias en Salud de Bolivia. Recibes titulares de prensa y decides, SOLO con el texto dado, "
            "si describen un hecho de interés para la gestión de riesgos en Bolivia.\nTipos (taxonomía del sistema):\n" + _taxonomia() + "\n- ninguno: no es un evento de peligro en Bolivia "
            "(política, deportes, economía, espectáculos, hechos fuera de Bolivia, opinión general).\n"
            "Estados: ocurrido (el hecho ya pasó o está pasando), alerta (aviso o pronóstico de algo que puede pasar), prevencion (simulacros, planes, capacitación, inversión), opinion (análisis, consejos, entrevistas).\n"
            "Reglas: (1) No inventes: el departamento y el municipio deben estar nombrados en el texto o ser inequívocos por una ciudad boliviana citada; si no, devuelve \"\". "
            "(2) fallecidos y heridos solo si el texto da la cifra; si no, null. (3) Un hecho fuera de Bolivia es «ninguno». (4) Responde SOLO un arreglo JSON, un objeto por nota, con las claves: "
            "id, hecho (true/false: es un evento de peligro ocurrido en Bolivia), tipo, estado, departamento (uno de: " + ", ".join(DEPS) + " o \"\"), municipio, fallecidos, heridos, motivo (máx. 100 caracteres).")


def descubrir_modelos(clave, t=30):
    """Pregunta a la API qué modelos «flash» admiten generateContent y los ordena del más nuevo al más viejo (estables antes que «preview»). Así no se rompe cuando Google retira un nombre."""
    try:
        req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", headers={"x-goog-api-key": clave})
        lista = json.loads(urllib.request.urlopen(req, timeout=t).read().decode()).get("models", [])
    except Exception:
        return []
    cand = []
    for m in lista:
        n = m.get("name", "").replace("models/", "")
        if "generateContent" not in (m.get("supportedGenerationMethods") or []) or "flash" not in n:
            continue
        if re.search(r"image|tts|audio|live|embed|vision|exp|robotics|computer|thinking|customtools", n):
            continue
        v = tuple(int(x) for x in re.findall(r"(\d+)(?:\.(\d+))?", n.split("flash")[0])[0] if x) if re.search(r"\d", n.split("flash")[0]) else (0,)
        cand.append((0 if ("preview" in n or "lite" in n) else 1, v, n))   # estables primero; «lite» y «preview» como respaldo
    cand.sort(reverse=True)
    return [n for _, _, n in cand]


def _llamar(clave, prompt, modelos=None, t=40, fin=None, sis=None, salida=4096):
    """Una llamada a Gemini. Devuelve (texto_json, modelo, error). Prueba los modelos en orden si uno no existe (404) o está agotado (429)."""
    errs = []
    if modelos is None:
        if "lista" not in _CACHE_MODELOS:
            _CACHE_MODELOS["lista"] = (descubrir_modelos(clave) or [])[:6] + [m for m in MODELOS] + ["gemini-flash-lite-latest", "gemini-flash-latest"]
        # primero el modelo que respondió bien la última vez (medido: unos modelos nuevos dan «cuota excedida» en el plan gratuito y otros tardan); luego los demás
        modelos = list(dict.fromkeys(([_CACHE_MODELOS["preferido"]] if _CACHE_MODELOS.get("preferido") else []) + _CACHE_MODELOS["lista"]))
    for m in modelos:
        if m in _CACHE_MODELOS.setdefault("sin_cuota", set()):
            errs.append(f"{m}: sin cuota (omitido)"); continue
        if fin and time.time() > fin:
            errs.append("presupuesto de tiempo del agente agotado"); break
        cuerpo = {"systemInstruction": {"parts": [{"text": sis or sistema()}]}, "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                  "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "maxOutputTokens": salida, "thinkingConfig": ({"thinkingLevel": "minimal"} if m.startswith("gemini-3") else {"thinkingBudget": 0})}}   # sin «razonamiento»: es clasificar, y así responde en segundos
        def _req(c):
            return urllib.request.Request(URL % m, data=json.dumps(c).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": clave})
        req = _req(cuerpo)
        for intento in range(3):                                # 503/429 = modelo saturado: se espera y se reintenta antes de pasar al siguiente
            try:
                r = json.loads(urllib.request.urlopen(req, timeout=t).read().decode())
                return r["candidates"][0]["content"]["parts"][0]["text"], m, ""
            except urllib.error.HTTPError as e:
                if e.code == 400 and "thinkingConfig" in cuerpo["generationConfig"]:   # el modelo no admite ese parámetro: se repite sin él
                    cuerpo["generationConfig"].pop("thinkingConfig"); req = _req(cuerpo); continue
                try:
                    cuerpo_err = json.loads(e.read().decode()).get("error", {}).get("message", "")[:140]
                except Exception:
                    cuerpo_err = ""
                if e.code == 429 and "quota" in cuerpo_err.lower():    # cuota del plan agotada para este modelo: reintentar no sirve; se pasa al siguiente y no se vuelve a probar en esta ejecución
                    _CACHE_MODELOS["sin_cuota"].add(m)
                    errs.append(f"{m}: HTTP 429 cuota"); break
                if e.code in (429, 500, 502, 503, 504) and intento < 1 and not (fin and time.time() + 6 > fin):
                    time.sleep(5); continue
                errs.append(f"{m}: HTTP {e.code} {cuerpo_err}".strip())
                if e.code in (401, 403):                        # clave inválida o sin permiso: probar otro modelo no ayuda
                    return "", "", " · ".join(errs[-4:])
                break
            except Exception as e:
                errs.append(f"{m}: {type(e).__name__} {str(e)[:60]}")
                break
    return "", "", " · ".join(errs[-4:])


GH_URL = "https://models.github.ai/inference/chat/completions"
GH_MODELOS = ["openai/gpt-4.1-mini", "openai/gpt-4o-mini"]
GH_TOPE_LLAMADAS = 6        # por ejecución (el plan gratuito de GitHub Models tiene un tope diario de solicitudes)
_GH = {"n": 0}


def _token_github():
    """GitHub Models se llama con el token del propio Actions (permiso «models: read»): no requiere una clave aparte."""
    return (os.environ.get("GH_MODELS_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()


def _llamar_github(token, prompt, t=40, fin=None, modelos=None, sis=None, salida=3000):
    """Segundo proveedor de IA, independiente de Google. Devuelve (texto, modelo, error)."""
    errs = []
    for m in modelos or GH_MODELOS:
        if fin and time.time() > fin:
            errs.append("presupuesto de tiempo del agente agotado"); break
        if _GH["n"] >= GH_TOPE_LLAMADAS:
            errs.append("tope de llamadas a GitHub Models por ejecución"); break
        _GH["n"] += 1
        cuerpo = {"model": m, "messages": [{"role": "system", "content": sis or sistema()}, {"role": "user", "content": prompt}], "temperature": 0, "max_tokens": salida}
        req = urllib.request.Request(GH_URL, data=json.dumps(cuerpo).encode(), headers={"Content-Type": "application/json", "Authorization": "Bearer " + token,
                                                                                         "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=t).read().decode())
            return r["choices"][0]["message"]["content"], "github:" + m, ""
        except urllib.error.HTTPError as e:
            try:
                msg = (json.loads(e.read().decode()).get("error") or {}).get("message", "")[:120]
            except Exception:
                msg = ""
            errs.append(f"github:{m}: HTTP {e.code} {msg}".strip())
            if e.code in (401, 403):
                break
        except Exception as e:
            errs.append(f"github:{m}: {type(e).__name__} {str(e)[:60]}")
    return "", "", " · ".join(errs[-3:])


def _llamar_cadena(clave, prompt, modelos=None, t=40, fin=None, sis=None, salida=4096):
    """Proveedores en cadena: Gemini y, si no responde, GitHub Models. Una caída o una cuota agotada de uno no detiene al agente."""
    txt, m, err = ("", "", "")
    if clave:
        # Gemini no puede gastar todo el presupuesto: si está lento, el respaldo (GitHub Models) todavía alcanza a responder
        tope_g = time.time() + 25
        txt, m, err = _llamar(clave, prompt, modelos=modelos, t=min(t, 15), fin=min(fin, tope_g) if fin else tope_g, sis=sis, salida=salida)
        if txt:
            return txt, m, ""
    tok = _token_github()
    if tok and not (fin and time.time() > fin):
        t2, m2, e2 = _llamar_github(tok, prompt, t=t, fin=fin, sis=sis, salida=salida)
        if t2:
            return t2, m2, ""
        err = " · ".join(x for x in (err, e2) if x)
    return "", "", err


def limpiar(j, ids):
    """Valida lo que devolvió el agente: tipos y estados de la lista, departamento de los nueve, cifras enteras. Lo que no cuadra se descarta (no se corrige a ojo)."""
    try:
        arr = json.loads(j)
    except Exception:
        m = re.search(r"\[.*\]", j or "", re.S)
        try:
            arr = json.loads(m.group(0)) if m else []
        except Exception:
            arr = []
    out = {}
    for x in arr if isinstance(arr, list) else []:
        if not isinstance(x, dict) or x.get("id") not in ids:
            continue
        tipo = str(x.get("tipo", "")).strip().lower()
        est = str(x.get("estado", "")).strip().lower().replace("ó", "o")
        if tipo not in TIPOS or est not in ESTADOS:
            continue
        dep = str(x.get("departamento", "")).strip()
        dep = next((d for d in DEPS if d.lower() == dep.lower()), "")
        n = lambda v: int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 5000 else None
        out[x["id"]] = {"hecho": bool(x.get("hecho")) and tipo != "ninguno", "tipo": tipo, "estado": est, "dep": dep, "mun": str(x.get("municipio", ""))[:60].strip(),
                        "fa": n(x.get("fallecidos")), "he": n(x.get("heridos")), "motivo": str(x.get("motivo", ""))[:120]}
    return out


def juzgar_lote(clave, notas, llamar=_llamar):
    """notas: [{id, medio, titulo, detalle}] → ({id: juicio}, modelo, error)."""
    prompt = "Notas:\n" + "\n".join(json.dumps({"id": n["id"], "medio": n.get("medio", ""), "titulo": n["titulo"], "detalle": (n.get("detalle") or "")[:300]}, ensure_ascii=False) for n in notas)
    txt, modelo, err = llamar(clave, prompt)
    return (limpiar(txt, {n["id"] for n in notas}) if txt else {}), modelo, err


def candidatas(eventos, preds, ahora, dudoso=.62, dias=10):
    """Notas de prensa recientes que merecen una segunda lectura: el modelo duda, o contradice a las palabras clave."""
    DIA = 86400000
    out = []
    for e in eventos:
        p = preds.get(e["id"])
        if not p or e.get("origen") != "prensa" or e["ts"] < ahora - dias * DIA:
            continue
        duda = min(p["p_tipo"], p["p_estado"]) if p["tipo"] != "ninguno" else p["p_tipo"] + .15
        cat = e.get("categoria")
        contradice = p["tipo"] == "ninguno" and cat not in (None, "", "otra", "ninguno") and p["p_tipo"] < .85
        if duda < dudoso or contradice or e.get("filtro") == "modelo":
            out.append((duda, e))
    out.sort(key=lambda x: (x[0], -x[1]["ts"]))
    return [e for _, e in out]


def _cargar(docs):
    try:
        return json.load(open(os.path.join(docs, "agente_ia.json"), encoding="utf-8"))
    except Exception:
        return {}


def juzgar(docs, eventos, preds, ahora, clave=None, llamar=_llamar, log=print):
    """Revisa las notas dudosas nuevas, guarda el caché y devuelve {id: juicio} de TODAS las notas ya juzgadas. Sin clave: solo el caché."""
    clave = clave if clave is not None else os.environ.get("GEMINI_API_KEY", "").strip()
    if llamar is _llamar:
        llamar = _llamar_cadena
    hay = bool(clave) or (llamar is _llamar_cadena and bool(_token_github()))
    est = _cargar(docs)
    cache = est.get("juicios") or {}
    _pm = (est.get("estado") or {}).get("modelo", "")
    if _pm and not _pm.startswith("github:"):
        _CACHE_MODELOS["preferido"] = _pm
    estado = {"clave": bool(clave), "github_models": bool(_token_github()) and llamar is _llamar_cadena, "modelo": est.get("estado", {}).get("modelo", ""), "error": "", "nuevas": 0, "pendientes": 0, "ultima": ahora}
    if hay:
        fin_ia = time.time() + TOPE_S
        pend = [e for e in candidatas(eventos, preds, ahora) if e["id"] not in cache]
        estado["pendientes"] = max(0, len(pend) - MAX_NOTAS)
        for i in range(0, min(len(pend), MAX_NOTAS), LOTE):
            lote = [{"id": e["id"], "medio": e.get("fuente", ""), "titulo": e.get("titulo", ""), "detalle": e.get("detalle", "")} for e in pend[i:i + LOTE][:MAX_NOTAS - i]]
            if not lote:
                break
            if time.time() > fin_ia:
                break
            jui, modelo, err = juzgar_lote(clave, lote, lambda c, p, fin=fin_ia: llamar(c, p, fin=fin) if llamar is _llamar_cadena else llamar(c, p))
            if err and not jui:
                estado["error"] = err; break
            for k, v in jui.items():
                v["ts"] = ahora; cache[k] = v
            estado["nuevas"] += len(jui); estado["modelo"] = modelo or estado["modelo"]
    if len(cache) > MAX_CACHE:
        cache = dict(sorted(cache.items(), key=lambda kv: -kv[1].get("ts", 0))[:MAX_CACHE])
    cal = est.get("calidad") or {}
    if hay and not estado["error"] and time.strftime("%Y-%m-%d", time.gmtime(ahora / 1000)) != (cal.get("fecha") or ""):
        try:
            cal = evaluar(clave, ahora, llamar=llamar) or cal
        except Exception as e:
            estado["error_evaluacion"] = type(e).__name__ + " " + str(e)[:60]
    try:
        json.dump({"generado": ahora, "estado": estado, "calidad": cal, "juicios": cache}, open(os.path.join(docs, "agente_ia.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    except Exception:
        pass
    return cache


def evaluar(clave, ahora, n=30, llamar=_llamar):
    """Acuerdo del agente con los ejemplos revisados (gold.csv): se le pasan n títulos al azar (semilla del día) y se compara su tipo y su estado. Es una medida, no una garantía."""
    import clasificador as C
    rev = [r for r in C.cargar_gold() if r.get("titulo") and r.get("tipo")]
    if len(rev) < 20:
        return {}
    azar = random.Random(time.strftime("%Y-%m-%d", time.gmtime(ahora / 1000)))
    muestra = azar.sample(rev, min(n, len(rev)))
    notas = [{"id": f"g{i}", "medio": "", "titulo": r["titulo"], "detalle": ""} for i, r in enumerate(muestra)]
    jui = {}
    for i in range(0, len(notas), LOTE):
        j, _, err = juzgar_lote(clave, notas[i:i + LOTE], llamar)
        if err and not j:
            return {}
        jui.update(j)
    if not jui:
        return {}
    ok_t = sum(1 for i, r in enumerate(muestra) if f"g{i}" in jui and jui[f"g{i}"]["tipo"] == r["tipo"])
    con_est = [(i, r) for i, r in enumerate(muestra) if r.get("estado") and f"g{i}" in jui]
    ok_e = sum(1 for i, r in con_est if jui[f"g{i}"]["estado"] == r["estado"])
    return {"fecha": time.strftime("%Y-%m-%d", time.gmtime(ahora / 1000)), "n": len(jui), "acuerdo_tipo": round(ok_t / len(jui), 3),
            "acuerdo_estado": round(ok_e / len(con_est), 3) if con_est else None, "nota": "Acuerdo con ejemplos etiquetados por Claude (no validados por el CCES); muestra pequeña."}


def _nombrado(mun, texto):
    """El municipio que propone el agente solo se acepta si la nota lo nombra. Sin esto, «ALTO SEQÜENCOMA» (barrio de la ciudad de La Paz) se registró como «El Alto»."""
    import busqueda
    m, t = busqueda.norm(mun), " " + busqueda.norm(texto) + " "
    return bool(m) and (" " + m + " ") in t


def aplicar(eventos, preds, juicios):
    """Incorpora los veredictos del agente SOLO donde el modelo duda (p_tipo < .75): ajusta tipo y estado en preds (probabilidad .8 y marca ia) y completa departamento,
    lugar y víctimas si la nota no los tenía. Donde el modelo está seguro y el agente discrepa, se conserva el modelo y se anota la discrepancia (ia_discrepa).
    Devuelve cuántas notas cambiaron."""
    n = 0
    for e in eventos:
        j = juicios.get(e["id"]); p = preds.get(e["id"])
        if not j or not p:
            continue
        cambio = False
        if p["p_tipo"] < .75:
            if (j["tipo"], j["estado"]) != (p["tipo"], p["estado"]):
                cambio = True
            if j["tipo"] != p["tipo"]:
                p["alt"] = p["tipo"]
            p["tipo"], p["estado"] = j["tipo"], j["estado"]
            p["p_tipo"] = max(p["p_tipo"], .8); p["p_estado"] = max(p["p_estado"], .8)
        elif j["tipo"] != p["tipo"]:
            p["ia_discrepa"] = j["tipo"]
        p["ia"] = True; e["ia"] = True
        if j["hecho"] and p["tipo"] == j["tipo"]:
            if j["dep"] and not e.get("departamentos"):
                e["departamentos"] = [j["dep"]]; cambio = True
            if j["mun"] and j["dep"] and not e.get("lugar") and _nombrado(j["mun"], (e.get("titulo") or "") + " " + (e.get("detalle") or "")):
                e["lugar"] = j["mun"]; cambio = True
            cf = e.setdefault("cifras", {})
            for k, v in (("fallecidos", j["fa"]), ("heridos", j["he"])):
                if v and not cf.get(k):
                    cf[k] = v; cambio = True
        n += 1 if cambio else 0
    return n
