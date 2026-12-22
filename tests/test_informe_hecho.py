# -*- coding: utf-8 -*-
"""El informe técnico de hecho no puede tratar un incendio como un choque: lo propio de tránsito solo sale en tránsito, y una causa solo se muestra si la nota la dice."""
import os
import re
import unittest

HTML = open(os.path.join(os.path.dirname(__file__), "..", "docs", "informe.html"), encoding="utf-8").read()


class InformeDeHecho(unittest.TestCase):
    def test_vehiculos_solo_en_transito(self):
        self.assertIn("(transit&&FI&&FI.vehiculos&&FI.vehiculos.length?'<tr><th>Vehículos</th>", HTML)
        self.assertIn("(transit&&FI&&FI.vehiculos&&FI.vehiculos.length?\", en el que estuvieron involucrados", HTML)

    def test_la_causa_no_es_una_negacion(self):
        """«los informes preliminares no dan cuenta de las causas» se leía como «Causa preliminar mencionada»."""
        self.assertIn("var NEGA=", HTML)
        self.assertIn("Causa:</b> no determinada en las notas revisadas", HTML)
        self.assertIn("transit||CAUSA_GRAL.test(FI.causa)", HTML)
        rx = re.search(r"var NEGA=/(.*?)/i;", HTML).group(1)
        self.assertTrue(re.search(rx, "informes preliminares no dan cuenta sobre las causas de esta tragedia", re.I))
        self.assertTrue(re.search(rx, "se investigan las causas", re.I))
        self.assertFalse(re.search(rx, "el incendio se habría originado por un cortocircuito", re.I))

    def test_tipo_de_hecho_por_el_texto(self):
        for palabra in ("Incendio estructural", "Explosión", "Fuga de gas", "Movimiento de masa", "Inundación", "Sismo", "Bloqueo"):
            self.assertIn('"' + palabra + '"', HTML)

    def test_ciudad_de_la_paz_y_zona(self):
        self.assertIn('m==="Nuestra Señora de La Paz"?"Ciudad de La Paz":m', HTML)
        self.assertIn("function zonaDe(", HTML)

    def test_todas_las_notas_y_cobertura_por_medio(self):
        self.assertIn('S.cargar("prensa_medios.json")', HTML)
        self.assertIn("Cobertura por medio", HTML)
        self.assertIn("function canonMedio(", HTML)

    def test_mapa_sin_glifos_que_el_pdf_no_dibuja(self):
        self.assertNotIn("N ↑", HTML)                                   # la flecha salía como «N ?» en el PDF
        self.assertIn("etq:ciudadMun", HTML)                            # municipios vecinos rotulados y el del hecho resaltado
        self.assertIn('" · referencia"', HTML)                          # el punto es el centro urbano: así se rotula, no con el nombre del barrio

    def test_secciones_largas_se_parten_entre_paginas(self):
        self.assertIn(".sec.lg{break-inside:auto}", HTML)
        self.assertIn('<div class="sec lg"><h2>5. Cronología', HTML)
        self.assertIn('<div class="sec lg"><h2>8. Fuentes', HTML)


if __name__ == "__main__":
    unittest.main()
