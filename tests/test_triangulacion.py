# -*- coding: utf-8 -*-
"""Pruebas de la triangulación: UNA escala (Alta / Media / Baja), UNA regla y UNA taxonomía de familias, en el motor y en el navegador.

La escala mide cuántas fuentes INDEPENDIENTES respaldan un hecho. Estas pruebas protegen cuatro cosas:
  1. la regla (cortes 3 y 2; cada medio distinto y cada familia no periodística suman una);
  2. la identidad de los medios (un medio con dos nombres cuenta una vez) y las copias (el mismo titular de agencia cuenta una vez);
  3. que eventos, hechos, avisos y tránsito usan esa misma regla y no una copia propia;
  4. que el navegador (docs/lib.js · SALA.TRI) dice exactamente lo mismo que triangulacion.py.
Se ejecutan con «python -m unittest discover -s tests» (es lo que hace la integración continua)."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import triangulacion as T  # noqa: E402
import unificar as U  # noqa: E402
import motor_hechos as M  # noqa: E402
import notificar as N  # noqa: E402
import transito as TR  # noqa: E402

NODE = shutil.which("node")
AHORA = 1_800_000_000_000
HORA = 3_600_000


def leer(*ruta):
    with open(os.path.join(RAIZ, *ruta), encoding="utf-8") as f:
        return f.read()


class Escala(unittest.TestCase):
    def test_una_escala_de_tres_niveles(self):
        self.assertEqual(T.NIVELES, ("Alta", "Media", "Baja"))
        self.assertEqual([T.nivel(n) for n in (0, 1, 2, 3, 4, 9)], ["Baja", "Baja", "Media", "Alta", "Alta", "Alta"])
        self.assertEqual((T.UMBRAL_ALTA, T.UMBRAL_MEDIA), (3, 2))

    def test_la_regla_suma_familias_no_periodisticas_y_origenes_de_prensa(self):
        self.assertEqual(T.evaluar(0, {"Oficial nacional"}), {"fuentes": 1, "nivel": "Baja"})
        self.assertEqual(T.evaluar(1, {"Prensa", "Satélite"}), {"fuentes": 2, "nivel": "Media"})      # «Prensa» no se cuenta dos veces
        self.assertEqual(T.evaluar(2, {"Satélite"}), {"fuentes": 3, "nivel": "Alta"})
        self.assertEqual(T.evaluar(3, ()), {"fuentes": 3, "nivel": "Alta"})
        self.assertEqual(T.evaluar(0, {"Oficial nacional", "Satélite", "Modelo"})["nivel"], "Alta")
        self.assertEqual(T.evaluar(0, ()), {"fuentes": 0, "nivel": "Baja"})

    def test_una_sola_taxonomia_de_familias(self):
        self.assertEqual(set(T.FAMILIA_DE.values()) - set(T.FAMILIAS), set(), "toda familia usada está declarada")
        self.assertEqual(T.familia("gdacs"), "Internacional")          # ya no existe «Satélite / GDACS»
        self.assertEqual(U.FAM, T.FAMILIA_DE, "unificar.py usa la taxonomía única, no la suya")
        self.assertEqual(T.familia("origen_desconocido"), "Otra")

    def test_las_palabras_de_caso_epidemiologico_no_son_niveles(self):
        for palabra in ("confirmado", "probable", "sin corroborar"):
            self.assertNotIn(palabra, [n.lower() for n in T.NIVELES])


class Identidad(unittest.TestCase):
    def test_un_medio_con_dos_nombres_es_un_medio(self):
        pares = [("El Deber", "Eldeber Com"), ("Opinión", "Opinion Com"), ("Los Tiempos", "Lostiempos Com"), ("Página Siete", "Paginasiete"),
                 ("El Día", "Eldia"), ("Erbol", "Erbol Com"), ("FM Bolivia", "Fmbolivia Com"), ("Brújula Digital", "Brujula")]
        for a, b in pares:
            self.assertEqual(T.clave_medio(a), T.clave_medio(b), "%s y %s son el mismo medio" % (a, b))
            self.assertEqual(T.canon_medio(a), T.canon_medio(b))
        self.assertNotEqual(T.clave_medio("Unitel"), T.clave_medio("Red Uno"))

    def test_lo_que_no_es_un_medio_periodistico_no_cuenta(self):
        for n in ("Amazon", "Yahoo Noticias", "Facebook", "MSN", "n", "A"):        # incluye letras sueltas: ruido del lector de portadas
            self.assertEqual(T.canon_medio(n), "")

    def test_unificar_usa_la_misma_identidad(self):
        self.assertEqual(U.canon_medio("Eldeber Com"), T.canon_medio("Eldeber Com"))


class Copias(unittest.TestCase):
    def test_el_mismo_titular_de_agencia_cuenta_una_vez(self):
        h = T.huella("Declaran emergencia por inundaciones en el Beni - Unitel")
        h2 = T.huella("Declaran emergencia por inundaciones en el Beni - Red Uno")
        self.assertEqual(h, h2, "el medio al final del titular no cambia la huella")
        o = T.origenes([["Unitel", 1000, h], ["Red Uno", 1100, h2]])
        self.assertEqual(len(o), 1)
        self.assertEqual((o[0]["medio"], o[0]["copias"]), ("Unitel", ["Red Uno"]), "el medio que publicó primero es el origen")

    def test_titulares_distintos_son_fuentes_distintas(self):
        o = T.origenes([["Unitel", 1000, T.huella("Declaran emergencia por inundaciones en el Beni")],
                        ["Red Uno", 1100, T.huella("Familias damnificadas por el desborde del río Mamoré reciben ayuda")]])
        self.assertEqual(len(o), 2)

    def test_registros_antiguos_sin_titular_por_medio_no_inventan_copias(self):
        e = {"medios": ["El Deber", "Opinión"], "ts": 1000, "titulo": "x"}
        self.assertEqual(len(T.origenes(T.notas_de(e), e["medios"])), 2)

    def test_une_notas_no_duplica_ni_pierde_medios(self):
        a = {"medios": ["Unitel"], "ts": 1000, "titulo": "Inundación en Rurrenabaque deja familias damnificadas hoy"}
        r = {"medios": ["Opinión"], "ts": 2000, "titulo": "Rurrenabaque: el río inunda barrios y hay evacuados en la zona"}
        T.une_notas(a, r)
        T.une_notas(a, r)                                                   # repetir no duplica
        self.assertEqual(sorted(n[0] for n in a["notas"]), ["Opinión", "Unitel"])


def _escenario(medios, notas=None, hay_senamhi=True, ts_prensa=None):
    """Una nota de prensa sobre un desborde en el Beni y, si se pide, un aviso del SENAMHI: la misma evidencia para eventos y para hechos."""
    ts = AHORA - HORA if ts_prensa is None else ts_prensa
    p = {"id": "p1", "origen": "prensa", "categoria": "hidrológica", "titulo": "Desborde del río Beni inunda comunidades en Rurrenabaque", "ts": ts, "ts_ult": ts,
         "departamentos": ["Beni"], "lugar": "Rurrenabaque", "lat": -14.4, "lon": -67.5, "medios": list(medios), "fuente": medios[0]}
    if notas:
        p["notas"] = [list(n) for n in notas]
    ev = [p]
    if hay_senamhi:
        ev.append({"id": "s1", "origen": "senamhi", "categoria": "hidrológica", "titulo": "Aviso de desborde de ríos en el Beni", "ts": ts - HORA, "ts_ult": ts + HORA,
                   "departamentos": ["Beni"], "medios": [], "fuente": "SENAMHI"})
    pr = {"p1": {"tipo": "hidrológica", "p_tipo": .9, "alt": "meteorológica", "estado": "ocurrido", "p_estado": .9}}
    return ev, pr


def _nivel_evento(ev):
    U.triangular(ev)
    c = ev[0]["confianza"]
    return c["nivel"], c["fuentes_independientes"]


def _nivel_hecho(ev, pr):
    H = M.construir(ev, pr, ahora=AHORA)
    assert len(H) == 1, H
    return H[0]["nc"], H[0]["fi"], H[0]


class Equivalencia(unittest.TestCase):
    """La misma evidencia da el mismo nivel como evento y como hecho: no hay dos reglas."""

    def comparar(self, esperado, *args, **kw):
        ev, pr = _escenario(*args, **kw)
        h_nivel, h_fi, h = _nivel_hecho(ev, pr)
        e_nivel, e_fi = _nivel_evento(ev)
        self.assertEqual((e_nivel, e_fi), esperado, "evento")
        self.assertEqual((h_nivel, h_fi), esperado, "hecho")
        return h

    def test_dos_medios_distintos_y_el_senamhi_son_tres_fuentes(self):
        ts = AHORA - HORA
        self.comparar(("Alta", 3), ["El Deber", "Opinión"],
                      [["El Deber", ts // 1000, T.huella("Desborde del río Beni inunda comunidades en Rurrenabaque")],
                       ["Opinión", ts // 1000 + 60, T.huella("Familias evacuadas en Rurrenabaque tras la crecida del Beni y el desborde")]])

    def test_un_medio_con_dos_nombres_cuenta_una_vez(self):
        h = self.comparar(("Media", 2), ["El Deber", "Eldeber Com"])
        self.assertEqual(h["m"], 1)

    def test_el_mismo_titular_en_dos_medios_cuenta_una_vez(self):
        ts = AHORA - HORA
        hu = T.huella("Desborde del río Beni inunda comunidades en Rurrenabaque")
        h = self.comparar(("Media", 2), ["Unitel", "Red Uno"], [["Unitel", ts // 1000, hu], ["Red Uno", ts // 1000 + 120, hu]])
        self.assertEqual(h["m"], 2, "se muestran los dos medios que lo publicaron…")
        self.assertEqual(h["fi"], 2, "…pero cuentan como una sola fuente de prensa")

    def test_sin_otra_fuente_es_baja(self):
        self.comparar(("Baja", 1), ["Unitel"], hay_senamhi=False)

    def test_el_hecho_ya_no_usa_la_escala_antigua(self):
        ev, pr = _escenario(["Unitel"])
        h = _nivel_hecho(ev, pr)[2]
        self.assertNotIn("cf", h)
        self.assertIn(h["nc"], T.NIVELES)
        self.assertTrue(0 <= h["pu"] <= 100)
        self.assertIn("_or", h, "el motor guarda los orígenes para aprender; generar() no los publica")

    def test_credibilidad_no_sube_por_copias(self):
        ts = AHORA - HORA
        hu = T.huella("Desborde del río Beni inunda comunidades en Rurrenabaque")
        solo = _nivel_hecho(*_escenario(["Unitel"]))[2]["pu"]
        copiado = _nivel_hecho(*_escenario(["Unitel", "Red Uno"], [["Unitel", ts // 1000, hu], ["Red Uno", ts // 1000 + 120, hu]]))[2]["pu"]
        self.assertEqual(solo, copiado, "una copia no aporta credibilidad")


class OtrosUsos(unittest.TestCase):
    def test_transito_cuenta_origenes_con_la_regla_unica(self):
        t = "Choque en la carretera La Paz Oruro deja dos heridos"
        notas = [{"fuente": "Unitel", "ts": 1000, "titulo": t + " - Unitel"}, {"fuente": "Red Uno", "ts": 2000, "titulo": t + " - Red Uno"}]
        c = TR.confianza_de(notas, ["Unitel", "Red Uno"])
        self.assertEqual((c["nivel"], c["origenes"]), ("Baja", 1), "el mismo titular en dos medios es una sola fuente")
        c2 = TR.confianza_de([{"fuente": "Unitel", "ts": 1000, "titulo": t}, {"fuente": "Opinión", "ts": 2000, "titulo": "Bloqueo y choque en la ruta Oruro La Paz: tráfico detenido"}], ["Unitel", "Opinión"])
        self.assertEqual((c2["nivel"], c2["origenes"]), ("Media", 2))

    def test_avisos_usan_nivel_alta(self):
        h = {"k": "x1", "tu": 1000, "pr": 10, "nv": 2, "nc": "Alta", "of": False, "t": "hidrológica", "ti": "t", "m": 2, "co": []}
        self.assertTrue(N.importante(h))
        self.assertFalse(N.importante(dict(h, nc="Media")))
        self.assertFalse(N.importante(dict(h, nc="Baja")))

    def test_el_estado_de_avisos_del_formato_anterior_no_repite_avisos(self):
        h = {"k": "x1", "tu": 1000, "pr": 10, "nv": 2, "nc": "Alta", "of": False}
        viejo = {"x1": {"t": 500, "nv": 2, "cf": "confirmado"}}              # docs/notificados.json de antes de la escala única
        av, est = N.decidir([h], viejo, 2000)
        self.assertEqual(av, [], "no se vuelve a avisar lo ya avisado")
        self.assertEqual(est["x1"]["nc"], "Alta")
        h2 = dict(h, nc="Media")
        av2, est2 = N.decidir([h2], {"x1": {"t": 500, "nv": 2, "nc": "Media"}}, 2000)
        self.assertEqual(av2, [])
        av3, _ = N.decidir([dict(h2, nv=3, nc="Alta", pr=10)], est2, 3000)
        self.assertEqual(len(av3), 1, "subir a confianza Alta con nivel Naranja o más sí se avisa")


class Espejo(unittest.TestCase):
    """docs/lib.js (SALA.TRI) es el espejo del navegador: tiene que decir exactamente lo mismo que triangulacion.py."""

    @classmethod
    def setUpClass(cls):
        m = re.search(r"/\*TRI:inicio[^*]*\*/(.*?)/\*TRI:fin\*/", leer("docs", "lib.js"), re.S)
        cls.bloque = m.group(1) if m else None

    def js(self):
        if not NODE:
            self.skipTest("node no disponible")
        self.assertIsNotNone(self.bloque, "falta el bloque TRI:inicio … TRI:fin en docs/lib.js")
        codigo = self.bloque + ";console.log(JSON.stringify({niveles: TRI.niveles, alta: TRI.umbralAlta, media: TRI.umbralMedia, regla: TRI.regla, familias: TRI.familias," \
                                " familiaDe: TRI.familiaDe, color: TRI.color, texto: TRI.texto, queEs: TRI.queEs, cortes: [0,1,2,3,4,9].map(TRI.nivel), otra: TRI.familia('xx')}));"
        r = subprocess.run([NODE, "-e", codigo], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        return json.loads(r.stdout.strip().splitlines()[-1])

    def test_misma_escala_regla_y_familias(self):
        j, d = self.js(), T.definicion()
        self.assertEqual(j["niveles"], d["niveles"])
        self.assertEqual((j["alta"], j["media"]), (d["umbral_alta"], d["umbral_media"]))
        self.assertEqual(j["familias"], d["familias"])
        self.assertEqual(j["familiaDe"], d["familia_de"])
        self.assertEqual(j["regla"], T.REGLA, "el texto de la regla es el mismo en el motor y en el navegador")
        self.assertEqual(j["cortes"], [T.nivel(n) for n in (0, 1, 2, 3, 4, 9)])
        self.assertEqual(j["otra"], "Otra")

    def test_cada_nivel_tiene_color_texto_y_explicacion(self):
        j = self.js()
        for n in T.NIVELES:
            self.assertRegex(j["color"][n], r"^#[0-9a-f]{6}$")
            self.assertRegex(j["texto"][n], r"^#[0-9a-f]{6}$")
            self.assertTrue(j["queEs"][n])


class SinCopias(unittest.TestCase):
    """Ningún otro archivo vuelve a definir la regla ni la escala antigua."""

    def archivos(self, carpeta, ext):
        for dp, dn, fn in os.walk(os.path.join(RAIZ, carpeta)):
            dn[:] = [d for d in dn if d not in ("reportes", "datos", "abierto", "__pycache__", "tests", ".git", "node_modules")]
            for f in fn:
                if f.endswith(ext):
                    yield os.path.join(dp, f)

    def test_ningun_modulo_del_motor_copia_la_regla(self):
        for ruta in self.archivos(".", ".py"):
            if os.path.dirname(ruta) != RAIZ or os.path.basename(ruta) == "triangulacion.py":
                continue
            with open(ruta, encoding="utf-8") as f:
                t = f.read()
            self.assertIsNone(re.search(r"""["']Alta["']\s+if\b""", t), os.path.basename(ruta) + " define su propia regla de nivel")
            self.assertNotIn("sin corroborar", t.lower(), os.path.basename(ruta))
            self.assertIsNone(re.search(r"""\[\s*["']cf["']\s*\]|\.get\(\s*["']cf["']""", t), os.path.basename(ruta) + " usa el campo «cf» de la escala antigua")

    def test_la_interfaz_no_usa_la_escala_antigua(self):
        prohibido = ["sin corroborar", "Confirmado o probable", "Confirmados o probables", "Un solo medio: sin confirmar", "Satélite / GDACS"]
        for ruta in list(self.archivos("docs", ".js")) + list(self.archivos("docs", ".html")):
            with open(ruta, encoding="utf-8") as f:
                t = f.read()
            for p in prohibido:
                self.assertNotIn(p.lower(), t.lower(), "%s contiene «%s»" % (os.path.basename(ruta), p))
            self.assertIsNone(re.search(r"\b(CFN|CFC|CFT)\b", t), os.path.basename(ruta) + " conserva una tabla de confianza propia")

    def test_las_vistas_de_evidencia_usan_las_familias_de_SALA_TRI(self):
        for n in ("evidencia.js", "triangulacion.js"):
            t = leer("docs", n)
            self.assertNotIn('"ins"', t, n)
            self.assertNotIn('n: "Instrumental"', t, n + ": «Instrumental» ya no es una familia de fuentes")
        self.assertIn("S.TRI.familiaDe", leer("docs", "evidencia.js"))
        self.assertIn("S.TRI.familia(", leer("docs", "triangulacion.js"))


if __name__ == "__main__":
    unittest.main()
