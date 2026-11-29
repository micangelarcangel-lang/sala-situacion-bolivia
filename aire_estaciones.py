#!/usr/bin/env python3
"""Mediciones REALES de calidad del aire (PM2,5 y PM10) de sensores y estaciones en Bolivia, para el módulo Climatológica.

Uso:  python aire_estaciones.py docs      ->  escribe docs/aire_estaciones.json

Por qué existe: el PM2,5 del modelo CAMS tiene una malla de ~40 km y no ve la contaminación urbana (una ciudad como Cochabamba sale «limpia»).
Este módulo añade lecturas puntuales de sensores y estaciones. Solo usa la biblioteca estándar y se ejecuta en GitHub Actions (con red).

Fuentes (cada una en su propio try/except; si una falla se anota el error y se conserva lo ya guardado de esa fuente si tiene ≤ 6 h):
  a) Sensor.Community (sin clave): sensores ciudadanos de bajo costo, sin calibrar. Se consulta un radio de 25 km alrededor de cada ciudad de CIUDADES.
     P1 = PM10, P2 = PM2,5. Se descartan lecturas de otro país, con valores no numéricos, negativos o > 1000 µg/m³, y con más de 3 h de antigüedad.
     Un lugar con varios sensores se resume con la mediana.
  b) OpenAQ v3 (solo si existe la variable de entorno OPENAQ_API_KEY): estaciones de monitoreo cargadas en OpenAQ. Última lectura de pm25 / pm10 (≤ 3 h).

Límites que la interfaz debe decir:
  * Son mediciones PUNTUALES de cada sensor/estación, no el promedio de la ciudad.
  * Los sensores de bajo costo sin calibrar pueden SOBRESTIMAR con humedad alta (no se aplica ninguna corrección).
  * «ciudad» es la ciudad de la lista más cercana al punto (≤ 35 km): es una asignación aproximada, no un límite administrativo.
  * Las lecturas son instantáneas (o de pocos minutos), no promedios de 24 h; comparar con la guía OMS de 24 h es solo orientativo.

Nunca lanza excepción hacia fuera y siempre termina con código 0: si algo falla se anota en «fuentes» y no se rompe el resto del motor."""
import datetime
import json
import math
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "sala-situacion-bolivia/1.0 (vigilancia abierta; aire_estaciones.py)"
ARCHIVO = "aire_estaciones.json"
UTC = datetime.timezone.utc

# (nombre, latitud, longitud) del centro de cada ciudad
CIUDADES = [
    ("La Paz", -16.50, -68.15), ("El Alto", -16.51, -68.19), ("Cochabamba", -17.39, -66.16),
    ("Santa Cruz de la Sierra", -17.78, -63.18), ("Sucre", -19.04, -65.26), ("Oruro", -17.97, -67.11),
    ("Potosí", -19.58, -65.75), ("Tarija", -21.53, -64.73), ("Trinidad", -14.83, -64.90),
    ("Cobija", -11.03, -68.77), ("Riberalta", -11.00, -66.06), ("Yacuiba", -22.02, -63.68),
    ("Montero", -17.34, -63.25), ("Quillacollo", -17.40, -66.28),
]
URL_SC = "https://data.sensor.community/airrohr/v1/filter/area={lat},{lon},25"
URL_OAQ_UBICACIONES = "https://api.openaq.org/v3/locations?iso=BO&limit=1000"
URL_OAQ_ULTIMO = "https://api.openaq.org/v3/locations/{id}/latest"

RADIO_CIUDAD_KM = 35          # una estación se asigna a la ciudad más cercana solo si está a ≤ 35 km
EDAD_MAX_H = 3                # lecturas con más de 3 h no se usan
CONSERVAR_H = 6               # ante un fallo de la fuente se conserva lo guardado si tiene ≤ 6 h
FUTURO_MAX_H = 1              # una hora de lectura adelantada más de 1 h respecto del reloj se considera errónea
PM_MAX = 1000.0               # por encima de esto el valor es absurdo (el SDS011 satura en ~1000 µg/m³)
MAX_OPENAQ = 120              # máximo de ubicaciones de OpenAQ por ejecución
PAUSA_SC = 1.0                # segundos entre ciudades
PAUSA_OAQ = 0.5               # segundos entre ubicaciones de OpenAQ
LIMITE_SC_S = 600             # tiempo máximo de la ronda de Sensor.Community (si se agota, las ciudades que faltan cuentan como fallidas)
LIMITE_OAQ_S = 360
# Rectángulo que contiene a Bolivia (se usa cuando una lectura no trae el país)
LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = -23.0, -9.3, -69.7, -57.4

AVISO = ("Son mediciones puntuales de sensores y estaciones, no un promedio de la ciudad; "
         "los sensores de bajo costo pueden sobrestimar con humedad alta.")
TIPO_SC = "sensor ciudadano de bajo costo (sin calibrar)"
TIPO_OAQ = "estación (OpenAQ)"
FUENTE_SC = "Sensor.Community"
FUENTE_OAQ = "OpenAQ"

# Cortes simples de PM2,5 (µg/m³) para pruebas y documentación. Solo el primero (15) es el nivel guía de 24 h de la OMS 2021;
# los demás son cortes operativos de la sala, NO cortes oficiales de la OMS. La interfaz hace su propia lectura.
CORTES_PM25 = ((15.0, "Dentro de la guía OMS"), (35.0, "Moderada"), (55.0, "Alta"), (150.0, "Muy alta"))
CATEGORIA_MAXIMA = "Peligrosa"


# ----------------------------------------------------------------------------- utilidades puras
def aqi_pm25(v):
    """Categoría de una concentración de PM2,5 (µg/m³): ≤15 «Dentro de la guía OMS», ≤35 «Moderada», ≤55 «Alta», ≤150 «Muy alta»,
    >150 «Peligrosa». Devuelve None si el valor no es un número válido (o es negativo)."""
    x = a_numero(v)
    if x is None or x < 0:
        return None
    for tope, nombre in CORTES_PM25:
        if x <= tope:
            return nombre
    return CATEGORIA_MAXIMA


def a_numero(x):
    """float finito o None (no acepta booleanos, 'NaN', 'inf' ni texto no numérico)."""
    if isinstance(x, bool):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def parsea_utc(s):
    """'YYYY-MM-DD HH:MM:SS' o ISO 8601 (con o sin Z) -> datetime con zona UTC; None si no se entiende. Sin zona se asume UTC."""
    if not isinstance(s, str):
        return None
    t = s.strip()
    if t.endswith(("Z", "z")):
        t = t[:-1] + "+00:00"
    try:
        d = datetime.datetime.fromisoformat(t)
    except ValueError:
        return None
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)


def iso_z(d):
    return d.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def mediana(xs):
    s = sorted(xs)
    n = len(s)
    if not n:
        return None
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def distancia_km(lat1, lon1, lat2, lon2):
    """Distancia en km sobre la esfera (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(a)))


def ciudad_mas_cercana(lat, lon, max_km=RADIO_CIUDAD_KM):
    """Nombre de la ciudad de CIUDADES más cercana, o None si la más cercana está a más de max_km."""
    mejor, dmin = None, None
    for nombre, la, lo in CIUDADES:
        d = distancia_km(lat, lon, la, lo)
        if dmin is None or d < dmin:
            mejor, dmin = nombre, d
    return mejor if dmin is not None and dmin <= max_km else None


def en_bolivia(lat, lon):
    return LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX


def edad_horas(hora, ahora):
    d = parsea_utc(hora)
    return None if d is None else (ahora - d).total_seconds() / 3600.0


def reciente(hora, ahora, max_h):
    """True si la hora es de hace ≤ max_h horas y no está adelantada más de FUTURO_MAX_H."""
    e = edad_horas(hora, ahora)
    return e is not None and -FUTURO_MAX_H <= e <= max_h


# ----------------------------------------------------------------------------- descarga (única función que toca la red; las pruebas la reemplazan)
def descarga_json(url, cabeceras=None, timeout=40, reintentos=2, espera=3.0, abre=None):
    """GET de una URL y respuesta JSON ya interpretada. Hasta 1 + `reintentos` intentos; reintenta ante fallos de red, 5xx, 429 y JSON truncado
    (no reintenta 4xx como 401/403/404). Si no se logra lanza RuntimeError con el motivo (nunca incluye cabeceras ni claves)."""
    if abre is None:
        ctx = ssl.create_default_context()
        abre = lambda rq, t: urllib.request.urlopen(rq, timeout=t, context=ctx)
    partes = urllib.parse.urlsplit(url)
    etiqueta = partes.netloc + partes.path
    cab = {"User-Agent": UA, "Accept": "application/json"}
    cab.update(cabeceras or {})
    motivo = "sin intentos"
    for intento in range(reintentos + 1):
        pausa = espera * (intento + 1)
        try:
            with abre(urllib.request.Request(url, headers=cab), timeout) as r:
                crudo = r.read(40_000_000)
            return json.loads(crudo.decode("utf-8"))
        except urllib.error.HTTPError as e:
            motivo = f"HTTP {e.code}"
            if e.code != 429 and e.code < 500:
                break
            if e.code == 429:
                try:
                    pausa = min(60.0, float(e.headers.get("Retry-After")))
                except (TypeError, ValueError, AttributeError):
                    pass
        except Exception as e:       # red, tiempo agotado, TLS, JSON truncado…
            motivo = f"{type(e).__name__}: {e}"
        if intento < reintentos:
            time.sleep(pausa)
    raise RuntimeError(f"{etiqueta}: {motivo}")


# ----------------------------------------------------------------------------- Sensor.Community
def lecturas_validas_sc(datos, ahora):
    """Lecturas crudas de Sensor.Community -> lecturas válidas con partículas. Descarta (ver docstring del módulo): país distinto de BO
    (si no hay país, fuera del rectángulo de Bolivia), coordenadas ilegibles, hora ilegible, > 3 h de antigüedad (o adelantada > 1 h),
    y toda lectura con un valor P1/P2 no numérico, negativo o > 1000. Las lecturas sin P1 ni P2 (temperatura, humedad…) se ignoran."""
    validas = []
    for d in datos or []:
        if not isinstance(d, dict):
            continue
        loc = d.get("location")
        if not isinstance(loc, dict) or loc.get("id") is None:
            continue
        pais = loc.get("country")
        lat, lon = a_numero(loc.get("latitude")), a_numero(loc.get("longitude"))
        if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        if isinstance(pais, str) and pais.strip():
            if pais.strip().upper() != "BO":
                continue
        elif not en_bolivia(lat, lon):
            continue
        if not reciente(d.get("timestamp"), ahora, EDAD_MAX_H):
            continue
        ts = parsea_utc(d.get("timestamp"))
        vals, malo = {}, False
        for sv in d.get("sensordatavalues") or []:
            if not isinstance(sv, dict) or sv.get("value_type") not in ("P1", "P2"):
                continue
            v = a_numero(sv.get("value"))
            if v is None or v < 0 or v > PM_MAX:
                malo = True
                break
            vals[sv["value_type"]] = v
        if malo or not vals:
            continue
        sensor = d.get("sensor") if isinstance(d.get("sensor"), dict) else {}
        tipo = sensor.get("sensor_type") if isinstance(sensor.get("sensor_type"), dict) else {}
        validas.append({"loc": str(loc["id"]), "sensor": str(sensor.get("id", d.get("id", ""))), "ts": ts, "lat": lat, "lon": lon,
                        "alt": a_numero(loc.get("altitude")), "pm25": vals.get("P2"), "pm10": vals.get("P1"),
                        "modelo": str(tipo.get("name") or "").strip()})
    return validas


def estaciones_sc(datos, ahora):
    """Agrupa por location.id (de cada sensor se usa su lectura más reciente; si un lugar tiene varios sensores, mediana) y arma las estaciones."""
    por_lugar = {}
    for lec in lecturas_validas_sc(datos, ahora):
        sensores = por_lugar.setdefault(lec["loc"], {})
        previa = sensores.get(lec["sensor"])
        if previa is None or lec["ts"] > previa["ts"]:
            sensores[lec["sensor"]] = lec
    salida = []
    for loc, sensores in por_lugar.items():
        lecs = list(sensores.values())
        ref = max(lecs, key=lambda x: x["ts"])
        pm25 = mediana([x["pm25"] for x in lecs if x["pm25"] is not None])
        pm10 = mediana([x["pm10"] for x in lecs if x["pm10"] is not None])
        modelos = sorted({x["modelo"] for x in lecs if x["modelo"]})
        salida.append({
            "id": f"sc:{loc}", "fuente": FUENTE_SC,
            "nombre": f"Sensor.Community {loc}" + (f" ({'/'.join(modelos)})" if modelos else ""),
            "ciudad": ciudad_mas_cercana(ref["lat"], ref["lon"]),
            "lat": round(ref["lat"], 5), "lon": round(ref["lon"], 5), "alt": ref["alt"],
            "pm25": None if pm25 is None else round(pm25, 1), "pm10": None if pm10 is None else round(pm10, 1),
            "hora": iso_z(max(x["ts"] for x in lecs)), "tipo": TIPO_SC})
    return salida


def lee_sensor_community(ahora, pausa=None, limite_s=None):
    """Devuelve (estaciones, error_parcial, es_perdida). Lanza RuntimeError si NINGUNA ciudad respondió (fallo total).
    es_perdida(estacion_guardada) indica si una estación guardada pertenecía a una ciudad que falló ahora (para conservarla)."""
    pausa = PAUSA_SC if pausa is None else pausa
    limite_s = LIMITE_SC_S if limite_s is None else limite_s
    t0 = time.monotonic()
    datos, fallidas, ok, ultimo = [], [], 0, ""
    for i, (nombre, lat, lon) in enumerate(CIUDADES):
        if time.monotonic() - t0 > limite_s:
            fallidas.extend(n for n, _, _ in CIUDADES[i:])
            ultimo = f"tiempo agotado ({int(limite_s)} s)"
            break
        if i:
            time.sleep(pausa)
        try:
            r = descarga_json(URL_SC.format(lat=lat, lon=lon))
            if not isinstance(r, list):
                raise ValueError("la respuesta no es una lista de lecturas")
            datos.extend(r)
            ok += 1
        except Exception as e:
            fallidas.append(nombre)
            ultimo = str(e)
    if ok == 0:
        raise RuntimeError(f"no respondió ninguna de las {len(CIUDADES)} ciudades; último error: {ultimo}")
    error = f"fallaron {len(fallidas)} de {len(CIUDADES)} ciudades ({', '.join(fallidas)}); último error: {ultimo}" if fallidas else ""
    perdidas = set(fallidas)
    return estaciones_sc(datos, ahora), error, lambda p: p.get("ciudad") in perdidas


# ----------------------------------------------------------------------------- OpenAQ v3
def _param(nombre):
    n = str(nombre or "").lower().replace(".", "").replace("_", "").replace(" ", "")
    return n if n in ("pm25", "pm10") else None


def ubicaciones_pm(respuesta, ahora):
    """Ubicaciones de OpenAQ con sensores de pm25/pm10 y coordenadas válidas -> lista de (ubicacion, {sensorId: 'pm25'|'pm10'}), por id.
    Si la ubicación informa su última lectura y es de hace más de 3 h, no se consulta (ahorra llamadas)."""
    locs = respuesta.get("results") if isinstance(respuesta, dict) else None
    if not isinstance(locs, list):
        raise ValueError("la respuesta de OpenAQ no trae «results»")
    cand = []
    for loc in locs:
        if not isinstance(loc, dict) or loc.get("id") is None:
            continue
        sensores = {}
        for s in loc.get("sensors") or []:
            if isinstance(s, dict) and s.get("id") is not None:
                p = _param((s.get("parameter") or {}).get("name") if isinstance(s.get("parameter"), dict) else None)
                if p:
                    sensores[str(s["id"])] = p
        if not sensores:
            continue
        co = loc.get("coordinates") if isinstance(loc.get("coordinates"), dict) else {}
        lat, lon = a_numero(co.get("latitude")), a_numero(co.get("longitude"))
        if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        ult = parsea_utc((loc.get("datetimeLast") or {}).get("utc") if isinstance(loc.get("datetimeLast"), dict) else None)
        if ult is not None and (ahora - ult).total_seconds() / 3600.0 > EDAD_MAX_H:
            continue
        cand.append((loc, sensores))
    cand.sort(key=lambda c: (str(c[0]["id"]).zfill(12)))
    return cand


def estacion_openaq(loc, sensores, ultimo, ahora):
    """Estación a partir de la respuesta de /locations/{id}/latest, o None si no hay ninguna lectura válida y reciente de pm25/pm10.
    Cada parámetro se toma por separado (valor numérico, 0–1000, ≤ 3 h); se relaciona sensorsId con el parámetro del sensor de la ubicación."""
    resultados = ultimo.get("results") if isinstance(ultimo, dict) else None
    if not isinstance(resultados, list):
        raise ValueError("la respuesta de OpenAQ no trae «results»")
    mejor = {}
    for r in resultados:
        if not isinstance(r, dict):
            continue
        p = sensores.get(str(r.get("sensorsId")))
        v = a_numero(r.get("value"))
        ts = parsea_utc((r.get("datetime") or {}).get("utc") if isinstance(r.get("datetime"), dict) else None)
        if p is None or v is None or v < 0 or v > PM_MAX or ts is None or not reciente(iso_z(ts), ahora, EDAD_MAX_H):
            continue
        if p not in mejor or ts > mejor[p][1]:
            mejor[p] = (v, ts)
    if not mejor:
        return None
    co = loc["coordinates"]
    lat, lon = float(co["latitude"]), float(co["longitude"])
    pm25, pm10 = mejor.get("pm25"), mejor.get("pm10")
    return {"id": f"oaq:{loc['id']}", "fuente": FUENTE_OAQ,
            "nombre": str(loc.get("name") or "").strip() or f"Estación OpenAQ {loc['id']}",
            "ciudad": ciudad_mas_cercana(lat, lon), "lat": round(lat, 5), "lon": round(lon, 5), "alt": None,
            "pm25": None if pm25 is None else round(pm25[0], 1), "pm10": None if pm10 is None else round(pm10[0], 1),
            "hora": iso_z(max(t for _, t in mejor.values())), "tipo": TIPO_OAQ}


def lee_openaq(clave, ahora, pausa=None, limite_s=None):
    """Devuelve (estaciones, error_parcial, es_perdida). Lanza excepción si falla la lista de ubicaciones o si fallan TODAS las consultas de lecturas."""
    pausa = PAUSA_OAQ if pausa is None else pausa
    limite_s = LIMITE_OAQ_S if limite_s is None else limite_s
    cab = {"X-API-Key": clave}
    cand = ubicaciones_pm(descarga_json(URL_OAQ_UBICACIONES, cab), ahora)[:MAX_OPENAQ]
    t0 = time.monotonic()
    estaciones, fallidas, ok, ultimo = [], [], 0, ""
    for i, (loc, sensores) in enumerate(cand):
        if time.monotonic() - t0 > limite_s:
            fallidas.extend(f"oaq:{l['id']}" for l, _ in cand[i:])
            ultimo = f"tiempo agotado ({int(limite_s)} s)"
            break
        time.sleep(pausa)
        try:
            est = estacion_openaq(loc, sensores, descarga_json(URL_OAQ_ULTIMO.format(id=loc["id"]), cab), ahora)
            ok += 1
            if est:
                estaciones.append(est)
        except Exception as e:
            fallidas.append(f"oaq:{loc['id']}")
            ultimo = str(e)
    if cand and ok == 0:
        raise RuntimeError(f"fallaron las {len(cand)} consultas de lecturas; último error: {ultimo}")
    error = f"fallaron {len(fallidas)} de {len(cand)} ubicaciones; último error: {ultimo}" if fallidas else ""
    perdidas = set(fallidas)
    return estaciones, error, lambda p: p.get("id") in perdidas


# ----------------------------------------------------------------------------- integración
def lee_previo(ruta):
    """Estaciones del archivo ya guardado ([] si no existe o está dañado)."""
    try:
        with open(ruta, encoding="utf-8") as f:
            est = json.load(f).get("estaciones")
        return [e for e in est if isinstance(e, dict) and e.get("id") and e.get("hora")] if isinstance(est, list) else []
    except Exception:
        return []


def corre_fuente(lector, fuente, previas, ahora):
    """Ejecuta una fuente de forma aislada. Devuelve (estaciones, {'estado','n','error'}). Nunca lanza.
    Fallo total -> estado «error» y se conservan las estaciones guardadas de esa fuente con ≤ 6 h.
    Fallo parcial -> estado «ok» con el error anotado y se conservan las guardadas de la parte que falló."""
    mias = [p for p in previas if p.get("fuente") == fuente and reciente(p.get("hora"), ahora, CONSERVAR_H)]
    try:
        estaciones, error, es_perdida = lector()
    except Exception as e:
        msg = str(e) or type(e).__name__
        if mias:
            msg += f" (se conservan {len(mias)} estaciones guardadas, de hace ≤ {CONSERVAR_H} h)"
        return mias, {"estado": "error", "n": len(mias), "error": msg}
    if error:
        nuevos = {e["id"] for e in estaciones}
        cons = [p for p in mias if es_perdida(p) and p["id"] not in nuevos]
        if cons:
            estaciones = estaciones + cons
            error += f" (se conservan {len(cons)} estaciones guardadas de lo que falló)"
    return estaciones, {"estado": "ok" if estaciones else "sin_datos", "n": len(estaciones), "error": error}


def ordena(estaciones):
    return sorted(estaciones, key=lambda e: (e.get("ciudad") is None, e.get("ciudad") or "", str(e.get("id"))))


def serializa(sal):
    """JSON legible y estable: una estación por línea (los cambios se ven bien en git)."""
    ests = sal.get("estaciones") or []
    cuerpo = "[\n" + ",\n".join("  " + json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in ests) + "\n ]" if ests else "[]"
    d = lambda x: json.dumps(x, ensure_ascii=False)
    return ("{\n"
            f' "actualizado": {d(sal.get("actualizado"))},\n'
            f' "fuentes": {d(sal.get("fuentes"))},\n'
            f' "estaciones": {cuerpo},\n'
            f' "aviso": {d(sal.get("aviso"))}\n'
            "}\n")


def actualiza(docs, ahora=None, clave=None):
    """Consulta las fuentes, arma el resultado y lo escribe en docs/aire_estaciones.json (reemplazo atómico). Devuelve el diccionario escrito."""
    ahora = ahora or datetime.datetime.now(UTC)
    if clave is None:
        clave = os.environ.get("OPENAQ_API_KEY", "")
    clave = (clave or "").strip()
    ruta = os.path.join(docs, ARCHIVO)
    previas = lee_previo(ruta)

    est_sc, f_sc = corre_fuente(lambda: lee_sensor_community(ahora), FUENTE_SC, previas, ahora)
    if clave:
        est_oaq, f_oaq = corre_fuente(lambda: lee_openaq(clave, ahora), FUENTE_OAQ, previas, ahora)
    else:
        est_oaq, f_oaq = [], {"estado": "sin_clave", "n": 0, "error": ""}

    sal = {"actualizado": iso_z(ahora), "fuentes": {"sensor_community": f_sc, "openaq": f_oaq},
           "estaciones": ordena(est_sc + est_oaq), "aviso": AVISO}
    os.makedirs(docs, exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(serializa(sal))
    os.replace(tmp, ruta)
    return sal


def main(argv=None):
    """Punto de entrada: nunca lanza excepción y siempre devuelve 0 (el motor y los workflows no deben romperse por la calidad del aire)."""
    try:
        argv = sys.argv[1:] if argv is None else argv
        sal = actualiza(argv[0] if argv else "docs")
        for k, f in sal["fuentes"].items():
            print(f"Aire · {k}: {f['estado']} ({f['n']} estaciones)" + (f" — {f['error']}" if f["error"] else ""))
        print(f"Aire · total: {len(sal['estaciones'])} estaciones")
    except Exception as e:
        print(f"Aire · error inesperado; no se modificó nada ({type(e).__name__}: {e})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
