# -*- coding: utf-8 -*-
"""Pruebas sin red del agente de IA: validación de lo que devuelve, caché, aplicación solo donde el modelo duda, calidad contra gold."""
import os, sys, json, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agente_ia as A

AHORA = 1_780_000_000_000


def falso(respuestas):
    """llamar() de mentira: devuelve el JSON que se le indique para los ids pedidos."""
    def f(clave, prompt, modelos=None, t=60):
        ids = [json.loads(l)["id"] for l in prompt.splitlines()[1:]]
        return json.dumps([respuestas(i) for i in ids]), "gemini-prueba", ""
    return f


def jui(i, **kw):
    d = {"id": i, "hecho": True, "tipo": "hidrológica", "estado": "ocurrido", "departamento": "Beni", "municipio": "Exaltación", "fallecidos": None, "heridos": 2, "motivo": "desborde"}
    d.update(kw); return d


class T(unittest.TestCase):
    def test_limpiar_descarta_lo_invalido(self):
        j = json.dumps([jui("a"), jui("b", tipo="inventada"), jui("c", departamento="Atlántida"), jui("d", fallecidos=-3, heridos=True), jui("zz")])
        r = A.limpiar(j, {"a", "b", "c", "d"})
        self.assertEqual(set(r), {"a", "c", "d"})
        self.assertEqual(r["c"]["dep"], "")                       # departamento que no existe → vacío, no se inventa
        self.assertIsNone(r["d"]["fa"]); self.assertIsNone(r["d"]["he"])
        self.assertEqual(r["a"]["he"], 2)

    def test_limpiar_tolera_texto_alrededor_y_basura(self):
        self.assertEqual(set(A.limpiar("Aquí va: " + json.dumps([jui("a")]) + " listo", {"a"})), {"a"})
        self.assertEqual(A.limpiar("no es json", {"a"}), {})

    def test_descubre_modelos_flash_estables_primero(self):
        import urllib.request
        lst = {"models": [{"name": "models/" + n, "supportedGenerationMethods": ["generateContent"]} for n in ("gemini-2.5-flash", "gemini-3-flash-preview", "gemini-3-flash", "gemini-2.5-flash-lite", "gemini-2.5-flash-image")]}
        orig = urllib.request.urlopen
        class R:
            def read(s): return json.dumps(lst).encode()
        urllib.request.urlopen = lambda *a, **k: R()
        try:
            self.assertEqual(A.descubrir_modelos("k"), ["gemini-3-flash", "gemini-2.5-flash", "gemini-3-flash-preview", "gemini-2.5-flash-lite"])   # estables primero; preview y lite de respaldo
        finally:
            urllib.request.urlopen = orig

    def test_reintenta_si_el_modelo_esta_saturado(self):
        import urllib.request, urllib.error
        n = {"c": 0}
        class R:
            def read(s): return json.dumps({"candidates": [{"content": {"parts": [{"text": "[]"}]}}]}).encode()
        def abre(req, timeout=0):
            n["c"] += 1
            if n["c"] < 2:
                raise urllib.error.HTTPError("u", 503, "x", {}, None)
            return R()
        orig, ts = urllib.request.urlopen, A.time.sleep
        urllib.request.urlopen = abre; A.time.sleep = lambda s: None
        try:
            txt, m, err = A._llamar("k", "p", modelos=["gemini-x"])
        finally:
            urllib.request.urlopen = orig; A.time.sleep = ts
        self.assertEqual((txt, m, err), ("[]", "gemini-x", ""))
        self.assertEqual(n["c"], 2)

    def test_si_el_modelo_rechaza_thinking_se_repite_sin_el(self):
        import urllib.request, urllib.error
        vistos = []
        class R:
            def read(s): return json.dumps({"candidates": [{"content": {"parts": [{"text": "[]"}]}}]}).encode()
        def abre(req, timeout=0):
            cfg = json.loads(req.data)["generationConfig"]; vistos.append("thinkingConfig" in cfg)
            if "thinkingConfig" in cfg:
                raise urllib.error.HTTPError("u", 400, "x", {}, None)
            return R()
        orig = urllib.request.urlopen; urllib.request.urlopen = abre
        try:
            txt, m, err = A._llamar("k", "p", modelos=["gemini-x"])
        finally:
            urllib.request.urlopen = orig
        self.assertEqual((txt, err), ("[]", "")); self.assertEqual(vistos, [True, False])

    def test_presupuesto_de_tiempo_corta_las_llamadas(self):
        import urllib.request
        orig = urllib.request.urlopen
        def no(*a, **k): raise AssertionError("no debe llamar con el presupuesto agotado")
        urllib.request.urlopen = no
        try:
            txt, m, err = A._llamar("k", "p", modelos=["a", "b"], fin=A.time.time() - 1)
        finally:
            urllib.request.urlopen = orig
        self.assertEqual(txt, ""); self.assertIn("presupuesto", err)

    def test_hecho_false_si_tipo_ninguno(self):
        r = A.limpiar(json.dumps([jui("a", tipo="ninguno", hecho=True)]), {"a"})
        self.assertFalse(r["a"]["hecho"])

    def _datos(self):
        ev = [{"id": "n1", "origen": "prensa", "ts": AHORA - 3600000, "titulo": "El Mamoré crece y preocupa en Exaltación", "fuente": "El Deber", "filtro": "modelo", "categoria": "otra", "cifras": {}},
              {"id": "n2", "origen": "prensa", "ts": AHORA - 3600000, "titulo": "Choque deja heridos", "fuente": "Unitel", "categoria": "antropogénica", "cifras": {}},
              {"id": "n3", "origen": "prensa", "ts": AHORA - 40 * 86400000, "titulo": "vieja", "fuente": "x", "categoria": "otra", "cifras": {}}]
        pr = {"n1": {"tipo": "ninguno", "p_tipo": .4, "alt": "ninguno", "estado": "alerta", "p_estado": .5},
              "n2": {"tipo": "antropogénica", "p_tipo": .95, "alt": "ninguno", "estado": "ocurrido", "p_estado": .9},
              "n3": {"tipo": "ninguno", "p_tipo": .3, "alt": "ninguno", "estado": "alerta", "p_estado": .5}}
        return ev, pr

    def test_candidatas_solo_dudosas_y_recientes(self):
        ev, pr = self._datos()
        self.assertEqual([e["id"] for e in A.candidatas(ev, pr, AHORA)], ["n1"])

    def test_juzgar_cachea_y_no_repite(self):
        ev, pr = self._datos(); d = tempfile.mkdtemp(); llamadas = []
        def ll(c, p, modelos=None, t=60):
            llamadas.append(p); return falso(lambda i: jui(i))(c, p)
        c = A.juzgar(d, ev, pr, AHORA, clave="k", llamar=ll, log=lambda *a: None)
        self.assertIn("n1", c)
        n = len(llamadas)
        A.juzgar(d, ev, pr, AHORA + 1000, clave="k", llamar=ll, log=lambda *a: None)
        self.assertEqual(len(llamadas), n, "no debe volver a preguntar por una nota ya juzgada")
        st = json.load(open(os.path.join(d, "agente_ia.json"), encoding="utf-8"))
        self.assertEqual(st["estado"]["modelo"], "gemini-prueba")

    def test_sin_clave_no_llama_y_devuelve_cache(self):
        ev, pr = self._datos(); d = tempfile.mkdtemp()
        json.dump({"juicios": {"n1": {"hecho": True, "tipo": "hidrológica", "estado": "ocurrido", "dep": "Beni", "mun": "", "fa": None, "he": None, "motivo": "", "ts": 1}}}, open(os.path.join(d, "agente_ia.json"), "w"))
        def no(*a, **k): raise AssertionError("no debe llamar sin clave")
        c = A.juzgar(d, ev, pr, AHORA, clave="", llamar=no, log=lambda *a: None)
        self.assertIn("n1", c)

    def test_error_de_la_api_se_registra_y_no_rompe(self):
        ev, pr = self._datos(); d = tempfile.mkdtemp()
        c = A.juzgar(d, ev, pr, AHORA, clave="k", llamar=lambda *a, **k: ("", "", "gemini-x: HTTP 403"), log=lambda *a: None)
        self.assertEqual(c, {})
        self.assertIn("403", json.load(open(os.path.join(d, "agente_ia.json"), encoding="utf-8"))["estado"]["error"])

    def test_aplicar_solo_donde_el_modelo_duda(self):
        ev, pr = self._datos()
        j = {"n1": {"hecho": True, "tipo": "hidrológica", "estado": "ocurrido", "dep": "Beni", "mun": "Exaltación", "fa": None, "he": 2, "motivo": ""},
             "n2": {"hecho": True, "tipo": "tecnológica", "estado": "ocurrido", "dep": "La Paz", "mun": "", "fa": None, "he": None, "motivo": ""}}
        n = A.aplicar(ev, pr, j)
        self.assertEqual(n, 1)
        self.assertEqual(pr["n1"]["tipo"], "hidrológica"); self.assertTrue(pr["n1"]["ia"])
        self.assertEqual(ev[0]["departamentos"], ["Beni"]); self.assertEqual(ev[0]["lugar"], "Exaltación"); self.assertEqual(ev[0]["cifras"]["heridos"], 2)
        self.assertEqual(pr["n2"]["tipo"], "antropogénica")           # el modelo estaba seguro (.95): se conserva
        self.assertEqual(pr["n2"]["ia_discrepa"], "tecnológica")      # y la discrepancia queda anotada

    def test_aplicar_no_acepta_un_municipio_que_la_nota_no_nombra(self):
        """«ALTO SEQÜENCOMA» es un barrio de la ciudad de La Paz: el agente lo leyó como «El Alto» y el hecho quedó en otro municipio."""
        ev = [{"id": "a1", "origen": "prensa", "ts": AHORA - 3600000, "titulo": "INCENDIO EN ALMACÉN DE RECICLAJE ALERTA A VECINOS DE ALTO SEQÜENCOMA", "fuente": "El Alteño", "categoria": "otra", "cifras": {}}]
        pr = {"a1": {"tipo": "ninguno", "p_tipo": .4, "alt": "ninguno", "estado": "alerta", "p_estado": .5}}
        A.aplicar(ev, pr, {"a1": {"hecho": True, "tipo": "tecnológica", "estado": "ocurrido", "dep": "La Paz", "mun": "El Alto", "fa": None, "he": None, "motivo": ""}})
        self.assertEqual(ev[0]["departamentos"], ["La Paz"])         # el departamento sí se completa
        self.assertFalse(ev[0].get("lugar"))                          # el municipio inventado no

    def test_aplicar_no_pisa_lo_que_la_nota_ya_trae(self):
        ev, pr = self._datos(); ev[0]["departamentos"] = ["Pando"]; ev[0]["lugar"] = "Cobija"; ev[0]["cifras"] = {"heridos": 5}
        A.aplicar(ev, pr, {"n1": {"hecho": True, "tipo": "hidrológica", "estado": "ocurrido", "dep": "Beni", "mun": "Exaltación", "fa": None, "he": 2, "motivo": ""}})
        self.assertEqual(ev[0]["departamentos"], ["Pando"]); self.assertEqual(ev[0]["lugar"], "Cobija"); self.assertEqual(ev[0]["cifras"]["heridos"], 5)

    def test_evaluar_mide_acuerdo_con_gold(self):
        import clasificador as C
        gold = {r["titulo"]: r for r in C.cargar_gold()}
        def resp(i):                    # acierta el tipo salvo en las notas impares
            return None
        def ll(c, p, modelos=None, t=60):
            out = []
            for l in p.splitlines()[1:]:
                n = json.loads(l); r = gold[n["titulo"]]
                par = int(n["id"][1:]) % 2 == 0
                out.append(jui(n["id"], tipo=r["tipo"] if par else ("ninguno" if r["tipo"] != "ninguno" else "geológica"), estado=r["estado"] if r.get("estado") in A.ESTADOS else "ocurrido"))
            return json.dumps(out), "m", ""
        r = A.evaluar("k", AHORA, n=30, llamar=ll)
        self.assertEqual(r["n"], 30); self.assertAlmostEqual(r["acuerdo_tipo"], .5, places=2)


class Cuota(unittest.TestCase):
    def test_cuota_agotada_pasa_al_siguiente_modelo_sin_reintentar_y_lo_recuerda(self):
        import urllib.request, urllib.error, io
        A._CACHE_MODELOS.clear()
        llam = []
        def abre(req, timeout=0):
            llam.append(req.full_url)
            if "m-sin-cuota" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 429, "x", {}, io.BytesIO(b'{"error":{"message":"You exceeded your current quota"}}'))
            class R:
                def read(self): return json.dumps({"candidates": [{"content": {"parts": [{"text": "[]"}]}}]}).encode()
            return R()
        orig, ts = urllib.request.urlopen, A.time.sleep
        urllib.request.urlopen = abre; A.time.sleep = lambda s: None
        try:
            txt, m, err = A._llamar("k", "p", modelos=["m-sin-cuota", "m-ok"])
            self.assertEqual((txt, m), ("[]", "m-ok")); self.assertEqual(len(llam), 2)          # sin reintento en el que no tiene cuota
            A._llamar("k", "p", modelos=["m-sin-cuota", "m-ok"])
            self.assertEqual(len(llam), 3)                                                      # la segunda vez ni se prueba el agotado
        finally:
            urllib.request.urlopen = orig; A.time.sleep = ts; A._CACHE_MODELOS.clear()


class Cadena(unittest.TestCase):
    def test_si_gemini_falla_responde_github_models(self):
        import urllib.request, urllib.error, io, json
        A._GH["n"] = 0
        def abre(req, timeout=0):
            if "generativelanguage" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 503, "x", {}, io.BytesIO(b'{"error":{"message":"overloaded"}}'))
            assert "models.github.ai" in req.full_url and req.headers.get("Authorization") == "Bearer tok"
            class R:
                def read(self): return json.dumps({"choices": [{"message": {"content": "[]"}}]}).encode()
            return R()
        orig, ts, env = urllib.request.urlopen, A.time.sleep, os.environ.get("GITHUB_TOKEN")
        urllib.request.urlopen = abre; A.time.sleep = lambda s: None; os.environ["GITHUB_TOKEN"] = "tok"
        try:
            txt, m, err = A._llamar_cadena("k", "p", modelos=["gemini-x"])
        finally:
            urllib.request.urlopen = orig; A.time.sleep = ts
            os.environ.pop("GITHUB_TOKEN") if env is None else os.environ.__setitem__("GITHUB_TOKEN", env)
        self.assertEqual((txt, err), ("[]", "")); self.assertTrue(m.startswith("github:"))

    def test_sin_ningun_proveedor_devuelve_error(self):
        env = os.environ.pop("GITHUB_TOKEN", None); env2 = os.environ.pop("GH_MODELS_TOKEN", None)
        try:
            self.assertEqual(A._llamar_cadena("", "p")[0], "")
        finally:
            if env: os.environ["GITHUB_TOKEN"] = env
            if env2: os.environ["GH_MODELS_TOKEN"] = env2

    def test_tope_de_llamadas_por_ejecucion(self):
        A._GH["n"] = A.GH_TOPE_LLAMADAS
        self.assertIn("tope", A._llamar_github("t", "p")[2])
        A._GH["n"] = 0


if __name__ == "__main__":
    unittest.main()
