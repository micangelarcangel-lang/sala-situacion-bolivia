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
        est, avisos = {"fuentes": {"a": {"leidos": 1}, "b": {"leidos": 1}, "caida": {"leidos": 0}}}, []        # fuentes ya conocidas: lo nuevo que publiquen sí se avisa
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
            self.assertIn(EF.grupo_de(f), EF.GRUPOS)

    def test_lista_oficial_del_usuario_esta_registrada(self):
        """Direcciones indicadas por el Dr. Quispe el 05/12/2026: los 9 SEDES, las entidades nacionales, los organismos internacionales y las ONG."""
        por_id = {f["id"]: f for f in EF.FUENTES}
        urls = lambda i: " ".join((por_id[i].get("paginas") or []) + [por_id[i].get("pagina", "")])
        deps = {por_id[i]["dep"] for i in por_id if por_id[i].get("grupo") == "sedes"}
        self.assertEqual(deps, set(EF.DEPS))                                              # un SEDES por departamento
        for i, frag in [("sedes-lp", "sedeslapaz.gob.bo"), ("sedes-scz", "sedescz.gob.bo"), ("sedes-scz", "ciudadano.santacruz.gob.bo/sedes/servicios"),
                        ("sedes-tja", "tarija.gob.bo/gobierno/servicios-departamentales/sedes"), ("sedes-ben", "beni.gob.bo/unidades-desconcentradas"), ("sedes-pan", "pando.gob.bo/sedes"),
                        ("msd-dge", "jdownloads/category/57-direccion-de-epidemiologia"), ("msd-ugred", "jdownloads/category/52-unidad-de-gestion-de-riesgos-emergencias-y-desastres"),
                        ("snis-ve", "snis.minsalud.gob.bo"), ("inlasa", "inlasa.gob.bo"), ("cenetrop", "cenetrop.org.bo"), ("videci", "defensacivil.gob.bo"), ("asuss", "asuss.gob.bo"),
                        ("ops-bol", "paho.org/es/bolivia"), ("onu-bol", "bolivia.un.org/es"), ("grus", "grus.org.bo/gestionderiesgodedesastres"), ("oras", "orasconhu.org"),
                        ("cruz-roja", "ifrc.org/es/national-societies-directory/cruz-roja-boliviana"), ("practical-action", "practicalaction.org")]:
            self.assertIn(frag, urls(i), i)
        self.assertEqual({EF.grupo_de(por_id[i]) for i in ("ops-bol", "onu-bol", "grus", "oras")}, {"internacional"})
        self.assertEqual({EF.grupo_de(por_id[i]) for i in ("cruz-roja", "practical-action")}, {"ong"})
        self.assertFalse(any("sedessantacruz" in u or "sedes.tarija" in u or "sedes.beni" in u or "sedesbeni" in u for u in " ".join(urls(i) for i in por_id).split()))   # las direcciones que no existen

    def test_fuente_nueva_entra_como_linea_base_sin_avisar_y_luego_si(self):
        avisos = []
        def lector(f, previos):
            n = 2 if previos.get("ronda2") else 1
            its = [{"id": "epi:n:%d" % i, "fuente": "N", "fuente_id": "n", "ambito": "Bolivia", "titulo": "Alerta %d" % i, "fecha": "2026-12-0%d" % i, "url": "https://x/n%d" % i, "resumen": "",
                    "menciona_bolivia": True, "enfermedades": [], "departamentos": []} for i in range(1, n + 1)]
            return its, {"nombre": "N", "ambito": "Bolivia", "leidos": len(its), "error": "", "fallos": 0}
        est, F = {"documentos": [{"id": "viejo", "url": "https://x/viejo", "fuente_id": "otra", "ambito": "Bolivia", "titulo": "Viejo", "fecha": "2026-11-01"}]}, [{"id": "n", "nombre": "N", "ambito": "Bolivia"}]
        EF.recuperar(est, datetime.date(2026, 12, 5), avisos.append, primera=False, fuentes=F, lector=lector)
        self.assertEqual(avisos, [])                                       # primera lectura de la fuente: línea base
        EF.recuperar(est, datetime.date(2026, 12, 5), avisos.append, primera=False, fuentes=F, lector=lambda f, p: lector(f, dict(p, ronda2=1)))
        self.assertEqual(len(avisos), 1)                                   # lo que publique después, sí

    def test_una_fuente_muy_activa_no_desplaza_a_las_demas(self):
        muchos = [{"id": "epi:a:%d" % i, "fuente": "A", "fuente_id": "a", "ambito": "Bolivia", "titulo": "Boletín %d" % i, "fecha": "2026-11-%02d" % (i % 28 + 1), "url": "https://x/a%d" % i, "resumen": "",
                   "menciona_bolivia": True, "enfermedades": [], "departamentos": []} for i in range(60)]
        uno = [{"id": "epi:b:1", "fuente": "B", "fuente_id": "b", "ambito": "Bolivia", "titulo": "Alerta", "fecha": "2026-01-02", "url": "https://x/b1", "resumen": "", "menciona_bolivia": True, "enfermedades": [], "departamentos": []}]
        lector = lambda f, p: ((muchos if f["id"] == "a" else uno), {"nombre": f["nombre"], "ambito": "Bolivia", "leidos": 1, "error": "", "fallos": 0})
        est = {}
        EF.recuperar(est, datetime.date(2026, 12, 5), None, primera=True, fuentes=[{"id": "a", "nombre": "A", "ambito": "Bolivia"}, {"id": "b", "nombre": "B", "ambito": "Bolivia"}], lector=lector)
        por = {}
        for d in est["documentos"]:
            por[d["fuente_id"]] = por.get(d["fuente_id"], 0) + 1
        self.assertEqual(por, {"a": 15, "b": 1})

    def test_varias_direcciones_se_prueban_hasta_que_una_entrega_boletines(self):
        from unittest import mock
        js = "<html><body><div id='app'></div><script>cargar()</script></body></html>"
        con = '<html><body><a href="/boletines/48">Boletín epidemiológico semana 48 de 2026</a></body></html>'
        def get(u, **k):
            if "caida" in u:
                raise RuntimeError("URLError: Name or service not known")
            return js if "solojs" in u else con
        F = {"id": "x", "nombre": "X", "ambito": "Bolivia", "dep": "Santa Cruz", "grupo": "sedes", "paginas": ["https://caida.bo/", "https://solojs.bo/", "https://buena.bo/"]}
        with mock.patch.object(EF, "_get", get):
            items, est = EF.leer_fuente(F, {})
        self.assertEqual(est["url"], "https://buena.bo/"); self.assertTrue(est["responde"]); self.assertEqual(est["leidos"], 1); self.assertEqual(est["grupo"], "sedes"); self.assertEqual(est["dep"], "Santa Cruz")
        self.assertEqual(items[0]["departamentos"], ["Santa Cruz"])        # el SEDES publica sobre su departamento aunque el título no lo diga
        with mock.patch.object(EF, "_get", get):
            _, e2 = EF.leer_fuente(dict(F, paginas=["https://solojs.bo/"]), {})
            _, e3 = EF.leer_fuente(dict(F, paginas=["https://caida.bo/"]), {})
        self.assertTrue(e2["responde"]); self.assertIn("responde pero sin boletines", e2["error"]); self.assertEqual(e2["leidos"], 0)
        self.assertFalse(e3["responde"]); self.assertIn("Name or service", e3["error"])                   # no responde ≠ responde sin boletines


if __name__ == "__main__":
    unittest.main()
