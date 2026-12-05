# -*- coding: utf-8 -*-
"""Límites departamentales y municipales que encajan exactamente (una sola topología).

Problema que resuelve: los departamentos y los municipios de geo.json vienen de capas distintas y se simplificaban por separado,
así que sus líneas se montaban una sobre otra (0,3–1 % de diferencia de área por departamento) y entre municipios quedaban rendijas.

Método (el de cualquier cartografía topológica):
  1. los municipios son la capa de referencia; se quitan solapes y se rellenan las rendijas con el vecino que más frontera comparte;
  2. todas las fronteras se parten en tramos que comparten nodos (cada frontera compartida existe UNA sola vez);
  3. cada tramo se simplifica una vez, así los dos lados de una frontera siguen siendo idénticos;
  4. los polígonos se reconstruyen desde los tramos: municipios, y los departamentos como unión de sus municipios.
Resultado: la línea departamental es exactamente una línea municipal; no hay rendijas ni montajes.
"""
import json
from shapely.geometry import shape, mapping, Polygon, MultiPolygon, LineString
from shapely.ops import unary_union, polygonize, linemerge
from shapely import STRtree
import shapely


def _poligonal(x):
    if x is None or x.is_empty:
        return Polygon()
    if x.geom_type in ("Polygon", "MultiPolygon"):
        return x
    ps = [p for p in getattr(x, "geoms", []) if p.geom_type in ("Polygon", "MultiPolygon")]
    return unary_union(ps) if ps else Polygon()


def _partes(x):
    return list(x.geoms) if x.geom_type == "MultiPolygon" else ([] if x.is_empty else [x])


def limpiar(polis, eps=0.012, max_hueco=0.03):
    """Quita solapes y rellena rendijas entre polígonos (lista de geometrías); devuelve la lista limpia, en el mismo orden."""
    P = [_poligonal(shapely.make_valid(p)) for p in polis]
    Q = [None] * len(P)
    ocup = Polygon()
    for i in sorted(range(len(P)), key=lambda i: -P[i].area):       # el más grande conserva lo disputado
        Q[i] = _poligonal(P[i].difference(ocup)) if not ocup.is_empty else P[i]
        ocup = unary_union([ocup, Q[i]])
    cierre = ocup.buffer(eps, join_style=2).buffer(-eps, join_style=2)
    huecos = _partes(_poligonal(cierre.difference(ocup)))
    arbol = STRtree(Q)
    for pz in huecos:
        if pz.area > max_hueco:
            continue
        mejor, lmax = None, 0.0
        borde = pz.boundary.buffer(1e-4)
        for j in arbol.query(pz.buffer(1e-4)):
            l = borde.intersection(Q[j].boundary).length
            if l > lmax:
                mejor, lmax = j, l
        if mejor is not None:
            Q[mejor] = _poligonal(unary_union([Q[mejor], pz]))
    return Q


def simplificar_topologico(polis, tol):
    """Simplifica una cobertura de polígonos sin romper las fronteras compartidas. Devuelve una lista alineada con la entrada."""
    lineas = unary_union([p.boundary for p in polis])               # nodos en todos los cruces; cada tramo compartido, una vez
    tramos = list(lineas.geoms) if hasattr(lineas, "geoms") else [lineas]
    simp = []
    for t in tramos:
        s = t.simplify(tol, preserve_topology=True)
        if s.length > 0:
            simp.append(s)
    caras = list(polygonize(unary_union(simp)))
    arbol = STRtree(polis)
    out = [[] for _ in polis]
    for c in caras:
        pt = c.representative_point()
        for j in arbol.query(pt):
            if polis[j].contains(pt):
                out[j].append(c)
                break
        else:                                                       # cara sin dueño: se une al vecino con el que más borde comparte
            cand = [(c.boundary.intersection(polis[j].boundary).length, j) for j in arbol.query(c.buffer(1e-3))]
            if cand and max(cand)[0] > 0:
                out[max(cand)[1]].append(c)
    res = []
    for i, cs in enumerate(out):
        g = _poligonal(unary_union(cs)) if cs else polis[i].simplify(tol, preserve_topology=True)
        res.append(g)
    return res


def construir(geo, tol=0.012, dec=4):
    """geo = {'dep': [...], 'mun': [...]} con '_s' (shapely). Devuelve (feat_dep, feat_mun) como listas de Feature GeoJSON coherentes."""
    mun = geo["mun"]
    Q = limpiar([m["_s"] for m in mun])
    S = [_poligonal(shapely.set_precision(s, 10.0 ** -dec)) for s in simplificar_topologico(Q, tol)]   # misma malla para todos: las fronteras siguen idénticas

    def redondear(o):
        if isinstance(o, (list, tuple)):
            return [redondear(x) for x in o]
        return round(o, dec) if isinstance(o, float) else o

    def feat(g, props):
        m = json.loads(json.dumps(mapping(g), separators=(",", ":")))
        m["coordinates"] = redondear(m["coordinates"])
        return {"type": "Feature", "properties": props, "geometry": m}

    fm = [feat(S[i], {"n": m["n"], "d": m["d"]}) for i, m in enumerate(mun)]
    fd = []
    for d in geo["dep"]:
        g = unary_union([S[i] for i, m in enumerate(mun) if m["d"] == d["n"]])
        g = _poligonal(g)
        if g.geom_type == "MultiPolygon":                           # sin islas diminutas por redondeo
            ps = sorted(g.geoms, key=lambda p: -p.area)
            g = MultiPolygon([p for p in ps if p.area > 1e-4]) if len(ps) > 1 else ps[0]
        fd.append(feat(g, {"n": d["n"]}))
    return fd, fm


def contorno_pais(feat_dep, dec=4, min_area=0.5):
    """Línea del contorno del país (solo anillos exteriores) = unión de los departamentos, de la MISMA topología que los demás límites.
    Se dibuja una sola vez: antes la frontera salía además del mapa base (OpenStreetMap, otra generalización) y las dos líneas se montaban.
    Solo el cuerpo del país (los fragmentos sueltos del interior, p. ej. en los salares, no son frontera)."""
    g = _poligonal(unary_union([shape(f["geometry"]) for f in feat_dep]))
    lineas = []
    for pz in _partes(g):
        if pz.area >= min_area:
            lineas.append([[round(x, dec), round(y, dec)] for x, y in pz.exterior.coords])
    geom = {"type": "LineString", "coordinates": lineas[0]} if len(lineas) == 1 else {"type": "MultiLineString", "coordinates": lineas}
    return {"type": "Feature", "properties": {"n": "Bolivia"}, "geometry": geom}


def anillos_dep(feat_dep):
    """Formato liviano para las fichas (geo_dep.json): [{n, r: [anillo, ...]}] con los anillos exteriores."""
    out = []
    for f in feat_dep:
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        out.append({"n": f["properties"]["n"], "r": [p[0] for p in polys]})
    return out
