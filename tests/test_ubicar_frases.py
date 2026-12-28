# -*- coding: utf-8 -*-
"""Dos ubicaciones equivocadas vistas el 27/12/2026: «el alto riesgo» se leyó como la ciudad de El Alto y «la vía Cochabamba-Santa Cruz» como el lugar del hecho."""
import unittest
from shapely.geometry import Point, box
import busqueda


def _geo():
    mun = [{"n": "El Alto", "d": "La Paz", "_s": Point(-68.2, -16.5).buffer(.05)},
           {"n": "Cochabamba", "d": "Cochabamba", "_s": Point(-66.15, -17.39).buffer(.05)},
           {"n": "Sorata", "d": "La Paz", "_s": Point(-68.65, -15.77).buffer(.05)},
           {"n": "Vacas", "d": "Cochabamba", "_s": Point(-65.58, -17.55).buffer(.05)},
           {"n": "Curva", "d": "La Paz", "_s": Point(-69.0, -15.13).buffer(.05)},
           {"n": "Reyes", "d": "Beni", "_s": Point(-67.33, -14.3).buffer(.05)},
           {"n": "Santa Cruz de la Sierra", "d": "Santa Cruz", "_s": Point(-63.18, -17.78).buffer(.05)}]
    dep = [{"n": "La Paz", "_s": box(-70, -17.5, -66.6, -13)}, {"n": "Santa Cruz", "_s": box(-64.5, -20, -57, -14)},
           {"n": "Cochabamba", "_s": box(-66.6, -18.5, -64.5, -16)}, {"n": "Beni", "_s": box(-68, -15, -62, -10)}]
    return {"mun": mun, "dep": dep}


class UbicacionPorNombre(unittest.TestCase):
    def setUp(self):
        busqueda._IDX.clear()

    def tearDown(self):
        busqueda._IDX.clear()

    def lugar(self, titulo, resumen=""):
        return busqueda.ubicar_nota(_geo(), titulo, resumen)[2]

    def test_el_alto_riesgo_no_es_la_ciudad_de_el_alto(self):
        self.assertEqual(self.lugar("Ola de calor en Santa Cruz: Piden dejar agua en las calles",
                                    "El veterinario advirtió sobre el alto riesgo de deshidratación en los animales."), "Santa Cruz (departamento)")
        self.assertEqual(self.lugar("Lluvias: advierten el alto riesgo de riadas"), "")
        for t in ("Granizada deja casas dañadas en El Alto", "El Alto: incendio en un depósito", "Alcaldía de El Alto atiende inundaciones"):
            self.assertEqual(self.lugar(t), "El Alto, La Paz", t)

    def test_el_alto_escrito_en_minusculas_sigue_siendo_la_ciudad(self):
        for t in ("Gestionan cooperacion para fortalecer bomberos en el alto", "La alcaldia de el alto inicia cambio vial"):
            self.assertEqual(self.lugar(t), "El Alto, La Paz", t)

    def test_el_nombre_de_un_camino_no_es_el_lugar_del_hecho(self):
        t = "Despliegan efectivos para atender a familias en el norte de La Paz y la ABC trabaja para habilitar la vía Cochabamba-Santa Cruz"
        self.assertEqual(self.lugar(t), "La Paz (departamento)")
        self.assertEqual(self.lugar(t, "Las riadas afectaron a Sorata."), "Sorata, La Paz")

    def test_si_el_camino_es_lo_unico_nombrado_se_conserva(self):
        self.assertEqual(self.lugar("Riada corta la carretera Cochabamba-Santa Cruz")[:10], "Cochabamba")

    def test_la_revision_no_toca_un_lugar_que_el_titular_sostiene(self):
        import unificar
        ev = [{"origen": "prensa", "lat": -17.39, "lon": -66.15, "lugar": "Cochabamba, Cochabamba", "metodo": "nombre de municipio en el titular",
               "titulo": "Choque en la carretera Cochabamba-Santa Cruz", "detalle": "", "departamentos": ["Cochabamba"]},
              {"origen": "prensa", "lat": -16.5, "lon": -68.2, "lugar": "El Alto, La Paz", "metodo": "nombre de municipio en el titular",
               "titulo": "Ola de calor en Santa Cruz", "detalle": "Advierten sobre el alto riesgo de deshidratación.", "departamentos": ["La Paz"]}]
        self.assertEqual(unificar.revalidar(ev, _geo()), 1)
        self.assertEqual(ev[0]["lugar"], "Cochabamba, Cochabamba")
        self.assertEqual((ev[1]["lugar"], ev[1]["departamentos"]), ("Santa Cruz (departamento)", ["Santa Cruz"]))

    def test_palabras_corrientes_y_apellidos(self):
        for t in ("Riada arrastra 50 vacas en el Beni", "Bus se vuelca en una curva cerrada", "Reyes Villa declara emergencia en Cochabamba"):
            self.assertNotIn(self.lugar(t), ("Vacas, Cochabamba", "Curva, La Paz", "Reyes, Beni"), t)
        self.assertEqual(self.lugar("Inundación en Reyes deja 30 familias afectadas"), "Reyes, Beni")

    def test_el_resumen_no_saca_el_hecho_del_departamento_del_titular(self):
        self.assertEqual(self.lugar("Granizada en La Paz", "El mismo fenómeno se esperaba en Cochabamba."), "La Paz (departamento)")
        self.assertEqual(self.lugar("Granizada en La Paz", "Las comunidades de Sorata fueron las más afectadas."), "Sorata, La Paz")

    def test_una_busqueda_en_minusculas_sigue_funcionando(self):
        self.assertEqual(self.lugar("inundacion en sorata"), "Sorata, La Paz")


if __name__ == "__main__":
    unittest.main()
