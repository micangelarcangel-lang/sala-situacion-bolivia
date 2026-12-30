"""Cifras y lugares que no son del suceso: balances del país, otros departamentos, animales y lugares puestos por el nombre de un medio."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import alcance
import expediente
import informe_hecho as ih
import motor_hechos
import unificar

SORATA = ["Sorata, La Paz", "Mapiri, La Paz", "Tipuani, La Paz"]


def dicho(k, v, texto):
    return (k, v, "Medio", 0, texto)


class Alcance(unittest.TestCase):
    def test_balance_del_pais_no_es_cifra_del_suceso(self):
        dichos = [dicho("fam", 89815, "Defensa Civil atendió 89.815 familias en 125 municipios"), dicho("fam", 760, "Sorata suma 760 familias damnificadas")]
        valor, quedan = alcance.depura("fam", 89815, dichos, SORATA, ["La Paz"])
        self.assertEqual(valor, 760)
        self.assertEqual([d[1] for d in quedan], [760])

    def test_no_hay_mas_familias_que_hogares(self):
        self.assertEqual(alcance.depura("fam", 226113, [], ["Villa Montes, Tarija"], ["Tarija"])[0], 0)

    def test_otro_departamento(self):
        self.assertTrue(alcance.ajena("Diez decesos corresponden al departamento de La Paz", ["Villa Montes, Tarija"], ["Tarija"]))
        self.assertFalse(alcance.ajena("13 fallecidos en Tarija", ["Villa Montes, Tarija"], ["Tarija"]))

    def test_el_titular_corrige_el_departamento(self):
        self.assertEqual(alcance.otro_departamento("Declaran desastre en La Paz y confirman 9 fallecidos", "Tarija, Tarija"), "la paz")
        self.assertEqual(alcance.otro_departamento("Dos personas mueren en un accidente en la vía Oruro", "Patacamaya, La Paz"), "")

    def test_lugar_tomado_del_nombre_de_un_medio(self):
        textos = ["gobierno reporta 14 fallecidos intensas lluvias", "cinco departamentos sufren desastres"]
        self.assertTrue(alcance.lugar_por_el_medio("Potosí, Potosí", ["El Potosí"], textos))
        self.assertFalse(alcance.lugar_por_el_medio("Potosí, Potosí", ["El Potosí"], ["granizada en potosi"]))


class Animales(unittest.TestCase):
    def test_animales_no_son_personas(self):
        self.assertEqual(ih.cifras("Más de 200 pollos mueren tras quedar varados")[0], 0)
        self.assertEqual(ih.cifras("Sequía: más de 200 cabezas de ganado muri3ron")[0], 0)
        self.assertEqual(ih.cifras("Salió a proteger a sus 15 ovejas y murió alcanzada por un rayo")[0], 1)
        self.assertEqual(ih.cifras("Derrumbe deja 3 muertos y 20 ovejas perdidas")[0], 3)

    def test_se_recuenta_lo_guardado(self):
        e = {"origen": "prensa", "titulo": "Más de 200 pollos mueren en un bloqueo", "nivel": 3, "cifras": {"fallecidos": 200, "heridos": 0}}
        self.assertEqual(unificar.corregir_cifras([e]), 1)
        self.assertEqual((e["cifras"]["fallecidos"], e["nivel"]), (0, 1))


class Expediente(unittest.TestCase):
    def dato(self, v, cita, m, ts, k="fallecidos"):
        return {"k": k, "v": v, "cita": cita, "m": m, "ts": ts, "u": "u" + m, "grupo": expediente.TOTAL, "oficial": False, "quien": ""}

    def test_saldo_no_baja_por_contar_una_sola_zona(self):
        ds = [self.dato(13, "13 fallecidos en Tarija", m, i) for i, m in enumerate(("Unitel", "ANF", "Red Uno"))]
        ds.append(self.dato(5, "otros cinco fallecimientos en Villa Montes", "Opinión", 9))
        self.assertEqual(expediente._triangula(ds)["v"], 13)

    def test_cifras_fuera_del_suceso(self):
        exp = {"lugares": ["Villa Montes, Tarija"], "deps": ["Tarija"], "notas": []}
        datos = [self.dato(226113, "226.113 familias afectadas por la sequía", "a", 1, "familias"), self.dato(10, "10 muertos en el norte de La Paz", "b", 2),
                 self.dato(1, "solo se había confirmado mediante un certificado de defunción una muerte", "c", 3), self.dato(13, "13 muertos en Tarija", "d", 4)]
        self.assertEqual([d["v"] for d in expediente.del_suceso(datos, exp)], [13])


class Motor(unittest.TestCase):
    def test_capitales_tienen_punto(self):
        for dep, capital in motor_hechos.CAPITAL.items():
            self.assertTrue(motor_hechos._centro(f"{capital}, {dep}"), capital)




class LugarAjeno(unittest.TestCase):
    def test_lugar_de_otro_departamento(self):
        for lugar in ("Camiri", "Icla", "Icla, Chuquisaca", "Chuquisaca y Santa Cruz"):
            self.assertTrue(alcance.lugar_ajeno(lugar, SORATA, ["La Paz"]), lugar)
        for lugar in ("Tipuani", "Yuna", "Sud Yungas", "norte de La Paz", "San José"):
            self.assertFalse(alcance.lugar_ajeno(lugar, SORATA, ["La Paz"]), lugar)

    def test_balance_que_mezcla_el_sur_del_pais(self):
        self.assertTrue(alcance.AMPLIO.search(alcance.norm("Las riadas en el norte de La Paz y en comunidades del sur del país dejaron 10 desaparecidos")))


if __name__ == "__main__":
    unittest.main()
