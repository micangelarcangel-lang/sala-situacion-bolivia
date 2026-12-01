# -*- coding: utf-8 -*-
import unittest
import informe_hecho as ih


class Afectacion(unittest.TestCase):
    def test_familias(self):
        self.assertEqual(ih.afectacion("Tipuani vuelve a quedar bajo el agua: cerca de 200 familias afectadas por las inundaciones")[0], 200)
        self.assertEqual(ih.afectacion("Riada deja al menos 180 familias afectadas en el norte de La Paz")[0], 180)
        self.assertEqual(ih.afectacion("Más de 1.250 familias damnificadas por el desborde")[0], 1250)
        self.assertEqual(ih.afectacion("Lluvias dejan 2 . 795 familias afectadas en 48 horas")[0], 2795)
        self.assertEqual(ih.afectacion("La sequía afecta a 114 mil familias")[0], 0)   # sin «afectadas/damnificadas»: no se cuenta (criterio conservador)
        self.assertEqual(ih.afectacion("Sequía: 114 mil familias afectadas en seis departamentos")[0], 114000)

    def test_sin_afectacion(self):
        self.assertEqual(ih.afectacion("Familias celebran la fiesta del barrio"), (0, False))
        self.assertEqual(ih.afectacion("Reparten 300 familias de ayuda alimentaria"), (0, False))

    def test_declaratoria(self):
        self.assertTrue(ih.afectacion("Tipuani se declara en zona de desastre tras inundaciones")[1])
        self.assertTrue(ih.afectacion("Oruro se declarará en desastre debido a la crisis hídrica")[1])
        self.assertTrue(ih.afectacion("Concejo aprobó la declaratoria de desastre")[1])
        self.assertFalse(ih.afectacion("El municipio no se declaró en desastre")[1])
        self.assertFalse(ih.afectacion("Gobernación atiende emergencia por lluvias")[1])
        self.assertFalse(ih.afectacion("Capacitaron a municipios sobre los procedimientos para atender emergencias y declarar situaciones de desastre, en un taller")[1])
        self.assertFalse(ih.afectacion("Municipios fortalecen su preparación ante emergencias y desastres")[1])

    def test_nivel(self):
        self.assertEqual(ih.nivel_afectacion(180, True, 1), (2, "declaratoria de desastre y 180 familias afectadas"))
        self.assertEqual(ih.nivel_afectacion(120, False, 1)[0], 2)
        self.assertEqual(ih.nivel_afectacion(1500, False, 1)[0], 3)
        self.assertEqual(ih.nivel_afectacion(0, False, 1), (1, ""))
        self.assertEqual(ih.nivel_afectacion(300, True, 3)[0], 3)   # nunca baja un nivel ya mayor


if __name__ == "__main__":
    unittest.main()
