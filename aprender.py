# -*- coding: utf-8 -*-
"""Aprendizaje continuo del clasificador.
1) Lee correcciones hechas por personas: incidencias de GitHub con título «Corrección de clasificación» (las genera el botón «¿Mal clasificado?» de la web).
2) Las guarda en datos_ml/correcciones.csv (pesan 40 veces más que una etiqueta automática) y cierra la incidencia.
3) Reentrena, mide la calidad con validación cruzada sobre los ejemplos revisados y guarda docs/ml_estado.json (con historial).
Sin GITHUB_TOKEN o sin red, solo reentrena y mide. Nada se inventa: la calidad que se muestra es la medida."""
import os, re, csv, json, time, urllib.request

REPO = os.environ.get("GITHUB_REPOSITORY", "micangelarcangel-lang/sala-situacion-bolivia")
AQUI = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(AQUI, "datos_ml", "correcciones.csv")
TIPOS = ["geológica", "meteorológica", "hidrológica", "climatológica", "biológica", "tecnológica", "antropogénica", "ninguno"]
ESTADOS = ["ocurrido", "alerta", "prevencion", "opinion"]


def _api(ruta, datos=None, metodo=None):
    h = {"Accept": "application/vnd.github+json", "User-Agent": "sala-situacion"}
    t = os.environ.get("GITHUB_TOKEN", "").strip()
    if t:
        h["Authorization"] = "Bearer " + t
    req = urllib.request.Request("https://api.github.com" + ruta, data=json.dumps(datos).encode() if datos is not None else None, headers=h, method=metodo)
    return json.loads(urllib.request.urlopen(req, timeout=30).read().decode() or "null")


def _campo(cuerpo, nombre):
    m = re.search(r"(?im)^[ \t]*" + nombre + r"[ \t]*:[ \t]*([^\r\n]+?)[ \t]*$", cuerpo or "")
    return m.group(1).strip() if m else ""


def _sin_acento(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def leer_incidencias():
    out = []
    try:
        for it in _api(f"/repos/{REPO}/issues?state=open&per_page=50") or []:
            if "pull_request" in it or not (it.get("title") or "").lower().startswith("corrección de clasificación") and not (it.get("title") or "").lower().startswith("correccion de clasificacion"):
                continue
            c = it.get("body") or ""
            tipo = _sin_acento(_campo(c, "tipo_correcto"))
            tipo = next((t for t in TIPOS if _sin_acento(t) == tipo), "")
            est = _sin_acento(_campo(c, "estado_correcto")); est = next((e for e in ESTADOS if e in est), "")
            titulo = _campo(c, "titulo")
            if titulo and (tipo or est):
                out.append({"n": it["number"], "id": _campo(c, "id"), "titulo": titulo, "tipo": tipo, "estado": est})
    except Exception as e:
        print("No se pudieron leer las incidencias:", type(e).__name__)
    return out


def guardar(filas):
    nuevo = not os.path.exists(CSV) or os.path.getsize(CSV) == 0
    previos = set()
    if not nuevo:
        previos = {(r["titulo"], r["tipo"], r["estado"]) for r in csv.DictReader(open(CSV, encoding="utf-8"))}
    n = 0
    with open(CSV, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["id", "titulo", "tipo", "estado", "origen", "fecha"])
        for r in filas:
            k = (r["titulo"], r["tipo"], r["estado"])
            if k in previos:
                continue
            w.writerow([r["id"], r["titulo"], r["tipo"], r["estado"], "persona", time.strftime("%Y-%m-%d")]); previos.add(k); n += 1
    return n


def cerrar(n):
    try:
        _api(f"/repos/{REPO}/issues/{n}/comments", {"body": "Gracias: la corrección se agregó a los ejemplos del modelo y se usará en el próximo entrenamiento."}, "POST")
        _api(f"/repos/{REPO}/issues/{n}", {"state": "closed"}, "PATCH")
    except Exception as e:
        print("No se pudo cerrar la incidencia", n, type(e).__name__)


def main(docs):
    import clasificador as C
    filas = leer_incidencias()
    n = guardar(filas) if filas else 0
    for f in filas:
        cerrar(f["n"])
    ev = json.load(open(os.path.join(docs, "eventos_unificados.json"), encoding="utf-8")).get("eventos", [])
    r = C.evaluar(ev)
    ruta = os.path.join(docs, "ml_estado.json")
    try:
        hist = json.load(open(ruta, encoding="utf-8")).get("historial", [])
    except Exception:
        hist = []
    ahora = int(time.time() * 1000)
    if r.get("tipo"):
        hist.append({"t": ahora, "n": r["n_revisados"], "tipo": r["tipo"]["exactitud"], "estado": r["estado"]["exactitud"]})
    r.update({"generado": ahora, "version": C.VERSION, "correcciones_nuevas": n, "historial": hist[-60:]})
    try:   # medición de la puerta de captación (palabras clave + modelo)
        import captacion
        pm = captacion.evaluar_puerta()
        if pm:
            pm["generado"] = ahora
            json.dump(pm, open(os.path.join(docs, "puerta_metricas.json"), "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass
    json.dump(r, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    return f"{len(filas)} corrección(es) leída(s), {n} nueva(s); ejemplos revisados {r.get('n_revisados')}; exactitud tipo {r.get('tipo', {}).get('exactitud')}, estado {r.get('estado', {}).get('exactitud')}"


if __name__ == "__main__":
    import sys
    print(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "docs")))
