# -*- coding: utf-8 -*-
"""Líneas del mapa base: camino, río y límite deben distinguirse a simple vista y poder identificarse.
Estas pruebas cuidan que no vuelvan a mezclarse: familias de color distintas por naturaleza, una sola definición compartida por todos los mapas,
leyenda con todos los tipos, y el identificador de líneas (hover) que informa cuando varias coinciden en un mismo punto."""
import colorsys, json, os, re, shutil, subprocess

import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(RAIZ, "docs")
NODE = shutil.which("node")


def _leer(n):
    with open(os.path.join(DOCS, n), encoding="utf-8") as f:
        return f.read()


def _paleta(tema):
    js = _leer("base_vec.js")
    m = re.search(r"\b%s: \{(.*?)\}," % tema, js, re.S)
    assert m, "no se encontró la paleta «%s»" % tema
    return dict(re.findall(r'(\w+): "(#[0-9a-fA-F]{6})"', m.group(1)))


def _tono(hexa):
    r, g, b = (int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return h * 360, s, v


def _capas_declaradas():
    """Identificadores (sin el prefijo v-) de todas las capas que declara la base: add({id: "x"}) y carretera("x", …, borde)."""
    js = _leer("base_vec.js")
    ids = set(re.findall(r'add\(\{id: "([\w-]+)"', js))
    for ident, borde in re.findall(r'carretera\("([\w-]+)", \[[^\]]*\], [\d.]+, [\d.]+, \[[^\]]*\], [\w.]+, (true|false)', js):
        ids.add(ident)
        if borde == "true":
            ids.add(ident + "-c")
    return ids



class LineasMapa(unittest.TestCase):
    def test_rios_y_caminos_tienen_familias_de_color_distintas(self):
        for tema in ("osc", "cla"):
            with self.subTest(tema=tema):
                c = _paleta(tema)
                for k in ("rio", "rioFino"):
                    h, s, _ = _tono(c[k])
                    assert 195 <= h <= 225 and s >= .6, "el río «%s» (%s) debe ser azul/celeste saturado" % (k, c[k])
                for k in ("cPri", "cSec", "cAut", "cTrk"):
                    h, s, _ = _tono(c[k])
                    assert 25 <= h <= 50 and s >= .35, "el camino «%s» (%s) debe ser ámbar/ocre" % (k, c[k])
                # y ninguna familia se parece a la de los límites (violeta)
                for k in ("limDep", "limMun"):
                    h, s, _ = _tono(c[k])
                    assert 240 <= h <= 285, "el límite «%s» (%s) debe mantenerse en violeta" % (k, c[k])

    def test_caminos_con_borde_y_arroyos_intermitentes_a_trazos(self):
        js = _leer("base_vec.js")
        ids = _capas_declaradas()
        assert {"via-pri", "via-pri-c", "via-sec", "via-sec-c", "via-min", "via-min-c", "via-aut", "via-aut-c"} <= ids, "los caminos deben llevar borde (casing) para separarse del fondo"
        assert '"arroyo-i"' in js and "line-dasharray" in js, "los arroyos intermitentes van en trazo discontinuo"
        # el único trazo continuo de los límites: nunca punteado (queja anterior: «rayas sobre rayas»)
        lim = js[js.index("function limites("):js.index("function contorno(")]
        assert "dasharray" not in lim, "los límites deben ser líneas continuas"

    def test_una_sola_definicion_de_grupos_de_capas_para_todos_los_mapas(self):
        js = _leer("base_vec.js")
        m = re.search(r"var GRUPOS = \{rios: \[(.*?)\], vias: \[(.*?)\]\};", js, re.S)
        assert m, "BASEVEC debe declarar GRUPOS {rios, vias}"
        rios, vias = (set(re.findall(r'"([\w-]+)"', g)) for g in m.groups())
        assert {"rio", "arroyo", "arroyo-i"} <= rios
        assert {"via-pri", "via-sec", "via-min", "via-trk", "riel", "sendero"} <= vias
        # toda capa de la base de tipo línea de agua o camino (incluidos los bordes) pertenece a un grupo: si no, al apagar el grupo quedaría un resto visible
        for ident in _capas_declaradas():
            if ident.startswith(("rio", "arroyo")):
                assert ident in rios, "la capa «%s» (agua) no está en el grupo de ríos" % ident
            if ident.startswith(("via-", "riel", "sendero")):
                assert ident in vias, "la capa «%s» (camino) no está en el grupo de caminos; al apagarlo quedaría visible" % ident
        for f in ("mapaz.js", "modulo.js"):
            assert "BASEVEC.grupos" in _leer(f), "%s debe usar los grupos compartidos de BASEVEC" % f

    def test_todos_los_mapas_vectoriales_ofrecen_la_leyenda_de_lineas(self):
        assert "BASEVEC.control" in _leer("mapaz.js"), "mapaz.js (módulos) debe montar el control «Líneas del mapa»"
        assert "BASEVEC.control" in _leer("modulo.js"), "modulo.js debe montar el control «Líneas del mapa»"
        t = _leer("territorio.js")
        assert "BASEVEC.control" in t and "BASEVEC.leyenda" in t and 'data-bv="vias"' in t and 'data-bv="rios"' in t
        assert "BASEVEC.sobre(m" in t, "en el mapa de territorio las líneas de la base van por encima del relleno por municipio"
        assert "BASEVEC.htmlLineas" in t and "BASEVEC.htmlLineas" in _leer("modulo.js")

    def test_la_leyenda_incluye_todos_los_tipos_de_linea(self):
        js = _leer("base_vec.js")
        ley = js[js.index("function leyenda("):js.index("function control(")]
        for rotulo in ("Frontera del país", "Límite departamental", "Límite municipal", "Río", "Quebrada o arroyo", "Arroyo intermitente",
                       "Camino principal", "Camino secundario", "Camino local", "Camino de tierra", "Ferrocarril"):
            assert rotulo in ley, "la leyenda no incluye «%s»" % rotulo
        assert "Límites generalizados" in ley, "la leyenda debe advertir que los límites son generalizados"

    def test_el_texto_del_mapa_respeta_el_minimo_de_11_px(self):
        js = _leer("base_vec.js")
        for px in re.findall(r"font[^;\"']*?(\d+(?:\.\d+)?)px", js):
            assert float(px) >= 11, "tamaño de letra menor a 11 px en base_vec.js (%s px)" % px

    @unittest.skipUnless(NODE, "node no disponible")
    def test_el_identificador_informa_cuando_varias_lineas_coinciden(self):
        """Ejecuta BASEVEC.queLinea con un mapa simulado: río + límite municipal + camino en el mismo punto."""
        prueba = r"""
        const fs = require('fs'), vm = require('vm');
        vm.runInThisContext(fs.readFileSync(%r, 'utf8') + '\n;globalThis.BASEVEC = BASEVEC;');
        const B = globalThis.BASEVEC;
        const f = (layer, props, type) => ({layer: {id: layer, type: type || 'line'}, properties: props});
        function mapa(feats, ocultas) {
          return {getLayer: id => true, getLayoutProperty: (id, p) => (ocultas || []).includes(id) ? 'none' : 'visible',
                  queryRenderedFeatures: (b, o) => feats.filter(x => o.layers.includes(x.layer.id))};
        }
        const base = [f('v-rio', {class: 'river', name: 'Río Pilcomayo'}), f('m-l', {n: 'Huacaya'}), f('m-l', {n: 'Macharetí'}), f('v-via-pri', {class: 'primary', surface: 'paved'}), f('v-arroyo-i', {class: 'stream', intermittent: 1})];
        const r = B.queLinea(mapa(base), {x: 10, y: 10}, true);
        console.log(JSON.stringify(r.map(x => [x.tipo, x.nom, x.det || ''])));
        const sin = B.queLinea(mapa(base, ['v-rio']), {x: 10, y: 10}, true);
        console.log(JSON.stringify(sin.map(x => x.tipo)));
        console.log(JSON.stringify(B.queLinea(mapa([]), {x: 1, y: 1}, false)));
        console.log(B.htmlLineas(mapa([]), {x: 1, y: 1}, false) === '');
        """ % os.path.join(DOCS, "base_vec.js")
        out = subprocess.run([NODE, "-e", prueba], capture_output=True, text=True, timeout=30)
        assert out.returncode == 0, out.stderr[-600:]
        l1, l2, l3, l4 = out.stdout.strip().splitlines()
        filas = json.loads(l1)
        tipos = [x[0] for x in filas]
        assert tipos[0] == "Límite municipal" and filas[0][1] == "Huacaya | Macharetí", filas
        assert "Río" in tipos and len(tipos) >= 3, filas
        assert len(filas) <= 4, "el globo no debe pasar de 4 líneas"
        assert "Río" not in json.loads(l2), "una capa apagada no debe identificarse"
        assert json.loads(l3) == [] and l4 == "true"


if __name__ == "__main__":
    unittest.main()
