# -*- coding: utf-8 -*-
"""Sismos oficiales del Observatorio San Calixto (tabla pública 'última semana').
Fuente: https://osc.org.bo/index.php/es/27-sismicidad/51-boletin-sismico
Guarda docs/sismos_oficiales.json (últimos 400 eventos acumulados) y docs/datos/sismos_historico.csv.
Avisa a Slack una vez por sismo según criterio técnico documentado (ver criterio_slack).

La tabla de la página cambió de formato (diciembre de 2026) y el lector entiende los dos:
  · actual: una fila <tr data-href="…ID=n"> con siete celdas (fecha, hora local, latitud, longitud, profundidad, magnitud y «Provincia, Departamento»),
    coordenadas con 2 decimales y un enlace propio por sismo;
  · anterior: texto corrido «dd/mm/aaaa hh:mm:ss lat lon prof mag Prov. X, Y», coordenadas con 3 decimales.
Un sismo ya guardado no se duplica aunque la página lo escriba con otra precisión, y no se avisa por Slack un sismo de más de 48 horas
(tras una caída de la fuente llegaría tarde y confundiría)."""
import re, os, ssl, csv, json, time, datetime, urllib.request
from html import unescape

URL = "https://osc.org.bo/index.php/es/27-sismicidad/51-boletin-sismico"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
# Criterio técnico (fuentes):
#  - USGS (clases por magnitud): 4.0-5.9 "moderada, posible daño en construcciones vulnerables"; 6.0-7.9 "severa".
#  - Observatorio San Calixto (OSC, boletín junio 2026): un sismo de más de 100 km de profundidad "es poco probable que sea sentido y cause daños en superficie".
# Regla: Slack si M >= 4.0 y profundidad <= 100 km (probablemente sentido), o si M >= 6.0 a cualquier profundidad.
MAG_SENTIDO, PROF_SENTIDO, MAG_SEVERO = 4.0, 100.0, 6.0
HORAS_AVISO = 48     # más antiguo que esto se guarda, pero no se avisa
TOL_GRADOS = 0.011   # mismo segundo y a menos de esto en latitud y longitud = el mismo sismo (la página pasó de 3 a 2 decimales)


def criterio_slack(e):
    if e["mag"] >= MAG_SEVERO:
        return True, "magnitud >= 6.0 (clase severa, USGS)"
    if e["mag"] >= MAG_SENTIDO and e["prof_km"] <= PROF_SENTIDO:
        return True, "magnitud >= 4.0 y profundidad <= 100 km: probablemente sentido (USGS / OSC)"
    return False, ""


RX = re.compile(r"(\d{2}/\d{2}/\d{4}) (\d{2}:\d{2}:\d{2}) (-?\d+\.\d+) (-?\d+\.\d+) (\d+\.?\d*) (\d+\.?\d*) (Prov\. [^\d|]+?)(?=\s+\d{2}/\d{2}/\d{4} \d{2}:|\s+\d+ \||\s*$)")
# formato actual: la fila empieza en <tr …> y trae siete celdas; a veces la fila no se cierra con </tr>, por eso no se exige.
# Una celda no puede cruzar otra etiqueta td/tr: así una fila corta o ajena no se «pega» con las filas de datos que siguen.
_CELDA = r"<td[^>]*>((?:(?!</?t[dr][\s>]).)*)</td>"
FILA = re.compile(r"<tr([^>]*)>\s*" + r"\s*".join([_CELDA] * 7), re.S | re.I)
_ENLACE = re.compile(r"""data-href\s*=\s*["']([^"']+)["']""", re.I)
_FECHA, _HORA, _NUM = re.compile(r"\d{2}/\d{2}/\d{4}"), re.compile(r"\d{2}:\d{2}:\d{2}"), re.compile(r"-?\d+(?:\.\d+)?")


def _ahora_utc():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _evento(f, h, la, lo, pr, mg, reg, url=""):
    d, m, a = f.split("/")
    reg = re.sub(r"^Prov\.\s*", "", reg.strip(" ,"))
    prov, _, dep = reg.partition(", ")
    e = {"id": f"{a}{m}{d}T{h.replace(':', '')}_{la}_{lo}", "fecha_local": f"{a}-{m}-{d} {h}", "lat": float(la), "lon": float(lo),
         "prof_km": float(pr), "mag": float(mg), "provincia": prov, "departamento": dep, "fuente": "Observatorio San Calixto"}
    e["probable_sentido"] = e["prof_km"] <= PROF_SENTIDO and e["mag"] >= MAG_SENTIDO
    if url:
        e["url"] = url
    return e


def reciente(e, ahora=None, horas=HORAS_AVISO):
    """¿Ocurrió hace menos de «horas»? La hora de la tabla es la local de Bolivia (UTC−4, sin cambio de hora)."""
    ahora = ahora or _ahora_utc()
    t = datetime.datetime.strptime(e["fecha_local"], "%Y-%m-%d %H:%M:%S") + datetime.timedelta(hours=4)
    return ahora - t <= datetime.timedelta(hours=horas)


def _descargar():
    err = ""
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": UA}), timeout=60, context=ssl.create_default_context()) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:
            err = type(e).__name__ + ": " + str(e)[:80]
            time.sleep(4)
    raise RuntimeError(err)


def leer(html):
    """Sismos de la tabla: por filas (formato actual) y, si la página volviera al texto corrido, por el patrón anterior."""
    out, vistos = [], set()
    for g in FILA.finditer(html):
        c = [re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in g.groups()[1:]]
        if not (_FECHA.fullmatch(c[0]) and _HORA.fullmatch(c[1]) and all(_NUM.fullmatch(x) for x in c[2:6]) and c[6]):
            continue   # encabezado, filtros u otra tabla
        enlace = _ENLACE.search(g.group(1))
        url = unescape(enlace.group(1)).strip() if enlace else ""
        e = _evento(*c, url=url if url.lower().startswith("https://") else "")
        if e["id"] not in vistos:
            vistos.add(e["id"])
            out.append(e)
    if out:
        return out
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))
    return [_evento(*x) for x in RX.findall(t)]


def _mismo(a, b):
    return a["fecha_local"] == b["fecha_local"] and abs(a["lat"] - b["lat"]) <= TOL_GRADOS and abs(a["lon"] - b["lon"]) <= TOL_GRADOS


def fusionar(previo, leidos):
    """Suma lo leído a lo guardado sin repetir. Un sismo ya guardado conserva su identificador y sus coordenadas (más finas) y solo se
    actualizan los valores preliminares que el Observatorio revisa (magnitud, profundidad, lugar) y su enlace. Devuelve (todos, nuevos)."""
    todos = {e["id"]: e for e in previo}
    por_hora = {}
    for e in previo:
        por_hora.setdefault(e["fecha_local"], []).append(e)
    nuevos = []
    for e in leidos:
        ya = todos.get(e["id"]) or next((p for p in por_hora.get(e["fecha_local"], []) if _mismo(p, e)), None)
        if ya is None:
            todos[e["id"]] = e
            por_hora.setdefault(e["fecha_local"], []).append(e)
            nuevos.append(e)
            continue
        ya.update({k: e[k] for k in ("mag", "prof_km", "provincia", "departamento", "probable_sentido")})
        if e.get("url"):
            ya["url"] = e["url"]
    return list(todos.values()), nuevos


def actualizar(docs, avisar=None, ahora=None):
    ev = leer(_descargar())
    if not ev:
        raise RuntimeError("no se leyó ningún sismo (¿cambió la página?)")
    ruta = os.path.join(docs, "sismos_oficiales.json")
    previo = []
    if os.path.exists(ruta):
        try:
            with open(ruta, encoding="utf-8") as f:
                previo = json.load(f).get("sismos", [])
        except Exception:
            pass
    todos, nuevos = fusionar(previo, ev)
    todos = sorted(todos, key=lambda e: e["fecha_local"], reverse=True)[:400]
    primera = not previo
    n_slack = n_tarde = 0
    if avisar and not primera:  # la primera vez solo se toma la línea base
        for e in sorted(nuevos, key=lambda e: e["fecha_local"]):
            ok, razon = criterio_slack(e)
            if ok and not reciente(e, ahora):
                n_tarde += 1
            elif ok:
                avisar(f":earth_americas: *Sismo registrado — Observatorio San Calixto* M {e['mag']:.1f}\n{e['fecha_local']} (hora local) · {e['provincia']}, {e['departamento']}\n"
                       f"Profundidad {e['prof_km']:.0f} km · lat {e['lat']}, lon {e['lon']}\n_Fuente: osc.org.bo (valor preliminar). Criterio de aviso: {razon}._")
                n_slack += 1
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({"actualizado": _ahora_utc().isoformat() + "Z", "fuente": URL, "criterio_slack": "M>=4.0 y prof<=100 km, o M>=6.0", "sismos": todos},
                  f, ensure_ascii=False, indent=1)
    os.makedirs(os.path.join(docs, "datos"), exist_ok=True)
    with open(os.path.join(docs, "datos", "sismos_historico.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "fecha_local", "lat", "lon", "prof_km", "mag", "provincia", "departamento", "fuente"])
        for e in todos:
            w.writerow([e[k] for k in ("id", "fecha_local", "lat", "lon", "prof_km", "mag", "provincia", "departamento", "fuente")])
    return (f"{len(ev)} sismos leídos, {len(nuevos)} nuevos, {n_slack} a Slack" + (f", {n_tarde} sin aviso por tener más de {HORAS_AVISO} h" if n_tarde else "")
            + (" (línea base)" if primera else ""))
