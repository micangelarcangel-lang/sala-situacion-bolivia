# -*- coding: utf-8 -*-
"""Pruebas sin red de la fecha real de las notas de prensa: una nota sin fecha en su feed NO se sella con la hora de lectura
(la muerte de un artista ocurrida semanas antes figuraba como «hoy» porque una portada la seguía enlazando)."""
import os, sys, json, time, tempfile, unittest, datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fecha_nota as FN
import captacion as K
import unificar as U

HORA, DIA = 3600000, 86400000
LP = FN.LP
UTC = datetime.timezone.utc


def ms(a, m, d, h=0):
    return int(datetime.datetime(a, m, d, h, tzinfo=LP).timestamp() * 1000)


def meta(iso, nombre="article:published_time"):
    return '<html><head><meta property="og:title" content="t"><meta property="%s" content="%s"></head></html>' % (nombre, iso)


class EnUrl(unittest.TestCase):
    def test_formatos_de_los_portales(self):
        self.assertEqual(FN.en_url("https://correodelsur.com/genteflash/20261129/fallece-walter.html"), ms(2026, 11, 29, 12))
        self.assertEqual(FN.en_url("https://unitel.bo/noticias/2026/12/20/choque"), ms(2026, 12, 20, 12))
        self.assertEqual(FN.en_url("https://x.bo/2026-12-05-incendio?utm=20250101"), ms(2026, 12, 5, 12))
        self.assertEqual(FN.en_url("https://elpais.bo/nacional/20261021_bosques-por-una-hectarea"), ms(2026, 10, 21, 12))

    def test_sin_fecha_o_fecha_imposible(self):
        for u in ("https://reduno.com.bo/noticias/tragedia-en-la-carretera", "https://x.bo/n/524932", "https://x.bo/20261345/a",
                  "https://x.bo/2026/11/titulo", "https://x.bo/id-202611291234", ""):
            self.assertEqual(FN.en_url(u), 0, u)


class EnPagina(unittest.TestCase):
    AHORA = ms(2026, 12, 20, 9)

    def test_meta_de_publicacion(self):
        self.assertEqual(FN.en_pagina(meta("2026-11-29T11:00:00-04:00"), self.AHORA), ms(2026, 11, 29, 11))
        self.assertEqual(FN.en_pagina('<meta content="2026-11-29T11:00:00-0400" name="pubdate">', self.AHORA), ms(2026, 11, 29, 11))

    def test_json_ld_y_time(self):
        j = '<script type="application/ld+json">{"@type":"NewsArticle","datePublished":"2026-11-30T08:11:00+00:00","dateModified":"2026-12-19T10:00:00+00:00"}</script>'
        self.assertEqual(FN.en_pagina(j, self.AHORA), int(datetime.datetime(2026, 11, 30, 8, 11, tzinfo=UTC).timestamp() * 1000))
        self.assertEqual(FN.en_pagina('<time itemprop="datePublished" datetime="2026-11-28 12:00:00">', self.AHORA), ms(2026, 11, 28, 12))   # sin desfase: hora de La Paz

    def test_ignora_modificacion_futuro_y_paginas_sin_fecha(self):
        self.assertEqual(FN.en_pagina(meta("2026-12-19T10:00:00-04:00", "article:modified_time"), self.AHORA), 0)    # modificada no es publicada
        self.assertEqual(FN.en_pagina(meta("2027-06-01T10:00:00-04:00"), self.AHORA), 0)                           # del futuro: no es creíble
        self.assertEqual(FN.en_pagina("<html></html>", self.AHORA), 0)


class Resolver(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.ahora = ms(2026, 12, 20, 9)
        self.reg = FN.Registro(self.dir, self.ahora)

    def test_la_direccion_manda_y_no_lee_la_pagina(self):
        leidas = []
        u = "https://c.bo/20261129/a"
        out = FN.resolver_lote([u], self.reg, leer=lambda x: leidas.append(x) or "")
        self.assertEqual(out[u], ms(2026, 11, 29, 12))
        self.assertEqual(leidas, [])

    def test_lee_la_pagina_una_sola_vez_y_la_recuerda(self):
        u, n = "https://c.bo/n/1", []
        leer = lambda x: n.append(x) or meta("2026-12-10T08:00:00-04:00")
        out = FN.resolver_lote([u], self.reg, leer=leer)
        self.reg.guardar()
        self.assertEqual(out[u], ms(2026, 12, 10, 8))
        siguiente = FN.Registro(self.dir, self.ahora + 15 * 60000)             # el ciclo siguiente
        self.assertEqual(FN.resolver_lote([u], siguiente, leer=leer), out)
        self.assertEqual(len(n), 1)

    def test_pagina_ilegible_se_omite_y_al_tercer_fallo_vale_la_primera_vez_vista(self):
        def falla(x):
            raise OSError("rechazada")
        u = "https://c.bo/n/2"
        for i in range(2):
            reg = FN.Registro(self.dir, self.ahora + i * 15 * 60000)
            self.assertEqual(FN.resolver_lote([u], reg, leer=falla), {}, "ciclo %d: no se sella con la hora de lectura" % i)
            reg.guardar()
        out = FN.resolver_lote([u], FN.Registro(self.dir, self.ahora + 2 * 15 * 60000), leer=falla)
        self.assertEqual(out[u], self.ahora)                                       # la primera vez que se vio, no la de hoy

    def test_pagina_sin_fecha_vale_la_primera_vez_y_no_se_rejuvenece(self):
        u = "https://c.bo/n/3"
        out = FN.resolver_lote([u], self.reg, leer=lambda x: "<html></html>")
        self.reg.guardar()
        self.assertEqual(out[u], self.ahora)
        tres_horas_despues = FN.Registro(self.dir, self.ahora + 3 * HORA)
        self.assertEqual(FN.resolver_lote([u], tres_horas_despues, leer=None)[u], self.ahora)

    def test_tope_por_ciclo_y_sin_tiempo(self):
        urls = ["https://c.bo/n/%d" % i for i in range(5)]
        out = FN.resolver_lote(urls, self.reg, leer=lambda x: meta("2026-12-18T08:00:00-04:00"), tope=2)
        self.assertEqual(len(out), 2)                                              # las demás esperan: no se sellan con «ahora»
        u = "https://c.bo/n/99"
        self.assertEqual(FN.resolver_lote([u], self.reg, leer=lambda x: meta("2026-12-18T08:00:00-04:00"), hasta=time.time() - 1), {})
        self.assertIsNone(self.reg.get(u))                                         # sin tiempo no cuenta como lectura fallida

    def test_el_registro_olvida_lo_de_hace_mas_de_dos_meses(self):
        u = "https://c.bo/n/4"
        self.reg.poner(u, ms(2026, 1, 1), "p")
        self.reg.f[FN.clave(u)][2] = self.ahora - 61 * DIA
        self.reg.guardar()
        self.assertIsNone(FN.Registro(self.dir, self.ahora).get(u))


class CaptarConFechas(unittest.TestCase):
    def setUp(self):
        self.orig = (K.captar_portal, K.captar_redes, K._modelo, K._navegador, K._leer_pagina)
        K.captar_redes = lambda n, b, h: (n, [], {}, {})
        K._modelo = lambda: None
        K._navegador = lambda p, h, tope_s=0: ({}, "")
        self.dir = tempfile.mkdtemp()
        self.ahora = datetime.datetime.now(UTC)

    def tearDown(self):
        K.captar_portal, K.captar_redes, K._modelo, K._navegador, K._leer_pagina = self.orig

    def captar(self, notas):
        K.captar_portal = lambda n, b, h: (n, notas, "portada", 0.1, "")
        return K.captar(self.dir, None, 72, log=lambda *a: None, portales={"P": "https://p"})[0]

    def test_nota_vieja_que_sigue_en_la_portada_no_se_sella_con_hoy(self):
        K._leer_pagina = lambda u: self.fail("la dirección ya trae la fecha: no hay que leer la página")
        hace20 = (self.ahora - datetime.timedelta(days=20)).strftime("%Y%m%d")
        ev = self.captar([("Fallece vocalista en un accidente de tránsito con dos muertos", "https://correodelsur.com/genteflash/%s/fallece.html" % hace20, 0)])
        self.assertEqual(ev, [])

    def test_nota_sin_fecha_toma_la_de_su_pagina(self):
        publicada = (self.ahora - datetime.timedelta(hours=5)).replace(microsecond=0)
        K._leer_pagina = lambda u: meta(publicada.isoformat())
        ev = self.captar([("Vuelco de bus deja dos fallecidos en la ruta", "https://p/a", 0)])
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["ts"], int(publicada.timestamp() * 1000))           # la de la página, no la hora de lectura

    def test_pagina_ilegible_espera_en_vez_de_inventar_hoy(self):
        def falla(u):
            raise OSError("rechazada")
        K._leer_pagina = falla
        self.assertEqual(self.captar([("Vuelco de bus deja dos fallecidos en la ruta", "https://p/b", 0)]), [])
        reg = json.load(open(os.path.join(self.dir, FN.ARCHIVO), encoding="utf-8"))["fechas"]
        self.assertEqual(reg[FN.clave("https://p/b")][1], "?")                      # queda pendiente para el próximo ciclo

    def test_la_fecha_del_feed_se_respeta_y_la_de_la_direccion_corrige_una_edicion(self):
        K._leer_pagina = lambda u: self.fail("no debe leer páginas de notas con fecha")
        feed = int((self.ahora - datetime.timedelta(hours=2)).timestamp() * 1000)
        hoy = self.ahora.astimezone(LP).strftime("%Y%m%d")
        hace20 = (self.ahora - datetime.timedelta(days=20)).strftime("%Y%m%d")
        ev = self.captar([("Incendio forestal arrasa 300 hectáreas en el Beni", "https://p/%s/incendio" % hoy, feed),
                          ("Vuelco de bus deja dos fallecidos en la ruta", "https://p/%s/vuelco" % hace20, feed)])   # el feed da la fecha de EDICIÓN de una nota vieja
        self.assertEqual([e["titulo"][:8] for e in ev], ["Incendio"])
        self.assertEqual(ev[0]["ts"], feed)

    def test_la_lectura_de_fechas_tiene_su_propio_tiempo_aunque_los_portales_agoten_el_suyo(self):
        visto, orig = {}, (FN.resolver_lote, K.TOPE_TOTAL_S)
        def espia(urls, reg, **kw):
            visto["hasta"] = kw.get("hasta")
            return orig[0](urls, reg, **kw)
        def lento(n, b, h):
            time.sleep(1.3)                                                       # el portal tarda más que todo el presupuesto de la captación
            return (n, [("Vuelco de bus deja dos fallecidos en la ruta", "https://p/lento", 0)], "portada", 1.3, "")
        K._leer_pagina = lambda u: meta((self.ahora - datetime.timedelta(hours=2)).isoformat())
        FN.resolver_lote, K.TOPE_TOTAL_S = espia, 1
        try:
            K.captar_portal = lento
            ev = K.captar(self.dir, None, 72, log=lambda *a: None, portales={"P": "https://p"})[0]
        finally:
            FN.resolver_lote, K.TOPE_TOTAL_S = orig
        self.assertGreater(visto["hasta"], time.time() + 20, "sin tiempo propio no se lee ninguna página y la nota esperaría para siempre")
        self.assertEqual(len(ev), 1)


class BaseUnificada(unittest.TestCase):
    AHORA = ms(2026, 12, 20, 9)

    def test_una_nota_releida_no_se_rejuvenece(self):
        previo, nuevo = {"id": "a", "ts": 100, "ts_ult": 300, "medios": ["X"]}, {"id": "a", "ts": 500, "medios": ["X"]}
        U.conservar_fecha(nuevo, previo)
        self.assertEqual((nuevo["ts"], nuevo["ts_ult"]), (100, 300))     # la misma nota con fecha nueva no la vuelve reciente
        otra = {"id": "a", "ts": 500, "ts_ult": 500, "medios": ["X", "Y"]}
        U.conservar_fecha(otra, previo)
        self.assertEqual((otra["ts"], otra["ts_ult"]), (100, 500))       # otro medio sí es actividad nueva

    def test_repara_la_actividad_inflada_de_una_nota_sola(self):
        sola = {"origen": "prensa", "ts": 100, "ts_ult": 900, "medios": ["X"]}
        grupo = {"origen": "prensa", "ts": 100, "ts_ult": 900, "medios": ["X", "Y"], "alias": ["b"]}
        self.assertEqual(U.fijar_actividad([sola, grupo]), 1)
        self.assertEqual((sola["ts_ult"], grupo["ts_ult"]), (100, 900))

    def test_corrige_lo_ya_guardado_con_sello_de_lectura(self):
        hoy = ms(2026, 12, 20, 8)
        sola = {"origen": "prensa", "url": "https://correodelsur.com/genteflash/20261129/fallece.html", "ts": hoy, "ts_ult": hoy, "medios": ["Correo del Sur"]}
        sin_fecha = {"origen": "prensa", "url": "https://x.bo/n/1", "ts": hoy, "ts_ult": hoy, "medios": ["X"]}
        grupo = {"origen": "prensa", "url": "https://c.bo/20261129/y", "ts": hoy, "ts_ult": hoy, "medios": ["A", "B"]}
        n = U.corregir_fechas([sola, sin_fecha, grupo], None, self.AHORA)
        self.assertEqual(n, 2)
        self.assertEqual((sola["ts"], sola["ts_ult"]), (ms(2026, 11, 29, 12), ms(2026, 11, 29, 12)))
        self.assertEqual((sin_fecha["ts"], sin_fecha["ts_ult"]), (hoy, hoy))       # sin fecha comprobable no se toca
        self.assertEqual((grupo["ts"], grupo["ts_ult"]), (ms(2026, 11, 29, 12), hoy))   # varias notas: la actividad la decide la más reciente

    def test_usa_la_fecha_que_fijo_el_registro_y_respeta_lo_legitimo(self):
        reg = FN.Registro(tempfile.mkdtemp(), self.AHORA)
        reg.poner("https://x.bo/n/7", ms(2026, 12, 1, 8), "p")
        e = {"origen": "prensa", "url": "https://x.bo/n/7", "ts": self.AHORA, "ts_ult": self.AHORA, "medios": ["X"]}
        legitima = {"origen": "prensa", "url": "https://c.bo/20261220/z", "ts": ms(2026, 12, 20, 15), "ts_ult": ms(2026, 12, 20, 15), "medios": ["C"]}
        self.assertEqual(U.corregir_fechas([e, legitima], reg, self.AHORA), 1)
        self.assertEqual(e["ts"], ms(2026, 12, 1, 8))
        self.assertEqual(legitima["ts"], ms(2026, 12, 20, 15))


class SoloNotas(unittest.TestCase):
    """La portada de un sitio y las páginas de etiqueta/categoría no son notas: no pueden aparecer como un hecho «de hoy»."""
    ARTICULOS = ("https://www.lostiempos.com/actualidad/cochabamba/20261217/sacaba-retiro-mas-122-toneladas", "https://x.bo/?p=12345",
                 "https://news.google.com/rss/articles/CBMiabc?oc=5", "https://www.youtube.com/shorts/r_12r6B3AEI", "https://t.me/canal/1234",
                 "https://www.reduno.com.bo/noticias/accidente-de-los-ronisch-20261129211815", "https://x.bo/nacional/seccion-uno-de-la-ley-1234")
    LISTADOS = ("https://www.oopp.gob.bo/tag/municipio-san-julian/", "https://www.cclp.gob.bo/", "https://x.bo", "https://x.bo/category/politica",
                "https://x.bo/categoria/sociedad/", "https://x.bo/page/2", "https://x.bo/autor/juan-perez", "https://x.bo/search?q=incendio", "https://x.bo/etiqueta/beni")

    def test_distingue_nota_de_listado(self):
        for u in self.ARTICULOS:
            self.assertTrue(FN.es_articulo(u), u)
        for u in self.LISTADOS:
            self.assertFalse(FN.es_articulo(u), u)

    def test_la_captacion_no_crea_eventos_de_portadas_ni_etiquetas(self):
        orig = (K.captar_portal, K.captar_redes, K._modelo, K._navegador, K._leer_pagina)
        try:
            K.captar_redes = lambda n, b, h: (n, [], {}, {})
            K._modelo = lambda: None
            K._navegador = lambda p, h, tope_s=0: ({}, "")
            K._leer_pagina = lambda u: meta((datetime.datetime.now(UTC) - datetime.timedelta(hours=1)).isoformat())
            notas = [("Municipio San Julián", "https://www.oopp.gob.bo/tag/municipio-san-julian/", 0), ("Centro de Comunicaciones La Paz", "https://www.cclp.gob.bo/", 0),
                     ("Vuelco de bus deja dos fallecidos en la ruta", "https://p/a-1", 0)]
            K.captar_portal = lambda n, b, h: (n, notas, "portada", 0.1, "")
            ev = K.captar(tempfile.mkdtemp(), None, 72, log=lambda *a: None, portales={"P": "https://p"})[0]
            self.assertEqual([e["titulo"][:5] for e in ev], ["Vuelc"])
        finally:
            K.captar_portal, K.captar_redes, K._modelo, K._navegador, K._leer_pagina = orig

    def test_la_base_unificada_retira_lo_que_ya_se_colo(self):
        e = lambda i, o, u: {"id": i, "origen": o, "url": u, "ts": 1, "titulo": "t"}
        base = [e("a", "prensa", "https://www.oopp.gob.bo/tag/doble-via/"), e("b", "prensa", "https://www.cclp.gob.bo/"), e("c", "prensa", "https://x.bo/n/1"),
                e("d", "sismo", "https://www.sismologia.gob.bo/"), e("e", "prensa", ""), e("f", "prensa", "https://news.google.com/rss/articles/CBMi?oc=5")]
        self.assertEqual([x["id"] for x in U.quitar_no_notas(base)], ["c", "d", "e", "f"])


class HistorialDeTransito(unittest.TestCase):
    """El hecho de tránsito guarda sus notas entre ciclos: una guardada con el sello de lectura debe volver a su fecha real."""

    def test_nota_guardada_con_sello_de_hoy_vuelve_a_su_fecha_y_se_une_al_hecho_original(self):
        import transito as T
        docs = tempfile.mkdtemp()
        ahora = int(time.time() * 1000)
        hace20 = (datetime.datetime.now(UTC) - datetime.timedelta(days=20)).strftime("%Y%m%d")
        url = "https://correodelsur.com/sociedad/%s/vuelco-de-bus.html" % hace20
        titulo = "Vuelco de bus en la ruta La Paz - Oruro deja dos fallecidos y un herido grave"
        nota = lambda i, ts, medio, u: {"id": i, "ts": ts, "medio": medio, "titulo": titulo, "url": u, "fall": 2, "her": 1}
        original = FN.en_url(url)
        hechos = [{"id": "transito:a", "ts": original, "ultima_nota": original, "notas": [nota("n1", original, "Unitel", "https://unitel.bo/n/1")], "lat": None, "lon": None, "lugar": "", "metodo_ubicacion": None},
                  {"id": "transito:b", "ts": ahora, "ultima_nota": ahora, "notas": [nota("noticia:vivo:r1", ahora, "Correo del Sur", url)], "lat": None, "lon": None, "lugar": "", "metodo_ubicacion": None}]
        with open(os.path.join(docs, "transito.json"), "w", encoding="utf-8") as fh:
            json.dump({"hechos": hechos}, fh)
        orig = (T.fotos, T._fusion_semantica)
        T.fotos, T._fusion_semantica = (lambda d, h: 0), (lambda g, d: g)        # sin red ni modelo
        try:
            T.actualizar(docs, [])
        finally:
            T.fotos, T._fusion_semantica = orig
        res = json.load(open(os.path.join(docs, "transito.json"), encoding="utf-8"))["hechos"]
        self.assertEqual(len(res), 1, "la nota rejuvenecida debe unirse al hecho de hace 20 días, no abrir uno «de hoy»")
        self.assertEqual(res[0]["ts"], original)
        self.assertLess(res[0]["ultima_nota"], ahora - 15 * DIA)


class Archivo(unittest.TestCase):
    """Notas de hace años que un buscador vuelve a fechar como de hoy."""
    AHORA = ms(2026, 12, 28, 20)

    def test_el_archivo_antiguo_de_fides_no_es_una_nota_de_hoy(self):
        for u in ("https://www.noticiasfides.com/nacional/sociedad/accidente-de-avioneta-en-santa-ana-363733-363653",
                  "https://www.noticiasfides.com/economia/transporte-pesado-vuelve-a-bloquear-418745"):
            self.assertFalse(FN.es_articulo(u), u)
        for u in ("https://www.noticiasfides.com/nacional/seguridad/ministro-de-defensa-confirma-una-persona-fallecida-en-mina-en-sorata",
                  "https://eju.tv/2026/12/intensa-granizada-en-irupana-ocasiona-que-240-familias-pierdan-sus-viviendas/"):
            self.assertTrue(FN.es_articulo(u), u)

    def test_sin_fecha_en_la_pagina_la_fecha_de_un_buscador_no_vale(self):
        u, v = "https://x.bo/nota-de-buscador", "https://x.bo/nota-de-portada"
        reg = FN.Registro(None, self.AHORA)
        out = FN.resolver_lote([u, v], reg, leer=lambda _u: "<html></html>", estrictas={u})
        self.assertNotIn(u, out)
        self.assertIn(v, out)
        self.assertNotIn(u, FN.resolver_lote([u], reg, leer=lambda _u: self.fail("no se relee"), estrictas={u}))

    def test_lo_guardado_se_corrige_o_sale(self):
        import unificar as U
        def ev(i, url, medios=("M",)):
            return {"id": i, "origen": "prensa", "url": url, "ts": ms(2026, 12, 26, 12), "ts_ult": ms(2026, 12, 26, 12), "medios": list(medios)}
        foto = "https://www.noticiasfides.com/nacional/sucre-fuerte-granizo"
        sin = "https://www.noticiasfides.com/nacional/sin-fecha"
        vieja, otra = "https://otro.bo/vieja", "https://otro.bo/sin-fecha"
        paginas = {vieja: '<meta property="article:published_time" content="2022-11-03T10:00:00-04:00">'}
        lista, fuera, corr = U.comprobar_sellos([ev("a", foto), ev("b", sin), ev("c", vieja), ev("d", otra)],
                                                {foto: {"img": "https://www.noticiasfides.com/images/news/2017/10/c-x.jpg"}},
                                                FN.Registro(None, self.AHORA), lambda u: paginas.get(u, "<html></html>"))
        self.assertEqual([e["id"] for e in lista], ["c", "d"])
        self.assertEqual(lista[0]["ts"], ms(2022, 11, 3, 10))
        self.assertEqual((fuera, corr), (2, 1))


if __name__ == "__main__":
    unittest.main()
