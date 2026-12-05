# -*- coding: utf-8 -*-
"""El contorno del país sale de la unión de los departamentos y existe UNA sola vez: sin la línea interior compartida y sin fragmentos sueltos."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import geo_coherente

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _cuadro(x0, y0, x1, y1):
    return {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}}


def test_contorno_une_departamentos_y_no_dibuja_la_linea_compartida():
    f = geo_coherente.contorno_pais([_cuadro(0, 0, 2, 2), _cuadro(2, 0, 4, 2)], min_area=0.1)
    assert f["geometry"]["type"] == "LineString"
    xs = {p[0] for p in f["geometry"]["coordinates"]}
    # la frontera interior (x = 2) desaparece como arista: ningún tramo del contorno la recorre entera
    pts = f["geometry"]["coordinates"]
    interior = [(a, b) for a, b in zip(pts, pts[1:]) if a[0] == 2 and b[0] == 2]
    assert not interior
    assert min(xs) == 0 and max(xs) == 4
    assert pts[0] == pts[-1]


def test_contorno_descarta_fragmentos_diminutos():
    f = geo_coherente.contorno_pais([_cuadro(0, 0, 3, 3), _cuadro(10, 10, 10.05, 10.05)], min_area=0.5)
    assert f["geometry"]["type"] == "LineString"


def test_archivo_publicado_es_una_sola_linea_cerrada_dentro_de_bolivia():
    ruta = os.path.join(RAIZ, "docs", "geo_pais.geojson")
    assert os.path.exists(ruta)
    g = json.load(open(ruta, encoding="utf-8"))
    geom = g["features"][0]["geometry"]
    lineas = [geom["coordinates"]] if geom["type"] == "LineString" else geom["coordinates"]
    assert len(lineas) == 1                                  # una sola frontera, no dos trazos superpuestos
    pts = lineas[0]
    assert pts[0] == pts[-1] and len(pts) > 200
    assert all(-70.0 <= x <= -57.0 and -23.5 <= y <= -9.0 for x, y in pts)
