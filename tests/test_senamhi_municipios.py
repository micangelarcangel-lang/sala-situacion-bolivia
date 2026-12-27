# -*- coding: utf-8 -*-
"""Un aviso alcanza todos los municipios que cruza: con un tope de 60 el mapa mostraba 60 de 141 (aviso 111/26, 27/12/2026)."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import senamhi

try:
    from shapely.geometry import box
except ImportError:          # sin shapely el lector tampoco calcula zonas
    box = None


@unittest.skipIf(box is None, "sin shapely")
class TodosLosMunicipios(unittest.TestCase):
    def test_un_aviso_grande_no_se_recorta(self):
        muns = [{"n": "M%d" % i, "d": "La Paz", "_s": box(i % 10, i // 10, i % 10 + 1, i // 10 + 1)} for i in range(100)]
        geo = {"dep": [{"n": "La Paz", "_s": box(0, 0, 10, 10)}], "mun": muns}
        deps, lista, n = senamhi._zonas(box(0, 0, 10, 10).__geo_interface__, geo)
        self.assertEqual((len(lista), n), (100, 100))


if __name__ == "__main__":
    unittest.main()
