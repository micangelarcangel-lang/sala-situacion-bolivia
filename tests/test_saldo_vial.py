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


class OlaDeCalor(unittest.TestCase):
    """26/12: 13 fallecidos en Tarija figuraban como incendio forestal («Villa Montes») y el titular venía disfrazado («f^llec¡das»)."""
    def notas(self):
        return [ev("a", "climatológica", "Tarija: Ola de calor deja 13 personas f^llec¡das en Bermejo y Villa Montes", "", 2, fal=13, dep="Tarija", lugar="Villa Montes, Tarija"),
                ev("b", "climatológica", "Sedes reporta fallecidos por ola de calor en Tarija", "", 3, dep="Tarija", lugar="Tarija, Tarija"),
                ev("c", "meteorológica", "Calor extremo deja cinco fallecidos en Villa Montes", "", 18, fal=5, dep="Tarija", lugar="Villa Montes, Tarija")]

    def test_un_solo_hecho_de_calor_con_la_cifra_mayor(self):
        hs = hechos(self.notas())
        self.assertEqual(len(hs), 1, [(h["t"], h["s"], h["ti"]) for h in hs])
        self.assertEqual((hs[0]["t"], hs[0]["s"], hs[0]["fal"]), ("meteorológica", "calor", 13))
        self.assertNotIn("^", hs[0]["ti"])

    def test_villa_montes_no_es_monte(self):
        self.assertEqual(M.subtipo("climatológica", "Ola de calor en Villa Montes"), "")
        self.assertEqual(M.subtipo("climatológica", "Arde el monte en Roboré"), "incendio forestal")


class CalorDeVariosDias(unittest.TestCase):
    def test_los_fallecidos_de_hoy_no_se_van_con_la_nota_de_hace_cuatro_dias(self):
        notas = [ev("v", "meteorológica", "Una ola de calor extremo se extiende sobre el sur de Bolivia", "", 92, dep="Tarija", lugar="Tarija, Tarija"),
                 ev("a", "meteorológica", "Tarija: Ola de calor deja 13 personas fallecidas en Bermejo y Villa Montes", "", 12, fal=13, dep="Tarija", lugar="Villa Montes, Tarija"),
                 ev("p", "meteorológica", "Frente frío pondrá fin a la ola de calor y traerá lluvias a Tarija", "", 5, dep="Tarija", lugar="Tarija, Tarija"),
                 ev("b", "meteorológica", "Sedes reporta fallecidos por ola de calor en Tarija", "", 1, dep="Tarija", lugar="Tarija, Tarija")]
        hs = sorted(hechos(notas), key=lambda h: -h["fal"])
        self.assertEqual([(h["s"], h["fal"], len(h["ids"])) for h in hs], [("calor", 13, 3), ("calor", 0, 1)], [h["ti"] for h in hs])
        self.assertIn("13 personas", hs[0]["ti"])

    def test_el_mismo_saldo_ubicado_en_otro_departamento_no_se_cuenta_dos_veces(self):
        notas = [ev("a", "meteorológica", "Tarija: Suman 13 muertes en medio de intenso calor por ola de calor", "", 8, fal=13, dep="Tarija", lugar="Tarija, Tarija"),
                 ev("x", "meteorológica", "Autoridades reportan al menos 13 fallecidos en medio de ola de calor en el sur de Bolivia", "", 2, fal=13, dep="Santa Cruz", lugar="Santa Cruz, Santa Cruz")]
        hs = hechos(notas)
        self.assertEqual([(h["fal"], len(h["ids"])) for h in hs], [(13, 2)], [(h["ti"], h["lu"]) for h in hs])


if __name__ == "__main__":
    unittest.main()
