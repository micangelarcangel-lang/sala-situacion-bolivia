# -*- coding: utf-8 -*-
"""Pruebas sin red de la captación ampliada: registro, turnos, puerta del modelo y escritura del estado."""
import os, sys, json, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import sklearn  # noqa
    HAY = True
except Exception:
    HAY = False
import captacion as K
import medios_bolivia as MB

DIA = 86400000


def pagina_de_hoy(url):
    """Página de mentira cuya cabecera declara que la nota se publicó hace una hora (las pruebas de captación no usan la red)."""
    import datetime
    d = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)
    return '<html><head><meta property="article:published_time" content="%s"></head></html>' % d.isoformat()


class Falso:
    """Modelo de mentira: dice «hidrológica» si el título trae «crece» y «ninguno» en lo demás."""
    def predecir(self, textos):
        return [{"tipo": "hidrológica" if "crece" in t else "ninguno", "p_tipo": .8 if "crece" in t else .9, "alt": "", "estado": "ocurrido", "p_estado": .5} for t in textos]


class Registro(unittest.TestCase):
    def test_sin_repetidos_y_con_categoria(self):
        p, c = MB.plano()
        self.assertEqual(len(p), len(c))
        urls = [u.rstrip("/") for u in p.values()]
        self.assertEqual(len(urls), len(set(urls)), "dos nombres apuntan al mismo portal")
        self.assertTrue({"prensa", "television", "radio", "oficial", "gobernacion", "sedes"} <= set(c.values()))
        self.assertTrue(all(u.startswith("https://") for u in urls))

    def test_el_nucleo_existe_y_los_originales_siguen(self):
        self.assertFalse(MB.NUCLEO - set(K.PORTALES), "hay portales del núcleo que no están registrados")
        for n in ("La Razón", "SENAMHI", "SEDES La Paz", "Unitel"):
            self.assertIn(n, K.PORTALES)
        self.assertGreater(len(K.PORTALES), 100)


class Turnos(unittest.TestCase):
    def setUp(self):
        self.P = {"A": "https://a", "B": "https://b", "C": "https://c", "D": "https://d", "E": "https://e"}

    def test_nucleo_siempre_y_los_nunca_leidos_primero(self):
        previo = {"C": {"ultima": 100}, "D": {"ultima": 50}}
        sel = K.seleccionar(previo, 1000, self.P, nucleo={"A"}, tope=2)
        self.assertEqual(sel[0], "A")
        self.assertEqual(sel[1:], ["B", "E"])          # B y E nunca se leyeron

    def test_luego_los_mas_antiguos(self):
        previo = {n: {"ultima": u} for n, u in (("B", 300), ("C", 100), ("D", 200), ("E", 400))}
        self.assertEqual(K.seleccionar(previo, 1000, self.P, nucleo={"A"}, tope=2), ["A", "C", "D"])

    def test_direccion_corregida_borra_el_historial_de_fallos(self):
        ahora = 10 * DIA
        previo = {"B": {"ultima": ahora - 3600000, "fallos": K.FALLOS_PAUSA, "url": "https://b-viejo"}}
        self.assertIn("B", K.seleccionar(previo, ahora, self.P, nucleo=set(), tope=10))       # la dirección cambió: se lee de inmediato
        previo["B"]["url"] = "https://b"
        self.assertNotIn("B", K.seleccionar(previo, ahora, self.P, nucleo=set(), tope=10))    # misma dirección: sigue en pausa

    def test_portal_caido_se_reintenta_una_vez_al_dia(self):
        ahora = 10 * DIA
        previo = {"B": {"ultima": ahora - 3600000, "fallos": K.FALLOS_PAUSA}, "C": {"ultima": ahora - 2 * DIA, "fallos": K.FALLOS_PAUSA}}
        sel = K.seleccionar(previo, ahora, self.P, nucleo=set(), tope=10)
        self.assertNotIn("B", sel)                      # falló hace una hora: se deja descansar
        self.assertIn("C", sel)                         # hace dos días: se reintenta


class Puerta(unittest.TestCase):
    def test_palabras_clave_pasan_sin_modelo(self):
        r = K.puerta(["Vuelco de bus deja dos heridos", "Real Oruro empata con Bolívar"], ["a", "b"], None)
        self.assertEqual(r[0][:2], (True, "regla"))
        self.assertFalse(r[1][0])

    def test_el_modelo_rescata_lo_que_las_palabras_no_ven(self):
        t = ["El Mamoré crece sin parar y preocupa a las comunidades", "Real Oruro empata con Bolívar"]
        r = K.puerta(t, t, Falso())
        self.assertEqual(r[0], (True, "modelo", "hidrológica"))
        self.assertFalse(r[1][0])

    def test_umbral(self):
        t = ["El río crece"]
        self.assertTrue(K.puerta(t, t, Falso(), umbral=.7)[0][0])
        self.assertFalse(K.puerta(t, t, Falso(), umbral=.9)[0][0])

    @unittest.skipUnless(HAY, "falta scikit-learn")
    def test_modelo_real_no_deja_pasar_deportes_y_si_un_incendio(self):
        m = K._modelo()
        self.assertIsNotNone(m)
        r = K.puerta(["Real Oruro empata 1 a 1 con Nacional Potosí", "Bolívar vence a The Strongest en el clásico paceño"] * 2, ["Real Oruro empata 1 a 1 con Nacional Potosí", "Bolívar vence a The Strongest en el clásico paceño"] * 2, m)
        self.assertFalse(any(x[0] for x in r))


class Captar(unittest.TestCase):
    def setUp(self):
        self.orig = (K.captar_portal, K.captar_redes, K._modelo, K._navegador, K._leer_pagina)
        K._leer_pagina = pagina_de_hoy
        notas = {"Portal1": [("Vuelco de bus deja dos fallecidos en la ruta", "https://p1/a?x=1", 0), ("El Mamoré crece sin parar y preocupa a las comunidades", "https://p1/b", 0),
                             ("Real Oruro empata con Bolívar", "https://p1/c", 0)],
                 "Portal2": []}
        K.captar_portal = lambda n, b, h: (n, notas.get(n, []), "rss /feed" if notas.get(n) else "", 0.1, "" if notas.get(n) else "el portal rechaza la lectura: URLError")
        K.captar_redes = lambda n, b, h: (n, [], {}, {})
        K._modelo = lambda: Falso()
        K._navegador = lambda p, h, tope_s=0: ({}, "navegador (prueba)")
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        K.captar_portal, K.captar_redes, K._modelo, K._navegador, K._leer_pagina = self.orig

    def test_captacion_completa(self):
        P = {"Portal1": "https://p1", "Portal2": "https://p2"}
        ev, msg = K.captar(self.dir, None, 72, log=lambda *a: None, portales=P)
        self.assertEqual(len(ev), 2, msg)
        por_via = {e["filtro"] for e in ev}
        self.assertEqual(por_via, {"regla", "modelo"})
        rescatada = [e for e in ev if e["filtro"] == "modelo"][0]
        self.assertEqual(rescatada["tipo"], "hidrológica")          # las palabras daban «otra»; el modelo le pone tipo
        st = json.load(open(os.path.join(self.dir, "captacion_estado.json"), encoding="utf-8"))
        self.assertEqual(st["ejecucion"]["rescatadas_por_modelo"], 1)
        self.assertEqual(st["portales"]["Portal1"]["por_modelo"], 1)
        self.assertEqual(st["portales"]["Portal1"]["fallos"], 0)
        self.assertEqual(st["portales"]["Portal2"]["fallos"], 1)
        # segunda ejecución: el portal caído suma otro fallo y el estado previo se conserva
        K.captar(self.dir, None, 72, log=lambda *a: None, portales=P)
        st2 = json.load(open(os.path.join(self.dir, "captacion_estado.json"), encoding="utf-8"))
        self.assertEqual(st2["portales"]["Portal2"]["fallos"], 2)

    def test_notas_repetidas_entre_portales_cuentan_una_vez(self):
        notas = [("Incendio forestal arrasa 300 hectáreas", "https://x/n?utm=1", 0)]
        K.captar_portal = lambda n, b, h: (n, notas, "rss", 0.1, "")
        ev, _ = K.captar(self.dir, None, 72, log=lambda *a: None, portales={"A": "https://a", "B": "https://b"})
        self.assertEqual(len(ev), 1)


class AutodescubrimientoRss(unittest.TestCase):
    def test_feeds_declarados_en_la_pagina(self):
        h = ('<html><head><link rel="alternate" type="application/rss+xml" href="/noticias/feed/"></head><body>'
             '<a href="/rss-abi/feed.xml">RSS ABI</a><a href="https://otro.com/feed">ajeno</a><a href="/contacto">c</a><a href="#">x</a></body></html>')
        r = K._feeds_en_pagina(h, "https://abi.bo/rss-abi/")
        self.assertEqual(r, ["https://abi.bo/noticias/feed/", "https://abi.bo/rss-abi/feed.xml"])

    def test_rss_usa_el_feed_descubierto_si_las_rutas_fijas_fallan(self):
        orig = K._get
        feed = '<rss><channel><item><title>Incendio en el Beni</title><link>https://abi.bo/n/1</link><pubDate>Fri, 04 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>'
        def falso(url, t=10, n=2_500_000):
            if url == "https://abi.bo/":
                return '<link rel="alternate" type="application/rss+xml" href="/boletin.xml">'
            if url == "https://abi.bo/boletin.xml":
                return feed
            raise OSError("no")
        K._get = falso
        try:
            out, met = K._rss("https://abi.bo")
        finally:
            K._get = orig
        self.assertEqual(out[0][0], "Incendio en el Beni"); self.assertIn("descubierto", met)


class PortalesBloqueados(unittest.TestCase):
    def test_los_portales_sin_lectura_se_leen_por_google_con_site(self):
        import fuentes_extra as F
        d = tempfile.mkdtemp()
        json.dump({"portales": {"ABI": {"url": "https://abi.bo", "fallos": 8, "categoria": "agencia"}, "Unitel": {"url": "https://unitel.bo", "fallos": 0},
                                "Gob. Cochabamba": {"url": "https://gobernaciondecochabamba.bo", "fallos": 3, "categoria": "gobernacion"}}}, open(os.path.join(d, "captacion_estado.json"), "w"))
        self.assertEqual([h for _, h in F.portales_bloqueados(d)], ["abi.bo", "gobernaciondecochabamba.bo"])
        qs = []
        def buscar(q, h, geo=None, max_items=0):
            qs.append(q)
            return ([{"titulo": "ABI informa de lluvias en Beni - ABI", "fuente": "ABI"}] if "abi.bo" in q else []), "ok"
        notas, msg = F.prensa_bloqueada(d, None, 72, buscar=buscar, workers=1)
        self.assertEqual(sorted(qs), ["site:abi.bo", "site:gobernaciondecochabamba.bo"])
        self.assertEqual(len(notas), 1); self.assertTrue(notas[0]["via"].startswith("google-site:")); self.assertIn("1/2", msg)


if __name__ == "__main__":
    unittest.main()


class Regional(unittest.TestCase):
    def test_consultas_cubren_departamentos_familias_y_enfermedades(self):
        import fuentes_extra as F
        q = F.consultas_regionales()
        self.assertEqual(len(q), 9 * 5 + len(F.EPIDEMIO))
        self.assertEqual(len({x[0] for x in q}), len(q))
        self.assertTrue(any('"Beni"' in x[0] and "dengue" in x[0] for x in q))

    def test_prensa_regional_une_sin_repetir_y_cuenta_fallos(self):
        import fuentes_extra as F
        def buscar(q, h, geo=None, max_items=0):
            if "Pando" in q:
                return [], "búsqueda en vivo no disponible (Timeout)"
            return [{"titulo": "Desborde en el Mamoré - Unitel", "fuente": "Unitel"}], "ok"
        notas, msg = F.prensa_regional(None, 72, buscar=buscar, workers=2)
        self.assertEqual(len(notas), 1)                      # la misma nota de la misma fuente cuenta una vez
        self.assertIn("5 fallidas", msg)


class Descubrimiento(unittest.TestCase):
    def test_candidatos_exigen_todas_las_palabras_distintivas_y_excluyen_redes(self):
        r = K.candidatos_dominio("SEDES Beni", ["https://sedeslapaz.gob.bo", "https://www.facebook.com/sedesbeni", "https://sedes.beni.gob.bo/x"])
        self.assertEqual(r, ["https://sedes.beni.gob.bo"])
        self.assertEqual(K.candidatos_dominio("Radio Illimani", ["https://onlineradiobox.com/bo/illimani/", "https://www.facebook.com/radioillimani"]), [])

    def test_descubrir_solo_acepta_si_la_lectura_trae_notas(self):
        buscar = lambda q: ["https://noexiste-x.bo/a", "https://radioilimani.bo/inicio"]
        def leer(n, u, h):
            return (n, [("t%d" % i, "https://radioilimani.bo/%d" % i, 0) for i in range(5)], "rss", 0.1, "") if "radioilimani" in u else (n, [], "", 0.1, "x")
        self.assertEqual(descubrir(K, "Radio Ilimani", buscar, leer)[0], "https://radioilimani.bo")
        self.assertEqual(descubrir(K, "Radio Ilimani", buscar, lambda n, u, h: (n, [("a", "https://x/1", 0)], "rss", 0.1, ""))[0], None)   # solo 1 nota: no se acepta

    def test_captar_guarda_dominio_descubierto_y_no_repite_en_una_semana(self):
        orig = (K.captar_portal, K.captar_redes, K._modelo, K._navegador, K.descubrir_dominio, K.CATEGORIA, K._leer_pagina)
        llam = []
        try:
            K._leer_pagina = pagina_de_hoy
            K.captar_portal = lambda n, b, h: (n, [], "", 0.1, "el portal rechaza la lectura: URLError <urlopen error [Errno -2] Name or service not known>")
            K.captar_redes = lambda n, b, h: (n, [], {}, {})
            K._modelo = lambda: None; K._navegador = lambda p, h, tope_s=0: ({}, "")
            K.CATEGORIA = dict(K.CATEGORIA, Muerto="radio")
            def desc(n, h):
                llam.append(n); return "https://vivo.bo", [("Incendio forestal en el Beni", "https://vivo.bo/1", 0), ("Vuelco de bus deja heridos", "https://vivo.bo/2", 0), ("Clima", "https://vivo.bo/3", 0)]
            K.descubrir_dominio = desc
            d = tempfile.mkdtemp()
            ev, _ = K.captar(d, None, 72, log=lambda *a: None, portales={"Muerto": "https://muerto.bo"})
            self.assertEqual(llam, ["Muerto"])
            self.assertEqual(json.load(open(os.path.join(d, "portales_descubiertos.json")))["urls"]["Muerto"], "https://vivo.bo")
            self.assertEqual(len(ev), 2)                                      # las dos notas de peligro del sitio recién descubierto pasan por la puerta
            st = json.load(open(os.path.join(d, "captacion_estado.json"), encoding="utf-8"))
            self.assertEqual(st["portales"]["Muerto"]["url"], "https://vivo.bo"); self.assertEqual(st["portales"]["Muerto"]["fallos"], 0)
            K.captar(d, None, 72, log=lambda *a: None, portales={"Muerto": "https://muerto.bo"})
            self.assertEqual(llam, ["Muerto"])                                # ya descubierto: no se vuelve a buscar
        finally:
            K.captar_portal, K.captar_redes, K._modelo, K._navegador, K.descubrir_dominio, K.CATEGORIA, K._leer_pagina = orig


def descubrir(K, n, buscar, leer):
    return K.descubrir_dominio(n, 72, buscar=buscar, leer=leer)
