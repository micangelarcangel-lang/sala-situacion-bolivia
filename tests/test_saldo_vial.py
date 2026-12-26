"""Un balance vial no puede prestarle sus víctimas a un choque concreto (caso de Nochebuena 2026: 3 muertos aparecían como 7)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clasificador as C  # noqa: E402
import motor_hechos as M  # noqa: E402
from test_desastre_unico import AHORA, ev, hechos  # noqa: E402


class SaldoVial(unittest.TestCase):
    def notas(self):
        choque = ev("a", "antropogénica", "Tres jóvenes mueren tras choque frontal de dos motocicletas en La Paz", "", 6, fal=3, lugar="La Paz, La Paz")
        saldos = [ev("b", "antropogénica", "Siete personas perdieron la vida en hechos de tránsito en La Paz", "", 5, fal=7, lugar="La Paz, La Paz"),
                  ev("c", "antropogénica", "La Paz registra siete muertos en cuatro accidentes de tránsito en Nochebuena", "", 4, fal=7, lugar="La Paz (departamento)")]
        return [choque] + saldos

    def test_el_balance_va_aparte_y_una_sola_vez(self):
        hs = hechos(self.notas())
        self.assertEqual(sorted((h["fal"], len(h["ids"])) for h in hs), [(3, 1), (7, 2)], [(h["ti"], h["fal"]) for h in hs])

    def test_frases_de_balance(self):
        for t in ("Cuatro accidentes, siete vidas perdidas: el triste saldo navideño en La Paz", "La Paz registra siete muertos en cuatro accidentes de tránsito",
                  "Siete personas perdieron la vida en hechos de tránsito en La Paz"):
            self.assertTrue(M.SALDO_VIAL.search(C.norm(t)), t)
        for t in ("Tres jóvenes mueren tras choque frontal de dos motocicletas", "Camión se embarranca y deja dos muertos en Caranavi",
                  "Accidente de tránsito deja un herido en Yacuiba"):
            self.assertFalse(M.SALDO_VIAL.search(C.norm(t)), t)


if __name__ == "__main__":
    unittest.main()
