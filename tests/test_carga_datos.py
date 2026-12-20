# -*- coding: utf-8 -*-
"""SALA.cargar (lib.js) debe funcionar también en un entorno sin Cache API y con un `fetch` mínimo (solo json()), como el de
riesgo_diario.js en Node: una vez la carga instantánea dejó el índice de riesgo diario en 0 municipios porque exigía text()."""
import os, shutil, subprocess, unittest

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
NODE = shutil.which("node")

ARNES = """
  global.window = {addEventListener(){}};
  global.document = {getElementById(){ return null; }, body: {}};
  var RESP = %s;
  global.fetch = function (u) { var f = String(u).split("?")[0]; return Promise.resolve(RESP[f] ? RESP[f]() : {ok: false, json: function () { return Promise.resolve(null); }}); };
  require("vm").runInThisContext(require("fs").readFileSync(%r, "utf8"));
"""


def correr(respuestas_js, codigo):
    arnes = ARNES % (respuestas_js, os.path.join(DOCS, "lib.js"))
    # lib.js deja un temporizador de 20 s para olvidar la descarga en curso: se termina el proceso apenas se imprime el resultado
    out = subprocess.run([NODE, "-e", arnes + codigo.replace("console.log(", "console.log(", 1) + "setTimeout(function () { process.exit(0); }, 300);"], capture_output=True, text=True, timeout=30)
    return out


@unittest.skipUnless(NODE, "node no disponible")
class CargaDeDatos(unittest.TestCase):
    def test_fetch_minimo_solo_con_json(self):
        r = correr('{"a.json": function () { return {ok: true, json: function () { return Promise.resolve({n: 7}); }}; }}',
                   'SALA.cargar("a.json").then(function (d) { console.log(JSON.stringify(d)); }).catch(function (e) { console.log("FALLO " + e); });')
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        self.assertEqual(r.stdout.strip(), '{"n":7}')

    def test_fetch_normal_con_text(self):
        r = correr('{"b.json": function () { return {ok: true, text: function () { return Promise.resolve(\'{"n":9}\'); }}; }}',
                   'SALA.cargar("b.json").then(function (d) { console.log(JSON.stringify(d)); }).catch(function (e) { console.log("FALLO " + e); });')
        self.assertEqual(r.stdout.strip(), '{"n":9}')

    def test_archivo_ausente_rechaza_en_vez_de_devolver_vacio(self):
        r = correr("{}", 'SALA.cargar("falta.json").then(function () { console.log("resolvio"); }).catch(function (e) { console.log("rechazo " + e.red); });')
        self.assertEqual(r.stdout.strip(), "rechazo true")


if __name__ == "__main__":
    unittest.main()
