# -*- coding: utf-8 -*-
"""Reporte PDF «a la carta» (docs/reporter.js): el usuario elige amenazas y partes (con/sin mapa, antecedentes, indicadores…)
y la hoja A4 trae SOLO lo elegido. Estas pruebas cuidan: la dirección (URL) del reporte, que panel y hoja compartan una sola definición,
que el panel no choque con estilos de las páginas, que lo que se ve en pantalla coincida con lo que se imprime (ancho, saltos de página,
gráficos que no se cortan) y, si hay navegador disponible, el recorrido completo en un Chromium real."""
import functools
import json
import os
import re
import shutil
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(RAIZ, "docs")
NODE = shutil.which("node")


def _leer(n):
    return open(os.path.join(DOCS, n), encoding="utf-8").read()


def _rt(expr):
    """Evalúa una expresión JS sobre el módulo RT (parse/url/dicho no tocan el DOM) y devuelve su JSON."""
    prueba = "const RT = require(%s); console.log(JSON.stringify(%s));" % (json.dumps(os.path.join(DOCS, "reporter.js")), expr)
    out = subprocess.run([NODE, "-e", prueba], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout.strip().splitlines()[-1])


TODAS = ["res", "mapa", "his", "ind", "act", "met"]
sin_node = pytest.mark.skipif(not NODE, reason="node no disponible")


# ───────────── dirección del reporte ─────────────
@sin_node
def test_sin_partes_elegidas_el_reporte_las_incluye_todas_en_orden():
    o = _rt('RT.parse("terr=1&dep=La%20Paz")')
    assert o["sec"] == TODAS and o["hz"] == [] and o["per"] == "30" and o["d"] == "La Paz" and o["mn"] == ""


@sin_node
def test_el_ejemplo_del_usuario_granizo_con_mapa_y_antecedentes_sin_indicadores():
    o = _rt('RT.parse("terr=1&dep=La%20Paz&sec=mapa,his&hz=granizo&per=30")')
    assert o["sec"] == ["mapa", "his"] and o["hz"] == ["granizo"]
    assert "ind" not in o["sec"] and "res" not in o["sec"]


@sin_node
def test_se_descarta_lo_desconocido_lo_repetido_y_se_normaliza():
    o = _rt('RT.parse("dep=Beni&sec=his,zzz,mapa,his&hz=granizo,xx,ri,granizo&per=999&tit=%20%20Mi%20%20%20reporte%20&nota=%20hola%20", ["ri","granizo","helada"])')
    assert o["sec"] == ["mapa", "his"], "las partes salen en el orden del reporte, sin repetir ni desconocidas"
    assert o["hz"] == ["granizo", "ri"], "se descartan amenazas desconocidas y repetidas"
    assert o["per"] == "30", "un período inválido vuelve al valor por defecto"
    assert o["tit"] == "Mi reporte" and o["nota"] == "hola"
    assert _rt('RT.parse("sec=nada,otra").sec') == TODAS, "si ninguna parte es válida se incluyen todas"
    for p in ("7", "30", "90", "365"):
        assert _rt('RT.parse("per=%s").per' % p) == p


@sin_node
def test_titulo_y_nota_tienen_limite():
    o = _rt('RT.parse("tit=" + "a".repeat(500) + "&nota=" + "b".repeat(2000))')
    assert len(o["tit"]) == 120 and len(o["nota"]) == 600


@sin_node
def test_la_direccion_va_y_vuelve_sin_perder_nada():
    o = _rt('(() => { const o = {d: "Santa Cruz", mn: "Pailón", sec: ["mapa","his","met"], hz: ["ri","granizo"], per: "90", tit: "Ñandú & «prueba» = 1", nota: "línea 1; línea 2, ¿ok?"};'
            'const u = RT.url(o); return {u: u, back: RT.parse(u.split("?")[1]), o: o}; })()')
    assert o["u"].startswith("reporte.html?terr=1&dep=Santa%20Cruz&mun=Pail%C3%B3n&sec=mapa,his,met&hz=ri,granizo&per=90")
    assert o["back"] == o["o"]


@sin_node
def test_el_reporte_territorial_se_distingue_del_reporte_por_defecto():
    u = _rt('RT.url({d: "La Paz", mn: "", sec: ["res"], hz: [], per: "30", tit: "", nota: ""})')
    assert u.startswith("reporte.html?terr=1&dep=La%20Paz&sec=res&hz=&per=30") and "tit=" not in u and "nota=" not in u and "mun=" not in u


@sin_node
def test_dicho_enumera_lo_que_incluye_y_lo_que_no():
    d = _rt('RT.dicho({sec: ["mapa","his"], hz: ["granizo","zz"]}, {granizo: "Granizo, tormentas y vientos fuertes"})')
    assert d["amenazas"] == ["Granizo, tormentas y vientos fuertes", "zz"], "una amenaza sin nombre conocido se muestra con su clave"
    assert d["incluye"] == ["mapa", "antecedentes históricos"]
    assert len(d["incluye"]) + len(d["excluye"]) == len(TODAS) and "indicadores" in d["excluye"]


@sin_node
def test_partes_periodos_y_atajos_son_coherentes():
    partes = _rt("RT.PARTES.map(p => p[0])")
    assert partes == TODAS
    for nombre, claves in _rt("RT.PRESETS"):
        assert claves and all(k in partes for k in claves), "el atajo «%s» usa una parte que no existe" % nombre
    assert [p[0] for p in _rt("RT.PERS")] == ["7", "30", "90", "365"]


# ───────────── una sola definición y sin choques ─────────────
def test_panel_y_hoja_se_cargan_en_el_orden_correcto():
    for pag in ("departamento.html", "municipio.html"):
        h = _leer(pag)
        orden = [h.find(s) for s in ("territorio.js", "perfilr.js", "reporter.js")]
        assert all(i > 0 for i in orden) and orden == sorted(orden), "%s: reporter.js debe cargarse después de territorio.js y perfilr.js" % pag
        assert re.search(r'<script src="reporter\.js\?v=[0-9a-f]+', h), "%s: reporter.js sin versión (?v=) — ejecute marca.py" % pag
    r = _leer("reporte.html")
    orden = [r.find(s) for s in ("territorio.js", "indgraf.js", "perfilr.js", "reporter.js")]
    assert all(i > 0 for i in orden) and orden == sorted(orden) or (orden[0] < orden[3] and orden[1] < orden[3] and orden[2] < orden[3]), "reporte.html debe cargar reporter.js al final"
    assert 'P.get("terr")' in r and "RT.render(" in r, "reporte.html debe despachar el reporte territorial con RT.render"
    assert "terr" in r and "contexto" in r


def test_la_ficha_usa_el_panel_y_expone_lo_que_la_hoja_necesita():
    t = _leer("territorio.js")
    assert 'id="rtHost"' in t and "RT.panel(" in t
    assert re.search(r"api\s*=\s*\{[^}]*svgMapa[^}]*fichaSpecs", t, re.S) or ("svgMapa" in t and "fichaSpecs" in t), "TERR.api debe exponer svgMapa y fichaSpecs"
    p = _leer("perfilr.js")
    exp = re.search(r"return\s*\{([^}]*)\};\s*\}\)\(\);?\s*$", p)
    assert exp, "no se encontró la exportación de PRF (return {…} al final del módulo)"
    for k in ("perfil", "indicadores", "recs", "why", "dest", "HZ"):
        assert re.search(r"\b%s\b" % k, exp.group(1)), "PRF debe exportar «%s»" % k


def test_la_clase_del_panel_no_choca_con_estilos_de_las_paginas():
    """Error visto: la clase «rt» ya existía en departamento/municipio (barra de 10 px con overflow oculto) y el panel quedaba de 34 px."""
    js = _leer("reporter.js")
    assert 'class="card noimp rtp"' in js
    clases = {c for v in re.findall(r'class="([^"]*)"', js) for c in v.split()}
    assert "rt" not in clases, "ninguna clase del panel puede llamarse «rt»"
    for pag in ("departamento.html", "municipio.html"):
        h = _leer(pag)
        for sel in re.findall(r"\.(rtp|rt-[a-z]+)\s*\{", h):
            pytest.fail("%s ya define .%s: chocaría con el panel" % (pag, sel))


def test_un_solo_boton_para_generar_el_reporte():
    js = _leer("reporter.js")
    assert js.count('id="rpGo"') == 1, "el panel debe tener un único botón de generar (sin duplicados con la misma función)"
    assert js.count('name="rtm"') == 2, "dos modos: reporte por defecto y «Armar mi reporte»"


def test_el_reporte_por_defecto_conserva_su_direccion_anterior():
    js = _leer("reporter.js")
    assert re.search(r'reporte\.html\?dep=', js), "el reporte por defecto debe seguir usando reporte.html?dep=…&per=…"


# ───────────── lo que se ve = lo que se imprime ─────────────
def test_el_ancho_de_la_hoja_en_pantalla_es_el_de_la_impresion():
    """Error visto: los gráficos (SVG de tamaño fijo) se dibujaban con el ancho de pantalla y al imprimir sobraban en el borde derecho."""
    h = _leer("reporte.html")
    pad = re.search(r"\.hoja\{[^}]*padding:\s*(\d+)mm\s+(\d+)mm\s+(\d+)mm", h)
    pag = re.search(r"@page\{[^}]*margin:\s*(\d+)mm", h)
    assert pad and pag, "faltan el relleno de .hoja o el margen de @page"
    assert int(pad.group(2)) == int(pag.group(1)), "el relleno lateral de la hoja en pantalla debe igualar el margen de @page"
    assert re.search(r"\.hoja\{[^}]*width:\s*210mm", h) or "max-width:210mm" in h or "width:210mm" in h


def test_los_saltos_de_pagina_no_dejan_titulos_huerfanos_ni_mapas_partidos():
    h = _leer("reporte.html")
    imp = h[h.index("@media print"):]
    assert re.search(r"h2,h3\.hzh,\.pq\{break-after:avoid\}", imp), "los títulos deben ir con lo que sigue"
    assert re.search(r"\.mapu\{break-inside:avoid\}", imp), "cada mapa va completo con su nota"
    assert "break-inside:avoid" in _leer("indgraf.js"), "las tarjetas de indicador no se parten entre páginas"


def test_las_tarjetas_anchas_nacen_con_su_ancho_definitivo():
    """Las tarjetas anchas (series, ranking, dispersión) deben tener su clase ANTES de dibujar el gráfico, no después."""
    js, ig = _leer("reporter.js"), _leer("indgraf.js")
    assert 'classList.add("ig-w")' not in js, "agregar ig-w después de dibujar deja el gráfico con el ancho de una tarjeta angosta"
    assert re.search(r"ancha:\s*!!sp\.ancha", js)
    assert 'opts.ancha ? " ig-w" : ""' in ig


def test_los_mapas_del_reporte_llevan_leyenda_html_y_no_dentro_del_dibujo():
    js, t = _leer("reporter.js"), _leer("territorio.js")
    assert js.count("sinLey: true") >= 2 and "cfg.sinLey" in t, "la leyenda dentro del SVG queda de 5 px al imprimir: debe ser HTML"
    assert "disp: DISP" in js or "disp:DISP" in js
    assert re.search(r"cfg\.disp", t), "las etiquetas del mapa deben escalarse al tamaño con que se imprime"


def test_el_texto_del_reporte_respeta_el_minimo_de_11_px():
    for n in ("reporter.js", "reporte.html"):
        for px in re.findall(r"font-size:\s*(\d+(?:\.\d+)?)px", _leer(n)):
            assert float(px) >= 11, "tamaño de letra menor a 11 px en %s (%s px)" % (n, px)


# ───────────── recorrido real en un navegador (si hay) ─────────────
class _Quieto(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def sitio():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quieto, directory=DOCS))
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    yield "http://127.0.0.1:%d/" % srv.server_address[1]
    srv.shutdown()


@pytest.fixture(scope="module")
def navegador():
    sync = pytest.importorskip("playwright.sync_api")
    with sync.sync_playwright() as p:
        try:
            b = p.chromium.launch(args=["--no-sandbox"])
        except Exception as e:  # sin Chromium instalado
            pytest.skip("no hay navegador: %s" % str(e)[:80])
        yield b
        b.close()


def _abre(navegador, url, espera):
    ctx = navegador.new_context(viewport={"width": 1280, "height": 1000})
    pg = ctx.new_page()
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)[:200]))
    pg.goto(url, wait_until="domcontentloaded")
    pg.wait_for_selector(espera, timeout=90000, state="attached")
    pg.wait_for_timeout(800)
    return ctx, pg, errores


def test_navegador_reporte_de_granizo_con_mapa_y_antecedentes_sin_indicadores(sitio, navegador):
    ctx, pg, errores = _abre(navegador, sitio + "reporte.html?terr=1&dep=La%20Paz&sec=mapa,his&hz=granizo&per=30", "body[data-rt=listo]")
    try:
        assert errores == []
        h2 = [t.strip().lower() for t in pg.eval_on_selector_all(".hoja h2", "els => els.map(e => e.textContent)")]
        assert len(h2) == 2 and h2[0].startswith("1. mapa") and h2[1].startswith("2. antecedentes"), h2
        assert pg.locator(".mapg").count() == 1, "un mapa (granizo) y ninguno del riesgo integrado"
        assert pg.locator("section.ig").count() == 3, "meses, tipos y años; sin indicadores ni resumen"
        assert "Resumen del territorio" not in pg.inner_text(".hoja") and "Situación actual" not in pg.inner_text(".hoja")
        # ningún gráfico se sale de su tarjeta y la hoja mide lo mismo que al imprimir (186 mm ≈ 703 px)
        malos = pg.evaluate("""() => [].filter.call(document.querySelectorAll('.ig'), c => {
            const s = c.querySelector('.ig-c svg'); if (!s) return true;
            return s.getBoundingClientRect().width > c.querySelector('.ig-c').clientWidth + 1; }).map(c => c.id)""")
        assert malos == [], "gráficos más anchos que su tarjeta: %s" % malos
        ancho = pg.evaluate("""() => { const h = document.querySelector('.hoja'), cs = getComputedStyle(h);
            return h.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight); }""")
        assert abs(ancho - 186 * 96 / 25.4) <= 1.5, ancho
    finally:
        ctx.close()


def test_navegador_panel_de_reporte_en_la_ficha_del_departamento(sitio, navegador):
    ctx, pg, errores = _abre(navegador, sitio + "departamento.html?d=La%20Paz", "#rtPanel")
    try:
        assert pg.locator("#rtPanel").bounding_box()["height"] > 200, "el panel no debe quedar colapsado"
        assert pg.get_attribute("#rpGo", "href") == "reporte.html?dep=La%20Paz&per=30", "por defecto: el reporte de siempre"
        pg.click("input[name=rtm][value=arm]")
        pg.click("[data-q=none]")
        pg.check("input[data-hz=granizo]")
        pg.click("[data-p='1']")                    # «Mapa y antecedentes» = mapa, antecedentes y fuentes
        pg.uncheck("input[data-sec=met]")
        assert pg.get_attribute("#rpGo", "href") == "reporte.html?terr=1&dep=La%20Paz&sec=mapa,his&hz=granizo&per=30"
        resumen = pg.inner_text("#rtSum").lower()
        assert "granizo" in resumen and "mapa" in resumen and "indicadores" in resumen
        # sin ninguna parte no se puede generar
        for k in TODAS:
            pg.uncheck("input[data-sec=%s]" % k) if pg.is_checked("input[data-sec=%s]" % k) else None
        assert "dis" in pg.get_attribute("#rpGo", "class").split()
        assert errores == []
    finally:
        ctx.close()
