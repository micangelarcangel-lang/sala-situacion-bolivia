# -*- coding: utf-8 -*-
"""Pruebas del aprendizaje permanente: se suma una sola vez cada hecho cerrado, los índices por medio son prudentes con pocos casos,
las variables críticas y la calibración salen de los contadores, y la lectura adaptativa reordena sin dejar a nadie fuera.
Se ejecutan con «python -m unittest discover -s tests»."""
import json
import os
import shutil
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import aprendizaje as A  # noqa: E402
import captacion as C  # noqa: E402
import triangulacion as T  # noqa: E402

DIA = 86_400_000
AHORA = 1_800_000_000_000


def hecho(k, medios, t="hidrológica", co=(), of=False, dias_inactivo=10, copias=None, ts0=1_700_000_000, **kw):
    """Un hecho cerrado con orígenes [clave, medio, segundos, copias]; medios = lista de nombres en orden de publicación."""
    copias = copias or {}
    o = [[T.clave_medio(m), T.canon_medio(m) or m, ts0 + i * 600, list(copias.get(m, []))] for i, m in enumerate(medios)]
    h = {"k": k, "t": t, "d": ["La Paz"], "tu": AHORA - dias_inactivo * DIA, "_or": o, "co": [{"o": c} for c in co], "of": of, "fi": len(o) + len(set(co)), "fam": 0, "fal": 0, "her": 0}
    h.update(kw)
    return h


class Estadistica(unittest.TestCase):
    def test_wilson_es_prudente_con_pocos_casos(self):
        lo, hi = A.wilson(3, 3)
        self.assertLess(lo, .5)                       # 3 de 3 no es certeza
        self.assertEqual(A.wilson(0, 0), (0.0, 1.0))
        lo2, hi2 = A.wilson(90, 100)
        self.assertGreater(lo2, .8)
        self.assertLess(hi2 - lo2, .2)

    def test_etapas_por_numero_de_casos(self):
        self.assertEqual([A.etapa(n) for n in (1, 7, 8, 24, 25, 100)], ["En prueba", "En prueba", "En consolidación", "En consolidación", "Consolidada", "Consolidada"])

    def test_un_medio_en_prueba_no_cambia_de_peso_y_uno_consolidado_cambia_poco(self):
        self.assertEqual(A.multiplicador({"n": 5, "co": 5}, .6), 1.0)
        self.assertEqual(A.multiplicador({"n": 8, "co": 8}, .6), round(1 + .8 * ((8 + A.PRIOR_K * .6) / (8 + A.PRIOR_K) - .6), 3))
        alto = A.multiplicador({"n": 500, "co": 500}, .6)
        bajo = A.multiplicador({"n": 500, "co": 0}, .6)
        self.assertLessEqual(alto, A.MULT_MAX)
        self.assertGreaterEqual(bajo, A.MULT_MIN)
        self.assertGreater(alto, 1)
        self.assertLess(bajo, 1)

    def test_informacion_mutua(self):
        util = {"a": {"n": 50, "pos": 50}, "b": {"n": 50, "pos": 0}}
        inutil = {"a": {"n": 50, "pos": 25}, "b": {"n": 50, "pos": 25}}
        self.assertGreater(A._info_mutua(util), .5)
        self.assertLess(A._info_mutua(inutil), .01)


class PruebaDeAzar(unittest.TestCase):
    """Una variable solo es «crítica» si supera al azar: la prueba G y la función de χ² se comprueban contra valores de tabla conocidos."""

    def test_chi_cuadrado_contra_valores_de_tabla(self):
        for gl, x in ((1, 3.841), (2, 5.991), (4, 9.488), (8, 15.507), (10, 18.307)):
            self.assertAlmostEqual(A.chi2_sf(x, gl), .05, places=3)
        self.assertAlmostEqual(A.chi2_sf(4.605, 2), .10, places=3)
        self.assertEqual(A.chi2_sf(0, 3), 1.0)
        self.assertEqual(A.chi2_sf(5, 0), 1.0)

    def test_variable_sin_relacion_no_es_senal(self):
        g, gl, p = A.prueba_g({"a": {"n": 50, "pos": 25}, "b": {"n": 50, "pos": 25}})
        self.assertEqual((round(g, 6), gl), (0.0, 1))
        self.assertEqual(p, 1.0)

    def test_variable_con_relacion_clara_es_senal(self):
        g, gl, p = A.prueba_g({"a": {"n": 40, "pos": 38}, "b": {"n": 40, "pos": 2}})
        self.assertEqual(gl, 1)
        self.assertLess(p, 1e-10)

    def test_categorias_pequenas_se_agrupan_y_sin_contraste_no_se_prueba(self):
        g, gl, p = A.prueba_g({"a": {"n": 30, "pos": 15}, "b": {"n": 2, "pos": 2}, "c": {"n": 2, "pos": 0}})
        self.assertEqual(gl, 1, "b y c suman 4 casos: se agrupan en «otras» y quedan 2 categorías")
        self.assertEqual(A.prueba_g({"a": {"n": 40, "pos": 40}, "b": {"n": 40, "pos": 40}})[2], 1.0, "todos respaldados: no hay nada que contrastar")
        self.assertEqual(A.prueba_g({"a": {"n": 10, "pos": 5}})[2], 1.0, "una sola categoría")

    def test_el_ranking_separa_senal_de_ruido_y_corrige_por_comparaciones(self):
        est = A.vacio()
        est["vars"] = {"tipo de peligro": {"hidrológica": {"n": 40, "pos": 38}, "geológica": {"n": 40, "pos": 2}},
                       "cifras": {"con cifras": {"n": 40, "pos": 21}, "sin cifras": {"n": 40, "pos": 19}},
                       "departamento": {"La Paz": {"n": 27, "pos": 16}, "Cochabamba": {"n": 27, "pos": 12}, "Beni": {"n": 26, "pos": 14}}}
        A.derivar(est, AHORA)
        R = {r["v"]: r for r in est["resumen"]["variables"]}
        self.assertTrue(R["tipo de peligro"]["sig"])
        self.assertFalse(R["cifras"]["sig"])
        self.assertFalse(R["departamento"]["sig"])
        self.assertEqual(est["resumen"]["variables"][0]["v"], "tipo de peligro", "las críticas van primero")
        self.assertGreaterEqual(R["cifras"]["p"], .05)
        self.assertEqual(est["resumen"]["minimos"]["alfa"], A.ALFA)


class Plegar(unittest.TestCase):
    def setUp(self):
        T.cargar_pesos({})
        self.est = A.vacio()

    def test_un_hecho_cerrado_se_suma_una_sola_vez(self):
        h = hecho("k1", ["Unitel", "Opinión"], co=["senamhi"])
        self.assertTrue(A.cerrado(h, AHORA))
        self.assertTrue(A.plegar(self.est, h, AHORA))
        self.assertFalse(A.plegar(self.est, h, AHORA), "el mismo hecho no se vuelve a sumar")
        self.assertEqual(self.est["medios"]["unitel"]["n"], 1)
        self.assertEqual(self.est["medios"]["unitel"]["ex"], 1, "el SENAMHI es una fuente no periodística: respaldó el hecho")

    def test_cierre_a_los_siete_dias(self):
        self.assertFalse(A.cerrado(hecho("a", ["Unitel"], dias_inactivo=6), AHORA))
        self.assertTrue(A.cerrado(hecho("a", ["Unitel"], dias_inactivo=7), AHORA))

    def test_un_modelo_no_confirma_pero_otro_medio_si(self):
        solo_modelo = hecho("m", ["Unitel"], co=["modelo", "caudal"])
        A.plegar(self.est, solo_modelo, AHORA)
        m = self.est["medios"]["unitel"]
        self.assertEqual((m["n"], m["co"], m["ex"]), (1, 0, 0), "un pronóstico no consolida")
        dos_medios = hecho("d", ["Red Uno", "Opinión"])
        A.plegar(self.est, dos_medios, AHORA)
        self.assertEqual(self.est["medios"]["reduno"]["co"], 1, "otro medio independiente sí consolida")

    def test_pionero_solo_si_publico_antes_que_otro(self):
        A.plegar(self.est, hecho("p", ["Unitel", "Opinión"]), AHORA)
        self.assertEqual((self.est["medios"]["unitel"]["pio"], self.est["medios"]["opinion"]["pio"]), (1, 0))
        h = hecho("q", ["Unitel", "Opinión"])
        h["_or"][1][2] = h["_or"][0][2]                                     # misma hora: no hay primero
        A.plegar(self.est, h, AHORA)
        self.assertEqual(self.est["medios"]["unitel"]["pio"], 1)

    def test_quien_copia_se_cuenta_como_copiador(self):
        A.plegar(self.est, hecho("c", ["Unitel"], copias={"Unitel": ["Red Uno", "Eldeber Com"]}), AHORA)
        self.assertEqual(self.est["medios"]["reduno"]["cop"], 1)
        self.assertEqual(self.est["medios"]["eldeber"]["cop"], 1, "el nombre alterno de El Deber es el mismo medio")
        self.assertEqual(self.est["medios"]["reduno"]["n"], 0)

    def test_un_hecho_sin_notas_independientes_se_marca_pero_no_enseña(self):
        h = hecho("v", [])
        self.assertFalse(A.plegar(self.est, h, AHORA))
        self.assertIn("v", self.est["plegados"])
        self.assertEqual(self.est["medios"], {})

    def test_el_total_de_hechos_cerrados_es_acumulado_y_no_se_reinicia(self):
        A.plegar(self.est, hecho("a", ["Unitel", "Opinión"]), AHORA)
        A.plegar(self.est, hecho("b", []), AHORA)                              # sin notas de prensa: cuenta como cerrado, pero no enseña a ningún medio
        A.plegar(self.est, hecho("a", ["Unitel", "Opinión"]), AHORA)           # repetido: no suma
        self.assertEqual(self.est["cuenta"], {"cerrados": 2, "con_medios": 1})
        for k in list(self.est["plegados"]):                                    # aunque se olviden los hechos viejos, el total se conserva
            self.est["plegados"][k] = 0
        A.derivar(self.est, AHORA)
        self.assertEqual((self.est["resumen"]["cerrados"], self.est["resumen"]["con_medios"]), (2, 1))

    def test_un_archivo_anterior_al_contador_parte_de_lo_que_recuerda(self):
        d = tempfile.mkdtemp()
        try:
            viejo = A.vacio()
            viejo["plegados"] = {"x": 1, "y": 2, "z": 3}
            del viejo["cuenta"]
            with open(os.path.join(d, A.RUTA), "w", encoding="utf-8") as f:
                json.dump(viejo, f)
            self.assertEqual(A.cargar(d)["cuenta"], {"cerrados": 3, "con_medios": 3})
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_variables_y_calibracion_solo_con_tipos_que_tienen_canal_oficial(self):
        A.plegar(self.est, hecho("t1", ["Unitel", "Opinión", "Red Uno"], t="hidrológica", co=["senamhi"]), AHORA)
        A.plegar(self.est, hecho("t2", ["Unitel"], t="antropogénica"), AHORA)
        self.assertEqual(sum(b["n"] for b in self.est["vars"]["tipo de peligro"].values()), 1, "la antropogénica no tiene fuente instrumental: no entra")
        c = self.est["calibracion"]
        self.assertEqual(c["3"], {"tp": 1, "fp": 0, "fn": 0, "tn": 0})
        self.assertEqual(c["2"]["tp"], 1)
        A.plegar(self.est, hecho("t3", ["Unitel"], t="hidrológica"), AHORA)     # 1 medio, sin respaldo externo → verdadero negativo en todos los umbrales
        self.assertEqual(self.est["calibracion"]["3"]["tn"], 1)


class Derivados(unittest.TestCase):
    def test_indices_etapas_y_pesos(self):
        est = A.vacio()
        for i in range(30):
            A.plegar(est, hecho("a%d" % i, ["Unitel", "Opinión"], co=["senamhi"]), AHORA)          # consolidados y respaldados
        for i in range(30):
            A.plegar(est, hecho("b%d" % i, ["Radio Fides"], co=["modelo"]), AHORA)                  # solos y sin respaldo
        A.derivar(est, AHORA)
        u, f = est["medios"]["unitel"], est["medios"]["radiofides"]
        self.assertEqual((u["et"], f["et"]), ("Consolidada", "Consolidada"))
        self.assertGreater(u["resp"], f["resp"])
        self.assertGreater(u["mul"], 1)
        self.assertLess(f["mul"], 1)
        self.assertEqual(est["pesos"]["unitel"], u["mul"])
        self.assertEqual(u["ic"][0] < u["resp"] < u["ic"][1] or u["ic"][1] <= 1, True)
        self.assertEqual(est["resumen"]["etapas"]["Consolidada"], 3)

    def test_medios_en_prueba_no_tienen_peso_aprendido(self):
        est = A.vacio()
        A.plegar(est, hecho("x", ["Unitel"]), AHORA)
        A.derivar(est, AHORA)
        self.assertEqual(est["pesos"], {})
        self.assertEqual(est["medios"]["unitel"]["et"], "En prueba")

    def test_calibracion_y_umbral_sugerido_exigen_diferencia_clara(self):
        est = A.vacio()
        est["calibracion"] = {"2": {"tp": 40, "fp": 20, "fn": 10, "tn": 30}, "3": {"tp": 30, "fp": 5, "fn": 20, "tn": 45}, "4": {"tp": 20, "fp": 2, "fn": 30, "tn": 48}}
        A.derivar(est, AHORA)
        c = est["resumen"]["calibracion"]
        self.assertEqual((c["3"]["sens"], c["3"]["esp"], c["3"]["vpp"]), (.6, .9, round(30 / 35, 3)))
        self.assertEqual(c["3"]["j"], .5)
        self.assertEqual(est["resumen"]["umbral_vigente"], 3)
        self.assertIsNone(est["resumen"]["umbral_sugerido"], "2 y 4 no superan a 3 por el margen exigido")
        est["calibracion"]["4"] = {"tp": 45, "fp": 2, "fn": 5, "tn": 48}          # un umbral claramente mejor
        A.derivar(est, AHORA)
        self.assertEqual(est["resumen"]["umbral_sugerido"], 4)

    def test_pocos_casos_no_sugieren_nada(self):
        est = A.vacio()
        est["calibracion"] = {"2": {"tp": 5, "fp": 1, "fn": 1, "tn": 5}, "3": {"tp": 3, "fp": 0, "fn": 3, "tn": 6}, "4": {"tp": 1, "fp": 0, "fn": 5, "tn": 6}}
        A.derivar(est, AHORA)
        self.assertFalse(est["resumen"]["suficiente"])
        self.assertIsNone(est["resumen"]["umbral_sugerido"])

    def test_ranking_de_variables_criticas(self):
        est = A.vacio()
        est["vars"] = {"tipo de peligro": {"hidrológica": {"n": 40, "pos": 38}, "geológica": {"n": 40, "pos": 2}},
                       "cifras": {"con cifras": {"n": 40, "pos": 20}, "sin cifras": {"n": 40, "pos": 20}}}
        A.derivar(est, AHORA)
        r = est["resumen"]["variables"]
        self.assertEqual(r[0]["v"], "tipo de peligro")
        self.assertEqual(r[0]["alto"]["c"], "hidrológica")
        self.assertGreater(r[0]["info"], r[1]["info"] * 20)


class Ciclo(unittest.TestCase):
    def setUp(self):
        T.cargar_pesos({})
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)
        T.cargar_pesos({})

    def eventos(self):
        return [{"origen": "prensa", "ts": AHORA - 2 * DIA, "medios": ["Radio Nueva Esperanza"], "fuente": "Radio Nueva Esperanza", "titulo": "Inundación en el Beni"} for _ in range(6)]

    def test_actualizar_es_idempotente_y_guarda_el_estado(self):
        hs = [hecho("h%d" % i, ["Unitel", "Opinión"], co=["senamhi"]) for i in range(5)] + [hecho("abierto", ["Unitel"], dias_inactivo=1)]
        txt = A.actualizar(self.d, hs, self.eventos(), AHORA)
        self.assertIn("5 hechos cerrados sumados", txt)
        est = A.cargar(self.d)
        self.assertEqual(est["medios"]["unitel"]["n"], 5)
        self.assertNotIn("abierto", est["plegados"], "un hecho que sigue activo no se suma todavía")
        A.actualizar(self.d, hs, self.eventos(), AHORA + 1000)
        self.assertEqual(A.cargar(self.d)["medios"]["unitel"]["n"], 5, "una segunda pasada no duplica")
        self.assertEqual(len(A.cargar(self.d)["historia"]), 1, "una foto por día")
        A.actualizar(self.d, hs, self.eventos(), AHORA + DIA)
        self.assertEqual(len(A.cargar(self.d)["historia"]), 2)

    def test_un_hecho_que_se_reabre_no_se_suma_otra_vez(self):
        h = hecho("r", ["Unitel", "Opinión"])
        A.actualizar(self.d, [h], [], AHORA)
        h2 = dict(h, tu=AHORA + DIA)                       # llegó una nota nueva: vuelve a estar abierto
        A.actualizar(self.d, [h2], [], AHORA + DIA)
        A.actualizar(self.d, [dict(h2, tu=AHORA - 10 * DIA)], [], AHORA + 20 * DIA)
        self.assertEqual(A.cargar(self.d)["medios"]["unitel"]["n"], 1)

    def test_candidatos_son_los_medios_vistos_que_no_estan_en_el_registro(self):
        A.actualizar(self.d, [], self.eventos(), AHORA)
        est = A.cargar(self.d)
        self.assertEqual([c["n"] for c in est["candidatos"]], ["Radio Nueva Esperanza"])
        self.assertEqual(est["candidatos"][0]["notas"], 6)
        self.assertEqual(est["resumen"]["observados"], 1)

    def test_los_registrados_no_son_candidatos(self):
        ev = [{"origen": "prensa", "ts": AHORA - DIA, "medios": ["El Deber"], "fuente": "El Deber", "titulo": "x"} for _ in range(9)]
        A.actualizar(self.d, [], ev, AHORA)
        self.assertEqual(A.cargar(self.d)["candidatos"], [])

    def test_los_pesos_aprendidos_llegan_a_la_credibilidad(self):
        hs = [hecho("a%d" % i, ["Unitel", "Opinión"], co=["senamhi"]) for i in range(30)] + [hecho("b%d" % i, ["Radio Fides"], co=["modelo"]) for i in range(30)]
        A.actualizar(self.d, hs, [], AHORA)
        base = T.peso("Radio Fides")
        T.cargar_aprendizaje(self.d)
        self.assertLess(T.peso("Radio Fides"), base, "un medio poco respaldado pesa menos")
        self.assertGreater(T.peso("Unitel"), T.peso_inicial("Unitel") - 1e-9)
        T.cargar_aprendizaje(os.path.join(self.d, "no_existe"))
        self.assertEqual(T.peso("Radio Fides"), base, "sin archivo vuelven los pesos iniciales y no se detiene nada")

    def test_por_descubrir_respeta_semana_y_mes(self):
        est = A.vacio()
        est["candidatos"] = [{"c": "radionuevaesperanza", "n": "Radio Nueva Esperanza", "notas": 6, "hechos": 0}, {"c": "otro", "n": "Otro Medio", "notas": 5, "hechos": 0}]
        A.guardar(self.d, est)
        self.assertEqual([n for _, n in A.por_descubrir(self.d, AHORA)], ["Radio Nueva Esperanza", "Otro Medio"])
        with open(os.path.join(self.d, "portales_descubiertos.json"), "w") as f:
            json.dump({"urls": {}, "intentos": {}, "nuevos_intentos": {"radionuevaesperanza": {"t": AHORA - 3 * DIA, "n": 1}, "otro": {"t": AHORA - 10 * DIA, "n": 3}}}, f)
        self.assertEqual(A.por_descubrir(self.d, AHORA), [], "uno se intentó hace 3 días y el otro, ya 3 veces, espera un mes")
        self.assertEqual([n for _, n in A.por_descubrir(self.d, AHORA + 5 * DIA)], ["Radio Nueva Esperanza"])
        self.assertEqual(len(A.por_descubrir(self.d, AHORA + 40 * DIA, tope=1)), 1, "el tope por ejecución se respeta")


class LecturaAdaptativa(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.estado = {"Alfa": {"lec": 30, "pel": 20, "ultima": 0}, "Beta": {"lec": 30, "pel": 5, "ultima": 0}, "Gamma": {"lec": 30, "pel": 0, "ultima": 0}, "Delta": {"lec": 2, "pel": 0, "ultima": 0}}

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_sin_datos_todos_valen_uno(self):
        self.assertEqual(set(A.valor_portales(self.d, {}, ["X", "Y"]).values()), {1.0})

    def test_rinde_mas_se_lee_antes_y_el_que_no_aporta_nada_se_lee_menos(self):
        v = A.valor_portales(self.d, self.estado)
        self.assertGreater(v["Alfa"], v["Beta"])
        self.assertEqual(v["Gamma"], .25, "30 lecturas sin una nota relevante")
        self.assertEqual(v["Delta"], 1.0, "con 2 lecturas todavía no se sabe")
        self.assertTrue(all(.25 <= x <= 2 for x in v.values()))

    def test_seleccionar_sin_valor_es_la_rotacion_de_siempre(self):
        portales = {"A": "u", "B": "u", "C": "u", "D": "u"}
        previo = {"A": {"ultima": 100}, "B": {"ultima": 400}, "C": {"ultima": 300}, "D": {"ultima": 200}}
        self.assertEqual(C.seleccionar(previo, 1000, portales, nucleo=set(), tope=2), ["A", "D"])

    def test_seleccionar_con_valor_reordena_pero_nadie_pasa_de_12_horas(self):
        h = 3_600_000
        ahora = 100 * h
        portales = {"Rinde": "u", "Calla": "u", "Vieja": "u", "Reciente": "u"}
        previo = {"Rinde": {"ultima": ahora - 2 * h}, "Calla": {"ultima": ahora - 4 * h}, "Vieja": {"ultima": ahora - 13 * h}, "Reciente": {"ultima": ahora - 1 * h}}
        valor = {"Rinde": 2.0, "Calla": .25, "Vieja": .25, "Reciente": 1.0}
        sel = C.seleccionar(previo, ahora, portales, nucleo=set(), tope=2, valor=valor)
        self.assertEqual(sel[0], "Vieja", "más de 12 horas sin leerse: pasa primero aunque valga poco")
        self.assertEqual(sel[1], "Rinde", "2 h × 2,0 supera a 4 h × 0,25")
        self.assertNotIn("Calla", sel)

    def test_el_nucleo_y_la_pausa_por_fallos_se_respetan(self):
        portales = {"N": "u", "F": "u", "O": "u"}
        previo = {"F": {"ultima": 1000, "fallos": C.FALLOS_PAUSA}}
        sel = C.seleccionar(previo, 2000, portales, nucleo={"N"}, tope=5, valor={"F": 2.0})
        self.assertEqual(sel, ["N", "O"], "F falló varias veces y se reintenta solo tras un día")



class DescubrimientoDeMedios(unittest.TestCase):
    """Un medio nuevo solo se suma si sus notas hablan de Bolivia: un sitio extranjero que cita a Bolivia de vez en cuando no entra a la lectura."""

    def setUp(self):
        import busqueda
        self.busqueda, self.orig = busqueda, busqueda.ubicar_por_nombre
        lugares = ("la paz", "cochabamba", "santa cruz", "oruro", "beni", "tarija")

        def falsa(geo, texto):
            t = texto.lower()
            return (-16.5, -68.1, "La Paz", "nombre") if any(l in t for l in lugares) else (None, None, "", "sin ubicar")
        busqueda.ubicar_por_nombre = falsa

    def tearDown(self):
        self.busqueda.ubicar_por_nombre = self.orig

    def notas(self, titulos):
        return [(t, "https://x.bo/" + str(i), 0) for i, t in enumerate(titulos)]

    def test_medio_con_notas_de_bolivia_pasa(self):
        L = self.notas(["Lluvias inundan barrios de La Paz", "Granizada en Cochabamba", "Incendio en Santa Cruz", "Concierto en el estadio", "Fútbol: resultados", "Economía del hogar"])
        self.assertTrue(C.es_boliviano(L, object()))              # 3 de 6 = 50 %

    def test_nombrar_a_bolivia_cuenta_aunque_no_haya_municipio(self):
        L = self.notas(["Gobierno de Bolivia declara alerta", "Bolivia recibe ayuda", "Ministro boliviano viaja", "Precio del dólar", "Receta de sopa", "Clima de hoy en el mundo", "Cine"])
        self.assertTrue(C.es_boliviano(L, object()))              # 3 de 7 = 43 %

    def test_sitio_extranjero_que_cita_bolivia_de_vez_en_cuando_no_pasa(self):
        L = self.notas(["Sismo sacude México", "Huracán en el Caribe", "Elecciones en Argentina", "Bolivia: protesta en La Paz", "Mercados europeos", "Lanzamiento espacial", "Clima en Madrid",
                        "Tormenta en Texas", "Incendio forestal en Chile", "Cumbre en Bruselas"])
        self.assertFalse(C.es_boliviano(L, object()))             # 1 de 10: ni 3 notas ni la cuarta parte

    def test_con_pocas_notas_de_bolivia_no_alcanza_aunque_sean_la_mayoria(self):
        self.assertFalse(C.es_boliviano(self.notas(["Lluvia en La Paz", "Granizo en Oruro"]), object()), "2 notas no bastan: hacen falta 3")

    def test_sin_lista_de_lugares_o_sin_notas_no_se_suma_lo_que_no_se_sabe_verificar(self):
        self.assertFalse(C.es_boliviano(self.notas(["Lluvia en La Paz"] * 5), None))
        self.assertFalse(C.es_boliviano([], object()))

    def test_un_error_al_ubicar_una_nota_no_tumba_la_verificacion(self):
        def rota(geo, texto):
            if "rota" in texto:
                raise ValueError("x")
            return (-16.5, -68.1, "La Paz", "nombre") if "paz" in texto.lower() else (None, None, "", "sin ubicar")
        self.busqueda.ubicar_por_nombre = rota
        L = self.notas(["nota rota", "Lluvia en La Paz", "Paz social", "Calle de La Paz", "Otra"])
        self.assertTrue(C.es_boliviano(L, object()))

    def test_captar_suma_el_medio_boliviano_y_descarta_el_extranjero_con_su_motivo(self):
        orig = (C.captar_portal, C.captar_redes, C._modelo, C._navegador, C.descubrir_dominio, A.por_descubrir)
        d = tempfile.mkdtemp()
        try:
            C.captar_portal = lambda n, b, h: (n, [("Incendio forestal en Santa Cruz", "https://vivo.bo/1", 0)], "rss", 0.1, "")
            C.captar_redes = lambda n, b, h: (n, [], {}, {})
            C._modelo = lambda: None
            C._navegador = lambda p, h, tope_s=0: ({}, "")
            A.por_descubrir = lambda docs, ahora, tope=2: [("radiox", "Radio X"), ("spaceref", "Spaceref")]
            bolivianas = [("Inundación en La Paz", "https://radiox.bo/1", 0), ("Granizada en Cochabamba", "https://radiox.bo/2", 0), ("Bloqueo en Santa Cruz", "https://radiox.bo/3", 0), ("Deportes", "https://radiox.bo/4", 0)]
            ajenas = [("Sismo en México", "https://spaceref.com/1", 0), ("Lanzamiento espacial", "https://spaceref.com/2", 0), ("Huracán en Florida", "https://spaceref.com/3", 0), ("Cumbre en Bruselas", "https://spaceref.com/4", 0)]
            C.descubrir_dominio = lambda n, h: ("https://radiox.bo", bolivianas) if n == "Radio X" else ("https://spaceref.com", ajenas)
            C.captar(d, object(), 72, log=lambda *a: None, portales={"Vivo": "https://vivo.bo"})
            with open(os.path.join(d, "portales_descubiertos.json"), encoding="utf-8") as f:
                desc = json.load(f)
            self.assertEqual(desc["nuevos"], {"Radio X": "https://radiox.bo"}, "solo el medio cuyas notas hablan de Bolivia entra al registro")
            self.assertEqual(desc["nuevos_intentos"]["spaceref"]["motivo"], "sus notas no son de Bolivia")
            self.assertEqual(desc["nuevos_intentos"]["spaceref"]["n"], 1)
            self.assertNotIn("motivo", desc["nuevos_intentos"]["radiox"])
            with open(os.path.join(d, "captacion_estado.json"), encoding="utf-8") as f:
                ej = json.load(f)["ejecucion"]
            self.assertEqual((ej["medios_descubiertos"], ej["medios_descubiertos_total"]), (1, 1))
        finally:
            C.captar_portal, C.captar_redes, C._modelo, C._navegador, C.descubrir_dominio, A.por_descubrir = orig
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
