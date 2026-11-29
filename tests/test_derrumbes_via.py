"""Pruebas de derrumbes_via.py SIN internet: vías sintéticas de «Overpass» (nada de esto se publica)."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import derrumbes_via as D  # noqa: E402

HOY = "2026-11-28"


def via(i, clase, nombre, ref, pts):
    return {"type": "way", "id": i, "tags": {"highway": clase, "name": nombre, "ref": ref}, "geometry": [{"lat": a, "lon": b} for a, b in pts]}


# una vía troncal casi recta de oeste a este a 0,02° (≈2,2 km) al sur del punto de la nota, y una terciaria más lejana al norte
TRONCAL = via(1, "trunk", "Ruta 4 Cochabamba - Santa Cruz", "4", [(-17.42, -66.30 + 0.01 * i) for i in range(0, 40)])
TERCIA = via(2, "tertiary", "Camino a Tiquipaya", "", [(-17.30, -66.30 + 0.01 * i) for i in range(0, 40)])
OVP = {"elements": [TRONCAL, TERCIA]}


def evento(titulo, metodo="nombre de municipio en el titular", lat=-17.40, lon=-66.15, i="e1", detalle=""):
    return {"id": i, "origen": "prensa", "categoria": "geológica", "titulo": titulo, "detalle": detalle, "lugar": "Cochabamba, Cochabamba", "metodo": metodo, "lat": lat, "lon": lon}


class Geometria(unittest.TestCase):
    def test_proyecta_segmento_extremos_y_medio(self):
        la, lo, d = D.proyecta_segmento(-17.40, -66.15, (-17.42, -66.30), (-17.42, -66.00))
        self.assertAlmostEqual(la, -17.42, 4); self.assertAlmostEqual(lo, -66.15, 4); self.assertTrue(2000 < d < 2400)
        la, lo, d = D.proyecta_segmento(-17.40, -65.90, (-17.42, -66.30), (-17.42, -66.00))
        self.assertAlmostEqual(lo, -66.00, 4)

    def test_tramo_es_corto_y_contiene_el_punto(self):
        geom = [(-17.42, -66.30 + 0.01 * i) for i in range(0, 40)]
        t = D.tramo_via(-17.42, -66.15, geom, 2.5)
        self.assertTrue(len(t) >= 3)
        lons = [p[0] for p in t]
        self.assertTrue(min(lons) < -66.15 < max(lons))
        largo = (max(lons) - min(lons)) * 111.32 * 0.954
        self.assertTrue(4.0 < largo < 6.0, largo)       # ≈ 2 × 2,5 km


class Pistas(unittest.TestCase):
    def test_via_y_ruta(self):
        p = D.pistas("Derrumbe corta el paso en la carretera nueva Cochabamba – Santa Cruz")
        self.assertTrue(p["contexto_via"]); self.assertIn("cochabamba", p["lugares"]); self.assertTrue(p["nueva"])
        p = D.pistas("Mazamorra bloquea la ruta 4 en el km 23")
        self.assertEqual(p["refs"], ["4"]); self.assertEqual(p["km"], 23.0)

    def test_sin_via_no_se_fuerza(self):
        self.assertFalse(D.pistas("Construcción en Calacoto sufre derrumbe y afecta a un edificio")["contexto_via"])


class Resuelve(unittest.TestCase):
    def test_con_texto_va_a_la_via_que_coincide(self):
        e = evento("Derrumbe corta el paso en la carretera nueva Cochabamba – Santa Cruz")
        r = D.resuelve(e, consulta=lambda la, lo, ra: OVP, hoy=HOY)
        self.assertEqual(r["precision"], "texto"); self.assertEqual(r["via"]["clase"], "trunk"); self.assertTrue(r["tramo"])
        self.assertEqual(r["lat0"], -17.4); self.assertTrue(r["dist_ajuste_m"] > 1500)

    def test_sin_mencion_de_via_no_se_ajusta(self):
        r = D.resuelve(evento("Construcción en Calacoto sufre derrumbe y afecta a un edificio contiguo"), consulta=lambda *a: OVP, hoy=HOY)
        self.assertEqual(r["precision"], "sin_via")

    def test_solo_departamento_no_se_ajusta(self):
        r = D.resuelve(evento("Derrumbe en la carretera", metodo="departamento en el titular"), consulta=lambda *a: OVP, hoy=HOY)
        self.assertEqual(r["precision"], "sin_via")

    def test_via_lejana_sin_texto_no_se_acepta(self):
        lejos = {"elements": [via(9, "primary", "", "", [(-17.60, -66.30 + 0.01 * i) for i in range(40)])]}
        r = D.resuelve(evento("Derrumbe bloquea el tramo"), consulta=lambda *a: lejos, hoy=HOY)
        self.assertEqual(r["precision"], "sin_via")


class Actualiza(unittest.TestCase):
    def test_flujo_completo_y_error_de_overpass_conserva(self):
        with tempfile.TemporaryDirectory() as d:
            ev = [evento("Derrumbe corta el paso en la carretera nueva Cochabamba – Santa Cruz", i="a"), evento("Sismo de magnitud 4", i="b")]
            json.dump({"eventos": ev}, open(os.path.join(d, "eventos_unificados.json"), "w", encoding="utf-8"))
            msg = D.actualiza(d, pausa=0, consulta=lambda *a: OVP, hoy=HOY)
            j = json.load(open(os.path.join(d, "derrumbes_via.json"), encoding="utf-8"))
            self.assertIn("a", j["items"]); self.assertNotIn("b", j["items"]); self.assertEqual(j["items"]["a"]["precision"], "texto")
            def cae(*a):
                raise RuntimeError("overpass caído")
            ev.append(evento("Otro derrumbe bloquea la carretera", i="c"))
            json.dump({"eventos": ev}, open(os.path.join(d, "eventos_unificados.json"), "w", encoding="utf-8"))
            D.actualiza(d, pausa=0, consulta=cae, hoy=HOY)
            j2 = json.load(open(os.path.join(d, "derrumbes_via.json"), encoding="utf-8"))
            self.assertEqual(j2["items"]["a"]["precision"], "texto")          # lo ya resuelto se conserva
            self.assertGreaterEqual(j2["estado"]["errores"], 1)


if __name__ == "__main__":
    unittest.main()
