# -*- coding: utf-8 -*-
"""Informe IA por hecho: el lector, el verificador y la orquestación se prueban sin red y sin modelo (todo simulado).
Lo importante: lo que el modelo invente (cifras, nombres, citas, ceros) NO debe llegar al informe publicado."""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import informe_ia as I

AHORA = 1766500000000          # 23/12/2026 ~09:46 UTC
HORA = 3600000

T1 = ("Seis personas murieron y 35 mineros permanecen atrapados tras las intensas lluvias que provocaron inundaciones y mazamorras en Sorata y Tipuani, "
      "en el norte de La Paz, informó este lunes el Centro de Operaciones de Emergencia Departamental. El director de Gestión de Riesgos, Marcelo Rojas, "
      "dijo: «Estamos priorizando el rescate de los mineros atrapados en la cooperativa». Más de 910 familias resultaron damnificadas. "
      "No se reportaron heridos graves hasta el cierre de esta nota. Los heridos leves fueron atendidos en el hospital de Guanay.")
T2 = ("El río Merke se desbordó en la madrugada y destruyó el puente de acceso a Mapiri, además de arrastrar un vehículo. La Alcaldía de Mapiri declaró emergencia municipal. "
      "El COE departamental informó que 910 familias están afectadas y que se enviaron brigadas de salud. Los vecinos denunciaron que el agua llegó sin aviso.")
T3 = ("Tipuani se declaró en zona de desastre por las inundaciones. La Gobernación de La Paz envió ayuda humanitaria y maquinaria. "
      "El gobernador pidió a la población evitar las riberas de los ríos. Hasta el momento hay seis fallecidos y 34 personas atrapadas, según el reporte oficial.")


def hecho(**kw):
    h = {"id": "h1", "ti": "Crecida del río Merke destruye un puente en Mapiri", "lu": "Mapiri, La Paz", "t": "hidrológico", "s": "inundación", "d": ["La Paz"],
         "ts": AHORA - 20 * HORA, "tu": AHORA - 1 * HORA, "m": 5, "n": 12, "fal": 6, "her": 0, "dec": 0, "en": []}
    h.update(kw)
    return h


def notas3():
    return [{"medio": "Opinión", "titulo": "Seis muertos y 35 mineros atrapados", "texto": T1, "url": "https://a.bo/1", "ts": AHORA - 5 * HORA, "imagen": "https://a.bo/f1.jpg", "estado": "texto completo"},
            {"medio": "Erbol", "titulo": "El río Merke destruye un puente", "texto": T2, "url": "https://b.bo/2", "ts": AHORA - 4 * HORA, "imagen": "https://b.bo/f2.jpg", "estado": "texto completo"},
            {"medio": "Unitel", "titulo": "Tipuani, zona de desastre", "texto": T3, "url": "https://c.bo/3", "ts": AHORA - 3 * HORA, "imagen": "https://c.bo/logo.png", "estado": "texto completo"}]


def informe_fiel():
    return {"titulo": "Inundaciones en Sorata y Tipuani dejan seis muertos y 35 mineros atrapados",
            "resumen": [{"t": "Seis personas murieron y 35 mineros permanecen atrapados por las lluvias en Sorata y Tipuani.", "n": [1]},
                        {"t": "El río Merke se desbordó y destruyó el puente de acceso a Mapiri.", "n": [2]}],
            "cronologia": [{"h": "madrugada", "t": "El río Merke se desbordó y destruyó el puente de acceso a Mapiri.", "n": [2]}],
            "afectacion": {"fallecidos": {"v": 6, "t": "Seis personas murieron", "n": [1]}, "heridos": {"v": 0, "t": "No se reportaron heridos graves", "n": [1]},
                           "evacuados": {"v": None}, "damnificados": {"v": 910, "t": "Más de 910 familias damnificadas", "n": [1, 2]},
                           "danos": [{"t": "Destruyó el puente de acceso a Mapiri y arrastró un vehículo.", "n": [2]}]},
            "atencion_medica": [{"t": "Los heridos leves fueron atendidos en el hospital de Guanay.", "n": [1]}],
            "respuesta": [{"t": "La Gobernación de La Paz envió ayuda humanitaria y maquinaria.", "n": [3]}],
            "declaraciones": [{"quien": "Marcelo Rojas, director de Gestión de Riesgos", "cita": "Estamos priorizando el rescate de los mineros atrapados en la cooperativa", "n": 1}],
            "causa": {"estado": "no informada", "t": "", "n": []},
            "situacion_actual": {"t": "Hay seis fallecidos y 34 personas atrapadas, según el reporte oficial.", "n": [3]},
            "discrepancias": [{"t": "Una nota habla de 35 mineros atrapados y otra de 34 personas atrapadas.", "n": [1, 3]}],
            "ignoradas": []}


class VerificadorTest(unittest.TestCase):
    def test_informe_fiel_pasa_completo(self):
        inf, adv, (ac, tot) = I.verificar(informe_fiel(), notas3(), hecho())
        self.assertEqual(adv, [], adv)
        self.assertEqual(ac, tot)
        self.assertEqual(len(inf["resumen"]), 2)
        self.assertEqual(inf["afectacion"]["fallecidos"]["v"], 6)
        self.assertEqual(inf["afectacion"]["damnificados"]["v"], 910)
        self.assertEqual(inf["afectacion"]["heridos"]["v"], 0)           # la nota dice expresamente que no hubo heridos graves
        self.assertIsNone(inf["afectacion"]["evacuados"]["v"])
        self.assertEqual(inf["declaraciones"][0]["n"], [1])
        self.assertTrue(inf["titulo"].startswith("Inundaciones en Sorata"))

    def test_cifra_inventada_se_descarta(self):
        j = informe_fiel()
        j["resumen"].append({"t": "Más de 80 mineros permanecen atrapados en Tipuani.", "n": [1]})
        inf, adv, _ = I.verificar(j, notas3(), hecho())
        self.assertEqual(len(inf["resumen"]), 2)
        self.assertTrue(any("80" in a for a in adv))

    def test_nombre_propio_inventado_se_descarta(self):
        j = informe_fiel()
        j["respuesta"].append({"t": "El ministro Carlos Mendoza visitó la zona del desastre.", "n": [3]})
        inf, adv, _ = I.verificar(j, notas3(), hecho())
        self.assertEqual(len(inf["respuesta"]), 1)
        self.assertTrue(any("mendoza" in a.lower() for a in adv))

    def test_cita_no_literal_se_descarta(self):
        j = informe_fiel()
        j["declaraciones"].append({"quien": "Marcelo Rojas", "cita": "Vamos a rescatar a todos los mineros esta misma noche sin falta", "n": 1})
        inf, adv, _ = I.verificar(j, notas3(), hecho())
        self.assertEqual(len(inf["declaraciones"]), 1)
        self.assertTrue(any("literal" in a for a in adv))

    def test_declarante_inventado_se_descarta(self):
        j = informe_fiel()
        j["declaraciones"] = [{"quien": "Pedro Suárez, comandante de Bomberos", "cita": "Estamos priorizando el rescate de los mineros atrapados en la cooperativa", "n": 1}]
        inf, adv, _ = I.verificar(j, notas3(), hecho())
        self.assertEqual(inf["declaraciones"], [])

    def test_cero_sin_negacion_no_se_acepta(self):
        j = informe_fiel()
        j["afectacion"]["evacuados"] = {"v": 0, "t": "Nadie fue evacuado", "n": [3]}
        inf, adv, _ = I.verificar(j, notas3(), hecho())
        self.assertIsNone(inf["afectacion"]["evacuados"]["v"])           # «no informado», nunca cero inventado
        self.assertTrue(any("cero" in a for a in adv))

    def test_cifra_de_afectacion_que_no_esta_en_la_nota_citada(self):
        j = informe_fiel()
        j["afectacion"]["fallecidos"] = {"v": 9, "t": "Nueve personas murieron", "n": [1]}
        inf, _, _ = I.verificar(j, notas3(), hecho())
        self.assertIsNone(inf["afectacion"]["fallecidos"]["v"])

    def test_nota_inexistente_o_sin_cita(self):
        j = informe_fiel()
        j["resumen"] = [{"t": "Seis personas murieron y 35 mineros permanecen atrapados en Sorata.", "n": [9]}, {"t": "Seis personas murieron en Sorata y Tipuani.", "n": []},
                        {"t": "Seis personas murieron y 35 mineros permanecen atrapados en Sorata y Tipuani.", "n": "1"}]
        inf, adv, _ = I.verificar(j, notas3(), hecho())
        self.assertEqual(len(inf["resumen"]), 1)                          # solo la que cita bien (un número suelto «1» se acepta como [1])
        self.assertEqual(inf["resumen"][0]["n"], [1])

    def test_texto_sin_respaldo_de_palabras(self):
        j = informe_fiel()
        j["resumen"] = [{"t": "La reconstrucción definitiva requerirá millonarias inversiones internacionales sostenidas durante varios años.", "n": [1]}]
        inf, adv, _ = I.verificar(j, notas3(), hecho())
        self.assertEqual(inf["resumen"], [])
        self.assertTrue(adv)

    def test_titulo_inventado_se_cambia_por_el_del_sistema(self):
        j = informe_fiel()
        j["titulo"] = "Tragedia en Caranavi deja 40 muertos"
        inf, _, _ = I.verificar(j, notas3(), hecho())
        self.assertEqual(inf["titulo"], hecho()["ti"])

    def test_el_resultado_solo_tiene_claves_conocidas(self):
        j = informe_fiel()
        j["resumen"][0]["html"] = "<script>alert(1)</script>"
        inf, _, _ = I.verificar(j, notas3(), hecho())
        self.assertEqual(set(inf["resumen"][0]), {"t", "n"})

    def test_estructura_basura_no_rompe(self):
        for basura in ({}, {"resumen": "texto", "afectacion": 5, "causa": "x", "declaraciones": [1, None, "a"]}, {"resumen": [None, 3, {"t": 4}], "situacion_actual": []}):
            inf, adv, (ac, tot) = I.verificar(basura, notas3(), hecho())
            self.assertEqual(inf["resumen"], [])
            self.assertEqual(inf["afectacion"]["fallecidos"], {"v": None})


class NumerosTest(unittest.TestCase):
    def test_numeros(self):
        self.assertEqual(I.numeros("1.629 familias y 3,5 hectáreas"), {"1629", "3.5"})
        self.assertIn("6", I.numeros("seis muertos"))
        self.assertIn("1", I.numeros("una persona", fuente=True))
        self.assertNotIn("1", I.numeros("una persona"))

    def test_grafias_del_lugar(self):
        base, extra = I.claves_del_hecho({"ti": "Incendio en Alto Seqüencoma consume viviendas", "lu": "La Paz, La Paz"}, ["Incendio forestal Alto Seguencoma", "Alto Seguencoma: incendio"])
        self.assertTrue(I.es_del_hecho("Bomberos controlan incendio en Alto Seguencoma", base, extra))
        self.assertFalse(I.es_del_hecho("Incendio en un mercado de Santa Cruz", base, extra))


class ExtractoTest(unittest.TestCase):
    def test_conserva_cabeza_y_datos_duros(self):
        relleno = " ".join(f"Frase de contexto número {i} sin información relevante para nadie." for i in range(60))
        texto = "Un incendio consumió tres viviendas en Alto Seqüencoma. " + relleno + " Cinco heridos fueron trasladados al Hospital del Norte. " + relleno
        e = I.extracto(texto, tope=1500, cabeza=300)
        self.assertLessEqual(len(e), 1600)
        self.assertIn("Un incendio consumió", e)
        self.assertIn("Hospital del Norte", e)


class CandidatosTest(unittest.TestCase):
    def test_ventana_y_umbral(self):
        hs = [hecho(id="a"), hecho(id="viejo", tu=AHORA - 100 * HORA), hecho(id="poco", m=1, fal=0, her=0), hecho(id="victimas", m=1, fal=2)]
        ids = [h["id"] for h in I.candidatos(hs, {}, AHORA)]
        self.assertIn("a", ids)
        self.assertIn("victimas", ids)
        self.assertNotIn("viejo", ids)
        self.assertNotIn("poco", ids)

    def test_no_se_rehace_antes_de_tiempo_y_si_se_rehace_con_notas_nuevas(self):
        h = hecho(n=12)
        e = {"resumen": [1], "generado": AHORA - 10 * 60000, "n_hecho": 12, "tu": h["tu"]}
        self.assertEqual(I.candidatos([h], {"h1": e}, AHORA), [])
        e["generado"] = AHORA - 45 * 60000
        self.assertEqual(I.candidatos([h], {"h1": e}, AHORA), [])                       # sin notas nuevas
        self.assertEqual(len(I.candidatos([hecho(n=16)], {"h1": e}, AHORA)), 1)           # 4 notas nuevas
        e["generado"] = AHORA - 7 * HORA
        self.assertEqual(I.candidatos([hecho(n=12)], {"h1": e}, AHORA), [])                  # sin novedades no se rehace aunque pasen horas
        self.assertEqual(len(I.candidatos([hecho(n=13)], {"h1": e}, AHORA)), 1)               # una nota nueva y más de 6 h: sí
        self.assertEqual(len(I.candidatos([hecho(n=12, tu=AHORA - 30 * 60000)], {"h1": e}, AHORA)), 1)   # actividad nueva y más de 6 h: sí

    def test_reintentos_espaciados_con_o_sin_informe_previo(self):
        h = hecho()
        err = {"estado": "error", "intento": AHORA - 5 * 60000, "intentos": 1}
        self.assertEqual(I.candidatos([h], {"h1": err}, AHORA), [])
        err["intento"] = AHORA - 25 * 60000
        self.assertEqual(len(I.candidatos([h], {"h1": err}, AHORA)), 1)
        err["intentos"] = 3
        self.assertEqual(I.candidatos([h], {"h1": err}, AHORA), [])                       # 3 fallos: espera 6 h
        previo = {"resumen": [1], "generado": AHORA - 9 * HORA, "n_hecho": 1, "tu": 0, "intento": AHORA - 2 * 60000, "intentos": 1}
        self.assertEqual(I.candidatos([hecho(n=30)], {"h1": previo}, AHORA), [])          # falló hace 2 min con un informe previo: no se repite ya

    def test_orden_por_importancia(self):
        hs = [hecho(id="menor", m=3, fal=0, n=5), hecho(id="mayor", m=20, fal=6, n=50)]
        self.assertEqual([h["id"] for h in I.candidatos(hs, {}, AHORA)], ["mayor", "menor"])


def _leer_falso(textos):
    def f(n, fin):
        t = textos.get(n["url"], "")
        return dict(n, texto=t, imagen=n.get("imagen", ""), estado="texto completo" if t else "solo titular (la página no entregó el texto)")
    return f


class OrquestacionTest(unittest.TestCase):
    def _cand(self):
        return [{"medio": m, "titulo": t, "url": u, "ts": AHORA - k * HORA, "rel": 9, "imagen": img}
                for k, (m, t, u, img) in zip((5, 4, 3), (("Opinión", "Seis muertos y 35 mineros atrapados", "https://a.bo/1", "https://a.bo/f1.jpg"),
                                                         ("Erbol", "El río Merke destruye un puente", "https://b.bo/2", "https://b.bo/f2.jpg"),
                                                         ("Unitel", "Tipuani, zona de desastre", "https://c.bo/3", "https://c.bo/logo.png")))]

    def _generar(self, respuesta, textos=None, h=None):
        textos = textos or {"https://a.bo/1": T1, "https://b.bo/2": T2, "https://c.bo/3": T3}
        return I.generar_uno(h or hecho(), ({}, {}), AHORA, 9e12, buscar_fn=lambda *a, **k: (self._cand(), []), leer_fn=_leer_falso(textos),
                             llamar=lambda p1, p2: (respuesta, "modelo-falso", ""), log=lambda *a: None)

    def test_flujo_completo(self):
        inf, diag = self._generar(json.dumps(informe_fiel()))
        self.assertIsNotNone(inf, diag)
        self.assertEqual(diag["leidas"], 3)
        self.assertEqual([n["medio"] for n in inf["notas"]], ["Opinión", "Erbol", "Unitel"])
        self.assertTrue(all(n["url"].startswith("https://") for n in inf["notas"]))
        self.assertEqual([i["medio"] for i in inf["imagenes"]], ["Opinión", "Erbol"])    # el logotipo no cuenta como fotografía
        self.assertEqual(inf["verificacion"]["afirmaciones"], inf["verificacion"]["aceptadas"])
        self.assertEqual(inf["modelo"], "modelo-falso")

    def test_respuesta_con_cerca_de_codigo(self):
        inf, _ = self._generar("```json\n" + json.dumps(informe_fiel()) + "\n```")
        self.assertIsNotNone(inf)

    def test_modelo_que_inventa_todo_no_publica_nada(self):
        j = informe_fiel()
        j["resumen"] = [{"t": "Ochenta y cinco personas murieron en Caranavi tras el choque de un bus con un camión cisterna.", "n": [1]}]
        inf, diag = self._generar(json.dumps(j))
        self.assertIsNone(inf)
        self.assertIn("verificación", diag["error"])

    def test_sin_texto_suficiente_no_hay_informe(self):
        inf, diag = self._generar(json.dumps(informe_fiel()), textos={"https://a.bo/1": T1})
        self.assertIsNone(inf)
        self.assertIn("no alcanza", diag["error"])

    def test_modelo_caido_o_respuesta_no_json(self):
        inf, diag = I.generar_uno(hecho(), ({}, {}), AHORA, 9e12, buscar_fn=lambda *a, **k: (self._cand(), []),
                                  leer_fn=_leer_falso({"https://a.bo/1": T1, "https://b.bo/2": T2}), llamar=lambda p1, p2: ("", "", "429 sin cuota"), log=lambda *a: None)
        self.assertIsNone(inf)
        self.assertIn("429", diag["error"])
        inf, diag = self._generar("Lo siento, no puedo ayudar con eso.")
        self.assertIsNone(inf)
        self.assertIn("JSON", diag["error"])

    def test_mismo_medio_no_se_repite(self):
        c = self._cand() + [{"medio": "Opinión", "titulo": "Otra nota", "url": "https://a.bo/9", "ts": AHORA, "rel": 5}]
        r = I.reunir(hecho(), c, 9e12, leer_fn=_leer_falso({"https://a.bo/1": T1, "https://b.bo/2": T2, "https://c.bo/3": T3, "https://a.bo/9": T1}))
        self.assertEqual(sorted(n["medio"] for n in r if n["texto"]), ["Erbol", "Opinión", "Unitel"])


class ActualizarTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        json.dump({"generado": AHORA, "hechos": [hecho(), hecho(id="h2", ti="Granizada en Alcalá afecta cultivos", lu="Alcalá, Chuquisaca", fal=0, m=10, n=10)]},
                  open(os.path.join(self.d, "hechos.json"), "w", encoding="utf-8"))
        self.cand = [{"medio": m, "titulo": t, "url": u, "ts": AHORA - k * HORA, "rel": 9} for k, (m, t, u) in zip((5, 4, 3), (("Opinión", "a", "https://a.bo/1"), ("Erbol", "b", "https://b.bo/2"), ("Unitel", "c", "https://c.bo/3")))]
        self.llamadas = 0

    def _llamar(self, p1, p2):
        self.llamadas += 1
        return json.dumps(informe_fiel()), "modelo-falso", ""

    def _run(self, ahora=AHORA, **kw):
        return I.actualizar(self.d, log=lambda *a: None, ahora=ahora, llamar=self._llamar, buscar_fn=lambda *a, **k: (self.cand, []),
                            leer_fn=_leer_falso({"https://a.bo/1": T1, "https://b.bo/2": T2, "https://c.bo/3": T3}), **kw)

    def test_escribe_el_archivo_y_no_repite(self):
        I.MAX_POR_CICLO = 1
        self._run()
        j = json.load(open(os.path.join(self.d, "informes_ia.json"), encoding="utf-8"))
        self.assertIn("h1", j["informes"])
        self.assertEqual(j["informes"]["h1"]["resumen"][0]["n"], [1])
        self.assertEqual(j["estado"]["procesados"], 1)
        n = self.llamadas
        self._run(ahora=AHORA + 5 * 60000)                         # 5 min después: h1 no se rehace (período), se hace h2
        self.assertEqual(self.llamadas, n + 1)
        self._run(ahora=AHORA + 10 * 60000)
        self.assertEqual(self.llamadas, n + 1)                      # ya no hay nada pendiente

    def test_error_se_anota_y_no_se_reintenta_enseguida(self):
        I.MAX_POR_CICLO = 1
        self.cand = []
        r = I.actualizar(self.d, log=lambda *a: None, ahora=AHORA, llamar=self._llamar, buscar_fn=lambda *a, **k: ([], []), leer_fn=_leer_falso({}))
        j = json.load(open(os.path.join(self.d, "informes_ia.json"), encoding="utf-8"))
        self.assertEqual(j["informes"]["h1"]["estado"], "error")
        self.assertEqual(j["informes"]["h1"]["intentos"], 1)
        self.assertEqual(self.llamadas, 0)
        self.assertNotIn("resumen", j["informes"]["h1"])
        r2 = I.candidatos(json.load(open(os.path.join(self.d, "hechos.json"), encoding="utf-8"))["hechos"], j["informes"], AHORA + 60000)
        self.assertEqual([h["id"] for h in r2], ["h2"])

    def test_sin_clave_no_hace_nada_y_no_falla(self):
        a, b = os.environ.pop("GEMINI_API_KEY", None), os.environ.pop("GITHUB_TOKEN", None)
        c = os.environ.pop("GH_MODELS_TOKEN", None)
        try:
            msg = I.actualizar(self.d, log=lambda *a: None, ahora=AHORA)
        finally:
            for k, v in (("GEMINI_API_KEY", a), ("GITHUB_TOKEN", b), ("GH_MODELS_TOKEN", c)):
                if v is not None:
                    os.environ[k] = v
        self.assertIn("sin clave", msg)

    def test_un_hecho_concreto(self):
        self._run(solo="h2", forzar=True)
        j = json.load(open(os.path.join(self.d, "informes_ia.json"), encoding="utf-8"))
        self.assertEqual(list(j["informes"]), ["h2"])


if __name__ == "__main__":
    unittest.main()
