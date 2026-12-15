# -*- coding: utf-8 -*-
"""Pruebas del lector del boletín de SENAMHI «Pronóstico de condiciones atmosféricas para propagación o disminución de focos de calor» (focos.py).

El boletín cambió de formato en noviembre de 2026 (título del día, dirección del viento, precipitación y varias regiones por línea) y el lector
dejó de reconocer la tabla: el pronóstico quedó congelado desde el 10/11 sin que nadie lo notara. BOLETIN_14 reproduce las líneas (sin las vacías) que pypdf
extrae del PDF real del 14/12/2026 (https://senamhi.gob.bo/focoscalor/2026/FC_12_DICIEMBRE_2026/Pron_Focos_Bolivia_20261214.pdf), obtenidas con la «Sonda de focos»;
BOLETIN_11 es un extracto del boletín del 11/12/2026, que trae regiones «Muy Propensa»."""
import collections
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import focos as F  # noqa: E402

ENCABEZADO_PAGINA = """MINISTERIO DE PRODUCCION SOSTENIBLE, MEDIO AMBIENTE Y AGUA
VICEMINISTERIO DE SEGURIDAD HÍDRICA, AGUA SANEAMIENTO BÁSICO Y RIEGO
SERVICIO NACIONAL DE METEOROLOGÍA E HIDROLOGÍA
 Calle Reyes Ortiz N° - 41 - Telefono: 2355824 –  Web: www.senamhi.gob.bo
  E-mail: dirmethi@senamhi.gob.bo
La Paz – Bolivia
"""
COLUMNAS = """PARAMETROS METEOROLÓGICOS TEMPERATURAS
MÁXIMAS (C°)
HUMEDAD
RELATIVA (%)
VIENTO PRECIPITACION
(mm) PROBABILIDAD DEPARTAMENTO REGIÓN (Km/h) Direccion
"""
PORTADA = """Servicio Nacional de
Meteorología e Hidrología
“BOLETÍN NACIONAL”
PRONÓSTICO DE CONDICIONES
ATMOSFÉRICAS PARA
PROPAGACIÓN O DISMINUCIÓN DE
FOCOS DE CALOR
14 al 16 de diciembre del 2026
www.senamhi.gob.bo
"""
TITULO = "Pronóstico de condiciones atmosféricas para propagación o disminución de focos de calor "

DIA_14 = """PANDO AMAZONIA 33 35 70 90 10 20 NO 0 a 10 Poco Propensa
BENI
AMAZONIA 33 34 70 90 10 20 NO 0 a 10 Poco Propensa
LLANURAS 32 35 70 90 20 40 NO 0 a 10 Propensa
PIEDEMONTE 33 34 70 90 20 40 NO 0 a 10 Propensa
SANTA CRUZ
CHIQUITANIA 36 42 50 70 10 20 NO 0 a 0 Propensa
NORTE INTEGRADO 31 36 70 90 60 90 NO 0 a 10 Propensa
VALLES 26 26 70 90 10 20 NE 0 a 10 Poco Propensa
CHACO 32 32 70 90 10 20 NE 10 a 20 Poco Propensa
LA PAZ AMAZONIA 33 34 60 80 10 20 NO 0 a 0 Propensa YUNGAS 27 35 70 90 10 20 NE 0 a 10 Poco Propensa
TARIJA VALLES 25 27 70 90 10 20 SO 10 a 20 Poco Propensa CHACO 28 32 70 90 10 20 SO 0 a 10 Poco Propensa
CHUQUISACA VALLES 26 26 70 90 10 20 NE 0 a 10 Poco Propensa CHACO 27 29 70 90 10 20 V 10 a 20 Poco Propensa
COCHABAMBA TROPICO DE COCHABAMBA 29 30 70 90 10 20 NO 0 a 0 Propensa
"""
DIA_15 = """PANDO AMAZONIA 32 34 60 90 10 20 NO 10 a 20 Poco Propensa
BENI
AMAZONIA 33 34 60 90 10 20 NO 10 a 20 Poco Propensa
LLANURAS 31 34 60 90 10 20 NO 10 a 20 Poco Propensa
PIEDEMONTE 31 33 60 90 10 20 NO 10 a 20 Poco Propensa
SANTA CRUZ
CHIQUITANIA 32 38 60 90 10 20 NO 10 a 20 Poco Propensa
NORTE INTEGRADO 26 31 60 90 20 40 NO 10 a 20 Propensa
VALLES 20 20 50 70 10 20 NE 0 a 0 Poco Propensa
CHACO 25 25 50 70 10 20 SO 0 a 0 Poco Propensa
LA PAZ AMAZONIA 32 33 70 90 10 20 NO 10 a 20 Poco Propensa YUNGAS 26 34 70 90 10 20 NE 10 a 20 Poco Propensa
TARIJA VALLES 23 24 60 80 10 20 SO 0 a 0 Poco Propensa CHACO 25 29 60 90 10 20 SO 0 a 0 Poco Propensa
CHUQUISACA VALLES 23 23 50 70 10 20 NE 0 a 0 Poco Propensa CHACO 20 22 50 70 10 20 V 0 a 0 Poco Propensa
COCHABAMBA TROPICO DE COCHABAMBA 27 28 60 90 10 20 NO 0 a 10 Poco Propensa
"""
DIA_16 = """PANDO AMAZONIA 32 34 60 70 10 20 NO 0 a 0 Propensa
BENI
AMAZONIA 34 35 60 70 10 20 NO 0 a 0 Propensa
LLANURAS 32 35 70 90 10 20 V 0 a 10 Poco Propensa
PIEDEMONTE 32 34 70 90 10 20 V 0 a 10 Poco Propensa
SANTA CRUZ
CHIQUITANIA 35 41 60 90 10 20 NO 0 a 10 Poco Propensa
NORTE INTEGRADO 30 35 70 90 20 40 NO 0 a 10 Propensa
VALLES 26 26 60 70 10 20 NE 0 a 0 Poco Propensa
CHACO 28 28 50 60 10 20 N 0 a 0 Poco Propensa
LA PAZ AMAZONIA 33 34 70 90 10 20 NO 0 a 10 Poco Propensa YUNGAS 27 34 70 90 10 20 NE 0 a 10 Poco Propensa
TARIJA VALLES 27 28 50 70 10 20 SE 0 a 0 Poco Propensa CHACO 30 34 50 60 10 20 SO 0 a 0 Propensa
CHUQUISACA VALLES 26 27 50 70 10 20 NE 0 a 0 Poco Propensa CHACO 25 27 50 60 10 20 N 0 a 0 Poco Propensa
COCHABAMBA TROPICO DE COCHABAMBA 25 26 70 90 10 20 NO 0 a 10 Poco Propensa
"""
AVISOS = """Aviso Meteorológico para la emisión de Alerta N° 104/26
PRIORIDAD NARANJA
ASCENSO DE TEMPERATURAS
Se pronostica ascenso de temperaturas máximas por encima de sus promedios habituales, alcanzando
valores de entre 36 °C y 42 °C. desde el día domingo 13 hasta el día lunes 14 de diciembre de 2026.
COBERTURA DE AVISO:
DEPARTAMENTO DE SANTA CRUZ:
En las provincias: Chiquitos, Ángel Sandóval, Germán Busch, noreste
de Cordillera, sudeste de Ñuflo de Chávez y Velasco.
Pronóstico de condiciones atmosféricas
14 al 16 de diciembre del 2026
14/12/2026 15/12/2026 16/12/2026
Pronóstico de temperaturas Máximas
"""
BOLETIN_14 = PORTADA + "".join(ENCABEZADO_PAGINA + TITULO + f + "\n" + COLUMNAS + tabla for f, tabla in
                                (("14/12/2026", DIA_14), ("15/12/2026", DIA_15), ("16/12/2026", DIA_16))) + AVISOS

BOLETIN_11 = ENCABEZADO_PAGINA + TITULO + "11/12/2026\n" + COLUMNAS + """PANDO AMAZONIA 32 36 60 80 10 20 NO 0 a 0 Propensa
BENI
AMAZONIA 34 35 60 80 10 20 NO 0 a 0 Propensa
LLANURAS 34 35 50 70 20 40 NO 0 a 0 Muy Propensa
PIEDEMONTE 33 35 50 70 20 40 NO 0 a 0 Muy Propensa
SANTA CRUZ
CHIQUITANIA 31 36 50 70 10 20 NO 0 a 0 Propensa
NORTE INTEGRADO 33 36 60 70 60 90 NO 0 a 0 Muy Propensa
VALLES 27 27 50 70 10 20 NE 0 a 0 Poco Propensa
CHACO 31 31 70 80 10 20 NE 0 a 0 Propensa
LA PAZ AMAZONIA 32 33 60 90 15 30 NO 0 a 0 Propensa YUNGAS 30 35 60 90 10 20 NE 0 a 10 Poco Propensa
"""

# Formato anterior (hasta octubre de 2026): reconstruido a partir de lo que aceptaba el lector anterior; no hay muestra real guardada.
ANTERIOR = """Pronóstico de condiciones favorables a la propagación de incendios forestales 10/11/2026
SANTA CRUZ
CHIQUITANIA 36 42 50 70 10 20 Propensa
VALLES 26 26 70 90 10 20 Poco Propensa
LA PAZ YUNGAS 27 35 70 90 10 20 Muy Propensa
Aviso Meteorológico para la emisión de Alerta N° 1/26
"""


class BoletinActual(unittest.TestCase):
    def setUp(self):
        self.dias = F.parsear(BOLETIN_14)

    def test_lee_los_tres_dias_con_sus_15_filas(self):
        self.assertEqual(sorted(self.dias), ["2026-12-14", "2026-12-15", "2026-12-16"])
        for dia, filas in self.dias.items():
            self.assertEqual(len(filas), 15, dia)

    def test_cada_fila_queda_con_su_departamento_y_region(self):
        pares = [(x["departamento"], x["region"]) for x in self.dias["2026-12-14"]]
        self.assertEqual(pares, [("Pando", "Amazonia"), ("Beni", "Amazonia"), ("Beni", "Llanuras"), ("Beni", "Piedemonte"),
                                 ("Santa Cruz", "Chiquitania"), ("Santa Cruz", "Norte Integrado"), ("Santa Cruz", "Valles"), ("Santa Cruz", "Chaco"),
                                 ("La Paz", "Amazonia"), ("La Paz", "Yungas"), ("Tarija", "Valles"), ("Tarija", "Chaco"),
                                 ("Chuquisaca", "Valles"), ("Chuquisaca", "Chaco"), ("Cochabamba", "Trópico de Cochabamba")])

    def test_dos_filas_en_la_misma_linea_no_se_mezclan(self):
        fila = {(x["departamento"], x["region"]): x for x in self.dias["2026-12-14"]}
        self.assertEqual(fila[("La Paz", "Amazonia")], {"departamento": "La Paz", "region": "Amazonia", "propension": "Propensa", "tmax": [33, 34], "hr": [60, 80],
                                                        "viento_kmh": [10, 20], "direccion": "NO", "precipitacion_mm": [0, 0]})
        self.assertEqual(fila[("La Paz", "Yungas")], {"departamento": "La Paz", "region": "Yungas", "propension": "Poco Propensa", "tmax": [27, 35], "hr": [70, 90],
                                                      "viento_kmh": [10, 20], "direccion": "NE", "precipitacion_mm": [0, 10]})

    def test_direccion_variable_y_precipitacion_en_rango(self):
        chaco = [x for x in self.dias["2026-12-14"] if (x["departamento"], x["region"]) == ("Chuquisaca", "Chaco")][0]
        self.assertEqual((chaco["direccion"], chaco["precipitacion_mm"], chaco["tmax"]), ("V", [10, 20], [27, 29]))
        norte = [x for x in self.dias["2026-12-16"] if x["region"] == "Chaco" and x["departamento"] == "Santa Cruz"][0]
        self.assertEqual(norte["direccion"], "N", "también hay direcciones de una sola letra")

    def test_probabilidades_de_cada_dia(self):
        self.assertEqual(dict(collections.Counter(x["propension"] for x in self.dias["2026-12-14"])), {"Poco Propensa": 9, "Propensa": 6})
        self.assertEqual(dict(collections.Counter(x["propension"] for x in self.dias["2026-12-16"])), {"Poco Propensa": 11, "Propensa": 4})

    def test_los_avisos_meteorologicos_no_se_leen_como_filas(self):
        self.assertEqual(sum(len(v) for v in self.dias.values()), 45)

    def test_muy_propensa(self):
        dias = F.parsear(BOLETIN_11)
        self.assertEqual(list(dias), ["2026-12-11"])
        muy = [(x["departamento"], x["region"]) for x in dias["2026-12-11"] if x["propension"] == "Muy Propensa"]
        self.assertEqual(muy, [("Beni", "Llanuras"), ("Beni", "Piedemonte"), ("Santa Cruz", "Norte Integrado")])
        self.assertEqual(len(dias["2026-12-11"]), 10)

    def test_nada_despues_del_aviso_meteorologico_se_lee_como_fila(self):
        """Los avisos van detrás de la última tabla. Hoy no traen nada con forma de fila, pero si algún día lo trajeran no es pronóstico de propensión."""
        texto = BOLETIN_11 + "Aviso Meteorológico para la emisión de Alerta N° 2/26\nPANDO AMAZONIA 40 41 20 30 10 20 NO 0 a 0 Muy Propensa\n"
        self.assertEqual(len(F.parsear(texto)["2026-12-11"]), 10)

    def test_texto_sin_tabla_no_inventa_filas(self):
        self.assertEqual(F.parsear("Boletín sin tabla\nAviso Meteorológico para la emisión de Alerta N° 1/26"), {})
        self.assertEqual(F.parsear(""), {})
        self.assertEqual(F.parsear(PORTADA), {})

    def test_el_formato_anterior_sigue_entendiendose(self):
        dias = F.parsear(ANTERIOR)
        self.assertEqual(list(dias), ["2026-11-10"])
        self.assertEqual([(x["departamento"], x["region"], x["propension"]) for x in dias["2026-11-10"]],
                         [("Santa Cruz", "Chiquitania", "Propensa"), ("Santa Cruz", "Valles", "Poco Propensa"), ("La Paz", "Yungas", "Muy Propensa")])
        self.assertEqual(dias["2026-11-10"][0]["tmax"], [36, 42])


class Actualizar(unittest.TestCase):
    """El recorrido completo (PDF → JSON → aviso a Slack), con el texto real del boletín y sin red."""

    def _pdf_falso(self, texto):
        class Pagina:
            def extract_text(self):
                return texto

        class Lector:
            def __init__(self, datos):
                self.pages = [Pagina()]
        return types.SimpleNamespace(PdfReader=Lector)

    def test_guarda_el_pronostico_y_avisa_una_sola_vez(self):
        avisos = []
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(F, "ultimo_pdf", return_value=("20261214", "https://senamhi.gob.bo/x/Pron_Focos_Bolivia_20261214.pdf")), \
                mock.patch.object(F, "_get", return_value=b"%PDF-1.7"), \
                mock.patch.dict(sys.modules, {"pypdf": self._pdf_falso(BOLETIN_14)}):
            r = F.actualizar(d, avisos.append)
            with open(os.path.join(d, "focos_propension.json"), encoding="utf-8") as f:
                guardado = json.load(f)
            self.assertEqual(guardado["boletin"], "20261214")
            self.assertEqual(sorted(guardado["dias"]), ["2026-12-14", "2026-12-15", "2026-12-16"])
            self.assertEqual(guardado["muy_propensa"], {"2026-12-14": [], "2026-12-15": [], "2026-12-16": []})
            self.assertIn("45 filas, 3 días", r)
            self.assertEqual(len(avisos), 1)
            self.assertIn("ninguna región en 'Muy Propensa'", avisos[0])
            self.assertIn("primer boletín leído", avisos[0])
            self.assertEqual(F.actualizar(d, avisos.append), "boletín 20261214 ya procesado")
            self.assertEqual(len(avisos), 1, "el mismo boletín no se vuelve a avisar")

    def _correr(self, carpeta, boletin, texto, avisos):
        with mock.patch.object(F, "ultimo_pdf", return_value=(boletin, f"https://senamhi.gob.bo/x/Pron_Focos_Bolivia_{boletin}.pdf")), \
                mock.patch.object(F, "_get", return_value=b"%PDF-1.7"), \
                mock.patch.dict(sys.modules, {"pypdf": self._pdf_falso(texto)}):
            return F.actualizar(carpeta, avisos.append)

    def test_el_aviso_nombra_las_regiones_muy_propensas_y_solo_el_primero_dice_primer_boletin(self):
        avisos = []
        with tempfile.TemporaryDirectory() as d:
            r = self._correr(d, "20261211", BOLETIN_11, avisos)
            self.assertEqual(r, "boletín 20261211: 10 filas, 1 días, 3 registros 'Muy Propensa'")
            self.assertIn("• 2026-12-11: Llanuras (Beni), Piedemonte (Beni), Norte Integrado (Santa Cruz)", avisos[0])
            self.assertIn("primer boletín leído", avisos[0])
            with open(os.path.join(d, "focos_propension.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["muy_propensa"], {"2026-12-11": ["Llanuras (Beni)", "Piedemonte (Beni)", "Norte Integrado (Santa Cruz)"]})
            self._correr(d, "20261214", BOLETIN_14, avisos)
            self.assertEqual(len(avisos), 2)
            self.assertNotIn("primer boletín leído", avisos[1], "con un boletín anterior ya guardado, el aviso no es el primero")
            self.assertIn("ninguna región en 'Muy Propensa'", avisos[1])

    def test_si_el_boletin_vuelve_a_cambiar_de_formato_falla_con_mensaje_claro(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(F, "ultimo_pdf", return_value=("20261215", "https://senamhi.gob.bo/x.pdf")), \
                mock.patch.object(F, "_get", return_value=b"%PDF-1.7"), \
                mock.patch.dict(sys.modules, {"pypdf": self._pdf_falso("Un boletín con otra estructura\nPANDO: propensa")}):
            with self.assertRaisesRegex(RuntimeError, "no se pudo leer la tabla del boletín"):
                F.actualizar(d, lambda m: None)
            self.assertFalse(os.path.exists(os.path.join(d, "focos_propension.json")), "no se escribe nada si no se entendió el boletín")


if __name__ == "__main__":
    unittest.main()
