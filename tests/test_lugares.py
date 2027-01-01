"""Cada lugar con lo suyo: lo que las notas dicen de ese municipio o comunidad, sin totales de varios ni muertes de otra causa. Sin internet."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lugares as LG  # noqa: E402

AHORA = 1798570800000          # 29/12/2026
H = 3600000


def construir(notas):
    """notas: [(titular, texto, horas, medio)] del departamento de La Paz."""
    evs = [{"id": str(i), "titulo": t, "detalle": x, "ts": AHORA - h * H, "fuente": m, "url": f"https://ejemplo.bo/{i}", "departamentos": ["La Paz"], "origen": "prensa"}
           for i, (t, x, h, m) in enumerate(notas)]
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "eventos_unificados.json"), "w", encoding="utf-8") as f:
            json.dump({"generado": AHORA, "eventos": evs}, f)
        return {r["clave"]: r for r in LG.construir(d, AHORA)["lugares"]}


class PorLugar(unittest.TestCase):
    def test_cada_municipio_lleva_su_cifra(self):
        r = construir([("Riada en Sorata deja 300 familias afectadas", "", 5, "Unitel"), ("Riada en Tipuani deja 400 familias afectadas", "", 4, "Erbol")])
        self.assertEqual(r["La Paz|Sorata"]["cifras"]["familias"]["v"], 300)
        self.assertEqual(r["La Paz|Tipuani"]["cifras"]["familias"]["v"], 400)

    def test_un_total_de_varios_municipios_no_es_de_ninguno(self):
        r = construir([("Riada en Sorata deja 300 familias afectadas", "", 5, "Unitel"),
                       ("Lluvias dejan 2.500 familias afectadas en 7 municipios, entre ellos Sorata", "", 4, "Erbol")])
        self.assertEqual(r["La Paz|Sorata"]["cifras"]["familias"]["v"], 300)

    def test_la_muerte_por_calor_no_es_de_la_riada(self):
        r = construir([("Ola de calor golpea el sur", "En Guanay fallecieron ocho personas por las altas temperaturas.", 5, "Unitel"),
                       ("Riada en Guanay deja 40 familias afectadas", "", 3, "Erbol")])
        c = r["La Paz|Guanay"]["cifras"]
        self.assertNotIn("fallecidos", c)
        self.assertEqual((c["fallecidos_calor"]["v"], c["familias"]["v"]), (8, 40))

    def test_familias_evacuadas_no_son_el_total_de_afectadas(self):
        r = construir([("Riada en Mapiri deja 120 familias afectadas", "", 8, "Unitel"), ("Mapiri: evacúan a 12 familias por la crecida", "", 2, "Erbol")])
        self.assertEqual(r["La Paz|Mapiri"]["cifras"]["familias"]["v"], 120)


class Naturaleza(unittest.TestCase):
    def test_causa_de_una_cifra(self):
        self.assertEqual(LG.naturaleza("en bermejo fallecieron ocho personas", "ola de calor en el sur"), "calor")
        self.assertEqual(LG.naturaleza("la riada deja dos muertos", "ola de calor y lluvias"), "")
        self.assertEqual(LG.naturaleza("el choque deja tres muertos en la carretera", ""), "transito")


class EdadesNoSonVictimas(unittest.TestCase):
    def test_edades(self):
        import informe_hecho as ih
        self.assertEqual(ih.cifras("Dos acompañantes mujeres, de 31 y 32 años, resultaron lesionadas."), (0, 2))
        self.assertEqual(ih.cifras("Seis personas heridas, de entre 20 y 45 años."), (0, 6))


if __name__ == "__main__":
    unittest.main()
