# -*- coding: utf-8 -*-
"""Pruebas del módulo ecosistema.py: la sala se mide a sí misma (docs/ecosistema.json).

Regla de oro del módulo: nunca inventa. Si falta un archivo de origen, el bloque queda en None; todo lo demás sale de contar o dividir.
Se ejecutan con «python -m unittest discover -s tests» (es lo que hace la integración continua)."""
import json
import os
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import ecosistema as E  # noqa: E402

# 12/12/2026 02:00 UTC = 11/12/2026 22:00 en Bolivia (UTC-4)
MS_NOCHE = 1797040800000
MS_MANANA = MS_NOCHE + 8 * 3600 * 1000     # 12/12/2026 06:00 en Bolivia


def lee(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def escribe(carpeta, nombre, obj):
    with open(os.path.join(carpeta, nombre), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


def captacion_ejemplo():
    return {"generado": 1000, "portales": {
        "A": {"categoria": "prensa", "metodo": "rss", "fallos": 0},
        "B": {"categoria": "prensa", "metodo": "ninguno", "fallos": 0},      # sin método de lectura
        "C": {"categoria": "prensa", "metodo": "html", "fallos": 2},         # con fallos seguidos
        "D": {"categoria": "radio", "metodo": "rss"},                        # sin campo fallos = sin fallos
        "E": {"metodo": "rss", "fallos": 0}},                                # sin categoría = prensa
        "redes": {"A": {}, "D": {}},
        "ejecucion": {"notas_leidas": 120, "segundos": 12.5, "pasan_por_palabras": 10, "rescatadas_por_modelo": 3, "portales_en_turno": 4, "publicaciones_redes": 7}}


class PruebaDia(unittest.TestCase):
    def test_dia_en_hora_de_bolivia(self):
        self.assertEqual(E.dia_bolivia(MS_NOCHE), "2026-12-11")      # en UTC ya es el 12, en Bolivia todavía es el 11
        self.assertEqual(E.dia_bolivia(MS_MANANA), "2026-12-12")


class PruebaCaptacion(unittest.TestCase):
    def test_portales_con_lectura_y_por_categoria(self):
        c = E.captacion(captacion_ejemplo(), None, None)
        P = c["portales"]
        self.assertEqual(P["registrados"], 5)
        self.assertEqual(P["con_lectura"], 3)                        # A, D y E; B no tiene método y C acumula fallos
        self.assertEqual(P["por_categoria"]["prensa"], {"n": 4, "con_lectura": 2})
        self.assertEqual(P["por_categoria"]["radio"], {"n": 1, "con_lectura": 1})
        self.assertEqual(sum(d["n"] for d in P["por_categoria"].values()), P["registrados"])
        self.assertEqual(c["ultima_corrida"]["notas_leidas"], 120)
        self.assertEqual(c["redes"], {"medios_con_cuentas": 2, "publicaciones_leidas": 7})

    def test_sin_archivos_todo_es_none(self):
        c = E.captacion(None, None, None)
        self.assertEqual(c, {"portales": None, "plataformas_epi": None, "fuentes_tecnicas": None, "redes": None, "ultima_corrida": None})

    def test_plataformas_y_fuentes_tecnicas(self):
        epi = {"fuentes": {"x": {"leidos": 3}, "y": {"leidos": 0}, "z": {}}, "documentos": [1, 2]}
        tec = {"fuentes": [{"estado": "ok"}, {"estado": "ok"}, {"estado": "error"}, {"estado": "sin_acceso"}]}
        c = E.captacion(None, tec, epi)
        self.assertEqual(c["plataformas_epi"], {"registradas": 3, "con_lectura": 1, "documentos": 2})
        self.assertEqual(c["fuentes_tecnicas"], {"n": 4, "ok": 2, "error": 1, "sin_acceso": 1})


class PruebaClasificadorYHechos(unittest.TestCase):
    def test_clasificador_sin_modelo_es_none(self):
        self.assertIsNone(E.clasificador(None, None, None))
        self.assertIsNone(E.clasificador({"estado": {}}, None, None))

    def test_clasificador_declara_quien_etiqueto(self):
        ml = {"tipo": {"exactitud": 0.8, "f1_macro": 0.81}, "estado": {"exactitud": 0.9, "f1_macro": 0.7}, "n_revisados": 100, "version": "1"}
        pu = {"sensibilidad_palabras": 0.5, "sensibilidad_puerta": 0.9, "falsos_positivos_palabras": 0.1, "falsos_positivos_puerta": 0.2, "peligros": 60, "no_peligros": 40}
        c = E.clasificador(ml, pu, {"modelo": {"entrenamiento": {"correcciones": 2}}})
        self.assertEqual(c["tipo"]["exactitud"], 0.8)
        self.assertEqual(c["revisados"], 100)
        self.assertEqual(c["correcciones"], 2)
        self.assertEqual(c["puerta"]["sensibilidad_modelo"], 0.9)
        self.assertIn("Claude", c["nota"])
        self.assertIn("CCES", c["nota"])                             # la cifra no se presenta como validada

    def test_hechos_resumen(self):
        H = {"hechos": [{"n": 3, "md": ["a", "b"], "nc": "Alta", "en": [1], "u": "", "co": [1]},
                        {"n": 2, "md": ["b", "c"], "nc": "Media", "en": [], "u": "https://x", "co": []},
                        {"n": 1, "md": [], "nc": "Baja", "en": [], "u": "", "co": []}]}
        r = E.hechos_resumen(H)
        self.assertEqual((r["total"], r["notas"], r["medios"]), (3, 6, 3))
        self.assertEqual(r["con_enlace"], 2)
        self.assertEqual(r["con_corroboracion"], 1)
        self.assertEqual(r["por_confianza"], {"Alta": 1, "Media": 1, "Baja": 1})      # una sola escala, la de triangulacion.py
        viejo = E.hechos_resumen({"hechos": [{"n": 1, "md": [], "cf": "confirmado"}]})   # archivo de antes de la escala única
        self.assertEqual(viejo["por_confianza"], {"Alta": 0, "Media": 0, "Baja": 0, "sin dato": 1})
        self.assertIsNone(E.hechos_resumen(None))
        self.assertIsNone(E.hechos_resumen({"hechos": "no es lista"}))


class PruebaHistorial(unittest.TestCase):
    def actual(self, portales=10, hechos=5):
        return {"captacion": {"portales": {"registrados": portales, "con_lectura": portales - 2}, "plataformas_epi": {"registradas": 3}},
                "base": {"eventos": 100}, "hechos": {"total": hechos}, "clasificador": {"revisados": 50}}

    def test_fila(self):
        f = E.fila(self.actual(), "2026-12-12")
        self.assertEqual(f, {"dia": "2026-12-12", "portales": 10, "con_lectura": 8, "plataformas": 3, "eventos": 100, "hechos": 5, "revisados": 50})
        self.assertTrue(E.fila(self.actual(), "2026-11-28", reconstruido=True)["reconstruido"])

    def test_fila_sin_datos_no_inventa(self):
        f = E.fila({"captacion": {}, "base": {}}, "2026-12-12")
        self.assertTrue(all(f[k] is None for k in ("portales", "con_lectura", "plataformas", "eventos", "hechos", "revisados")))

    def test_un_dia_una_fila_y_orden(self):
        h = E.unir_historial([{"dia": "2026-12-11", "portales": 1}, {"dia": "2026-12-10", "portales": 1}], {"dia": "2026-12-12", "portales": 2})
        self.assertEqual([f["dia"] for f in h], ["2026-12-10", "2026-12-11", "2026-12-12"])
        h = E.unir_historial(h, {"dia": "2026-12-12", "portales": 3})          # el mismo día reemplaza, no duplica
        self.assertEqual([f["dia"] for f in h], ["2026-12-10", "2026-12-11", "2026-12-12"])
        self.assertEqual(h[-1]["portales"], 3)

    def test_tope_de_dias(self):
        viejo = [{"dia": "2000-01-%02d" % d if d < 29 else "2001-01-%02d" % (d - 28), "portales": d} for d in range(1, 29)]
        h = viejo
        for i in range(E.MAX_DIAS + 20):
            h = E.unir_historial(h, {"dia": "2020-%03d" % i, "portales": i})
        self.assertEqual(len(h), E.MAX_DIAS)
        self.assertEqual(h[-1]["portales"], E.MAX_DIAS + 19)

    def test_ignora_filas_rotas(self):
        h = E.unir_historial([None, "x", {"sin": "dia"}, {"dia": "2026-12-11", "portales": 1}], {"dia": "2026-12-12", "portales": 2})
        self.assertEqual([f["dia"] for f in h], ["2026-12-11", "2026-12-12"])


class PruebaActualizar(unittest.TestCase):
    def test_carpeta_vacia_no_escribe(self):
        with tempfile.TemporaryDirectory() as d:
            msg = E.actualizar(d, MS_MANANA)
            self.assertIn("no se escribe", msg)
            self.assertFalse(os.path.exists(os.path.join(d, "ecosistema.json")))

    def test_escribe_y_acumula_dias(self):
        with tempfile.TemporaryDirectory() as d:
            escribe(d, "captacion_estado.json", captacion_ejemplo())
            escribe(d, "eventos_unificados.json", {"n": 7, "eventos": []})
            E.actualizar(d, MS_NOCHE)
            E.actualizar(d, MS_NOCHE + 60000)                       # mismo día: sigue habiendo una fila
            J = lee(os.path.join(d, "ecosistema.json"))
            self.assertEqual(J["version"], E.VERSION)
            self.assertEqual(len(J["historial"]), 1)
            self.assertEqual(J["historial"][0]["dia"], "2026-12-11")
            self.assertEqual(J["actual"]["base"]["eventos"], 7)
            self.assertEqual(J["actual"]["captacion"]["portales"]["registrados"], 5)
            self.assertIsNone(J["actual"]["clasificador"])           # no había ml_estado.json: no se inventa
            self.assertIsNone(J["actual"]["hechos"])
            E.actualizar(d, MS_MANANA)                              # otro día: fila nueva
            J = lee(os.path.join(d, "ecosistema.json"))
            self.assertEqual([f["dia"] for f in J["historial"]], ["2026-12-11", "2026-12-12"])
            self.assertIn("reconstruyeron", J["nota_historial"])

    def test_conserva_filas_reconstruidas(self):
        with tempfile.TemporaryDirectory() as d:
            escribe(d, "captacion_estado.json", captacion_ejemplo())
            escribe(d, "ecosistema.json", {"historial": [{"dia": "2026-11-28", "portales": 34, "reconstruido": True}]})
            E.actualizar(d, MS_MANANA)
            J = lee(os.path.join(d, "ecosistema.json"))
            self.assertTrue(J["historial"][0].get("reconstruido"))
            self.assertEqual(J["historial"][0]["portales"], 34)

    def test_archivo_roto_no_detiene(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "captacion_estado.json"), "w") as f:
                f.write("{no es json")
            escribe(d, "hechos.json", {"hechos": []})
            msg = E.actualizar(d, MS_MANANA)
            self.assertIn("0 hechos", msg)


class PruebaArchivoReal(unittest.TestCase):
    """docs/ecosistema.json tal como está en el repositorio (lo regenera el motor en cada ciclo)."""

    @classmethod
    def setUpClass(cls):
        ruta = os.path.join(RAIZ, "docs", "ecosistema.json")
        if not os.path.exists(ruta):
            raise unittest.SkipTest("docs/ecosistema.json aún no existe")
        cls.J = lee(ruta)

    def test_estructura(self):
        for k in ("generado", "version", "actual", "historial", "nota_historial"):
            self.assertIn(k, self.J)
        for k in ("captacion", "clasificador", "hechos", "base"):
            self.assertIn(k, self.J["actual"])

    def test_historial_ordenado_sin_repetir_dias(self):
        dias = [f["dia"] for f in self.J["historial"]]
        self.assertEqual(dias, sorted(set(dias)))
        self.assertLessEqual(len(dias), E.MAX_DIAS)

    def test_cobertura_consistente(self):
        P = self.J["actual"]["captacion"]["portales"]
        if P:
            self.assertLessEqual(P["con_lectura"], P["registrados"])
            self.assertEqual(sum(d["n"] for d in P["por_categoria"].values()), P["registrados"])
            self.assertEqual(sum(d["con_lectura"] for d in P["por_categoria"].values()), P["con_lectura"])


class PruebaIntegracion(unittest.TestCase):
    def test_el_ciclo_lo_ejecuta_sin_poder_romperlo(self):
        with open(os.path.join(RAIZ, "ejecutar.py"), encoding="utf-8") as f:
            src = f.read()
        i = src.find("import ecosistema")
        self.assertGreater(i, 0, "ejecutar.py debe llamar a ecosistema.actualizar")
        self.assertGreater(i, src.find("motor_hechos"), "el ecosistema se mide después de unificar y de generar los hechos")
        bloque = src[src.rfind("try:", 0, i):src.find("except", i) + 40]
        self.assertIn("except Exception", bloque, "un fallo del ecosistema no debe detener el ciclo")


if __name__ == "__main__":
    unittest.main()
