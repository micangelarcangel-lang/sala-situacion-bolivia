# -*- coding: utf-8 -*-
"""«Mapa en vivo» es una página propia (antes era una pestaña dentro del Parte de situación): su función es explorar DÓNDE ocurre algo ahora."""
import os, re, unittest

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
leer = lambda n: open(os.path.join(DOCS, n), encoding="utf-8").read()


class MapaVivo(unittest.TestCase):
    def test_la_pagina_trae_todo_lo_que_el_mapa_necesita(self):
        h = leer("mapa-vivo.html")
        self.assertIn('data-vista="map"', h)
        for i in ("mapa", "layers", "legMap", "munPanel", "mDep", "mMun", "rgDias", "lblDias", "lHeat", "lComp", "lRed", "lCue", "lLag", "lRio", "lSis", "lEv", "lBase", "foot", "mvWin", "mvK", "mvN", "mvLista", "t-map"):
            self.assertIn('id="%s"' % i, h, i)
        self.assertRegex(h, r'id="lSis" checked')
        self.assertRegex(h, r'id="lEv" checked')
        for ventana in (6, 24, 72, 168):
            self.assertIn('data-h="%d"' % ventana, h)
        self.assertIn("app.js?v=", h)
        self.assertEqual(len(re.findall(r'<h1\b', h)), 1)

    def test_el_parte_ya_no_lleva_el_mapa_y_la_direccion_antigua_redirige(self):
        self.assertNotIn('id="t-map"', leer("index.html"))
        a = leer("app.js")
        self.assertIn('location.replace("mapa-vivo.html")', a)
        self.assertIn("function vivo(", a)
        self.assertNotIn('mostrar("map")', a)        # la guía del Parte ya no cambia a una pestaña de mapa que no existe

    def test_el_menu_apunta_a_la_pagina_propia(self):
        n = leer("nav.js")
        self.assertIn('"h": "mapa-vivo.html"', n)
        self.assertNotIn("index.html#map", n)

    def test_el_tablero_comun_funciona_sin_las_demas_pestañas(self):
        a = leer("app.js")
        self.assertIn('if ($("hotW")) $("hotW").onclick', a)       # sin protección, la página del mapa fallaría al cargar
        self.assertIn("if (!VISTA) history.replaceState", a)


if __name__ == "__main__":
    unittest.main()
