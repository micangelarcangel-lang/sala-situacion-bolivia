# -*- coding: utf-8 -*-
"""Portada (index.html): botones de evento en vidrio con iconos propios y fondo vivo.
Se ejecutan con «python -m unittest» (GitHub Actions) y con pytest."""
import json
import os
import re
import shutil
import subprocess
import unittest
import xml.etree.ElementTree as ET

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(RAIZ, "docs")
NODE = shutil.which("node")
TIPOS = ["geológica", "meteorológica", "hidrológica", "climatológica", "biológica", "tecnológica", "antropogénica", "__todos__"]


def _leer(n):
    with open(os.path.join(DOCS, n), encoding="utf-8") as f:
        return f.read()


def _iconos():
    codigo = "global.window = {addEventListener(){}}; global.document = {documentElement: {classList: {add(){}}}};" \
             "require(%s); console.log(JSON.stringify(window.ICT));" % json.dumps(os.path.join(DOCS, "portada.js"))
    out = subprocess.run([NODE, "-e", codigo], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-500:]
    return json.loads(out.stdout.strip().splitlines()[-1])


class Montaje(unittest.TestCase):
    def test_la_portada_carga_su_estilo_y_su_script_antes_de_app_js(self):
        h = _leer("index.html")
        self.assertIn('<body class="portada">', h)
        self.assertTrue(re.search(r'<link rel="stylesheet" href="portada\.css\?v=[0-9a-f]+">', h), "portada.css sin versión (?v=): ejecute marca.py")
        self.assertTrue(re.search(r'<script (?:defer )?src="portada\.js\?v=[0-9a-f]+"></script>', h), "portada.js sin versión (?v=): ejecute marca.py")
        self.assertTrue(h.index("interfaz.css") < h.index("portada.css"), "portada.css debe cargarse después de interfaz.css")
        self.assertTrue(h.index("portada.js") < h.index('src="app.js'), "portada.js debe cargarse antes de app.js (ICT)")

    def test_las_tarjetas_usan_los_iconos_propios_con_respaldo(self):
        a = _leer("app.js")
        self.assertIn("window.ICT && ICT[c] || X.ic(df.ic)", a)
        self.assertIn('window.ICT && ICT.__todos__ || X.ic("list")', a)

    def test_el_vidrio_solo_aplica_a_la_portada_y_al_estilo_cristal(self):
        css = _leer("portada.css")
        reglas = re.findall(r"(?m)^([^\s@/}{][^{]*)\{", css)
        sueltas = [r.strip() for r in reglas if "tipo" in r and "body.portada" not in r and "html.lite" not in r and ".tpi" not in r and "tipo:hover .tpi" not in r]
        self.assertEqual(sueltas, [], "reglas .tipo fuera del alcance de la portada: %s" % sueltas[:3])
        for sel in re.findall(r"(?m)^(:root\[data-estilo=cristal\][^{,]*)", css):
            self.assertIn("body.portada", sel)

    def test_letra_minima_11_px(self):
        for px in re.findall(r"font-size:\s*(\d+(?:\.\d+)?)px", _leer("portada.css")):
            self.assertGreaterEqual(float(px), 11)

    def test_respeta_movimiento_reducido_y_equipos_lentos(self):
        css, js = _leer("portada.css"), _leer("portada.js")
        self.assertIn("prefers-reduced-motion:reduce", css)
        self.assertIn("[data-mov=off]", css)
        self.assertIn("html.lite", css)
        self.assertIn('"lite"', js)
        self.assertIn("sala_lite", js)

    def test_el_modo_claro_deja_los_textos_legibles(self):
        css = _leer("portada.css")
        for k in ("tipo-t", "tipo-ej", "tipo-f", "tipo-go"):
            self.assertRegex(css, r"data-theme=light\] body\.portada \.%s[^{]*\{[^}]*color:#10253b!important" % k if k == "tipo-go" else r"data-theme=light\] body\.portada \.%s" % k)

    def test_el_fondo_compone_escena_base_y_fenomeno_del_dia(self):
        f = _leer("fondo.js")
        self.assertIn("r.o = escenaRiesgo", f)
        self.assertIn("DIB[s.o](t)", f)


@unittest.skipUnless(NODE, "node no disponible")
class Iconos(unittest.TestCase):
    def test_hay_un_icono_por_tipo_y_para_el_total(self):
        self.assertEqual(sorted(_iconos()), sorted(TIPOS))

    def test_cada_icono_es_un_svg_valido_y_con_zona_animable(self):
        for k, svg in _iconos().items():
            with self.subTest(tipo=k):
                raiz = ET.fromstring(svg)
                self.assertTrue(raiz.tag.endswith("svg"))
                self.assertEqual(raiz.get("viewBox"), "0 0 48 48")
                self.assertEqual(raiz.get("aria-hidden"), "true")
                clases = " ".join(e.get("class", "") for e in raiz.iter())
                self.assertIn("f", clases.split(), "falta el relleno suave (.f)")
                self.assertIn("a", clases.split(), "falta el acento (.a)")
                self.assertIn(raiz.get("class").split()[1], _leer("portada.css"), "el icono no tiene animación en portada.css")


if __name__ == "__main__":
    unittest.main()
