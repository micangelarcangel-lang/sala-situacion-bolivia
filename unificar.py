# -*- coding: utf-8 -*-
"""Base unificada de eventos: reúne prensa, SENAMHI, sismos, focos de calor y epidemiología en UN solo formato.
Salida: docs/eventos_unificados.json (acumulativo, 400 días), docs/datos/eventos_unificados.csv, docs/geo_dep.json (mapa simplificado para las fichas).
Cada registro: id, origen, categoria, titulo, ts (ms), nivel (0-3 o null), nivel_txt, oficial, lugar, departamentos[], lat, lon, detalle, fuente, url, cifras{}"""
import os, re, csv, json, time, datetime as dt
import triangulacion as TRI          # la escala, la regla y la taxonomía de fuentes viven ahí (una sola vez)
import relevancia

TZ = dt.timezone(dt.timedelta(hours=-4))
NIV = {"VERDE": 0, "AMARILLA": 1, "AMARILLO": 1, "NARANJA": 2, "ROJA": 3, "ROJO": 3}
NOMNIV = ["Verde", "Amarilla", "Naranja", "Roja"]
DEPS = ["La Paz", "Cochabamba", "Santa Cruz", "Oruro", "Potosí", "Chuquisaca", "Tarija", "Beni", "Pando"]


def _j(ruta, defecto):
    try:
        return json.load(open(ruta, encoding="utf-8"))
    except Exception:
        return defecto


def _ms(s):
    for f in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return int(dt.datetime.strptime(s[:19] if " " in s else s[:10], f).replace(tzinfo=TZ).timestamp() * 1000)
        except Exception:
            pass
    return None


def _ih():
    """informe_hecho (extracción de cifras); si no se puede cargar, el sistema sigue sin esa mejora."""
    try:
        import informe_hecho
        return informe_hecho
    except Exception:
        return None


def desde_reportes(docs, geo=None):
    """Reportes oficiales registrados a mano en reportes_oficiales.csv (carpeta raíz del repositorio)."""
    try:
        import reportes_oficiales as ro
        return ro.eventos(os.path.join(os.path.dirname(os.path.abspath(docs)), ro.CSV), geo)
    except Exception as ex:
        print("Reportes oficiales no leídos: " + type(ex).__name__ + " " + str(ex)[:100])
        return []


def _suma_cifras(a, b):
    """Al fundir dos notas del mismo hecho se conserva la mayor cifra de cada tipo (sin sumar: es el mismo hecho)."""
    fa, fb = a["cifras"], b["cifras"]
    for k in ("fallecidos", "heridos", "familias"):
        fa[k] = max(fa.get(k, 0) or 0, fb.get(k, 0) or 0)
    fa["declaratoria"] = bool(fa.get("declaratoria") or fb.get("declaratoria"))


def _dep_de_texto(t):
    t = t or ""
    return [d for d in DEPS if d.lower() in t.lower()]


def _norm(t):
    import unicodedata
    return re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")).strip()


def canon_medio(m):
    """Nombre único del medio (La Patria = La Patria Bolivia; El Deber = Eldeber Com) para que un mismo medio no cuente como dos fuentes. '' si no es un medio periodístico."""
    return TRI.canon_medio(m)


def _fuente_extranjera(f):
    f = _norm(f)
    return bool(re.search(r"\b(pe|ar|cl|br|co|mx|ec|py|uy|ve|es|cu)$", f) or " salta" in " " + f)


def _medios_directos(docs, geo, horas=96):
    """Notas de los RSS directos de los medios (fuentes_nuevas.json) con el mismo formato que las de Google Noticias.
    Solo titulares con palabras de peligro; así un hecho que cuentan varios medios sube de confianza."""
    import hashlib, email.utils, time as _t
    try:
        import busqueda, informe_hecho as ih
    except Exception:
        return []
    out, lim = [], (_t.time() - horas * 3600) * 1000
    for k, lista in (_j(os.path.join(docs, "fuentes_nuevas.json"), {}).get("datos", {}) or {}).items():
        if not k.startswith("Prensa/oficial"):
            continue
        for x in lista:
            if not x.get("ruta") or not x.get("relevante") or not x.get("titulo") or not (x.get("url") or "").startswith("http"):
                continue
            try:
                ts = int(email.utils.parsedate_to_datetime(x["fecha"]).timestamp() * 1000)
            except Exception:
                continue
            if ts < lim:
                continue
            t = x["titulo"]
            f, h = ih.cifras(t)
            lat = lon = None; lugar, metodo = "", "sin ubicar"
            if geo:
                lat, lon, lugar, metodo = busqueda.ubicar_nota(geo, t, x.get("resumen") or "")
            out.append({"id": "noticia:rss:" + hashlib.md5(x["url"].encode()).hexdigest()[:12], "ts": ts, "fuente": x["medio"], "tipo": busqueda.tipo_por_texto(t + " " + (x.get("resumen") or "")),
                        "nivel": 3 if (f >= 10 or h >= 30) else 2 if (f >= 3 or h >= 10) else 1, "titulo": t, "detalle": (x.get("resumen") or "")[:300], "url": x["url"], "fall": f, "her": h,
                        "lat": lat, "lon": lon, "lugar": lugar, "metodo": metodo})
    for x in (_j(os.path.join(docs, "prensa_medios.json"), {}).get("eventos") or []):
        if x.get("ts", 0) >= lim:
            out.append(x)
    return out


def desde_prensa(docs, ubicar, geo=None):
    out, vistos = [], {}
    for e in _j(os.path.join(docs, "data.json"), {}).get("eventos", []) + _medios_directos(docs, geo):
        deps = []
        if e.get("lat") is not None and ubicar:
            d, _m = ubicar(e["lat"], e["lon"])
            if d:
                deps = [d]
        deps = deps or _dep_de_texto(e.get("lugar"))
        n = e.get("nivel") or 0
        pref = e["id"].split(":")[0]
        origen = {"clima": "modelo", "gdacs": "gdacs", "usgs": "usgs"}.get(pref, "prensa")
        oficial = origen in ("gdacs", "usgs")
        titulo = re.sub(r" - [^-]+$", "", e.get("titulo", "")) if origen == "prensa" else e.get("titulo", "")
        det = e.get("detalle") or ""
        if origen == "prensa" and _fuente_extranjera(e.get("fuente")):
            det = ("Atención: la nota proviene de un medio extranjero y no está verificada por un medio boliviano. " + det).strip()
        if origen == "modelo":
            det = ("Pronóstico del modelo Open-Meteo (no es una observación ni un aviso oficial). " + det).strip()
        txt = {"prensa": " (preliminar)", "modelo": " (pronóstico de modelo)", "gdacs": " (GDACS)", "usgs": " (USGS)"}[origen]
        r = {"id": e["id"], "origen": origen, "categoria": e.get("tipo") or "otra", "titulo": titulo, "ts": e["ts"], "nivel": n, "nivel_txt": NOMNIV[n] + txt,
             "oficial": oficial, "lugar": e.get("lugar") or "", "departamentos": deps, "lat": e.get("lat"), "lon": e.get("lon"), "detalle": det, "fuente": e.get("fuente", ""),
             "url": e.get("url", ""), "ts_ult": e["ts"], "medios": [e.get("fuente", "")] if origen == "prensa" else [], "cifras": {"fallecidos": e.get("fall") or 0, "heridos": e.get("her") or 0, "notas": e.get("n_notas") or 1}, "metodo": e.get("metodo") or "",
             "canal": e.get("canal") or "", "filtro": e.get("filtro") or ""}
        if origen == "prensa":
            _m = _ih()
            _fm, _dc = _m.afectacion(titulo + " " + det) if _m else (0, False)
            r["cifras"]["familias"] = _fm; r["cifras"]["declaratoria"] = _dc
        if origen == "prensa":
            try:
                import depurar
                if depurar.revisar(r) is None:   # no es un evento o es del extranjero
                    continue
            except ImportError:
                pass
        if origen == "prensa":  # mismo titular el mismo día = mismo hecho: se funde
            k = _norm(titulo)[:70]
            if k in vistos and abs(vistos[k]["ts"] - r["ts"]) <= 72 * 3600000:
                a = vistos[k]
                TRI.une_notas(a, r)          # mismo titular: queda registrado que es la misma nota en dos medios (una sola fuente)
                a["cifras"]["notas"] = a["cifras"].get("notas", 1) + r["cifras"]["notas"]
                _suma_cifras(a, r)
                a["ts_ult"] = max(a.get("ts_ult", a["ts"]), r["ts"])
                a["ts"] = min(a["ts"], r["ts"])
                a["medios"] = sorted(set(a.get("medios", [])) | set(r.get("medios", [])))
                a.setdefault("alias", []).append(r["id"])
                continue
            vistos[k] = r
        if origen == "prensa":
            try:
                import transito
                c = transito.clasificar(titulo)
                if c:
                    r["subtipo"] = "Tránsito: " + c["tipo"]
            except Exception:
                pass
        out.append(r)
    return out


_DEPN = {"cochabamba", "santa", "potosi", "oruro", "tarija", "beni", "pando", "chuquisaca", "paz", "alto", "sucre", "bolivia", "carretera", "accidente", "heridos", "choque"}


def _precision(e):
    """3 = municipio, ciudad o barrio nombrado (o coordenada de la fuente); 1 = solo departamento (aproximado); 0 = sin ubicar. Una coordenada sin método es solo un departamento."""
    m = e.get("metodo") or ""
    if e.get("lat") is None or m == "sin ubicar":
        return 0 if e.get("lat") is None else 1
    return 1 if ("departamento" in m or "gentilicio" in m) else 3


def revalidar(evs, geo):
    """Una nota de prensa se ubicó con las reglas del día en que entró. Si quedó en un municipio que hoy ninguno de sus textos sostiene («Mineros» por «36 mineros atrapados»,
    «El Alto» por «el alto riesgo», «Cochabamba» por «la vía Cochabamba-Santa Cruz»), se calcula de nuevo. Las ubicaciones que sí se sostienen no se tocan."""
    import busqueda
    n = 0
    municipios = {f"{m[3]}, {m[4]}": m[0] for m in busqueda._indice(geo)[0]}
    for e in evs:
        if e.get("origen") != "prensa" or e.get("lat") is None or e.get("metodo") != "nombre de municipio en el titular":
            continue
        nombre = municipios.get(e.get("lugar") or "")
        if not nombre:
            continue
        titulo, detalle = e.get("titulo") or "", e.get("detalle") or ""
        textos = [titulo, f"{titulo}. {detalle}"] + [x[2] for x in (e.get("notas") or []) if isinstance(x, (list, tuple)) and len(x) > 2 and isinstance(x[2], str)]
        if not any(f" {nombre} " in f" {busqueda.norm(t)} " for t in textos):
            continue                                  # el lugar salió de un resumen que ya no se guarda: no se puede comprobar, no se toca
        if any(e.get("lugar") in busqueda.candidatos(geo, t) for t in textos):
            continue
        lat, lon, lugar, met = busqueda.ubicar_nota(geo, titulo, detalle)
        if lugar == (e.get("lugar") or ""):
            continue
        e["lat"], e["lon"], e["lugar"], e["metodo"] = lat, lon, lugar, met
        dep = lugar.rsplit(", ", 1)[-1] if ", " in lugar else lugar.replace(" (departamento)", "")
        e["departamentos"] = [dep] if dep else []
        n += 1
    return n


def reubicar(evs, geo):
    """La ubicación se calculó cuando la nota entró, con las reglas de ese día; las reglas mejoran. Los hechos de prensa sin ubicar o solo con departamento se ubican de nuevo con TODAS
    las notas del hecho: la primera nota rara vez nombra el lugar y otra sí («ALTO SEQÜENCOMA», «la ciudad de La Paz»). Gana el lugar que más notas nombran; nunca se baja de precisión
    y el lugar sale siempre del texto de alguna nota (no se infiere ni se inventa)."""
    import busqueda
    n = 0
    for e in evs:
        if e.get("origen") != "prensa" or _precision(e) >= 3:
            continue
        textos = [(e.get("titulo") or "") + " " + (e.get("detalle") or "")] + [x[2] for x in (e.get("notas") or []) if isinstance(x, (list, tuple)) and len(x) > 2 and isinstance(x[2], str)]
        votos = {}
        for t in textos:
            lat, lon, lugar, met = busqueda.ubicar_por_nombre(geo, t)
            if lat is not None and ("municipio" in met or "ciudad o barrio" in met):
                votos[(lat, lon, lugar, met)] = votos.get((lat, lon, lugar, met), 0) + 1
        if not votos:
            continue
        (lat, lon, lugar, met), _v = max(votos.items(), key=lambda kv: kv[1])
        e["lat"], e["lon"], e["lugar"], e["metodo"] = lat, lon, lugar, met
        dep = lugar.rsplit(", ", 1)[-1] if ", " in lugar else ""
        if dep:
            e["departamentos"] = [dep]
        n += 1
    return n


def _temas(t):
    try:
        import depurar
        return depurar.tema(t)
    except ImportError:
        return set()


def fusion_semantica(evs):
    """Une notas de prensa que cuentan el MISMO hecho aunque el titular cambie (misma categoría, departamento compatible, ≤72 h,
    palabras específicas y nombres propios en común). Acumula los medios distintos: eso es lo que sube la confianza."""
    try:
        import transito as T
    except Exception:
        return evs
    res, grupos = [], []
    absorbidas = {}
    for r in evs:
        for al in r.get("alias", []):
            absorbidas[al] = r["id"]
    evs = [r for r in evs if not (r["origen"] == "prensa" and r["id"] in absorbidas and absorbidas[r["id"]] != r["id"])]   # nota ya fundida en otro hecho
    for r in sorted(evs, key=lambda x: x["ts"]):
        if r["origen"] != "prensa":
            res.append(r); continue
        ti = r["titulo"]
        tk, es = T._toks(ti), T._ents(ti)
        dp = set(r.get("departamentos") or [])
        destino = None
        for g in grupos:
            a = g["ev"]
            if abs(a["ts"] - r["ts"]) > 72 * 3600000:
                continue
            comun = g["tk"] & tk
            esp = {w for w in comun if w not in T._GEN}
            if a["categoria"] != r["categoria"]:
                # mismo hecho clasificado distinto por dos medios (p. ej. decreto de emergencia por El Niño): exige casi el mismo titular
                if len(esp) >= 4 and T._sim(g["tk"] - T._GEN, tk - T._GEN) >= 0.6 and abs(a["ts"] - r["ts"]) <= 48 * 3600000:
                    destino = g; break
                continue
            # (a) mismo hecho con departamento distinto en la nota (p. ej. «Los Chicos Fieles»): dos o más palabras específicas largas en común, ≤48 h
            fuertes = {w for w in esp if len(w) >= 6 and w not in _DEPN}
            ec = {w for w in (g["es"] & es) if w not in _DEPN}
            if len(fuertes) >= 2 and ec and abs(a["ts"] - r["ts"]) <= 48 * 3600000:
                destino = g; break
            if g["dp"] and dp and not (g["dp"] & dp):
                continue
            # (b) fenómeno de área (sequía, granizada, brote…): mismo tema, mismo departamento, ≤48 h
            try:
                import depurar as _dp
                if r["categoria"] in _dp.AREA and (g["th"] & _dp.tema(ti)) and abs(a["ts"] - r["ts"]) <= 48 * 3600000 and (g["dp"] & dp):
                    destino = g; break
            except ImportError:
                pass
            distintos = bool(g["es"] and es and not (g["es"] & es))
            s = T._sim(g["tk"] - T._GEN, tk - T._GEN)
            if (g["es"] & es and len(comun) >= 2) or (not distintos and s >= 0.5 and len(esp) >= 2):
                destino = g; break
        if destino is None:
            grupos.append({"ev": r, "tk": set(tk), "es": set(es), "dp": set(dp), "th": _temas(ti)}); res.append(r); continue
        a = destino["ev"]
        TRI.une_notas(a, r)
        a["medios"] = sorted(set(a.get("medios", [])) | set(r.get("medios", [])))
        _suma_cifras(a, r)
        a["ts_ult"] = max(a.get("ts_ult", a["ts"]), r.get("ts_ult", r["ts"]))
        a["alias"] = sorted(set(a.get("alias", [])) | {r["id"]} | set(r.get("alias", [])))
        a["cifras"]["notas"] = 1 + len(a["alias"])
        if _precision(r) > _precision(a):       # la nota que se une nombra mejor el lugar: el hecho toma su ubicación completa (antes se mezclaban coordenadas de una nota con el lugar de otra)
            for k in ("lat", "lon", "lugar", "metodo"):
                a[k] = r.get(k, a.get(k))
            if r.get("departamentos"):
                a["departamentos"] = r["departamentos"]
        destino["tk"] |= tk; destino["es"] |= es; destino["dp"] |= dp; destino["th"] |= _temas(ti)
        if not a["departamentos"]:
            a["departamentos"] = r.get("departamentos") or []
    return res


def desde_senamhi(docs):
    out = []
    for a in _j(os.path.join(docs, "senamhi_alertas.json"), {}).get("alertas", []):
        n = NIV.get((a.get("nivel") or "").upper())
        ts = _ms(a.get("publicada") or "") or _ms(a.get("inicio") or "")
        if ts is None:
            continue
        clave = re.search(r"(\d+)\s*$", a.get("url") or a.get("pdf") or "") or re.search(r"alerta_(\d+)", a.get("pdf") or "")
        idn = ((a.get("tipo") or "hidrológica")[:4] + "-" + (clave.group(1) if clave else str(ts)))
        det = a.get("descripcion") or ""
        if a.get("rios"):
            det += (" " if det else "") + "Ríos citados: " + ", ".join(a["rios"][:15]) + "."
        if a.get("poblaciones"):
            det += " Poblaciones: " + ", ".join(a["poblaciones"][:15]) + "."
        out.append({"id": "senamhi:" + idn, "origen": "senamhi", "categoria": a.get("tipo") or "hidrológica", "titulo": a.get("titulo") or a.get("fenomeno") or "Aviso SENAMHI",
                    "ts": ts, "nivel": n, "nivel_txt": (a.get("nivel") or "").title() + " (oficial SENAMHI)", "oficial": True, "lugar": ", ".join(a.get("departamentos") or []),
                    "departamentos": a.get("departamentos") or [], "lat": None, "lon": None, "detalle": det.strip(), "fuente": "SENAMHI", "url": a.get("url") or a.get("pdf") or "",
                    "cifras": {"inicio": a.get("inicio"), "fin": a.get("fin"), "municipios": len(a.get("municipios") or []) or a.get("n_municipios") or 0},
                    "municipios": (a.get("municipios") or [])[:80], "fenomeno": a.get("fenomeno") or ""})
    return out


def desde_sismos(docs):
    out = []
    for s in _j(os.path.join(docs, "sismos_oficiales.json"), {}).get("sismos", []):
        ts = _ms(s.get("fecha_local", ""))
        if ts is None:
            continue
        sent = s.get("mag", 0) >= 4.0 and s.get("prof_km", 999) <= 100
        out.append({"id": "sismo:" + s["id"], "origen": "sismo", "categoria": "geológica", "titulo": f"Sismo M {s['mag']:.1f} — {s.get('provincia','')}, {s.get('departamento','')}",
                    "ts": ts, "nivel": None, "nivel_txt": "Sin nivel (magnitud y profundidad)", "oficial": True, "lugar": f"{s.get('provincia','')}, {s.get('departamento','')}",
                    "departamentos": [s.get("departamento")] if s.get("departamento") else [], "lat": s.get("lat"), "lon": s.get("lon"),
                    "detalle": ("Posiblemente sentido por la población (M≥4,0 y profundidad ≤100 km)." if sent else "Poco probable que haya sido sentido (magnitud <4,0 o profundidad >100 km)."),
                    "fuente": "Observatorio San Calixto", "url": s.get("url") or "https://osc.org.bo/index.php/es/27-sismicidad/51-boletin-sismico",
                    "cifras": {"magnitud": s["mag"], "profundidad_km": s["prof_km"]}})
    return out


def desde_focos(docs):
    out = []
    d = _j(os.path.join(docs, "focos_detectados.json"), {})
    for dia, v in (d.get("dias") or {}).items():
        ts = _ms(dia)
        if ts is None:
            continue
        for dep, n in v.items():
            muni = [m.split(" (")[0] + f" {c}" for m, c in (d.get("municipios", {}).get(dia, {}) or {}).items() if m.endswith(f"({dep})")][:5]
            out.append({"id": f"foco:{dia}:{dep}", "origen": "foco", "categoria": "climatológica", "titulo": f"Focos de calor detectados — {dep}: {n}", "ts": ts + 12 * 3600000,
                        "nivel": None, "nivel_txt": "Sin nivel (conteo de detecciones)", "oficial": True, "lugar": dep, "departamentos": [dep], "lat": None, "lon": None,
                        "detalle": "Detecciones térmicas del satélite VIIRS (NASA FIRMS); incluyen quemas agrícolas y no equivalen a incendios confirmados." + (" Municipios con más: " + ", ".join(muni) + "." if muni else ""),
                        "fuente": "NASA FIRMS (VIIRS NOAA-21)", "url": "https://firms.modaps.eosdis.nasa.gov/", "cifras": {"focos": n}})
    return out


def desde_epi(docs):
    out = []
    d = _j(os.path.join(docs, "epidemio_oficial.json"), {})
    for b in d.get("boletines", [])[:12]:
        out.append({"id": f"epi:msd-se{b.get('semana')}", "origen": "epidemiologia", "categoria": "biológica", "titulo": f"Boletín epidemiológico Bolivia — semana {b.get('semana')}",
                    "ts": _ms(((b.get("periodo") or "")[-4:] + "-01-01")) or int(time.time() * 1000), "nivel": None, "nivel_txt": "Sin nivel", "oficial": True, "lugar": "Bolivia",
                    "departamentos": [], "lat": None, "lon": None, "detalle": " ".join(b.get("frases") or [])[:900], "fuente": "Ministerio de Salud y Deportes", "url": b.get("url", ""),
                    "cifras": {"semana": b.get("semana")}, "periodo": b.get("periodo")})
    for x in d.get("internacional", [])[:40]:
        ts = _ms(x.get("fecha", ""))
        if ts is None:
            continue
        out.append({"id": "epi:" + (x.get("slug") or x.get("titulo", "")[:40]), "origen": "epidemiologia", "categoria": "biológica", "titulo": x.get("titulo", ""), "ts": ts + 12 * 3600000,
                    "nivel": None, "nivel_txt": "Sin nivel (vigilancia internacional)", "oficial": True, "lugar": "Internacional", "departamentos": [], "lat": None, "lon": None,
                    "detalle": x.get("resumen") or "", "fuente": x.get("fuente", ""), "url": x.get("url", ""), "cifras": {}, "menciona_bolivia": bool(x.get("menciona_bolivia")), "internacional": True})
    ya = {x.get("url") for x in d.get("internacional", [])}
    sem_msd = {b.get("semana") for b in d.get("boletines", [])}
    for x in d.get("documentos", [])[:90]:          # plataformas institucionales (epidemio_fuentes.py): boletines en PDF, alertas, RSS
        ts = _ms(x.get("fecha") or x.get("detectado") or "")
        if ts is None or x.get("url") in ya or (x.get("fuente_id") == "msd" and x.get("semana") in sem_msd):
            continue
        bol = x.get("ambito") == "Bolivia"
        deps = list(x.get("departamentos") or []) if bol else []
        out.append({"id": x["id"], "origen": "epidemiologia", "categoria": "biológica", "titulo": x.get("titulo", ""), "ts": ts + 12 * 3600000, "nivel": None,
                    "nivel_txt": "Sin nivel (fuente oficial)" if bol else "Sin nivel (vigilancia internacional)", "oficial": True,
                    "lugar": ", ".join(deps[:3]) if deps else ("Bolivia" if bol else "Internacional"), "departamentos": deps, "lat": None, "lon": None,
                    "detalle": x.get("resumen") or "", "fuente": x.get("fuente", ""), "url": x.get("url", ""), "cifras": {}, "enfermedades": x.get("enfermedades") or [],
                    "menciona_bolivia": bool(x.get("menciona_bolivia")), "internacional": not bol})
    return out


def desde_extra(docs):
    out = []
    for x in _j(os.path.join(docs, "extra_eventos.json"), {}).get("eventos", []):
        out.append({"id": x["id"], "origen": "eonet", "categoria": x["categoria"], "titulo": x["titulo"] + " (NASA EONET)", "ts": x["ts"], "nivel": None, "nivel_txt": "Sin nivel (evento NASA EONET)",
                    "oficial": True, "lugar": "", "departamentos": [], "lat": x["lat"], "lon": x["lon"], "detalle": x["detalle"], "fuente": "NASA EONET", "url": x.get("url", ""), "cifras": {}})
    return out


def desde_complejos(docs):
    out = []
    d = _j(os.path.join(docs, "focos_complejos.json"), {})
    ts = _ms(d.get("dia", "")) if d.get("dia") else None
    for c in d.get("complejos", [])[:15]:
        if ts is None:
            break
        out.append({"id": "complejo:" + c["id"] + ":" + str(c.get("departamento")), "origen": "foco", "categoria": "climatológica",
                    "titulo": f"Complejo de focos de calor — {c.get('municipio') or c['departamento']} ({c['n']} detecciones)", "ts": ts + 13 * 3600000,
                    "nivel": None, "nivel_txt": "Sin nivel (agrupación de detecciones)", "oficial": True, "lugar": f"{c.get('municipio','')}, {c['departamento']}".strip(", "),
                    "departamentos": [c["departamento"]], "lat": c["lat"], "lon": c["lon"],
                    "detalle": f"Agrupación de {c['n']} detecciones térmicas (VIIRS NOAA-21) en dos días, con potencia radiativa acumulada de {c['frp_mw']} MW. Municipios: {', '.join(c.get('municipios') or [])}. "
                               "Las detecciones incluyen quemas agrícolas y no equivalen a incendios confirmados.",
                    "fuente": "NASA FIRMS (VIIRS NOAA-21)", "url": "https://firms.modaps.eosdis.nasa.gov/map/#d:24hrs;@" + f"{c['lon']},{c['lat']},11z",
                    "cifras": {"detecciones": c["n"], "frp_mw": c["frp_mw"]}, "bbox": c.get("bbox")})
    return out


def desde_sequia(docs):
    out = []
    d = _j(os.path.join(docs, "sequia.json"), {})
    um = d.get("ultimo_mes")
    ts = _ms(um + "-28") if um else None
    for dep, v in (d.get("departamentos") or {}).items():
        sev = min([x for x in (v.get("nivel3"), v.get("nivel6"), v.get("nivel12")) if x is not None] or [0])
        if ts is None or sev > -1:
            continue
        esc = min(((v.get("nivel%d" % k), k) for k in (3, 6, 12) if v.get("nivel%d" % k) is not None), key=lambda t: t[0])[1]
        out.append({"id": f"sequia:{um}:{dep}", "origen": "sequia", "categoria": "climatológica", "titulo": f"Déficit de precipitación — {dep}: {v.get('clase%d' % esc)} (SPI-{esc} {v.get('spi%d' % esc)})",
                    "ts": ts, "nivel": None, "nivel_txt": "Sin nivel (índice SPI)", "oficial": False, "lugar": dep, "departamentos": [dep], "lat": None, "lon": None,
                    "detalle": f"SPI-1 {v.get('spi1')} · SPI-3 {v.get('spi3')} · SPI-6 {v.get('spi6')} · SPI-12 {v.get('spi12')}. Precipitación del mes {v.get('precip_mes_mm')} mm ({v.get('pct_normal')} % de lo normal). "
                               "Indicador calculado con ERA5 (método OMM); no es una declaratoria de sequía.",
                    "fuente": "ERA5 / Open-Meteo (SPI-OMM)", "url": "https://library.wmo.int/idurl/4/39629", "cifras": {k: v.get(k) for k in ("spi1", "spi3", "spi6", "spi12")}})
    return out


def desde_caudales(docs):
    out = []
    d = _j(os.path.join(docs, "caudales.json"), {})
    ts = _ms(d.get("actualizado", "")[:10]) if d.get("actualizado") else None
    for p in d.get("puntos", []):
        if ts is None or (p.get("nivel") or 0) < 2:
            continue
        out.append({"id": f"caudal:{p['nombre']}:{p.get('hoy')}", "origen": "caudal", "categoria": "hidrológica", "titulo": f"Caudal elevado — {p['rio']} en {p['nombre']}", "ts": ts + 12 * 3600000,
                    "nivel": None, "nivel_txt": "Sin nivel (indicador de modelo)", "oficial": False, "lugar": f"{p['nombre']}, {p['departamento']}", "departamentos": [p["departamento"]],
                    "lat": p["lat"], "lon": p["lon"], "detalle": f"{p['estado']}. Caudal máximo previsto en 10 días: {p.get('caudal_max_10d')} m³/s. Indicador del modelo GloFAS, no alerta oficial.",
                    "fuente": "GloFAS (Copernicus EMS)", "url": "https://global-flood.emergency.copernicus.eu/", "cifras": {"caudal_max_10d_m3s": p.get("caudal_max_10d"), "ratio_p90": p.get("ratio_p90_max_10d")}})
    return out


FAM = TRI.FAMILIA_DE          # una sola taxonomía de fuentes (definida en triangulacion.py)


# ---------------------------------------------------------------- triangulación con modelo de lenguaje (embeddings multilingües)
UMBRAL_EMB = 0.75   # mismo umbral semántico que usa World Monitor (semanticClusterThreshold)
_EMB = {}


def _embed(textos, espera_s=150):
    """Vectores normalizados con un modelo multilingüe pequeño (fastembed/ONNX, sin GPU). Devuelve None si no está disponible
    (sin internet para descargar el modelo, librería no instalada o demora): entonces se usa solo la fusión por reglas."""
    import threading
    res = {}

    def trabajo():
        try:
            import numpy as np
            from fastembed import TextEmbedding
            if "m" not in _EMB:
                _EMB["m"] = TextEmbedding("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
            v = np.array(list(_EMB["m"].embed(textos)), dtype="float32")
            v /= (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
            res["v"] = v
        except Exception as e:
            res["err"] = type(e).__name__ + " " + str(e)[:80]
    t = threading.Thread(target=trabajo, daemon=True)
    t.start(); t.join(espera_s)
    return res.get("v"), res.get("err", "sin respuesta a tiempo" if "v" not in res else "")


def fusion_embeddings(evs, docs=None, log=print):
    """Segunda pasada de triangulación: une notas de prensa del MISMO hecho aunque el titular use otras palabras.
    Condiciones (todas): similitud semántica ≥ UMBRAL_EMB, ≤48 h, departamento compatible, y al menos un indicio concreto en común
    (una palabra específica larga, un nombre propio o la misma cifra de víctimas). Cada unión queda en docs/triangulacion_log.json para auditarla."""
    try:
        import transito as T
    except Exception:
        return evs
    prensa = [e for e in evs if e["origen"] == "prensa"]
    if len(prensa) < 2:
        return evs
    V, err = _embed([re.sub(r"\s+", " ", (e["titulo"] + ". " + (e.get("detalle") or ""))[:300]) for e in prensa])
    if V is None:
        log("Triangulación por modelo de lenguaje no disponible (" + err + "); se usan solo las reglas.")
        return evs
    import numpy as np
    S_ = V @ V.T
    absorbido, union, log_u = {}, [], []
    orden = sorted(range(len(prensa)), key=lambda i: prensa[i]["ts"])
    for ia in range(len(orden)):
        i = orden[ia]
        if i in absorbido:
            continue
        a = prensa[i]
        for ib in range(ia + 1, len(orden)):
            j = orden[ib]
            if j in absorbido:
                continue
            b = prensa[j]
            if abs(a["ts"] - b["ts"]) > 48 * 3600000 or S_[i, j] < UMBRAL_EMB:
                continue
            da, db = set(a["departamentos"] or []), set(b["departamentos"] or [])
            if da and db and not (da & db):
                continue
            ta, tb = T._toks(a["titulo"]) - T._GEN, T._toks(b["titulo"]) - T._GEN
            esp = {w for w in (ta & tb) if len(w) >= 5 and w not in _DEPN}
            ea, eb = T._ents(a["titulo"]), T._ents(b["titulo"])
            ent = {w for w in (ea & eb) if w not in _DEPN}
            fa, fb = a["cifras"], b["cifras"]
            if ea and eb and not (ea & eb) and S_[i, j] < 0.85:
                continue    # nombres propios distintos: probablemente hechos distintos
            absorbido[j] = i
            TRI.une_notas(a, b)
            a["medios"] = sorted(set(a.get("medios", [])) | set(b.get("medios", [])))
            _suma_cifras(a, b)
            a["alias"] = sorted(set(a.get("alias", [])) | {b["id"]} | set(b.get("alias", [])))
            a["cifras"]["notas"] = 1 + len(a["alias"])
            a["ts_ult"] = max(a.get("ts_ult", a["ts"]), b.get("ts_ult", b["ts"]))
            if _precision(b) > _precision(a):       # igual que en la fusión por reglas: el hecho toma la ubicación completa de la nota mejor ubicada
                for k in ("lat", "lon", "lugar", "metodo"):
                    a[k] = b.get(k, a.get(k))
                if b.get("departamentos"):
                    a["departamentos"] = b["departamentos"]
            if not a["departamentos"]:
                a["departamentos"] = b.get("departamentos") or []
            log_u.append({"similitud": round(float(S_[i, j]), 3), "a": a["titulo"][:110], "b": b["titulo"][:110], "indicio": sorted(esp | ent)[:4] or "misma cifra de víctimas"})
    if docs:
        try:
            json.dump({"generado": int(time.time() * 1000), "umbral": UMBRAL_EMB, "uniones": log_u[:200]}, open(os.path.join(docs, "triangulacion_log.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        except Exception:
            pass
    log(f"Triangulación por modelo de lenguaje: {len(log_u)} notas unidas a un hecho existente")
    return [e for k, e in enumerate(evs) if not (e["origen"] == "prensa" and prensa.index(e) in absorbido)]


def triangular(evs):
    """Triangulación: cuántas FUENTES INDEPENDIENTES respaldan un evento, con la regla única de triangulacion.py.
    Cada medio de prensa distinto que cuenta el mismo hecho suma 1 (varios medios con el mismo titular de agencia suman 1); cada familia no periodística
    (oficial nacional, satélite, internacional, modelo) con evento relacionado (misma categoría, departamento compatible, ≤72 h) suma 1.  Alta ≥ 3 · Media 2 · Baja 1."""
    def ventana(e):
        return 15 * 86400000 if e["origen"] in ("sequia", "caudal") else 72 * 3600000
    for e in evs:
        if e["origen"] == "prensa" and e.get("cifras") is not None:
            ci = e["cifras"]
            _m = _ih()
            if _m:   # también para hechos guardados antes de esta regla: se vuelve a leer el titular
                _fm, _dc = _m.afectacion(e.get("titulo", "") + " " + (e.get("detalle") or ""))
                ci["familias"] = max(ci.get("familias", 0) or 0, _fm); ci["declaratoria"] = bool(ci.get("declaratoria") or _dc)
            n2, mot = _m.nivel_afectacion(ci.get("familias", 0), ci.get("declaratoria", False), e.get("nivel")) if _m else (e.get("nivel"), "")
            if mot:
                e["nivel"] = n2; e["nivel_txt"] = NOMNIV[n2] + " (preliminar: " + mot + ")"
    for e in evs:
        fam = {FAM.get(e["origen"], "Otra")}
        if e["origen"] == "prensa":
            e["medios"] = sorted({canon_medio(m) for m in e.get("medios", []) if canon_medio(m)})
        medios = {m for m in e.get("medios", []) if m} if e["origen"] == "prensa" else set()
        rel = 0
        for o in evs:
            if o is e or o["categoria"] != e["categoria"] or o.get("internacional") != e.get("internacional"):
                continue
            if max(0, max(o["ts"], e["ts"]) - min(o.get("ts_ult", o["ts"]), e.get("ts_ult", e["ts"]))) > max(ventana(e), ventana(o)):
                continue   # separación entre los intervalos de actividad de ambos hechos (un hecho que sigue activo no «caduca» a las 72 h)
            de, do = set(e["departamentos"]), set(o["departamentos"])
            if de and do and not (de & do):
                continue
            if (not de or not do) and not (e["origen"] in ("epidemiologia",) or o["origen"] in ("epidemiologia",)):
                continue
            if o["origen"] == "prensa" and e["origen"] == "prensa":
                continue                      # otra nota de prensa NO es el mismo hecho: solo cuenta si fue fusionada arriba
            fam.add(FAM.get(o["origen"], "Otra")); rel += 1
            if o["origen"] == "prensa":
                medios |= set()
        orig = TRI.origenes(TRI.notas_de(e), medios) if e["origen"] == "prensa" else []
        n_prensa = len(orig) if orig else (1 if "Prensa" in fam else 0)
        ev_ = TRI.evaluar(n_prensa, fam)
        e["confianza"] = {"nivel": ev_["nivel"], "familias": sorted(fam), "relacionados": rel, "medios": len(medios), "origenes": n_prensa, "copias": max(0, len(medios) - len(orig)) if orig else 0,
                          "fuentes_independientes": ev_["fuentes"], "puntaje": TRI.puntaje(fam, orig, "Prensa" in fam and not orig)}
        TRI.compactar(e)
    return evs


GEO_VERSION = "2026-12-topologico-2"       # súbelo para regenerar los límites en el siguiente ciclo


def geo_simplificado(geo, ruta, docs=None):
    """Departamentos simplificados (mapas SVG de las fichas, sin depender de internet): salen de la MISMA topología que el mapa interactivo."""
    import geo_coherente
    ft = None
    try:
        fc = json.load(open(os.path.join(docs or os.path.dirname(ruta), "geo_dep.geojson"), encoding="utf-8"))
        ft = fc["features"]
    except Exception:
        pass
    if ft is None:
        ft = geo_coherente.construir(geo, tol=0.016)[0]
    json.dump(geo_coherente.anillos_dep(ft), open(ruta, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def geo_geojson(geo, docs):
    """GeoJSON de departamentos y municipios para el mapa interactivo. Una sola topología: la línea departamental ES una línea municipal
    (antes cada capa se simplificaba por separado y se montaban una sobre otra)."""
    import geo_coherente
    fd, fm = geo_coherente.construir(geo, tol=0.016)
    for nombre, feats in (("geo_dep.geojson", fd), ("geo_mun.geojson", fm), ("geo_pais.geojson", [geo_coherente.contorno_pais(fd)])):
        json.dump({"type": "FeatureCollection", "features": feats}, open(os.path.join(docs, nombre), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def indice_territorios(docs):
    """Lista mínima de territorios para el buscador universal (Ctrl+K): 9 departamentos y 339 municipios.
    Sale de los mismos límites que usan los mapas: si cambia la división territorial, el buscador cambia solo."""
    ruta, fuente = os.path.join(docs, "buscar_territorios.json"), os.path.join(docs, "geo_mun.geojson")
    if not os.path.exists(fuente):
        return False
    if os.path.exists(ruta) and os.path.getmtime(ruta) >= os.path.getmtime(fuente):
        return False
    mun = sorted([[f["properties"]["n"], f["properties"]["d"]] for f in _j(fuente, {}).get("features", [])], key=lambda x: (x[1], x[0]))
    if not mun:
        return False
    json.dump({"dep": sorted({m[1] for m in mun}), "mun": mun}, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return True


def conservar_fecha(nuevo, previo):
    """Una nota de prensa que vuelve a leerse NUNCA se rejuvenece: conserva su fecha más antigua y su última actividad.
    Solo OTRA nota (otro medio u otro enlace) mueve la actividad: releer la misma no la vuelve «de hace horas»."""
    otras = set(nuevo.get("alias") or []) - set(previo.get("alias") or []) - {previo.get("id")}
    otras |= set(nuevo.get("medios") or []) - set(previo.get("medios") or [])
    ult = previo.get("ts_ult", previo["ts"])
    nuevo["ts_ult"] = max(nuevo.get("ts_ult", nuevo["ts"]), ult) if otras else ult
    nuevo["ts"] = min(nuevo["ts"], previo["ts"])
    return nuevo


def fijar_actividad(eventos):
    """Repara lo ya guardado: una nota sola, sin otra que la acompañe, no tiene más actividad que su propia publicación."""
    n = 0
    for e in eventos:
        if e.get("origen") == "prensa" and not e.get("alias") and len(e.get("medios") or []) <= 1 and (e.get("ts_ult") or e["ts"]) > e["ts"]:
            e["ts_ult"] = e["ts"]; n += 1
    return n


def corregir_cifras(eventos):
    """Lo ya guardado que contó animales como personas («200 pollos mueren»): se vuelve a contar con las reglas vigentes."""
    ih, n = _ih(), 0
    for e in (eventos if ih else []):
        c = e.get("cifras") or {}
        if e.get("origen") != "prensa" or not c.get("fallecidos"):
            continue
        det = e.get("detalle") or ""
        textos = [t for t in [e.get("titulo"), det if len(det) <= 280 else ""] + [x[2] for x in e.get("notas") or [] if len(x) > 2] if t]
        if not any(ih.ANIMAL_MUERE.search(ih.norm(t)) for t in textos):
            continue
        f, h = max(ih.cifras(t)[0] for t in textos), c.get("heridos") or 0
        if f >= c["fallecidos"]:
            continue
        nivel = lambda x: 3 if (x >= 10 or h >= 30) else 2 if (x >= 3 or h >= 10) else 1
        if e.get("nivel") == nivel(c["fallecidos"]):
            e["nivel"] = nivel(f)
        c["fallecidos"] = f; n += 1
    return n


def quitar_no_notas(eventos):
    """Saca de lo ya guardado los «eventos» de prensa cuya dirección es la portada de un sitio o una página de etiqueta/categoría/autor
    (listan notas, no son una). Devuelve la lista limpia."""
    import fecha_nota as FN
    return [e for e in eventos if not (e.get("origen") == "prensa" and e.get("url") and str(e["url"]).startswith("http") and not FN.es_articulo(e["url"]))]


def corregir_fechas(eventos, registro=None, ahora=None):
    """Baja a su fecha real las notas ya guardadas que fueron rejuvenecidas (sellos «ahora» de ciclos anteriores): la fecha escrita en su
    dirección o la que fijó el registro (docs/fechas_notas.json). Devuelve cuántas corrigió."""
    import fecha_nota as FN
    ahora = ahora or int(time.time() * 1000)
    margen, n = FN.MARGEN_URL_H * 3600000, 0
    for e in eventos:
        if e.get("origen") != "prensa" or not e.get("url"):
            continue
        t = FN.fecha_conocida(e["url"], registro, ahora)
        if not t or e["ts"] - t <= margen:
            continue
        e["ts"] = t
        if len(e.get("medios") or []) <= 1 and (e.get("ts_ult") or 0) - t > margen:
            e["ts_ult"] = t                              # una sola nota: su actividad es su propia fecha (en un hecho con varias notas no se toca)
        n += 1
    return n


def sello_de_buscador(e):
    """Mediodía exacto de La Paz: la marca de una fecha puesta por un buscador, no leída del medio."""
    return e.get("origen") == "prensa" and len(e.get("medios") or []) <= 1 and 16 * 3600 <= (e.get("ts", 0) // 1000) % 86400 < 16 * 3600 + 120


def comprobar_sellos(eventos, imagenes=None, registro=None, leer=None, tope=40, hasta=None):
    """Notas ya guardadas con fecha de buscador: se corrigen con la fecha de su página y salen las que resultan ser de archivo.
    Devuelve (lista limpia, cuántas salieron, cuántas se corrigieron)."""
    import fecha_nota as FN
    imagenes, fuera, corregidas, dudosas = imagenes or {}, set(), 0, []
    for e in eventos:
        if not sello_de_buscador(e) or not e.get("url"):
            continue
        img = (imagenes.get(e["url"]) or {}).get("img") or ""
        m = re.search(r"noticiasfides\.com/images/news/(20\d\d)/(\d\d)/", img)
        d = dt.datetime.fromtimestamp(e["ts"] / 1000, dt.timezone.utc)
        if m and (d.year * 12 + d.month) - (int(m[1]) * 12 + int(m[2])) >= 2:
            fuera.add(e["id"])                          # la foto propia de la nota es de meses o años atrás
        else:
            dudosas.append(e)
    if registro is not None and leer is not None and dudosas:
        fechas = FN.resolver_lote([e["url"] for e in dudosas], registro, leer=leer, tope=tope, hasta=hasta, estrictas={e["url"] for e in dudosas})
        for e in dudosas:
            t, r = fechas.get(e["url"]), registro.get(e["url"])
            if t:
                if e["ts"] - t > FN.MARGEN_URL_H * 3600000:
                    e["ts"] = e["ts_ult"] = t; corregidas += 1
            elif r and r[1] == "x" and "noticiasfides.com" in e["url"]:
                fuera.add(e["id"])                      # ese medio sí trae archivo antiguo: sin fecha comprobable no se muestra
    return [e for e in eventos if e["id"] not in fuera], len(fuera), corregidas


def actualizar(docs, geo=None, retener_dias=400):
    ubicar = None
    if geo:
        from shapely.geometry import Point
        def ubicar(lat, lon):
            p = Point(lon, lat)
            d = next((u["n"] for u in geo["dep"] if u["_s"].contains(p)), None)
            return d, None
        if not os.path.exists(os.path.join(docs, "geo_pais.geojson")) or not os.path.exists(os.path.join(docs, "geo_mun.geojson")) or _j(os.path.join(docs, "geo_version.json"), {}).get("v") != GEO_VERSION:
            geo_geojson(geo, docs)
            json.dump({"v": GEO_VERSION}, open(os.path.join(docs, "geo_version.json"), "w"))
        geo_simplificado(geo, os.path.join(docs, "geo_dep.json"), docs)
    indice_territorios(docs)
    ruta = os.path.join(docs, "eventos_unificados.json")
    previo = {e["id"]: e for e in _j(ruta, {}).get("eventos", [])}
    try:   # lo ya guardado también se depura (extranjero, no-eventos) y se reclasifica con las reglas vigentes
        import depurar
        for k in [k for k, e in previo.items() if e.get("origen") == "prensa" and depurar.revisar(e) is None]:
            del previo[k]
    except ImportError:
        pass
    for k in [k for k, e in previo.items() if e.get("origen") == "reporte"]:
        del previo[k]   # los reportes oficiales salen siempre del CSV: si se quita una fila, desaparece también de la base
    nuevos = desde_prensa(docs, ubicar, geo) + desde_senamhi(docs) + desde_sismos(docs) + desde_focos(docs) + desde_complejos(docs) + desde_sequia(docs) + desde_caudales(docs) + desde_reportes(docs, geo) + desde_epi(docs) + desde_extra(docs)
    for e in nuevos:
        p = previo.get(e["id"])
        if p and e["origen"] == "prensa":   # un hecho que sigue recibiendo notas conserva su última actividad; una nota releída no se rejuvenece
            conservar_fecha(e, p)
        previo[e["id"]] = e
    try:
        import fecha_nota
        corregidas = corregir_fechas(list(previo.values()), fecha_nota.Registro(docs))
        if corregidas:
            print(f"Fechas: {corregidas} nota(s) de prensa guardadas con fecha de lectura se llevaron a su fecha real")
    except Exception as ex_:
        print("Corrección de fechas falló: " + type(ex_).__name__ + " " + str(ex_)[:80])
    try:
        contadas = corregir_cifras(previo.values())
        if contadas:
            print(f"Cifras: {contadas} nota(s) contaban animales muertos como personas")
    except Exception as ex_:
        print("Corrección de cifras falló: " + type(ex_).__name__ + " " + str(ex_)[:80])
    releidas = fijar_actividad(previo.values())
    if releidas:
        print(f"Fechas: {releidas} nota(s) releídas figuraban con actividad reciente que no tenían")
    try:   # portadas de sitios y páginas de etiqueta/categoría/autor que se colaron como «evento»
        n0 = len(previo); previo = {e["id"]: e for e in quitar_no_notas(list(previo.values()))}
        if len(previo) < n0:
            print(f"Prensa: {n0 - len(previo)} página(s) de portada, etiqueta o categoría retiradas de la base (no son notas)")
    except Exception as ex_:
        print("Depuración de portadas falló: " + type(ex_).__name__ + " " + str(ex_)[:80])
    try:   # fechas que puso un buscador: se comprueban y las notas de archivo salen
        import fecha_nota, captacion
        red = bool(os.environ.get("GITHUB_ACTIONS"))
        reg = fecha_nota.Registro(docs)
        lista, fuera, corr = comprobar_sellos(list(previo.values()), _j(os.path.join(docs, "imagenes.json"), {}), reg,
                                              captacion._leer_pagina if red else None, hasta=time.time() + 40)
        reg.guardar()
        previo = {e["id"]: e for e in lista}
        if fuera or corr:
            print(f"Fechas de buscador: {fuera} nota(s) de archivo retiradas y {corr} con su fecha real")
    except Exception as ex_:
        print("Comprobación de fechas falló: " + type(ex_).__name__ + " " + str(ex_)[:80])
    lim = int(time.time() * 1000) - retener_dias * 86400000
    todos = sorted([e for e in previo.values() if e["ts"] >= lim], key=lambda e: -e["ts"])
    if geo:
        try:
            _v = revalidar(todos, geo)
            if _v:
                print(f"Ubicación: {_v} nota(s) de prensa cambiaron de municipio con las reglas vigentes (un nombre común como «mineros» ya no cuenta como lugar)")
        except Exception as ex_:
            print("Revalidación de ubicaciones falló: " + type(ex_).__name__ + " " + str(ex_)[:80])
    todos = sorted(fusion_semantica(todos), key=lambda e: -e["ts"])
    try:
        todos = sorted(fusion_embeddings(todos, docs), key=lambda e: -e["ts"])
    except Exception as ex:
        print("Triangulación por modelo de lenguaje falló (se conserva la de reglas): " + type(ex).__name__ + " " + str(ex)[:100])
    if geo:
        try:
            _r = reubicar(todos, geo)
            if _r:
                print(f"Ubicación: {_r} hecho(s) de prensa pasaron de «sin ubicar» o departamento a municipio, ciudad o barrio con las reglas vigentes")
        except Exception as ex_:
            print("Reubicación falló: " + type(ex_).__name__ + " " + str(ex_)[:80])
    TRI.cargar_aprendizaje(docs)
    triangular(todos)
    try:   # las listas de notas del sitio muestran solo lo que es de la Sala (relevancia.py); la nota descartada queda en el registro
        print(f"Relevancia: {relevancia.marcar(todos)} nota(s) de prensa quedan fuera de las listas (no cuentan una amenaza ni daño a personas)")
    except Exception as ex_:
        print("Marca de relevancia falló: " + type(ex_).__name__ + " " + str(ex_)[:80])
    json.dump({"generado": int(time.time() * 1000), "n": len(todos), "eventos": todos}, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    os.makedirs(os.path.join(docs, "datos"), exist_ok=True)
    with open(os.path.join(docs, "datos", "eventos_unificados.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "fecha_hora_La_Paz", "origen", "categoria", "titulo", "nivel", "oficial", "lugar", "departamentos", "lat", "lon", "fuente", "url", "cifras", "detalle"])
        for e in todos:
            w.writerow([e["id"], dt.datetime.fromtimestamp(e["ts"] / 1000, TZ).strftime("%Y-%m-%d %H:%M"), e["origen"], e["categoria"], e["titulo"], e["nivel_txt"], "sí" if e["oficial"] else "no",
                        e["lugar"], "; ".join(e["departamentos"]), e["lat"] if e["lat"] is not None else "", e["lon"] if e["lon"] is not None else "", e["fuente"], e["url"],
                        json.dumps(e["cifras"], ensure_ascii=False), (e["detalle"] or "")[:600]])
    por = {}
    for e in todos:
        por[e["origen"]] = por.get(e["origen"], 0) + 1
    return f"{len(todos)} eventos unificados ({', '.join(f'{k} {v}' for k, v in por.items())})"
