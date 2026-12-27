# -*- coding: utf-8 -*-
"""Solo entra a la Sala lo que cuenta una amenaza en curso o un daño a personas (titulares reales del 26–27/12/2026)."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import relevancia as R


class Relevancia(unittest.TestCase):
    def test_lo_que_no_es_un_evento_queda_fuera(self):
        for t, tipo, fal in (("Bolivia: el diario español El País incluye a Cochabamba entre las ciudades navideñas destacadas del mundo", "otra", 0),
                             ("Policía intensifica controles en Oruro y seguirá hasta Año Nuevo", "otra", 0),
                             ("Por qué el fenómeno de El Niño se llama así y cuál es su vínculo con la Navidad", "climatológica", 0),
                             ("Regantes de Calderas harán rogativa por lluvia y que termine la sequía", "climatológica", 13),
                             ("Bolivia suma 91 víctimas de feminicidio en 2026 tras un nuevo caso registrado en El Alto", "antropogénica", 0),
                             ("Santa Cruz concentra el 58% de los accidentes de tránsito en 2026", "antropogénica", 0),
                             ("Denuncian robo y agresiones en una tienda cercana al mercado Mutualista", "antropogénica", 0),
                             ("Último adiós: Despiden al minero fallecido en el norte de La Paz", "hidrológica", 0),
                             ("Automóvil termina volcado dentro de un canal tras un accidente en Santa Cruz", "antropogénica", 0)):
            self.assertFalse(R.es_de_sala(t, tipo, fal), t)

    def test_amenazas_y_danos_entran(self):
        for t, tipo, fal, her in (("Torrencial lluvia provoca riada y deja dos desaparecidos en Chuquisaca", "hidrológica", 0, 0),
                                  ("Ola de calor deja 13 fallecidos en Bermejo y Villa Montes", "meteorológica", 13, 0),
                                  ("Gestión de Riesgo atiende tres emergencias por vientos de hasta 80 km/h en Santa Cruz", "otra", 0, 0),
                                  ("Colisión por alcance deja seis heridos en carretera La Paz–Oruro", "antropogénica", 1, 7),
                                  ("Tras declaratoria de desastre en La Paz, Presidente anuncia más ayuda", "otra", 0, 0),
                                  ("Incendio en una vivienda de La Paz moviliza a vecinos y Bomberos", "tecnológica", 0, 0),
                                  ("SEDES confirma 40 casos de dengue en Santa Cruz", "biológica", 0, 0),
                                  ("Bus embarranca con conductor ebrio: 20 muertos", "antropogénica", 20, 0)):
            self.assertTrue(R.es_de_sala(t, tipo, fal, her), t)

    def test_un_medio_de_otro_pais_no_habla_de_bolivia(self):
        t = "Diez personas lesionadas tras accidente de autobús en San Pablo Tacachico"
        self.assertTrue(R.medio_extranjero("elsalvador.com", t))
        self.assertFalse(R.medio_extranjero("El Deber", t))
        self.assertFalse(R.medio_extranjero("Diario de Chile", "Bolivia: riada deja tres muertos"))

    def test_las_letras_no_se_pierden_al_descargar(self):
        import captacion
        frase = "según el Sedes: circulación cortada"
        self.assertEqual(captacion._texto(frase.encode("cp1252")), frase)
        self.assertEqual(captacion._texto(frase.encode("utf-8")), frase)
        self.assertTrue(captacion._texto("años".encode("utf-8") + "ó".encode("utf-8")[:1]).startswith("años"))

    def test_la_marca_solo_toca_la_prensa(self):
        ev = [{"origen": "prensa", "titulo": "Zofra Cobija obsequia juguetes por Navidad", "categoria": "otra"},
              {"origen": "sismo", "titulo": "Sismo M 2.5", "categoria": "geológica"}]
        self.assertEqual(R.marcar(ev), 1)
        self.assertEqual([e.get("sala") for e in ev], [False, None])


if __name__ == "__main__":
    unittest.main()
