# -*- coding: utf-8 -*-
"""Ecosistema: la sala se mide a sí misma.

Lee los archivos que el propio motor ya escribe (registro de portales, plataformas epidemiológicas, fuentes técnicas, clasificador,
hechos y base unificada) y escribe docs/ecosistema.json con dos bloques:
  · actual: cuántas fuentes hay y cuántas se leen hoy, qué calidad medida tiene el clasificador, cuántas notas se agrupan en cuántos
    hechos, qué rastro conserva cada hecho y qué ha aprendido la sala (medios que consolidan, variables críticas, calibración del nivel);
  · historial: una fila por día (hora de Bolivia) para ver cómo crece el ecosistema.

La portada lo lee para contar de qué se trata el sistema con cifras reales. Nunca inventa: si falta un archivo, ese bloque queda en null
y la portada muestra «sin dato». Todas las cifras salen de contar o dividir lo que ya existe; ninguna se estima.
"""
import os, json, time, datetime
import triangulacion as TRI

TZ_BOLIVIA = datetime.timezone(datetime.timedelta(hours=-4))   # sin horario de verano
MAX_DIAS = 400
VERSION = 1
NOTA_HISTORIAL = ("Una fila por día (hora de Bolivia): el último estado del día. Las filas anteriores a la primera ejecución de este módulo "
                  "se reconstruyeron del historial de versiones del repositorio con las mismas definiciones (marcadas «reconstruido»).")


def _j(ruta, defecto=None):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return defecto


def dia_bolivia(ms):
    """Fecha AAAA-MM-DD en hora de Bolivia de un instante en milisegundos."""
    return datetime.datetime.fromtimestamp(ms / 1000.0, TZ_BOLIVIA).strftime("%Y-%m-%d")


def _lee_portal(v):
    """Un portal «con lectura vigente» tiene método de lectura y no acumula fallos (misma regla que fuentes.html)."""
    m = (v or {}).get("metodo")
    return bool(m) and m != "ninguno" and not (v or {}).get("fallos")


def leer(docs):
    """Los archivos de origen, tal como están en disco (None si no existen)."""
    r = lambda n: _j(os.path.join(docs, n))
    return {"captacion": r("captacion_estado.json"), "fuentes": r("estado_fuentes.json"), "epi": r("epidemio_oficial.json"),
            "ml": r("ml_estado.json"), "puerta": r("puerta_metricas.json"), "hechos": r("hechos.json"), "eventos": r("eventos_unificados.json"),
            "aprendizaje": r("aprendizaje.json")}


def captacion(cap, fuentes, epi):
    """Cobertura: qué se registra y qué se logra leer."""
    out = {"portales": None, "plataformas_epi": None, "fuentes_tecnicas": None, "redes": None, "ultima_corrida": None}
    if cap and isinstance(cap.get("portales"), dict):
        P = cap["portales"]
        cats = {}
        for v in P.values():
            c = (v or {}).get("categoria") or "prensa"
            d = cats.setdefault(c, {"n": 0, "con_lectura": 0})
            d["n"] += 1
            d["con_lectura"] += 1 if _lee_portal(v) else 0
        out["portales"] = {"registrados": len(P), "con_lectura": sum(d["con_lectura"] for d in cats.values()), "por_categoria": cats}
        e = cap.get("ejecucion") or {}
        out["ultima_corrida"] = {"generado": cap.get("generado"), "notas_leidas": e.get("notas_leidas"), "segundos": e.get("segundos"),
                                 "pasan_por_palabras": e.get("pasan_por_palabras"), "rescatadas_por_modelo": e.get("rescatadas_por_modelo"),
                                 "portales_en_turno": e.get("portales_en_turno")}
        if isinstance(cap.get("redes"), dict):
            out["redes"] = {"medios_con_cuentas": len(cap["redes"]), "publicaciones_leidas": e.get("publicaciones_redes")}
    if epi and isinstance(epi.get("fuentes"), dict):
        F = epi["fuentes"]
        out["plataformas_epi"] = {"registradas": len(F), "con_lectura": sum(1 for v in F.values() if (v or {}).get("leidos")),
                                  "documentos": len(epi.get("documentos") or [])}
    if fuentes and isinstance(fuentes.get("fuentes"), list):
        L = fuentes["fuentes"]
        out["fuentes_tecnicas"] = {"n": len(L), "ok": sum(1 for f in L if f.get("estado") == "ok"), "error": sum(1 for f in L if f.get("estado") == "error"),
                                   "sin_acceso": sum(1 for f in L if f.get("estado") == "sin_acceso")}
    return out


def clasificador(ml, puerta, hechos):
    """Calidad medida del clasificador (validación cruzada con titulares revisados)."""
    if not ml or not isinstance(ml.get("tipo"), dict):
        return None
    ent = ((hechos or {}).get("modelo") or {}).get("entrenamiento") or {}
    out = {"tipo": {"exactitud": ml["tipo"].get("exactitud"), "f1_macro": ml["tipo"].get("f1_macro")},
           "estado": {"exactitud": (ml.get("estado") or {}).get("exactitud"), "f1_macro": (ml.get("estado") or {}).get("f1_macro")},
           "revisados": ml.get("n_revisados"), "correcciones": ent.get("correcciones"), "version": ml.get("version"), "puerta": None,
           "nota": "Los titulares de validación fueron etiquetados por Claude y están por validar con el CCES: las medidas describen al sistema sobre ellos, no sobre la realidad."}
    if puerta and puerta.get("sensibilidad_puerta") is not None:
        out["puerta"] = {"sensibilidad_palabras": puerta.get("sensibilidad_palabras"), "sensibilidad_modelo": puerta.get("sensibilidad_puerta"),
                         "falsos_positivos_palabras": puerta.get("falsos_positivos_palabras"), "falsos_positivos_modelo": puerta.get("falsos_positivos_puerta"),
                         "peligros": puerta.get("peligros"), "no_peligros": puerta.get("no_peligros")}
    return out


NOTA_APRENDIZAJE = ("Aprende con etiquetas débiles: mide si otra fuente independiente respaldó después un hecho, no si el medio dice la verdad. "
                    "Un hecho sin respaldo no es falso y un medio local puede parecer poco respaldado por no tener competencia. "
                    "Los umbrales de la escala (3 y 2) no se cambian solos: el sistema mide y sugiere; cambiarlos exige validación del CCES.")


def aprendizaje(ap, cap=None):
    """Lo que la sala ha aprendido hasta hoy. Es un resumen de docs/aprendizaje.json (el detalle por medio vive en ese archivo); None si aún no existe."""
    r = (ap or {}).get("resumen")
    if not isinstance(r, dict) or not r:
        return None
    med = ap.get("medios") or {}
    cons = [m for m in med.values() if isinstance(m, dict) and m.get("et") == "Consolidada" and m.get("resp") is not None]
    cons.sort(key=lambda m: (-(m.get("resp") or 0), -(m.get("n") or 0), str(m.get("nom") or "")))
    cal = r.get("calibracion") or {}
    ej = (cap or {}).get("ejecucion") or {}
    return {"desde": ap.get("desde") or None, "actualizado": ap.get("actualizado") or None,
            "hechos_cerrados": r.get("cerrados", r.get("plegados")), "con_medios": r.get("con_medios"), "resueltos": r.get("resueltos"),
            "medios": {"con_historial": r.get("medios"), "etapas": r.get("etapas"), "observados": r.get("observados"), "candidatos": r.get("candidatos"),
                       "descubiertos": ej.get("medios_descubiertos_total"), "promedio_respaldo": r.get("mu")},
            "consolidados": [{"nom": m.get("nom"), "n": m.get("n"), "resp": m.get("resp"), "ic": m.get("ic")} for m in cons[:5]],
            "variables": [{"v": v.get("v"), "info": v.get("info"), "n": v.get("n"), "base": v.get("base"), "p": v.get("p"), "sig": bool(v.get("sig")),
                           "alto": v.get("alto"), "bajo": v.get("bajo")} for v in (r.get("variables") or [])[:4]],
            "variables_evaluadas": len(r.get("variables") or []), "variables_criticas": sum(1 for v in (r.get("variables") or []) if v.get("sig")),
            "calibracion": {"vigente": r.get("umbral_vigente"), "sugerido": r.get("umbral_sugerido"), "suficiente": bool(r.get("suficiente")),
                            "minimos": r.get("minimos"),
                            "por_umbral": {u: {k: d.get(k) for k in ("n", "sens", "esp", "vpp", "vpn", "j")} for u, d in sorted(cal.items())}},
            "nota": NOTA_APRENDIZAJE}


def hechos_resumen(hechos):
    """Notas agrupadas en hechos y rastro que conserva cada hecho."""
    H = (hechos or {}).get("hechos")
    if not isinstance(H, list):
        return None
    conf = {n: 0 for n in TRI.NIVELES}                      # la escala única del sistema (triangulacion.py)
    medios = set()
    for h in H:
        nv = h.get("nc") if h.get("nc") in conf else "sin dato"
        conf[nv] = conf.get(nv, 0) + 1
        medios.update(h.get("md") or [])
    return {"total": len(H), "notas": sum(int(h.get("n") or 0) for h in H), "medios": len(medios),
            "con_enlace": sum(1 for h in H if h.get("en") or str(h.get("u") or "").startswith("http")),
            "con_corroboracion": sum(1 for h in H if h.get("co")), "por_confianza": conf}


def instantanea(raw, ahora_ms):
    """El estado actual del ecosistema, calculado solo con los archivos de origen."""
    ev = (raw.get("eventos") or {})
    return {"generado": ahora_ms, "captacion": captacion(raw.get("captacion"), raw.get("fuentes"), raw.get("epi")),
            "clasificador": clasificador(raw.get("ml"), raw.get("puerta"), raw.get("hechos")), "hechos": hechos_resumen(raw.get("hechos")),
            "aprendizaje": aprendizaje(raw.get("aprendizaje"), raw.get("captacion")),
            "base": {"eventos": ev.get("n") if isinstance(ev.get("n"), int) else (len(ev["eventos"]) if isinstance(ev.get("eventos"), list) else None)}}


def fila(actual, dia, reconstruido=False):
    """Una fila del historial: solo las cifras que muestran el crecimiento (None si no había dato ese día)."""
    p = ((actual.get("captacion") or {}).get("portales")) or {}
    e = ((actual.get("captacion") or {}).get("plataformas_epi")) or {}
    r = {"dia": dia, "portales": p.get("registrados"), "con_lectura": p.get("con_lectura"), "plataformas": e.get("registradas"),
         "eventos": (actual.get("base") or {}).get("eventos"), "hechos": (actual.get("hechos") or {}).get("total"),
         "revisados": (actual.get("clasificador") or {}).get("revisados")}
    a = actual.get("aprendizaje")
    if a:                                                   # el aprendizaje se mide desde que existe; las filas anteriores no lo llevan (no se inventa)
        m = a.get("medios") or {}
        r.update({"medios_hist": m.get("con_historial"), "consolidados": (m.get("etapas") or {}).get("Consolidada"), "hechos_cerrados": a.get("hechos_cerrados")})
    if reconstruido:
        r["reconstruido"] = True
    return r


def unir_historial(historial, nueva):
    """Una fila por día: la del día en curso reemplaza a la anterior del mismo día; se conservan los últimos MAX_DIAS."""
    H = [f for f in (historial or []) if isinstance(f, dict) and f.get("dia") and f.get("dia") != nueva["dia"]]
    H.append(nueva)
    H.sort(key=lambda f: f["dia"])
    return H[-MAX_DIAS:]


def actualizar(docs, ahora_ms=None):
    ahora_ms = int(ahora_ms or time.time() * 1000)
    raw = leer(docs)
    if not any(raw.values()):
        return "sin archivos de origen: no se escribe nada"
    actual = instantanea(raw, ahora_ms)
    ruta = os.path.join(docs, "ecosistema.json")
    previo = _j(ruta, {}) or {}
    historial = unir_historial(previo.get("historial"), fila(actual, dia_bolivia(ahora_ms)))
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"generado": ahora_ms, "version": VERSION, "actual": actual, "historial": historial, "nota_historial": NOTA_HISTORIAL},
                  f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, ruta)
    p = (actual["captacion"] or {}).get("portales") or {}
    a = actual.get("aprendizaje") or {}
    ap = ("; aprendizaje: %s medios con historial (%s consolidados)" % ((a.get("medios") or {}).get("con_historial", "s/d"), ((a.get("medios") or {}).get("etapas") or {}).get("Consolidada", "s/d"))) if a else ""
    return "%s portales (%s con lectura), %s hechos, %s eventos; historial de %d días%s" % (
        p.get("registrados", "s/d"), p.get("con_lectura", "s/d"), (actual["hechos"] or {}).get("total", "s/d"), actual["base"]["eventos"], len(historial), ap)


if __name__ == "__main__":
    import sys
    print(actualizar(sys.argv[1] if len(sys.argv) > 1 else "docs"))
