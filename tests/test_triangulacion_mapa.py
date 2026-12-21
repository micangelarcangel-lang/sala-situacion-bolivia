# -*- coding: utf-8 -*-
"""Triangulación (página): el mapa solo ubica y debe leerse a simple vista.
Reglas pedidas por el usuario: límites siempre continuos (nunca punteados), sin mosaico claro que lave los colores
de la convergencia, y cada familia de fuentes con nombre e icono (no puntos sin rótulo)."""
import os
import re
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leer(n):
    with open(os.path.join(RAIZ, "docs", n), encoding="utf-8") as f:
        return f.read()


def familias():
    return re.search(r"var FAM = \[(.*?)\];", leer("triangulacion.js"), re.S).group(1)


class TriangulacionMapa(unittest.TestCase):
    def test_limites_continuos(self):
        self.assertNotIn("dasharray", leer("triangulacion.js"), "los límites deben ser líneas continuas")

    def test_sin_mosaico_que_lave_los_colores(self):
        js = leer("triangulacion.js")
        self.assertNotIn("openstreetmap", js)
        self.assertNotIn('type: "raster"', js)

    def test_cada_familia_tiene_nombre_corto_e_icono(self):
        fam = familias()
        self.assertEqual(len(re.findall(r'\{k: "', fam)), 5)
        self.assertEqual(len(re.findall(r' s: "', fam)), 5, "cada familia necesita su nombre corto para el encabezado de columna")
        self.assertEqual(len(re.findall(r' i: "[a-z]+"', fam)), 5, "cada familia necesita su icono")
        self.assertIn('id="cmRh"', leer("triangulacion.js"), "la cola lleva encabezado de columnas rotulado")

    def test_los_iconos_de_las_familias_existen(self):
        s2 = leer("s2.js")
        for ic in re.findall(r' i: "([a-z]+)"', familias()):
            self.assertIn('"%s":"' % ic, s2, "el icono «%s» no existe en s2.js" % ic)

    def test_los_marcadores_no_se_recrean_al_mover_el_mapa(self):
        js = leer("triangulacion.js")
        f = js[js.index("function rotular()"):js.index("function refrescar()")]
        self.assertNotIn("innerHTML", f, "reescribir el HTML en cada movimiento reinicia el pulso")

    def test_tres_estados_de_cada_familia_en_la_cola(self):
        js = leer("triangulacion.js")
        self.assertIn('["off", "se", "co"]', js)
        css = leer("triangulacion.html")
        for clase in (".cm-k.se", ".cm-k.off", ".cm-rh"):
            self.assertIn(clase, css)


if __name__ == "__main__":
    unittest.main()
