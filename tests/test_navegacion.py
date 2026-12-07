# -*- coding: utf-8 -*-
"""La navegación sale de UN manifiesto (docs/nav.js): estas pruebas impiden que vuelvan los destinos duplicados, las páginas huérfanas
(como el explorador, que antes no tenía entrada en el menú), los enlaces rotos y los números distintos entre el menú y las tarjetas."""
import glob, json, os, re, struct, sys
from urllib.parse import urlsplit

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(RAIZ, "docs")
sys.path.insert(0, RAIZ)
import marca


def _leer(nombre):
    return open(os.path.join(DOCS, nombre), encoding="utf-8").read()


def manifiesto():
    m = re.search(r"/\*NAV:INICIO\*/(.*?)/\*NAV:FIN\*/", _leer("nav.js"), re.S)
    assert m, "no se encontró el manifiesto entre /*NAV:INICIO*/ y /*NAV:FIN*/"
    return json.loads(m.group(1))


def _items():
    return [(a, it) for a in manifiesto()["areas"] for it in a["it"]]


def test_cada_area_y_cada_item_dicen_para_que_sirven():
    ids = set()
    for a in manifiesto()["areas"]:
        assert a["t"] and a["ic"] and len(a["para"]) >= 20 and a["it"], "área incompleta: %s" % a.get("id")
        assert a["id"] not in ids, "id repetido: %s" % a["id"]
        ids.add(a["id"])
        for it in a["it"]:
            assert it["t"] and it["ic"] and it["h"] and it.get("k"), "ítem incompleto: %s" % it
            assert len(it["para"]) >= 20, "el ítem «%s» no explica para qué sirve" % it["t"]
            assert it["id"] not in ids, "id repetido: %s" % it["id"]
            ids.add(it["id"])


def test_cada_destino_aparece_una_sola_vez_y_cada_nombre_tambien():
    hrefs, nombres = {}, {}
    for a, it in _items():
        assert it["h"] not in hrefs, "«%s» y «%s» llevan al mismo destino (%s)" % (hrefs.get(it["h"]), it["t"], it["h"])
        hrefs[it["h"]] = it["t"]
        assert it["t"] not in nombres, "el nombre «%s» está repetido" % it["t"]
        nombres[it["t"]] = 1


def test_los_destinos_existen_y_las_pestanas_del_inicio_tambien():
    tabs = re.search(r"var TABS = \[(.*?)\];\n", _leer("app.js"), re.S).group(1)
    pestanas = set(re.findall(r'\["(\w+)", "', tabs))
    for a, it in _items():
        u = urlsplit(it["h"])
        assert os.path.exists(os.path.join(DOCS, u.path)), "no existe %s (ítem «%s»)" % (u.path, it["t"])
        if u.fragment:
            assert u.path == "index.html" and u.fragment in pestanas, "la pestaña #%s no existe en el inicio" % u.fragment


def test_ninguna_pagina_queda_sin_entrada():
    nav = manifiesto()
    en_menu = {urlsplit(it["h"]).path for _, it in _items()}
    for ruta in glob.glob(os.path.join(DOCS, "*.html")):
        p = os.path.basename(ruta)
        assert p in en_menu or p in nav["paginas"], "%s no está en el menú ni en «paginas» del manifiesto: queda huérfana" % p
    for p, d in nav["paginas"].items():
        assert os.path.exists(os.path.join(DOCS, p)), "«paginas» menciona %s, que no existe" % p
        if d.get("area") not in ("", "*"):
            assert d["area"] in {a["id"] for a in nav["areas"]}, "área desconocida en %s" % p
        if d.get("item"):
            assert d["item"] in {it["id"] for _, it in _items()}, "ítem desconocido en %s" % p


def test_toda_pagina_con_encabezado_carga_la_navegacion_y_la_marca():
    for ruta in glob.glob(os.path.join(DOCS, "*.html")):
        t = open(ruta, encoding="utf-8").read()
        p = os.path.basename(ruta)
        if "s2.js" in t:
            assert "<!--nav:inicio-->" in t and "nav.js?v=" in t and "nav.css?v=" in t, "%s usa el encabezado pero no carga nav.js/nav.css (ejecute python3 marca.py)" % p
        assert "<!--marca:inicio-->" in t and 'rel="icon"' in t and 'property="og:image"' in t, "%s no tiene el icono ni la vista previa (ejecute python3 marca.py)" % p


def test_cabeceras_y_versiones_estan_al_dia():
    """Si cambia un .js/.css o la marca, hay que ejecutar python3 marca.py: el «?v=» es el resumen del contenido (sin caché vieja)."""
    for ruta in glob.glob(os.path.join(DOCS, "*.html")):
        t = open(ruta, encoding="utf-8").read()
        assert marca.versiones(t) == t, "%s tiene versiones de recursos desactualizadas (ejecute python3 marca.py)" % os.path.basename(ruta)
        assert marca.bloque_nav() in t, "%s tiene el bloque de navegación desactualizado" % os.path.basename(ruta)


def test_el_menu_y_las_tarjetas_cuentan_con_la_misma_funcion():
    app, s2 = _leer("app.js"), _leer("s2.js")
    assert "X.listaTipo(D.ev, c, now)" in app and "X.resumenTipo(L, now)" in app, "las tarjetas del inicio deben usar las funciones compartidas"
    assert "conteoTipos(ev, Date.now())" in s2, "el menú debe contar con conteoTipos"
    assert "function unico(A) { return X.unico(A); }" in app, "el inicio no debe tener su propio «unico»"


def test_indice_de_territorios_cubre_los_339_municipios():
    ind = json.load(open(os.path.join(DOCS, "buscar_territorios.json"), encoding="utf-8"))
    geo = json.load(open(os.path.join(DOCS, "geo_mun.geojson"), encoding="utf-8"))["features"]
    assert len(ind["dep"]) == 9 and len(ind["mun"]) == len(geo) == 339
    assert {(m[0], m[1]) for m in ind["mun"]} == {(f["properties"]["n"], f["properties"]["d"]) for f in geo}


def _png(ruta):
    b = open(ruta, "rb").read(24)
    assert b[:8] == b"\x89PNG\r\n\x1a\n", ruta
    return struct.unpack(">II", b[16:24])


def test_la_marca_tiene_todos_sus_formatos():
    d = os.path.join(DOCS, "marca")
    for f in ("marca.svg", "favicon.svg", "favicon.ico", "apple-touch-icon.png", "icon-32.png", "icon-192.png", "icon-512.png", "icon-maskable-512.png", "og.png"):
        assert os.path.getsize(os.path.join(d, f)) > 200, f
    assert _png(os.path.join(d, "apple-touch-icon.png")) == (180, 180)
    assert _png(os.path.join(d, "icon-192.png")) == (192, 192) and _png(os.path.join(d, "icon-512.png")) == (512, 512)
    assert _png(os.path.join(d, "og.png")) == (1200, 630)
    assert os.path.getsize(os.path.join(d, "og.png")) < 300 * 1024, "la vista previa debe pesar menos de 300 KB (WhatsApp)"
    man = json.load(open(os.path.join(DOCS, "site.webmanifest"), encoding="utf-8"))
    for i in man["icons"]:
        assert os.path.exists(os.path.join(DOCS, i["src"])), i["src"]


def test_la_silueta_de_la_marca_sale_del_contorno_del_pais():
    d, f, n = marca.silueta(376)
    assert 40 <= n <= 160 and d.startswith("M") and d.endswith("Z")
    x, y = f(*marca.LAPAZ)
    assert 0 < x < 376 and 0 < y < 376


def test_las_areas_tienen_destino_y_las_rutas_salen_del_manifiesto():
    """La ruta «Hoy › Área › Página» la genera nav.js (migas): ningún módulo debe escribir la suya a mano (antes decía «Tablero» y el menú decía «Hoy»)."""
    for a in manifiesto()["areas"]:
        assert a.get("h"), "el área «%s» no tiene destino propio (h): la ruta de migas no sabe adónde llevar" % a["t"]
        assert os.path.exists(os.path.join(DOCS, urlsplit(a["h"]).path)), "el destino del área «%s» no existe: %s" % (a["t"], a["h"])
    for ruta in glob.glob(os.path.join(DOCS, "*.js")) + glob.glob(os.path.join(DOCS, "*.html")):
        t = open(ruta, encoding="utf-8").read()
        assert 'href="index.html">Tablero</a>' not in t, "%s escribe su ruta a mano: use X.migas()" % os.path.basename(ruta)
    s2 = _leer("s2.js")
    assert "migas: migas" in s2 and "NAVUI.migas" in s2, "S2 debe exportar migas (desde nav.js)"


def test_letra_minima_de_11_px_en_estilos_y_graficos():
    """Nada de texto de 9–10,5 px (ilegible en pantallas de campo). La hoja de impresión (estilo.css) queda fuera. Los gráficos ECharts se corrigen en
    ejecución con el gancho de s2.js, porque varios módulos crean los suyos."""
    css = re.compile(r"font-size:\s*(\d+(?:\.\d+)?)px")
    svg = re.compile(r'font-size="(\d+(?:\.\d+)?)"')
    malos = []
    for ruta in glob.glob(os.path.join(DOCS, "*.css")) + glob.glob(os.path.join(DOCS, "*.html")) + glob.glob(os.path.join(DOCS, "*.js")):
        if os.path.basename(ruta) == "estilo.css":
            continue
        t = open(ruta, encoding="utf-8").read()
        for rx in (css, svg):
            for m in rx.finditer(t):
                if float(m.group(1)) < 11:
                    malos.append("%s: %s" % (os.path.basename(ruta), m.group(0)))
    assert not malos, "letra menor de 11 px: " + "; ".join(malos[:12])
    s2 = _leer("s2.js")
    assert "echarts.init = function" in s2 and "o[k] = MIN" in s2, "falta el gancho que sube a 11 px la letra de los gráficos"


def test_el_explorador_y_la_tabla_de_sismos_se_pueden_usar_con_teclado():
    d = _leer("distrib.js")
    assert 'en.setAttribute("aria-label"' in d and 'addEventListener("focus"' in d, "cada punto del explorador debe tener nombre y mostrar su ficha al enfocarse"
    g = _leer("geologica.js")
    assert 'tabindex="0"' in g and "r.onkeydown" in g, "las filas de la tabla de sismos deben abrirse con Enter"
