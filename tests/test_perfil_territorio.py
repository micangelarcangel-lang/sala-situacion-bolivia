# -*- coding: utf-8 -*-
"""Perfil de riesgo por territorio: la ficha de un departamento o municipio ordena SUS amenazas y cada indicador ofrece varias gráficas.
Estas pruebas cuidan lo que no debe volver a romperse: los scripts cargados, los datos geográficos derivados y el mínimo de tres vistas por indicador."""
import json, os, re, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(RAIZ, "docs")
DEPS = ["La Paz", "Cochabamba", "Santa Cruz", "Oruro", "Potosí", "Chuquisaca", "Tarija", "Beni", "Pando"]


def _leer(n):
    return open(os.path.join(DOCS, n), encoding="utf-8").read()


def test_las_fichas_cargan_el_menu_de_graficas_y_el_perfil_despues_de_territorio():
    for pag in ("departamento.html", "municipio.html"):
        h = _leer(pag)
        i, j, k = (h.find('src="%s' % s) for s in ("territorio.js", "indgraf.js", "perfilr.js"))
        assert -1 < i < j < k, "%s debe cargar territorio.js, luego indgraf.js y luego perfilr.js" % pag


def test_cada_forma_de_dato_ofrece_al_menos_tres_graficas():
    js = _leer("indgraf.js")
    m = re.search(r"var ORD = \{(.*?)\};", js, re.S)
    assert m, "no se encontró el orden de vistas (ORD)"
    formas = re.findall(r"(\w+): \[([^\]]*)\]", m.group(1))
    assert {f for f, _ in formas} >= {"serie", "cat", "mes", "medidor", "rank", "xy"}
    for forma, vistas in formas:
        assert len(re.findall(r'"\w+"', vistas)) >= 3, "la forma «%s» ofrece menos de tres gráficas" % forma


def test_los_nueve_departamentos_tienen_rasgos_geograficos_declarados():
    js = _leer("perfilr.js")
    geo = js[js.index("var GEO = {"):js.index("/* ───────── utilidades de datos")]
    for d in DEPS:
        assert '"%s": {z:' % d in geo, "falta el contexto geográfico de %s" % d
    assert geo.count("p: {") == 9 and geo.count("r: {") == 9


def test_relaciones_geograficas_derivadas():
    d = json.load(open(os.path.join(DOCS, "terr_hidro.json"), encoding="utf-8"))
    assert sorted(d["dep"]) == sorted(DEPS) and len(d["mun"]) == 339
    assert d["meta"]["fuente"] and d["meta"]["metodo"]
    p = d["dep"]["Potosí"]
    assert any(l[0] == "Salar de Uyuni" for l in p["lagos"]), "Potosí debe incluir el Salar de Uyuni"
    nombres = [r[0].lower().replace("í", "i") for r in p["rios"]]
    assert any("pilcomayo" in n for n in nombres), "Potosí debe incluir el río Pilcomayo"
    assert any(c[0].startswith("Cuenca del Plata") for c in p["cuencas"])
    # no hay nombres de río repetidos por variante (Río/Rio)
    sin = [re.sub(r"[^a-z ]", "", r[0].lower().replace("í", "i").replace("ó", "o")) for r in p["rios"]]
    assert len(sin) == len(set(sin))


def test_la_tarjeta_de_inicio_tiene_un_solo_boton_hacia_el_territorio():
    h = _leer("index.html")
    assert 'id="tGo"' in h and "Ver perfil de riesgo" in h
    assert "Mapa de territorios" not in h[h.index('id="tGo"') - 800:h.index('id="tGo"') + 400]


def test_los_graficos_se_dibujan_diferidos_y_se_ajustan_al_ancho():
    """Error visto en producción: las tarjetas nacían con el ancho provisional de la cuadrícula y se salían de su recuadro."""
    js = _leer("indgraf.js")
    assert "ResizeObserver" in js and "IntersectionObserver" in js, "cada gráfico debe ajustarse solo y dibujarse al ser visible"
    assert ".ig-c{width:100%;min-width:0;min-height:230px;overflow:hidden" in js, "el contenedor del gráfico nunca debe desbordar su tarjeta"
    assert "beforeprint" in js, "antes de imprimir deben dibujarse los gráficos pendientes"


def test_toda_forma_declarada_en_el_orden_por_defecto_tiene_su_dibujo():
    """Cada gráfica del menú «Ver como» debe estar definida (se ejecuta indgraf.js con un navegador simulado mínimo)."""
    import shutil
    import subprocess
    if not shutil.which("node"):
        import pytest
        pytest.skip("node no disponible")
    guion = (
        "global.window={addEventListener:function(){}};global.document={documentElement:{getAttribute:function(){return 'dark'}},getElementById:function(){return null}};"
        "global.MutationObserver=function(){this.observe=function(){}};global.localStorage={getItem:function(){return null},setItem:function(){}};"
        "const fs=require('fs'),vm=require('vm');vm.runInThisContext(fs.readFileSync(process.argv[1],'utf8')+'\\n;globalThis.__IG=IG;');"
        "const ig=globalThis.__IG,mal=[];Object.keys(ig.ORD).forEach(function(f){if(ig.ORD[f].length<3)mal.push(f+': menos de 3');ig.ORD[f].forEach(function(id){const v=ig.V[f]&&ig.V[f][id];if(!v||typeof v.f!=='function'||!v.t)mal.push(f+'.'+id)})});"
        "console.log(JSON.stringify(mal));"
    )
    r = subprocess.run(["node", "-e", guion, os.path.join(DOCS, "indgraf.js")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-400:]
    assert json.loads(r.stdout.strip().splitlines()[-1]) == [], r.stdout
