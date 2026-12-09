#!/usr/bin/env python3
"""Relaciones geográficas fijas de cada departamento y municipio (derivadas de archivos del propio sistema; no usa red).

Produce docs/terr_hidro.json con, para cada territorio:
  rios    ríos con nombre que lo cruzan: [nombre, clase A/B/C, km dentro del territorio, km totales en Bolivia]
  lagos   lagos y salares que lo tocan: [nombre, tipo, km² del contorno de referencia dentro, % del contorno total]
  cuencas gran cuenca (% del área del territorio): [nombre, %]
  aport   cuencas aportantes a los puntos de caudal GloFAS que cubren ≥ 5 % del territorio: [punto, % del territorio]

Entradas: docs/geo_mun.geojson, docs/geo_dep.geojson (límites generalizados), docs/hidro_rios.json (OpenStreetMap, ODbL),
docs/hidro_lagos.json (Natural Earth + OSM), docs/hidro_cuencas.json (HydroBASINS, HydroSHEDS).
Los límites están generalizados y los ríos simplificados a ~300 m: las cifras son de orden de magnitud (no de catastro).
Uso: python terr_hidro.py        (volver a ejecutar si cambian los archivos de entrada)
"""
import json
import math
import os
import sys
import unicodedata
from datetime import datetime, timezone

from shapely.geometry import shape
from shapely.affinity import scale
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree

RAIZ = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(RAIZ, "docs")


def clave(n):
    """Nombre sin tildes ni mayúsculas, para unir variantes (Río/Rio, Lípez/Lipez)."""
    return "".join(c for c in unicodedata.normalize("NFD", n.lower()) if unicodedata.category(c) != "Mn").strip()


def cargar(nombre):
    with open(os.path.join(DOCS, nombre), encoding="utf-8") as f:
        return json.load(f)


def km_lineas(g):
    """Longitud en km de una geometría en grados (escala local por latitud media)."""
    if g.is_empty:
        return 0.0
    lat = g.centroid.y
    k = math.cos(math.radians(lat))
    return scale(g, 111.32 * k, 110.57, origin=(0, 0)).length


def km2(g):
    if g.is_empty:
        return 0.0
    lat = g.centroid.y
    k = math.cos(math.radians(lat))
    return scale(g, 111.32 * k, 110.57, origin=(0, 0)).area


def main():
    mun = cargar("geo_mun.geojson")["features"]
    dep = cargar("geo_dep.geojson")["features"]
    rios = cargar("hidro_rios.json")["features"]
    lagos = cargar("hidro_lagos.json")["features"]
    cuen = cargar("hidro_cuencas.json")["features"]

    R = [(shape(f["geometry"]), f["properties"]) for f in rios]
    Rg = [r[0] for r in R]
    arbolR = STRtree(Rg)
    Rtot = {p["n"]: p.get("km") for _, p in R}
    L = [(shape(f["geometry"]).buffer(0), f["properties"]) for f in lagos]
    Lkm2 = {p["n"]: km2(g) for g, p in L}
    grandes = {}
    for f in cuen:
        p = f["properties"]
        if p.get("t") == "grande":
            grandes.setdefault(p["n"], []).append(shape(f["geometry"]).buffer(0))
    grandes = {n: unary_union(v) for n, v in grandes.items()}
    aport = [(f["properties"]["p"], f["properties"]["n"], shape(f["geometry"]).buffer(0)) for f in cuen if f["properties"].get("t") == "aportante"]

    def perfil(geom):
        geom = geom.buffer(0)
        pg = prep(geom)
        a = km2(geom)
        out = {"km2": round(a)}
        # ríos
        acum = {}
        for i in arbolR.query(geom):
            g = Rg[int(i)]
            if not pg.intersects(g):
                continue
            k = km_lineas(g.intersection(geom))
            if k >= 3:
                p = R[int(i)][1]
                ck = clave(p["n"])
                tot = Rtot.get(p["n"]) or round(km_lineas(g))
                if ck in acum:      # variantes del mismo nombre (Río/Rio): se suman y se conserva la mejor clase
                    a0 = acum[ck]
                    a0[2] += round(k)
                    a0[3] = max(a0[3], tot)
                    a0[1] = min(a0[1], p.get("c", "C"))
                    if "í" in p["n"] and "í" not in a0[0]:
                        a0[0] = p["n"]
                else:
                    acum[ck] = [p["n"], p.get("c", "C"), round(k), tot]
        out["rios"] = sorted(acum.values(), key=lambda x: -x[2])[:14]
        out["rios_km"] = sum(x[2] for x in acum.values())
        # lagos y salares
        lg = []
        for g, p in L:
            if pg.intersects(g):
                dentro = km2(g.intersection(geom))
                if dentro >= 1:
                    lg.append([p["n"], p.get("t", "lago"), round(dentro, 1), round(100 * dentro / Lkm2[p["n"]]) if Lkm2.get(p["n"]) else None])
        out["lagos"] = sorted(lg, key=lambda x: -x[2])
        # grandes cuencas
        cu = []
        for n, g in grandes.items():
            if pg.intersects(g):
                v = km2(g.intersection(geom)) / a * 100 if a else 0
                if v >= 1:
                    cu.append([n, round(v)])
        out["cuencas"] = sorted(cu, key=lambda x: -x[1])
        # cuencas aportantes a los puntos de caudal
        ap = []
        for punto, n, g in aport:
            if pg.intersects(g):
                v = km2(g.intersection(geom)) / a * 100 if a else 0
                if v >= 5:
                    ap.append([punto, round(v)])
        out["aport"] = sorted(ap, key=lambda x: -x[1])
        return out

    res = {"meta": {
        "generado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fuente": "Derivado de hidro_rios.json (OpenStreetMap, ODbL), hidro_lagos.json (Natural Earth, dominio público; OSM), hidro_cuencas.json (HydroBASINS/HydroSHEDS) y los límites generalizados del sistema.",
        "metodo": "Intersección geométrica de cada río, lago y cuenca con el polígono del territorio. Km y km² con escala local por latitud. Ríos simplificados a ~300 m y límites generalizados: cifras de orden de magnitud. Solo ríos con nombre de ≥ 40 km dentro de Bolivia.",
        "campos": {"rios": "[nombre, clase, km dentro del territorio, km totales]", "lagos": "[nombre, tipo, km² dentro, % del contorno]", "cuencas": "[gran cuenca, % del territorio]", "aport": "[punto de caudal, % del territorio dentro de su cuenca aportante]"}},
        "dep": {}, "mun": {}}
    for f in dep:
        res["dep"][f["properties"]["n"]] = perfil(shape(f["geometry"]))
    for f in mun:
        p = f["properties"]
        res["mun"][p["d"] + "|" + p["n"]] = perfil(shape(f["geometry"]))
    with open(os.path.join(DOCS, "terr_hidro.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, separators=(",", ":"))
    print("terr_hidro.json:", len(res["dep"]), "departamentos,", len(res["mun"]), "municipios,", os.path.getsize(os.path.join(DOCS, "terr_hidro.json")) // 1024, "KB")


if __name__ == "__main__":
    sys.exit(main())
