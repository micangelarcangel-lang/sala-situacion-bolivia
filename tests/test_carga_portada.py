# -*- coding: utf-8 -*-
"""La portada no espera a los eventos (1,3 MB) para mostrarse: sale con ecosistema.json (2 KB) y deja un esqueleto en las tres
cifras que dependen de los eventos; no se muestra «sin dato» ni cajas vacías mientras carga."""
import json, os, re, shutil, subprocess, unittest

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
NODE = shutil.which("node")
leer = lambda n: open(os.path.join(DOCS, n), encoding="utf-8").read()

FIXTURA = {"actual": {"captacion": {"portales": {"registrados": 144, "con_lectura": 75}, "plataformas_epi": {"registradas": 37, "con_lectura": 14}},
                      "hechos": {"total": 464, "notas": 2200, "medios": 85}, "clasificador": {"tipo": {"exactitud": 0.793}, "revisados": 816},
                      "base": {"eventos": 6556}}, "historial": []}

ARNES = """
  function el() { return {innerHTML: "", className: "", style: {}, setAttribute(){}, querySelectorAll(){ return []; }, classList: {add(){}, remove(){}, toggle(){}}}; }
  var hero = el(), pedidos = 0, SAL = {
    esc: function (s) { return String(s).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); },
    fecha: function (ms) { return "f" + ms; },
    cargar: function (r) { pedidos++; return Promise.resolve(%s); }};
  global.window = {addEventListener(){}, pageXOffset: 0, pageYOffset: 0, innerHeight: 800, SALA: SAL, S2: {ic: function (n) { return "<svg data-ic='" + n + "'></svg>"; }}};
  global.SALA = SAL;
  global.document = {addEventListener(){}, getElementById(id){ return id === "ecoHero" ? hero : null; }, body: {}, documentElement: {clientWidth: 1200}};
  global.localStorage = {getItem(){ return null; }, setItem(){}};
  require("vm").runInThisContext(require("fs").readFileSync(%s, "utf8"));
  var antes = hero.innerHTML;
  setTimeout(function () {
    var sinEventos = hero.innerHTML;
    ECO.pintar({ev30: [{url: "https://a.bo/1"}, {url: ""}], conf: {Alta: 1, Media: 0, Baja: 1}, ev: [1, 2]});
    var conEventos = hero.innerHTML;
    console.log(JSON.stringify({antes: antes, sinEventos: sinEventos, conEventos: conEventos, pedidos: pedidos}));
    process.exit(0);
  }, 20);
"""


@unittest.skipUnless(NODE, "node no disponible")
class PortadaProgresiva(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        js = ARNES % (json.dumps(FIXTURA), json.dumps(os.path.join(DOCS, "ecosistema.js")))
        out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
        assert out.returncode == 0, out.stderr[-500:]
        cls.r = json.loads(out.stdout.strip().splitlines()[-1])

    def test_pide_sus_datos_al_arrancar_sin_esperar_a_los_eventos(self):
        self.assertEqual(self.r["antes"], "")                  # el mismo instante en que carga el script aún no hay respuesta
        self.assertEqual(self.r["pedidos"], 1)

    def test_con_solo_ecosistema_json_ya_muestra_la_presentacion_con_cifras_reales(self):
        h = self.r["sinEventos"]
        self.assertIn("Qué está pasando en Bolivia", h)
        self.assertIn("75", h)                                 # portales con lectura vigente
        self.assertIn("464", h)                                # hechos unificados
        self.assertIn("79,3", h)                               # acierto del clasificador

    def test_las_cifras_que_dependen_de_los_eventos_muestran_esqueleto_y_no_sin_dato(self):
        h = self.r["sinEventos"]
        self.assertEqual(h.count("eco-sk"), 3)
        self.assertNotIn('class="eco-sd"', h)                  # «sin dato» sería afirmar que falta algo que solo está en camino

    def test_al_llegar_los_eventos_se_completan(self):
        h = self.r["conEventos"]
        self.assertNotIn("eco-sk", h)
        self.assertIn("50", h)                                 # 1 de 2 eventos con enlace → 50 %

    def test_index_trae_esqueleto_y_avance_de_carga(self):
        i = leer("index.html")
        self.assertRegex(i, r'id="ecoHero"[^>]*aria-busy="true"><div class="sk-hero"')
        self.assertIn('id="cargaEstado"', i)
        self.assertIn("avance", leer("s2.js"))
        self.assertIn('$("cargaEstado")', leer("app.js"))
        self.assertIn("prefers-reduced-motion:reduce){.sk,.eco-sk{animation:none}", leer("ecosistema.css"))


if __name__ == "__main__":
    unittest.main()
