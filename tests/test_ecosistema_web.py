# -*- coding: utf-8 -*-
"""Portada: presentación del sistema y sección «Cómo trabaja la sala» (docs/ecosistema.js y ecosistema.css).

Cubre lo que no debe romperse: el montaje en index.html, que cada indicador tenga su ficha de metadatos completa, las funciones puras
(porcentajes, elección del ejemplo de rastro, cifras de los eventos) y, si hay Chromium, el recorrido real (cifras, ficha ⓘ, ocultar).
Se ejecutan con «python -m unittest discover -s tests» (GitHub Actions) y con pytest."""
import functools
import json
import os
import re
import shutil
import subprocess
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(RAIZ, "docs")
NODE = shutil.which("node")


def _leer(n):
    with open(os.path.join(DOCS, n), encoding="utf-8") as f:
        return f.read()


class Montaje(unittest.TestCase):
    def test_index_carga_estilo_y_codigo_en_orden(self):
        h = _leer("index.html")
        css = re.search(r'<link rel="stylesheet" href="ecosistema\.css\?v=[0-9a-f]+">', h)
        js = re.search(r'<script (?:defer )?src="ecosistema\.js\?v=[0-9a-f]+"></script>', h)
        self.assertTrue(css and js, "index.html debe cargar ecosistema.css y ecosistema.js con ?v= (lo escribe marca.py)")
        self.assertGreater(css.start(), h.index("portada.css"), "las reglas del ecosistema van después de las de la portada")
        self.assertGreater(js.start(), h.index("portada.js"))
        self.assertLess(js.start(), h.index('src="app.js'), "ECO debe existir cuando app.js llama a ECO.pintar")

    def test_sitios_de_montaje(self):
        h = _leer("index.html")
        for ident in ("ecoHero", "ecoSecT", "ecoSec"):
            self.assertEqual(len(re.findall(r'id="%s"' % ident, h)), 1, ident)
        self.assertLess(h.index('id="t-res"'), h.index('id="ecoHero"'))
        self.assertLess(h.index('id="ecoHero"'), h.index('class="cmd"'), "la presentación va arriba de todo, antes del parte de situación")
        self.assertNotIn('id="eviM"', h, "la matriz de fuentes vive solo en Triangulación, no en el Parte")
        self.assertLess(h.index('id="hot"'), h.index('id="ecoSecT"'), "«Cómo trabaja la sala» sigue a «Lo que más se mueve»")
        self.assertLess(h.index('id="ecoSec"'), h.index("Panorama general"))

    def test_app_llama_a_eco_con_la_misma_base_que_las_tarjetas(self):
        a = _leer("app.js")
        i = a.index("ECO.pintar(")
        self.assertIn("ev30: ev30", a[i:i + 80])
        self.assertIn("conf: cnt", a[i:i + 80])
        self.assertLess(a.index("cnt[e.confianza.nivel]++"), i, "las cifras de confianza ya deben estar contadas")
        self.assertIn("window.ECO", a[i - 20:i], "si ecosistema.js no carga, la portada debe seguir funcionando")

    def test_la_regla_de_confianza_se_describe_como_en_el_codigo(self):
        """La regla (cada medio de prensa distinto + cada familia no periodística; Alta ≥ 3, Media 2, Baja 1) vive solo en triangulacion.py."""
        for n in ("fuentes.html", "index.html"):
            t = _leer(n)
            self.assertNotIn("3 medios de prensa distintos", t)
            self.assertNotIn("Alta</b> = 3 o más familias", t)
        self.assertIn("fuentes independientes", _leer("fuentes.html"))
        with open(os.path.join(RAIZ, "triangulacion.py"), encoding="utf-8") as f:
            self.assertIn('"Alta" if n >= UMBRAL_ALTA else "Media" if n >= UMBRAL_MEDIA else "Baja"', f.read())
        with open(os.path.join(RAIZ, "unificar.py"), encoding="utf-8") as f:
            u = f.read()
        self.assertIn("TRI.evaluar(", u, "unificar usa la regla única, no su propia copia")
        self.assertNotIn('"Alta" if', u)


class Fichas(unittest.TestCase):
    """«Metadatos obligatorios para todo indicador»: cada cifra de la portada tiene su ficha de cinco campos."""

    @classmethod
    def setUpClass(cls):
        cls.js = _leer("ecosistema.js")

    def test_ids_usados_tienen_ficha(self):
        usados = set(re.findall(r'\bib\("([a-z0-9_]+)"\)', self.js))
        usados |= set(re.findall(r'\bvital\("([a-z0-9_]+)"', self.js))
        usados |= set(re.findall(r'etapa\(\d, "#[0-9a-f]{6}", "[a-z]+", "[^"]+", "([a-z0-9_]+)"', self.js))
        esperados = {"portales", "eventos30", "confianza", "enlace", "hechos", "clasificador", "cobertura", "rastro", "crecimiento",
                     "a_medios", "a_variables", "a_calibracion",
                     "e_captar", "e_clasificar", "e_unificar", "e_triangular", "e_publicar"}
        self.assertTrue(esperados <= usados, "faltan fichas usadas: %s" % (esperados - usados))
        meta = self._meta()
        for i in usados:
            self.assertIn(i, meta, "el indicador «%s» no tiene ficha de metadatos" % i)

    def _meta(self):
        if not NODE:
            self.skipTest("node no disponible")
        out = subprocess.run([NODE, "-e", _arnes() + "console.log(JSON.stringify(window.ECO.META));"], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr[-500:])
        return json.loads(out.stdout.strip().splitlines()[-1])

    def test_cada_ficha_tiene_sus_cinco_campos(self):
        for i, m in self._meta().items():
            self.assertIn(m.get("k"), ("i", "e"), i)
            self.assertTrue(m.get("t"), i)
            for c in "abcde":
                self.assertTrue(len(m.get(c, "")) > 15, "la ficha «%s» no tiene el campo %s" % (i, c))
            self.assertRegex(m["c"], r"\.(json|py)", "la ficha «%s» debe nombrar el archivo de origen" % i)

    def test_el_boton_de_ficha_es_accesible(self):
        self.assertIn('aria-label="Ficha del indicador: ', self.js)
        self.assertIn('aria-expanded="false"', self.js)
        self.assertIn('role", "dialog"', self.js)
        self.assertIn("Escape", self.js)

    def test_no_se_inventan_datos(self):
        """Sin dato → «sin dato»; ningún valor de relleno."""
        self.assertIn("sin dato", self.js)
        self.assertNotIn("Math.random", self.js)


class Estilos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = _leer("ecosistema.css")

    def test_letra_minima_de_11_px(self):
        for px in re.findall(r"font-size:\s*(\d+(?:\.\d+)?)px", self.css):
            self.assertGreaterEqual(float(px), 11, "letra menor a 11 px (%s)" % px)

    def test_la_ficha_gana_a_vida_css(self):
        """vida.css fuerza «body > :not(#fondo){position:relative}» (especificidad de id): la ficha, hija de body, debe imponerse."""
        self.assertRegex(_leer("vida.css"), r"body\s*>\s*:not\(#fondo\)\{position:relative")
        self.assertRegex(self.css, r"\.eco-pop\{position:absolute!important")

    def test_movimiento_reducido_equipo_lento_e_impresion(self):
        self.assertIn("prefers-reduced-motion:reduce", self.css)
        self.assertIn("data-mov=off", self.css)
        self.assertIn("html.lite", self.css)
        self.assertIn("@media print", self.css)

    def test_vidrio_solo_en_cristal_y_en_la_portada(self):
        for sel in re.findall(r"^(:root\[data-estilo=cristal\][^{]*)\{", self.css, re.M):
            self.assertIn("body.portada", sel, sel)

    def test_celular_sin_desborde(self):
        self.assertIn("max-width:699px", self.css)
        self.assertIn("scroll-snap-type", self.css)


def _arnes():
    """Un navegador mínimo de mentira para cargar ecosistema.js en Node y probar sus funciones puras."""
    return ("""
      var cls = function () { return {add(){}, remove(){}, toggle(){}}; };
      global.window = {addEventListener(){}, pageXOffset: 0, pageYOffset: 0, innerHeight: 800,
        SALA: {esc: function (s) { return String(s).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }, fecha: function (ms) { return "f" + ms; }, diaKey: function (ms) { return "2026-12-12"; }},
        S2: {ic: function (n) { return "<svg data-ic='" + n + "'></svg>"; }}};
      global.document = {addEventListener(){}, getElementById(){ return null; }, body: {}, documentElement: {clientWidth: 1200}};
      global.localStorage = {getItem(){ return null; }, setItem(){}};
      global.fetch = function () { return Promise.reject(new Error("sin red")); };
      require("vm").runInThisContext(require("fs").readFileSync(%s, "utf8"));
    """ % json.dumps(os.path.join(DOCS, "ecosistema.js")))


def _aprendizaje(**cambios):
    """Lo que el motor escribe en ecosistema.json → actual.aprendizaje (forma real de producción, recortada)."""
    a = {"desde": 1797242041234, "actualizado": 1797264665828, "hechos_cerrados": 248, "con_medios": 248, "resueltos": 101,
         "medios": {"con_historial": 57, "etapas": {"En prueba": 38, "En consolidación": 12, "Consolidada": 7}, "observados": 217,
                    "candidatos": 9, "descubiertos": 0, "promedio_respaldo": .825},
         "consolidados": [{"nom": "Brújula Digital", "n": 31, "resp": .944, "ic": [.838, .994]},
                          {"nom": "Unitel", "n": 40, "resp": .89, "ic": [.769, .96]}],
         "variables": [
             {"v": "tipo de peligro", "info": .1326, "n": 101, "base": .812, "p": .0015, "sig": True,
              "alto": {"c": "climatológica", "p": 1.0, "n": 30}, "bajo": {"c": "geológica", "p": .6, "n": 20}},
             {"v": "departamento", "info": .0438, "n": 101, "base": .812, "p": 1.0, "sig": False,
              "alto": {"c": "La Paz", "p": .955, "n": 22}, "bajo": {"c": "Cochabamba", "p": .765, "n": 17}}],
         "variables_evaluadas": 7, "variables_criticas": 1,
         "calibracion": {"vigente": 3, "sugerido": None, "suficiente": True,
                         "minimos": {"resueltos": 60, "por_clase": 15, "margen_j": .1, "alfa": .05},
                         "por_umbral": {"2": {"n": 101, "sens": .463, "esp": .579, "vpp": .826, "vpn": .2, "j": .042},
                                        "3": {"n": 101, "sens": .317, "esp": .737, "vpp": .839, "vpn": .2, "j": .054},
                                        "4": {"n": 101, "sens": .256, "esp": .895, "vpp": .913, "vpn": .218, "j": .151}}}}
    a.update(cambios)
    return {"actual": {"aprendizaje": a}}


@unittest.skipUnless(NODE, "node no disponible")
class FuncionesPuras(unittest.TestCase):
    def _js(self, expr):
        out = subprocess.run([NODE, "-e", _arnes() + "console.log(JSON.stringify(%s));" % expr], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr[-600:])
        return json.loads(out.stdout.strip().splitlines()[-1])

    def test_porcentajes(self):
        self.assertEqual(self._js("[ECO.pct(0.3187), ECO.pct(0.803, 1), ECO.pct(0.8, 1), ECO.pct(null), ECO.pct(NaN)]"), ["32", "80,3", "80", None, None])

    def test_nunca_se_redondea_hacia_100(self):
        """3541 de 3542 con enlace es 99,97 %: se muestra 99,9 %, no 100 %."""
        self.assertEqual(self._js("[ECO.pct(3541/3542, 0, true), ECO.pct(1, 0, true), ECO.pct(0.5, 0, true)]"), ["99,9", "100", "50"])

    def test_cifras_de_los_eventos(self):
        r = self._js("""ECO.cliente({ev30: [{url: "https://a"}, {url: ""}, {url: "http://b"}, {}], conf: {Alta: 1, Media: 2, Baja: 1}, ev: [1, 2, 3, 4, 5]})""")
        self.assertEqual(r, {"n": 4, "ma": 3, "alta": 1, "media": 2, "baja": 1, "enlaces": 2, "base": 5})

    def test_minisparkline(self):
        self.assertIsNone(self._js("ECO.spark([null, 0, 0])"))
        s = self._js("ECO.spark([1, 2, 4])")
        self.assertTrue(s["l"].startswith("M0.00 "))
        self.assertEqual(s["x"], 100)
        self.assertEqual(s["y"], 10, "el máximo queda arriba (margen 4 de 40); las barras parten de cero")
        self.assertIsNotNone(self._js("ECO.spark([null, 5])"), "los días sin dato no rompen la serie")

    def test_eleccion_del_ejemplo_de_rastro(self):
        eventos = """(function () { var ya = Date.now(), d = 864e5;
          function ev(id, fams, fuentes, dias, extra) { var e = {id: id, url: "https://x/" + id, categoria: "hidrológica", ts: ya - dias * d, confianza: {familias: fams, fuentes_independientes: fuentes}};
            for (var k in (extra || {})) e[k] = extra[k]; return e; }
          return ECO.elegir([ev("dos", ["Prensa", "Modelo"], 3, 1), ev("tres", ["Prensa", "Modelo", "Oficial nacional"], 4, 2), ev("viejo", ["Prensa", "Modelo", "Oficial nacional"], 10, 20),
            ev("otra", ["Prensa", "Modelo", "Oficial nacional", "Satélite"], 9, 1, {categoria: "otra"}), ev("sinurl", ["Prensa", "Modelo", "Oficial nacional"], 9, 1, {url: ""})]).id; })()"""
        self.assertEqual(self._js(eventos), "tres", "más familias entre los recientes, con enlace y tipo conocido")
        solo_prensa = """ECO.elegir([{id: "a", url: "https://a", categoria: "geológica", ts: Date.now(), confianza: {familias: ["Prensa"], fuentes_independientes: 2}}]).id"""
        self.assertEqual(self._js(solo_prensa), "a", "si ninguno tiene dos familias, se muestra el mejor disponible")
        self.assertIsNone(self._js("ECO.elegir([])"))
        self.assertIsNone(self._js("""ECO.elegir([{id: "x", url: "", categoria: "geológica", ts: 1, confianza: {familias: ["Prensa"]}}])"""), "sin enlace no hay rastro que mostrar")

    # ───── «Aprender y consolidar»: las tres tarjetas de la portada ─────
    def _tarjetas(self, J):
        return self._js("ECO.aprender(%s)" % json.dumps(J, ensure_ascii=False))

    def test_tarjetas_de_aprendizaje_con_datos(self):
        h = self._tarjetas(_aprendizaje())
        self.assertIn("Aprender y consolidar", h)
        for ficha in ("a_medios", "a_variables", "a_calibracion"):
            self.assertIn('data-m="%s"' % ficha, h, "cada tarjeta lleva su ficha de metadatos")
        self.assertIn("Brújula Digital", h)
        self.assertIn("94 %", h, "el respaldo se muestra como porcentaje entero")
        self.assertIn("<b>57</b> medios con historial, a partir de <b>248</b> hechos cerrados desde el 12/12", h)
        self.assertIn("no mide si dicen la verdad", h, "el límite de las etiquetas débiles va a la vista")
        self.assertIn('href="fuentes.html#apr"', h)
        for malo in ("undefined", "NaN", "null"):
            self.assertNotIn(malo, h)

    def test_variables_separan_senal_y_ruido(self):
        h = self._tarjetas(_aprendizaje())
        self.assertEqual(h.count('class="eco-vr"'), 1)
        self.assertEqual(h.count('class="eco-vr ruido"'), 1)
        self.assertIn("<b>1 de 7</b> variables superan al azar y se consideran críticas", h)
        senal = h[h.index('class="eco-vr"'):]
        senal = senal[:senal.index("</p>")]
        self.assertIn("más respaldado: <b>climatológica</b> 100 % (30)", senal)
        self.assertIn("menos: <b>geológica</b> 60 % (20)", senal)
        self.assertIn("0,13 bits", h)
        ruido = h[h.index('class="eco-vr ruido"'):]
        ruido = ruido[:ruido.index("</p>")]
        self.assertIn("dentro del ruido", ruido)
        for no in ("más respaldado", "La Paz", "Cochabamba"):
            self.assertNotIn(no, ruido, "lo que no supera al azar no se presenta como más o menos respaldado")

    def test_variable_con_senal_sin_categorias_no_rompe(self):
        a = _aprendizaje()["actual"]["aprendizaje"]
        a["variables"] = [{"v": "tipo de peligro", "info": .2, "n": 40, "p": .001, "sig": True}]
        h = self._tarjetas({"actual": {"aprendizaje": a}})
        self.assertIn("<b>señal</b>", h)
        self.assertNotIn("undefined", h)

    def test_ninguna_variable_critica_se_dice_asi(self):
        a = _aprendizaje()["actual"]["aprendizaje"]
        a["variables"] = [dict(v, sig=False) for v in a["variables"]]
        a["variables_criticas"] = 0
        h = self._tarjetas({"actual": {"aprendizaje": a}})
        self.assertIn("<b>0 de 7</b> variables superan al azar: aún ninguna es crítica", h)
        self.assertNotIn('class="eco-vr"', h)

    def test_calibracion_marca_la_vigente_y_no_cambia_sola(self):
        h = self._tarjetas(_aprendizaje())
        self.assertEqual(h.count("Alta · vigente"), 1)
        i = h.index("Alta · vigente")
        self.assertIn("3 o más", h[i - 80:i], "la etiqueta «vigente» va en la fila del umbral que está en uso")
        self.assertEqual(h.count('<span class="eco-tag">Media</span>'), 1)
        self.assertIn("discrimina poco", h, "con J máximo de 0,15 contar medios separa poco el respaldo oficial")
        self.assertIn("J máximo 0,15", h)
        self.assertIn("Se mantiene el umbral vigente", h)
        self.assertNotIn("Umbral sugerido", h)

    def test_calibracion_sugiere_pero_decide_el_cces(self):
        a = _aprendizaje()["actual"]["aprendizaje"]
        a["calibracion"]["sugerido"] = 4
        h = self._tarjetas({"actual": {"aprendizaje": a}})
        self.assertIn("Umbral sugerido: <b>4 medios</b>", h)
        self.assertIn("La decisión es del CCES: el sistema no lo cambia solo.", h)
        self.assertEqual(h.count("Alta · vigente"), 1, "sugerir no mueve el umbral vigente")

    def test_calibracion_con_pocos_casos_no_sugiere(self):
        a = _aprendizaje()["actual"]["aprendizaje"]
        c = a["calibracion"]
        c["suficiente"] = False
        for d in c["por_umbral"].values():
            d["n"] = 12
        h = self._tarjetas({"actual": {"aprendizaje": a}})
        self.assertIn("Aún no hay casos para sugerir un umbral: hacen falta 60 hechos resueltos, con 15 o más de cada clase (van 12).", h)
        self.assertNotIn("Umbral sugerido", h)

    def test_calibracion_con_buena_separacion_lo_dice(self):
        a = _aprendizaje()["actual"]["aprendizaje"]
        a["calibracion"]["por_umbral"]["3"]["j"] = .35
        h = self._tarjetas({"actual": {"aprendizaje": a}})
        self.assertIn("separa el respaldo oficial", h)
        self.assertNotIn("discrimina poco", h)

    def test_sin_aprendizaje_cada_tarjeta_dice_que_aun_no_hay(self):
        for J in (None, {}, {"actual": {}}, {"actual": {"aprendizaje": None}}, {"actual": {"aprendizaje": {"medios": {"con_historial": 0}}}}):
            h = self._tarjetas(J)
            self.assertIn("aún no hay medios con historial", h)
            self.assertIn("aún no alcanzan", h)
            self.assertIn("La calibración necesita hechos cerrados de tipos con canal oficial: aún no hay.", h)
            self.assertNotIn("undefined", h)
            self.assertNotIn("NaN", h)

    def test_nombres_de_medios_se_escapan(self):
        a = _aprendizaje()["actual"]["aprendizaje"]
        a["consolidados"][0]["nom"] = '<img src=x onerror="alert(1)">'
        h = self._tarjetas({"actual": {"aprendizaje": a}})
        self.assertNotIn("<img", h)
        self.assertIn("&lt;img", h)

    def test_serie_de_un_solo_dia_dice_primer_dia_de_medicion(self):
        base = {"portales": 144, "plataformas": 5, "con_lectura": 73, "hechos": 419}
        hist = [dict(base, dia="2026-12-13", eventos=5000),
                dict(base, dia="2026-12-14", eventos=5446, medios_hist=57, consolidados=7, hechos_cerrados=248)]
        h = self._js("ECO.crece(%s)" % json.dumps({"historial": hist}))
        self.assertEqual(h.count("primer día de medición"), 2, "medios consolidados y hechos cerrados empiezan ese día: no hay con qué compararlos")
        self.assertIn("sin cambios desde el 13/12", h)
        self.assertIn("+446 desde el 13/12", h)
        self.assertIn("Medios consolidados", h)
        self.assertIn("Hechos cerrados aprendidos", h)
        self.assertEqual(h.count('class="eco-g"'), 6)
        self.assertIn("eco-gr g6", h)


# ───────────── recorrido real en un navegador (si hay) ─────────────
class _Quieto(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Navegador(unittest.TestCase):
    """Chromium real (Playwright) contra docs/ servido en local. Sin Playwright o sin Chromium se omite (en GitHub Actions no corre)."""

    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright
        except Exception:
            raise unittest.SkipTest("playwright no instalado")
        cls._pw = sync_playwright().start()
        try:
            cls._nav = cls._pw.chromium.launch(args=["--no-sandbox"])
        except Exception as e:
            cls._pw.stop()
            raise unittest.SkipTest("no hay Chromium: %s" % str(e)[:80])
        cls._srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quieto, directory=DOCS))
        threading.Thread(target=cls._srv.serve_forever, daemon=True).start()
        cls.sitio = "http://127.0.0.1:%d/" % cls._srv.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls._srv.shutdown()
        cls._srv.server_close()
        cls._nav.close()
        cls._pw.stop()

    def _abre(self, ancho=1440, alto=900):
        ctx = self._nav.new_context(viewport={"width": ancho, "height": alto})
        ctx.add_init_script("try{localStorage.setItem('sala_theme','dark');localStorage.setItem('sala_lite','off');localStorage.removeItem('sala_eco_hero')}catch(e){}")
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)[:200]))
        pg.goto(self.sitio + "index.html", wait_until="domcontentloaded")
        pg.wait_for_selector(".eco-st", timeout=90000, state="attached")
        pg.wait_for_timeout(500)
        return pg, errores

    def test_presentacion_y_etapas_con_cifras_reales(self):
        pg, errores = self._abre()
        self.assertEqual(errores, [])
        self.assertEqual(pg.locator(".eco-v").count(), 6, "seis cifras vivas en el pulso")
        self.assertEqual(pg.locator(".eco-p").count(), 4, "cuatro propósitos")
        self.assertEqual(pg.locator(".eco-st").count(), 5, "cinco etapas: captar, clasificar, unificar, triangular, trazar y publicar")
        self.assertGreaterEqual(pg.locator(".eco-i").count(), 6 + 5 + 3, "una ficha por cifra, etapa y tarjeta")
        self.assertNotRegex(pg.inner_text("#ecoSec"), r"NaN|undefined|null")
        self.assertNotRegex(pg.inner_text("#ecoHero"), r"NaN|undefined|null")
        # misma base que las tarjetas: el total de «Todos los eventos» es la cifra de eventos únicos del pulso
        total = pg.locator(".eco-v").nth(1).locator(".eco-n").inner_text().replace(".", "").replace(" ", "")
        self.assertRegex(total, r"^\d+$")

    def test_la_ficha_se_abre_en_su_sitio_y_se_cierra(self):
        pg, errores = self._abre()
        boton = pg.locator(".eco-v .eco-i").nth(2)
        caja = boton.bounding_box()
        boton.click()
        fic = pg.locator(".eco-pop")
        self.assertEqual(fic.count(), 1)
        self.assertEqual(pg.evaluate("getComputedStyle(document.querySelector('.eco-pop')).position"), "absolute")
        c = fic.bounding_box()
        self.assertLess(abs(c["y"] - (caja["y"] + caja["height"] + 8)), 40, "la ficha aparece junto a su botón, no al final de la página")
        self.assertEqual(pg.locator(".eco-pop dt").count(), 5)
        pg.keyboard.press("Escape")
        self.assertEqual(pg.locator(".eco-pop").count(), 0)
        self.assertEqual(errores, [])

    def test_ocultar_y_mostrar_la_presentacion(self):
        pg, errores = self._abre()
        pg.click("[data-act=ocultar]")
        self.assertIn("min", pg.get_attribute("#ecoHero", "class"))
        self.assertEqual(pg.evaluate("localStorage.getItem('sala_eco_hero')"), "min")
        self.assertTrue(pg.locator(".eco-min").is_visible())
        self.assertFalse(pg.locator(".eco-h").is_visible())
        pg.click("[data-act=mostrar]")
        self.assertNotIn("min", pg.get_attribute("#ecoHero", "class"))
        self.assertEqual(errores, [])

    def test_celular_sin_desborde_horizontal(self):
        pg, errores = self._abre(390, 844)
        self.assertEqual(pg.evaluate("document.documentElement.scrollWidth"), 390)
        self.assertEqual(errores, [])


if __name__ == "__main__":
    unittest.main()
