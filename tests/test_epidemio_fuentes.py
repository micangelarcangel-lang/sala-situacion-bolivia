# -*- coding: utf-8 -*-
"""Pruebas sin red de la recuperación epidemiológica institucional."""
import os, sys, io, json, tempfile, datetime, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import epidemio_fuentes as EF
import unificar

RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>
<item><title>Alerta epidemiológica: sarampión en las Américas</title><link>https://x/a</link><pubDate>Tue, 24 Nov 2026 10:00:00 GMT</pubDate><description>&lt;p&gt;Casos en Bolivia y Brasil&lt;/p&gt;</description></item>
<item><title>Resultados deportivos de la semana</title><link>https://x/b</link><pubDate>Mon, 23 Nov 2026 10:00:00 GMT</pubDate><description>Fútbol</description></item>
</channel></rss>"""

HTML = """<html><body>
<a href="/docs/boletin-epidemiologico-se-47.pdf">Boletín epidemiológico SE 47 (16 al 22 de noviembre de 2026)</a>
<a href="/docs/boletin-epidemiologico-se-46.pdf">Boletín epidemiológico SE 46</a>
<a href="/contacto">Contacto</a>
<a href="/noticias/alerta-dengue">Alerta por dengue en Santa Cruz</a></body></html>"""


def pdf_de_prueba(texto):
    from reportlab.pdfgen import canvas
    b = io.BytesIO(); c = canvas.Canvas(b)
    y = 800
    for ln in texto:
        c.drawString(40, y, ln); y -= 18
    c.save()
    return b.getvalue()


class T(unittest.TestCase):
    def test_fechas(self):
        self.assertEqual(EF.fecha_de("Tue, 24 Nov 2026 10:00:00 GMT"), "2026-11-24")
        self.assertEqual(EF.fecha_de("publicado el 5 de octubre de 2026"), "2026-10-05")
        self.assertEqual(EF.fecha_de("alerta-16-octubre-2026"), "2026-10-16")
        self.assertEqual(EF.fecha_de("2026-11-24T10:00:00Z"), "2026-11-24")
        self.assertEqual(EF.fecha_de("sin fecha"), "")

    def test_rss_limpia_html_y_fecha(self):
        it = EF.items_rss(RSS)
        self.assertEqual(len(it), 2)
        self.assertEqual(it[0][2], "2026-11-24")
        self.assertIn("Bolivia", it[0][3]); self.assertNotIn("<p>", it[0][3])

    def test_enlaces_de_pagina(self):
        it = EF.items_pagina(HTML, "https://www.sedes.gob.bo/inicio")
        urls = [u for _, u, _, _ in it]
        self.assertIn("https://www.sedes.gob.bo/docs/boletin-epidemiologico-se-47.pdf", urls)
        self.assertIn("https://www.sedes.gob.bo/noticias/alerta-dengue", urls)
        self.assertNotIn("https://www.sedes.gob.bo/contacto", urls)
        self.assertEqual(it[0][2], "2026-11-22")          # fin del período del boletín

    def test_pdf_enfermedades_departamentos_y_semana(self):
        pdf = pdf_de_prueba(["Boletin Epidemiologico Semana Epidemiologica N 47", "En Santa Cruz se observa un incremento de casos de dengue en Santa Cruz y Beni.",
                             "Se notificaron nuevos casos de sarampion en Beni. El dengue sigue en descenso en La Paz." * 1,
                             "Este documento contiene suficiente texto para superar el minimo de lectura del resumen automatico del boletin semanal de vigilancia."])
        r = EF.resumir_pdf(pdf)
        self.assertIsNotNone(r)
        self.assertIn("dengue", r["enfermedades"])
        self.assertEqual(r["semana"], 47)
        self.assertIn("Santa Cruz", r["departamentos"])

    def test_items_de_menu_no_son_boletines(self):
        h = '<a href="/m">Epidemiológica</a><a href="/c">Comunicados Oficiales del MSyD</a><a href="/d/b.pdf">Boletín epidemiológico SE 47</a>'
        self.assertEqual([x[0] for x in EF.items_pagina(h, "https://x.bo/")], ["Boletín epidemiológico SE 47"])

    def test_pdf_sin_texto_no_inventa(self):
        self.assertIsNone(EF.resumir_pdf(pdf_de_prueba(["x"])))

    def test_recuperar_funde_sin_repetir_y_guarda_estado(self):
        def lector(f, previos):
            if f["id"] == "caida":
                raise RuntimeError("HTTP 403")
            it = {"id": "epi:" + f["id"] + ":1", "fuente": f["nombre"], "fuente_id": f["id"], "ambito": f["ambito"], "titulo": "Alerta de sarampión", "fecha": "2026-11-24", "url": "https://x/" + f["id"],
                  "resumen": "Casos.", "menciona_bolivia": f["ambito"] == "Bolivia", "enfermedades": ["sarampión"], "departamentos": ["Beni"] if f["ambito"] == "Bolivia" else []}
            return [it], {"nombre": f["nombre"], "ambito": f["ambito"], "leidos": 1, "error": "", "fallos": 0}
        F = [{"id": "a", "nombre": "A", "ambito": "Bolivia"}, {"id": "b", "nombre": "B", "ambito": "Mundial"}, {"id": "caida", "nombre": "C", "ambito": "Región"}]
        est, avisos = {}, []
        m = EF.recuperar(est, datetime.date(2026, 12, 3), avisos.append, primera=False, fuentes=F, lector=lector)
        self.assertEqual(len(est["documentos"]), 2)
        self.assertEqual(est["fuentes"]["caida"]["fallos"], 1)
        self.assertIn("2/3", m)
        self.assertEqual(len(avisos), 1)                                   # solo lo que toca a Bolivia
        EF.recuperar(est, datetime.date(2026, 12, 3), avisos.append, primera=False, fuentes=F, lector=lector)
        self.assertEqual(len(est["documentos"]), 2)                        # no se duplican
        self.assertEqual(len(avisos), 1)                                   # ni se avisa dos veces
        self.assertEqual(est["fuentes"]["caida"]["fallos"], 2)

    def test_se_purgan_restos_sin_fecha_de_fuentes_leidas(self):
        est = {"documentos": [{"id": "x", "url": "https://m/menu", "fuente_id": "msd", "ambito": "Bolivia", "titulo": "Epidemiológica", "fecha": "", "detectado": "2026-12-01"}]}
        lector = lambda f, p: ([{"id": "epi:msd:1", "fuente": "M", "fuente_id": "msd", "ambito": "Bolivia", "titulo": "Boletín SE 47", "fecha": "2026-11-24", "url": "https://m/b.pdf", "resumen": "", "menciona_bolivia": True, "enfermedades": [], "departamentos": []}], {"leidos": 1, "error": "", "fallos": 0})
        EF.recuperar(est, datetime.date(2026, 12, 3), None, primera=True, fuentes=[{"id": "msd", "nombre": "M", "ambito": "Bolivia"}], lector=lector)
        self.assertEqual([d["url"] for d in est["documentos"]], ["https://m/b.pdf"])

    def test_primera_carga_no_avisa(self):
        avisos = []
        lector = lambda f, p: ([{"id": "epi:a:1", "fuente": "A", "fuente_id": "a", "ambito": "Bolivia", "titulo": "t", "fecha": "2026-11-24", "url": "https://x/1", "resumen": "", "menciona_bolivia": True,
                                 "enfermedades": [], "departamentos": []}], {"leidos": 1, "error": "", "fallos": 0})
        EF.recuperar({}, datetime.date(2026, 12, 3), avisos.append, primera=True, fuentes=[{"id": "a", "nombre": "A", "ambito": "Bolivia"}], lector=lector)
        self.assertEqual(avisos, [])

    def test_unificar_incluye_documentos_con_departamentos_y_sin_repetir_boletin(self):
        d = tempfile.mkdtemp()
        est = {"boletines": [{"semana": 41, "periodo": "11 de octubre al 17 de octubre 2026", "url": "u", "frases": []}], "internacional": [],
               "documentos": [{"id": "epi:sedes:1", "fuente": "SEDES Santa Cruz", "fuente_id": "sedes-scz", "ambito": "Bolivia", "titulo": "Alerta por dengue en Santa Cruz", "fecha": "2026-11-30", "url": "https://s/1",
                               "resumen": "Incremento de casos", "menciona_bolivia": True, "enfermedades": ["dengue"], "departamentos": ["Santa Cruz"]},
                              {"id": "epi:msd:41", "fuente": "MSyD", "fuente_id": "msd", "ambito": "Bolivia", "titulo": "Boletín SE 41", "fecha": "2026-10-20", "url": "https://s/2", "semana": 41, "departamentos": []},
                              {"id": "epi:cdc:1", "fuente": "CDC", "fuente_id": "cdc-han", "ambito": "Mundial", "titulo": "HAN: measles", "fecha": "2026-11-20", "url": "https://c/1", "departamentos": ["La Paz"], "menciona_bolivia": False}]}
        json.dump(est, open(os.path.join(d, "epidemio_oficial.json"), "w"))
        ev = unificar.desde_epi(d)
        ids = {e["id"]: e for e in ev}
        self.assertIn("epi:sedes:1", ids); self.assertEqual(ids["epi:sedes:1"]["departamentos"], ["Santa Cruz"])
        self.assertNotIn("epi:msd:41", ids)                                 # ya está como boletín MSyD
        self.assertEqual(ids["epi:cdc:1"]["departamentos"], [])             # «La Paz» fuera de Bolivia no se ubica
        self.assertTrue(ids["epi:cdc:1"]["internacional"])

    def test_fuentes_validas(self):
        ids = [f["id"] for f in EF.FUENTES]
        self.assertEqual(len(ids), len(set(ids)))
        for f in EF.FUENTES:
            self.assertTrue(f.get("pagina") or f.get("feed") or f.get("paginas")); self.assertIn(f["ambito"], ("Bolivia", "Región", "Mundial"))


if __name__ == "__main__":
    unittest.main()
