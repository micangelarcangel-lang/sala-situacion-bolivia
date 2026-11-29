#!/usr/bin/env python3
"""Ubica cada derrumbe / deslizamiento / mazamorra de prensa SOBRE la vía de OpenStreetMap (Overpass) y guarda el resultado en
docs/derrumbes_via.json, que lee el módulo Geológica.

Qué hace y qué NO hace (se dice también en la interfaz):
  * La coordenada de estos hechos sale de la nota de prensa: casi siempre es el centro del municipio nombrado en el titular, no el punto del evento.
  * Solo se ajusta a una vía cuando el texto habla de una vía (carretera, ruta, camino, tramo, ABC, SEDCAM…). Un derrumbe en un barrio, en una obra
    o en un canal NO se fuerza a una carretera.
  * Con mención de ruta (número de ruta o «Chulumani–La Asunta») se elige la vía de OpenStreetMap que coincide con el texto (precisión «texto»).
    Sin coincidencia solo se acepta la vía importante más cercana si está a ≤ UMBRAL_CERCANA_M (precisión «cercana»). Si no, queda sin vía.
  * Es una ESTIMACIÓN de dónde dibujar el símbolo; siempre se guarda cuánto se movió el punto (dist_ajuste_m). El kilómetro exacto casi nunca se conoce.
  * El tipo de camino es el de OpenStreetMap (trunk, primary…); no es la clasificación oficial de la ABC.

Se ejecuta en GitHub Actions (con red). Si Overpass falla se conserva lo ya resuelto y se anota el error; nunca rompe el resto del motor."""
import datetime
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

UA = "sala-situacion-bolivia/1.0 (vigilancia abierta; derrumbes_via.py)"
ESPEJOS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
CLASES = ("motorway", "trunk", "primary", "secondary", "tertiary")
TIPO_ES = {"motorway": "Autopista", "trunk": "Troncal (red fundamental)", "primary": "Primaria", "secondary": "Secundaria", "tertiary": "Terciaria",
           "unclassified": "Camino local", "track": "Camino vecinal"}
PESO = {"motorway": 5.0, "trunk": 5.0, "primary": 4.0, "secondary": 3.0, "tertiary": 2.0, "unclassified": 1.0, "track": 0.2}
UMBRAL_CERCANA_M = 6000        # sin coincidencia de texto: solo se acepta una vía así de cerca del punto
RADIO_MUNICIPIO_M = 15000      # el punto es el centro del municipio nombrado: se buscan vías en este radio
RADIO_PRECISO_M = 3000         # coordenada que no viene de un municipio
CONSERVAR_DIAS = 90

RX_DERR = re.compile(r"derrumb|deslizam|mazamorra|desprendimiento|socav|hundimiento", re.I)
RX_SISMO = re.compile(r"sismo|terremoto|tembl", re.I)
RX_VIA = re.compile(r"carretera|\bruta\b|\bv[ií]a\b|\bvias\b|camino|tramo|transitabilidad|transitable|\bABC\b|SEDCAM|SEDCAR|tr[aá]nsito|circulaci[oó]n|"
                    r"paso (?:vehicular|restringido|cerrado)|veh[ií]culos? var|corta el paso|bloquea|peaje|\bkm\b|kil[oó]metro|salidas? hacia|pavimento|asfalto", re.I)
NOMBRE = r"[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ'’.]+"
PIEZA = r"(?:\s+(?:de|del|la|las|los|el)\s+" + NOMBRE + r"|\s+" + NOMBRE + r")"
LUGAR = NOMBRE + PIEZA + r"{0,2}"
RX_CORREDOR = re.compile(r"(" + LUGAR + r")\s*[–—\-]\s*(" + LUGAR + r")")
RX_HACIA = re.compile(r"(?:hacia|rumbo a|ruta (?:a|al)|carretera (?:a|al)|v[ií]a (?:a|al))\s+(?:los |las |el |la )?(" + LUGAR + r")")
RX_RUTA = [re.compile(p, re.I) for p in (r"\bruta\s+(?:nacional\s+)?(?:n[°º.]?\s*)?(\d{1,3})\b", r"\bRN\s*-?\s*(\d{1,3})\b", r"\bcarretera\s+(?:nacional\s+)?n[°º.]?\s*(\d{1,3})\b")]
RX_KM = re.compile(r"(?:\bkm\b\.?|kil[oó]metro)\s*(\d{1,4}(?:[.,]\d+)?)", re.I)
RX_NUEVA = re.compile(r"carretera nueva|camino nuevo|ruta nueva|v[ií]a nueva", re.I)
NO_LUGAR = {"abc", "sedcam", "sedcar", "bolivia", "ruta", "oriente", "occidente", "norte", "sur", "este", "oeste", "la", "el", "los", "las"}


def norm(s):
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s.lower())).strip()


# ------------------------------------------------------------------ geometría (funciones puras)
def _xy(lat0, lat, lon, lon0):
    """Metros (x este, y norte) de (lat, lon) respecto de (lat0, lon0): plano local, suficiente para decenas de km."""
    k = 111320.0
    return (lon - lon0) * k * math.cos(math.radians(lat0)), (lat - lat0) * k


def proyecta_segmento(lat, lon, a, b):
    """Punto más cercano de (lat, lon) al segmento a-b (cada extremo = (lat, lon)). Devuelve (lat_p, lon_p, dist_m)."""
    ax, ay = _xy(lat, a[0], a[1], lon)
    bx, by = _xy(lat, b[0], b[1], lon)
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / l2))
    px, py = ax + t * dx, ay + t * dy
    return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), math.hypot(px, py)


def proyecta_via(lat, lon, geom):
    """Punto más cercano de (lat, lon) a una polilínea [(lat, lon), …]. Devuelve (lat_p, lon_p, dist_m) o None."""
    best = None
    for i in range(len(geom) - 1):
        r = proyecta_segmento(lat, lon, geom[i], geom[i + 1])
        if best is None or r[2] < best[2]:
            best = r
    if best is None and geom:
        d = math.hypot(*_xy(lat, geom[0][0], geom[0][1], lon))
        best = (geom[0][0], geom[0][1], d)
    return best


def tramo_via(lat, lon, geom, medio_km=2.5):
    """Trozo de la vía (≈ medio_km a cada lado del punto proyectado) como [[lon, lat], …]: es el tramo que se dibuja coloreado por tipo de camino.
    No es el tramo afectado real (la nota casi nunca lo dice): es una guía visual de la vía sobre la que se ubicó el símbolo."""
    if not geom:
        return []
    if len(geom) == 1:
        return [[round(geom[0][1], 5), round(geom[0][0], 5)]]
    mejor, k, lp, lq = None, 0, None, None
    for i in range(len(geom) - 1):
        r = proyecta_segmento(lat, lon, geom[i], geom[i + 1])
        if mejor is None or r[2] < mejor:
            mejor, k, lp, lq = r[2], i, r[0], r[1]
    def d(a, b):
        return math.hypot(*_xy(a[0], b[0], b[1], a[1]))
    lim = medio_km * 1000.0
    ade = [(lp, lq)]
    acu, prev, j = 0.0, (lp, lq), k + 1
    while j < len(geom) and acu < lim:
        paso = d(prev, geom[j])
        if acu + paso > lim and paso > 0:
            t = (lim - acu) / paso
            ade.append((prev[0] + (geom[j][0] - prev[0]) * t, prev[1] + (geom[j][1] - prev[1]) * t)); acu = lim; break
        ade.append(geom[j]); acu += paso; prev = geom[j]; j += 1
    atr = []
    acu, prev, j = 0.0, (lp, lq), k
    while j >= 0 and acu < lim:
        paso = d(prev, geom[j])
        if acu + paso > lim and paso > 0:
            t = (lim - acu) / paso
            atr.append((prev[0] + (geom[j][0] - prev[0]) * t, prev[1] + (geom[j][1] - prev[1]) * t)); acu = lim; break
        atr.append(geom[j]); acu += paso; prev = geom[j]; j -= 1
    pts = list(reversed(atr)) + ade
    return [[round(q[1], 5), round(q[0], 5)] for q in pts]


# ------------------------------------------------------------------ pistas del texto
def pistas(texto):
    """Qué dice el texto de la vía: ¿habla de una vía?, números de ruta, lugares que la nombran, kilómetro."""
    t = texto or ""
    refs = set()
    for rx in RX_RUTA:
        refs.update(m.group(1) for m in rx.finditer(t))
    lugares = []

    def anota(n):
        n = norm(n)
        if n and n not in NO_LUGAR and len(n) > 2 and n not in lugares:
            lugares.append(n)
    for m in RX_CORREDOR.finditer(t):
        anota(m.group(1)); anota(m.group(2))
    for m in RX_HACIA.finditer(t):
        anota(m.group(1))
    km = RX_KM.search(t)
    return {"contexto_via": bool(RX_VIA.search(t)), "refs": sorted(refs), "lugares": lugares, "km": float(km.group(1).replace(",", ".")) if km else None,
            "nueva": bool(RX_NUEVA.search(t))}


def coincidencia(tags, p):
    """(coincide_ruta, n_lugares, coincide_nueva) entre las etiquetas de una vía de OSM y las pistas del texto."""
    tags = tags or {}
    blob = norm(" ".join(str(tags.get(k, "")) for k in ("name", "name:es", "alt_name", "official_name", "old_name", "destination", "int_name")))
    digs = set(re.findall(r"\d+", str(tags.get("ref", "")) + " " + str(tags.get("name", ""))))
    ruta = bool(digs & set(p.get("refs") or []))
    nl = sum(1 for l in (p.get("lugares") or []) if re.search(r"\b" + re.escape(l) + r"\b", blob))
    nueva = bool(p.get("nueva") and re.search(r"\bnuev[ao]\b", blob))
    return ruta, nl, nueva


def puntaje(clase, dist_m, ruta, nl, nueva):
    return PESO.get(clase, 0.5) * 2 + (10 if ruta else 0) + 6 * nl + (3 if nueva else 0) - dist_m / 1000.0 * 1.5


def elige_via(vias, lat, lon, p):
    """vias = [{"id", "tags", "geom": [(lat, lon), …]}]. Devuelve el ajuste elegido o None.
    precision «texto»: coincide el número de ruta o algún lugar del texto; «cercana»: solo distancia/clase y ≤ UMBRAL_CERCANA_M."""
    cand = []
    for v in vias:
        tags = v.get("tags") or {}
        clase = tags.get("highway")
        if clase not in PESO or not v.get("geom"):
            continue
        pr = proyecta_via(lat, lon, v["geom"])
        if not pr:
            continue
        ruta, nl, nueva = coincidencia(tags, p)
        cand.append({"v": v, "clase": clase, "pr": pr, "txt": ruta or nl > 0, "s": puntaje(clase, pr[2], ruta, nl, nueva)})
    if not cand:
        return None
    con_texto = [c for c in cand if c["txt"]]
    if con_texto:
        c = max(con_texto, key=lambda x: x["s"]); prec = "texto"
    else:
        cerca = [c for c in cand if c["pr"][2] <= UMBRAL_CERCANA_M and c["clase"] in CLASES]
        if not cerca:
            return None
        c = max(cerca, key=lambda x: x["s"]); prec = "cercana"
    tags = c["v"].get("tags") or {}
    return {"lat": round(c["pr"][0], 5), "lon": round(c["pr"][1], 5), "dist_ajuste_m": int(round(c["pr"][2])), "precision": prec,
            "tramo": tramo_via(c["pr"][0], c["pr"][1], c["v"]["geom"]),
            "via": {"nombre": tags.get("name") or tags.get("name:es") or "", "ref": tags.get("ref") or "", "clase": c["clase"], "tipo_es": TIPO_ES.get(c["clase"], c["clase"]),
                    "osm": "way/%s" % c["v"].get("id", "")}}


# ------------------------------------------------------------------ Overpass
def consulta_overpass(q, espejos=None, reintentos=2, espera=6.0, abre=None):
    """POST a Overpass; prueba cada espejo con reintentos. Lanza RuntimeError si todos fallan."""
    espejos = espejos or ESPEJOS
    abre = abre or (lambda rq, t: urllib.request.urlopen(rq, timeout=t))
    err = ""
    for url in espejos:
        for i in range(reintentos):
            try:
                rq = urllib.request.Request(url, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": UA}, method="POST")
                with abre(rq, 120) as r:
                    return json.loads(r.read().decode("utf-8"))
            except Exception as e:
                err = "%s %s: %s" % (url.split("/")[2], type(e).__name__, str(e)[:80])
                time.sleep(espera * (i + 1))
    raise RuntimeError(err)


def consulta_vias(lat, lon, radio_m):
    q = '[out:json][timeout:90];way["highway"~"^(%s)$"](around:%d,%.5f,%.5f);out geom tags;' % ("|".join(CLASES), radio_m, lat, lon)
    return consulta_overpass(q)


def vias_de(j):
    out = []
    for e in (j or {}).get("elements", []):
        if e.get("type") == "way" and e.get("geometry"):
            out.append({"id": e.get("id"), "tags": e.get("tags") or {}, "geom": [(g["lat"], g["lon"]) for g in e["geometry"]]})
    return out


# ------------------------------------------------------------------ eventos
def es_derrumbe(e):
    """Mismo criterio que el módulo Geológica: prensa geológica que no es sismo y habla de derrumbe/deslizamiento/mazamorra."""
    if e.get("origen") != "prensa" or e.get("categoria") != "geológica":
        return False
    t = e.get("titulo") or ""
    return bool(RX_DERR.search(t)) and not RX_SISMO.search(t) and e.get("lat") is not None and e.get("lon") is not None


def texto_evento(e):
    return " ".join(str(e.get(k) or "") for k in ("titulo", "detalle", "lugar"))


def resuelve(e, consulta=None, hoy=None):
    """Item de derrumbes_via.json para un evento. consulta(lat, lon, radio) -> JSON de Overpass (inyectable en pruebas)."""
    consulta = consulta or consulta_vias
    hoy = hoy or datetime.date.today().isoformat()
    lat, lon = e["lat"], e["lon"]
    base = {"lat0": round(lat, 5), "lon0": round(lon, 5), "resuelto": hoy}
    metodo = (e.get("metodo") or "").lower()
    p = pistas(texto_evento(e))
    if "departamento" in metodo:
        return dict(base, precision="sin_via", motivo="el texto solo nombra el departamento")
    if not p["contexto_via"]:
        return dict(base, precision="sin_via", motivo="la nota no habla de una carretera o camino")
    radio = RADIO_MUNICIPIO_M if "municipio" in metodo else RADIO_PRECISO_M
    vias = vias_de(consulta(lat, lon, radio))
    r = elige_via(vias, lat, lon, p)
    if not r:
        return dict(base, precision="sin_via", motivo="no hay una vía de OpenStreetMap que coincida o esté cerca (%d vías en %d km)" % (len(vias), radio // 1000))
    r.update(base)
    if p["km"] is not None:
        r["km_texto"] = p["km"]
    if p["refs"]:
        r["ruta_texto"] = p["refs"]
    return r


def _reintentar(it, hoy):
    if it.get("precision") == "error":
        return True
    if it.get("precision") == "sin_via" and str(it.get("motivo", "")).startswith("no hay una vía"):
        try:
            return (datetime.date.fromisoformat(hoy) - datetime.date.fromisoformat(it.get("resuelto", hoy))).days >= 7
        except Exception:
            return True
    return False


def actualiza(docs, max_nuevos=40, pausa=3.0, consulta=None, hoy=None):
    ruta = os.path.join(docs, "derrumbes_via.json")
    hoy = hoy or datetime.date.today().isoformat()
    previo = {}
    try:
        previo = json.load(open(ruta, encoding="utf-8")).get("items", {})
    except Exception:
        pass
    eventos = json.load(open(os.path.join(docs, "eventos_unificados.json"), encoding="utf-8")).get("eventos", [])
    items = dict(previo)
    cand = [e for e in eventos if es_derrumbe(e)]
    st = {"candidatos": len(cand), "consultados": 0, "ajustados": 0, "sin_via": 0, "errores": 0, "ultimo_error": ""}
    for e in cand:
        it = items.get(e["id"])
        moved = it and (abs(it.get("lat0", 0) - e["lat"]) > 1e-4 or abs(it.get("lon0", 0) - e["lon"]) > 1e-4)
        if it and not moved and not _reintentar(it, hoy):
            continue
        if st["consultados"] >= max_nuevos:
            break
        try:
            nuevo = resuelve(e, consulta, hoy)
        except Exception as ex:     # Overpass caído: se conserva lo previo de este evento y se sigue (sin romper el motor)
            st["errores"] += 1; st["ultimo_error"] = (type(ex).__name__ + ": " + str(ex))[:160]
            if st["errores"] >= 3:
                break               # varios fallos seguidos: no se insiste en esta ejecución
            continue
        st["consultados"] += 1
        items[e["id"]] = nuevo
        if pausa:
            time.sleep(pausa)
    limite = (datetime.date.fromisoformat(hoy) - datetime.timedelta(days=CONSERVAR_DIAS)).isoformat()
    vivos = {e["id"] for e in cand}
    items = {k: v for k, v in items.items() if k in vivos or v.get("resuelto", hoy) >= limite}
    st["ajustados"] = sum(1 for v in items.values() if v.get("precision") in ("texto", "cercana"))
    st["sin_via"] = sum(1 for v in items.values() if v.get("precision") == "sin_via")
    out = {"actualizado": datetime.datetime.utcnow().isoformat() + "Z",
           "fuente": "OpenStreetMap (Overpass API): vías highway = motorway, trunk, primary, secondary, tertiary",
           "aviso": "Estimación: la nota de prensa casi nunca da el punto exacto. Si hay mención de ruta se usa la vía que coincide con el texto; si no, la vía importante más cercana a ≤ %d km; si tampoco, no se asigna vía. Tipo de camino según OpenStreetMap, no la clasificación oficial de la ABC." % (UMBRAL_CERCANA_M // 1000),
           "estado": st, "items": items}
    tmp = ruta + ".tmp"
    json.dump(out, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, ruta)
    return "%d derrumbes candidatos, %d consultados, %d ajustados a una vía, %d sin vía, %d errores de Overpass%s" % (
        st["candidatos"], st["consultados"], st["ajustados"], st["sin_via"], st["errores"], (" (" + st["ultimo_error"] + ")") if st["ultimo_error"] else "")


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "docs"
    print(actualiza(d))
