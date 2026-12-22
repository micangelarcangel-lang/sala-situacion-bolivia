# -*- coding: utf-8 -*-
"""La prensa llama «la ciudad de La Paz» al municipio que el mapa oficial nombra «Nuestra Señora de La Paz»: sin alias el hecho caía al centro del departamento."""
import unittest
from shapely.geometry import Point, box
import busqueda


def _geo():
    mun = [{"n": "Nuestra Señora de La Paz", "d": "La Paz", "_s": Point(-68.15, -16.5).buffer(.1)},
           {"n": "El Alto", "d": "La Paz", "_s": Point(-68.19, -16.51).buffer(.05)},
           {"n": "Santa Cruz de la Sierra", "d": "Santa Cruz", "_s": Point(-63.18, -17.78).buffer(.1)},
           {"n": "Cochabamba", "d": "Cochabamba", "_s": Point(-66.16, -17.39).buffer(.1)}]
    dep = [{"n": "La Paz", "_s": box(-70, -17.5, -66, -13)}, {"n": "Santa Cruz", "_s": box(-65, -20, -57, -14)}]
    return {"mun": mun, "dep": dep}


class AliasMunicipio(unittest.TestCase):
    def _u(self, t):
        return busqueda.ubicar_por_nombre(_geo(), t)

    def test_ciudad_de_la_paz_es_el_municipio_no_el_departamento(self):
        for t in ("Registran incendio en un predio de reciclaje en la ciudad de La Paz", "Sede de gobierno: bloqueo en el centro", "Alerta en la zona sur de La Paz por el viento"):
            lat, lon, lugar, met = self._u(t)
            self.assertEqual(lugar, "Nuestra Señora de La Paz, La Paz", t)
            self.assertNotIn("departamento", met, t)
            self.assertAlmostEqual(lat, -16.5, delta=.2)          # la ciudad, no el centro del departamento

    def test_barrio_de_la_ciudad(self):
        for t in ("INCENDIO EN ALMACÉN DE RECICLAJE ALERTA A VECINOS DE ALTO SEQÜENCOMA", "Bomberos controlan incendio de magnitud en Alto Seguencoma", "Choque en Calacoto deja dos heridos"):
            self.assertEqual(self._u(t)[2], "Nuestra Señora de La Paz, La Paz", t)

    def test_el_alto_no_se_confunde_con_alto_seguencoma(self):
        self.assertEqual(self._u("Incendio en la ciudad de El Alto deja daños")[2], "El Alto, La Paz")

    def test_la_paz_a_secas_sigue_siendo_el_departamento(self):
        for t in ("Accidente en la carretera La Paz - Oruro deja dos muertos", "Lluvias en el departamento de La Paz dejan 300 familias afectadas", "Gobernación de La Paz declara alerta"):
            self.assertIn("departamento", self._u(t)[2], t)

    def test_santa_cruz(self):
        self.assertEqual(self._u("Incendio en la ciudad de Santa Cruz")[2], "Santa Cruz de la Sierra, Santa Cruz")
        self.assertEqual(self._u("Bloqueo paraliza la capital cruceña")[2], "Santa Cruz de la Sierra, Santa Cruz")
        self.assertIn("departamento", self._u("Lluvias en el departamento de Santa Cruz")[2])

    def test_nombre_oficial_sigue_funcionando(self):
        self.assertEqual(self._u("Incendio en Nuestra Señora de La Paz")[2], "Nuestra Señora de La Paz, La Paz")


class ReubicarHechos(unittest.TestCase):
    """Un hecho de prensa sin ubicar o solo con departamento se ubica con las reglas vigentes y con todas las notas del hecho."""

    def _ev(self, **k):
        e = {"id": "x", "origen": "prensa", "titulo": "Incendio alerta a vecinos", "detalle": "", "lat": None, "lon": None, "lugar": "", "metodo": "sin ubicar", "departamentos": [], "notas": []}
        e.update(k)
        return e

    def test_otra_nota_del_hecho_nombra_el_barrio(self):
        import unificar
        e = self._ev(lat=-14.948, lon=-68.386, notas=[["El Día", 1, "incendio alerta vecinos"], ["Red Uno", 2, "bomberos controla incendio alto sequencoma"], ["Urgente.bo", 3, "incendio zona alto seguencoma"]])
        self.assertEqual(unificar.reubicar([e], _geo()), 1)
        self.assertEqual((e["lugar"], e["departamentos"]), ("Nuestra Señora de La Paz, La Paz", ["La Paz"]))
        self.assertIn("ciudad o barrio", e["metodo"])
        self.assertAlmostEqual(e["lat"], -16.4957, places=3)            # el centro urbano, no el centro del departamento

    def test_no_baja_la_precision_ni_inventa(self):
        import unificar
        con_mun = self._ev(lat=-16.5, lon=-68.19, lugar="El Alto, La Paz", metodo="nombre de municipio en el titular", departamentos=["La Paz"], notas=[["a", 1, "incendio sequencoma"]])
        sin_pista = self._ev(notas=[["a", 1, "incendio alerta vecinos"]])
        self.assertEqual(unificar.reubicar([con_mun, sin_pista], _geo()), 0)
        self.assertEqual(con_mun["lugar"], "El Alto, La Paz")
        self.assertEqual((sin_pista["lugar"], sin_pista["lat"]), ("", None))

    def test_solo_prensa(self):
        import unificar
        e = self._ev(origen="sismo", titulo="Sismo en la ciudad de La Paz")
        self.assertEqual(unificar.reubicar([e], _geo()), 0)

    def test_precision(self):
        import unificar
        P = unificar._precision
        self.assertEqual(P({"lat": None}), 0)
        self.assertEqual(P({"lat": -14.9, "metodo": "sin ubicar"}), 1)        # coordenada sin método: solo el centro de un departamento
        self.assertEqual(P({"lat": -14.9, "metodo": "nombre de departamento en el titular (aprox.)"}), 1)
        self.assertEqual(P({"lat": -16.5, "metodo": "nombre de ciudad o barrio en el titular"}), 3)
        self.assertEqual(P({"lat": -16.5, "metodo": "nombre de municipio en el titular"}), 3)

    def test_centro_urbano_cae_dentro_del_municipio_oficial(self):
        import json, os
        ruta = os.path.join(os.path.dirname(__file__), "..", "docs", "geo_mun.geojson")
        if not os.path.exists(ruta):
            self.skipTest("sin geo_mun.geojson")
        from shapely.geometry import shape, Point
        G = json.load(open(ruta, encoding="utf-8"))
        for nombre, (la, lo) in busqueda.CENTRO_URBANO.items():
            f = [x for x in G["features"] if x["properties"]["n"] == nombre]
            self.assertEqual(len(f), 1, nombre)
            self.assertTrue(shape(f[0]["geometry"]).contains(Point(lo, la)), nombre + ": el centro urbano debe caer dentro del polígono municipal")


if __name__ == "__main__":
    unittest.main()
