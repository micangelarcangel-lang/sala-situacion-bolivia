"""El expediente de un suceso: la IA decide qué notas son del suceso, el código comprueba cada cifra y triangula. Modelo y lector simulados."""
import json, os, re, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import expediente as E

AHORA = 1798120000000
H = 3600000
# url: (medio, hace_horas, titular, texto)
NOTAS = {
    "https://a.bo/1": ("ABI", 20, "Riada en Mapiri deja familias damnificadas", "La riada en Mapiri dejó seis fallecidos, informó la Alcaldía. Hay 910 familias damnificadas en la zona."),
    "https://b.bo/2": ("Unitel", 15, "Derrumbe e inundación en Mapiri y Sorata", "Vecinos de Mapiri reportan 450 familias damnificadas por el desborde del río tras la riada."),
    "https://c.bo/3": ("Red Uno", 10, "Tres cooperativistas asesinados en Sorata", "La Policía informó que tres cooperativistas fueron asesinados en Sorata."),
    "https://d.bo/4": ("Erbol", 2, "Viceministro de Defensa Civil: ocho fallecidos por la riada en Mapiri", "El viceministro de Defensa Civil informó que son ocho fallecidos por la riada en Mapiri."),
    "https://e.bo/5": ("Fides", 1, "Muere un minero en la mina San Lorenzo de Sorata tras la riada", "El ministro de Defensa confirmó una persona fallecida en la mina San Lorenzo."),
}


def nota(url):
    m, h, t, x = NOTAS[url]
    return {"medio": m, "titulo": t, "url": url, "ts": AHORA - h * H, "origen": "sistema"}


def hecho(i, urls, **k):
    h = {"id": i, "ti": "Riada en Mapiri y Sorata", "t": "hidrológica", "s": "riada", "lu": "Mapiri, La Paz", "d": ["La Paz"], "ts": AHORA - 30 * H, "tu": AHORA - 2 * H,
         "m": 6, "n": 8, "fal": 6, "her": 0, "en": [{"u": u, "m": NOTAS[u][0]} for u in urls], "ids": []}
    h.update(k)
    return h


def buscar(h, notas, ev, ahora, rss=None, log=print):
    return [nota(x["u"]) for x in h["en"]], []


def leer(n, fin):
    return dict(n, texto=NOTAS[n["url"]][3], imagen="", estado="texto completo", ts_pub=n["ts"])


class Modelo:
    def __init__(self):
        self.decididas, self.redacciones = [], 0

    def __call__(self, pg, pgh, sis):
        if sis == E.SIS_ORDEN:
            return json.dumps({"alcances": [{"i": int(i), "a": "Mina San Lorenzo" if "mina" in d else E.TOTAL} for i, d in re.findall(r"^(\d+)\. [^\n]*?dicho: «([^»]*)»", pg, re.M)]}), "simulado", ""
        if sis != E.SIS_GESTOR:
            self.redacciones += 1
            return json.dumps({"titulo": "Riada en Mapiri", "resumen": [{"t": "La riada en Mapiri dejó familias damnificadas.", "n": [1]}]}), "simulado", ""
        out = []
        for i, tit in re.findall(r"^\[(\d+)\] [^\n]*«([^»]*)»", pg, re.M):
            self.decididas.append(tit)
            if "asesinados" in tit:
                out.append({"i": int(i), "d": "otro", "por": "es un delito"}); continue
            datos = []
            if "familias damnificadas" in tit and "Riada" in tit:
                datos = [{"k": "fallecidos", "v": 6, "quien": "Alcaldía", "cita": "La riada en Mapiri dejó seis fallecidos"},
                         {"k": "familias", "v": 910, "quien": "el medio", "cita": "Hay 910 familias damnificadas en la zona"},
                         {"k": "heridos", "v": 40, "quien": "el medio", "cita": "Se cuentan 40 heridos"}]           # frase inventada
            elif "Derrumbe" in tit:
                datos = [{"k": "familias", "v": 450, "quien": "vecinos", "cita": "Vecinos de Mapiri reportan 450 familias damnificadas"}]
            elif "Viceministro" in tit:
                datos = [{"k": "fallecidos", "v": 8, "alcance": "toda la emergencia", "quien": "Viceministro de Defensa Civil", "cita": "son ocho fallecidos por la riada"}]
            elif "minero" in tit:
                datos = [{"k": "fallecidos", "v": 1, "alcance": "mina San Lorenzo", "quien": "ministro de Defensa", "cita": "confirmó una persona fallecida en la mina San Lorenzo"}]
            out.append({"i": int(i), "d": "mismo", "por": "misma riada", "datos": datos})
        return json.dumps({"notas": out}), "simulado", ""


class Expediente(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.pon("hechos.json", {"hechos": [hecho("h1", list(NOTAS))]})
        self.m = Modelo()

    def pon(self, f, o):
        json.dump(o, open(os.path.join(self.d, f), "w", encoding="utf-8"))

    def corre(self, ahora=AHORA):
        E.actualizar(self.d, log=lambda *a: None, ahora=ahora, llamar=self.m, buscar_fn=buscar, leer_fn=leer)
        return json.load(open(os.path.join(self.d, "expedientes.json"), encoding="utf-8"))

    def test_decide_que_es_del_suceso(self):
        e = self.corre()["expedientes"]["h1"]
        d = {n["u"]: n["d"] for n in e["notas"]}
        self.assertEqual(d["https://c.bo/3"], "otro")
        self.assertEqual(sum(1 for x in d.values() if x == "mismo"), 4)

    def test_solo_entran_las_cifras_cuya_frase_esta_en_la_nota(self):
        e = self.corre()["expedientes"]["h1"]
        self.assertNotIn("heridos", e["cifras"][E.TOTAL])
        self.assertTrue(any("heridos" in x for x in e["descartes"]))

    def test_triangula_vigente_oficial_y_muestra_las_otras(self):
        c = self.corre()["expedientes"]["h1"]["cifras"][E.TOTAL]
        self.assertEqual((c["fallecidos"]["v"], c["fallecidos"]["m"]), (8, "Erbol"))
        self.assertEqual([o["v"] for o in c["fallecidos"]["otras"]], [6])
        self.assertEqual([x["v"] for x in c["fallecidos"]["cambios"]], [6, 8])
        self.assertEqual({c["familias"]["v"]} | {o["v"] for o in c["familias"]["otras"]}, {910, 450})

    def test_el_muerto_de_la_mina_no_se_compara_con_los_de_toda_la_riada(self):
        c = self.corre()["expedientes"]["h1"]["cifras"]
        self.assertEqual(c["Mina San Lorenzo"]["fallecidos"]["v"], 1)
        self.assertEqual(c[E.TOTAL]["fallecidos"]["v"], 8)
        self.assertNotIn(1, [o["v"] for o in c[E.TOTAL]["fallecidos"]["otras"]])

    def test_la_misma_mina_dicha_de_cinco_maneras_es_un_solo_alcance(self):
        def d(k, v, a, cita="x", ts=AHORA, m="A"):
            return {"k": k, "v": v, "alcance": a, "cita": cita, "ts": ts, "m": m, "u": "u" + a, "quien": "el medio", "oficial": False}
        c = E.triangular([d("atrapados", 28, "mina San Lorenzo de Luriacani"), d("atrapados", 27, "mina San Lorenzo"), d("rescatados", 25, "centro minero de Sorata"),
                          d("atrapados", 30, "mina de Sorata"), d("rescatados", 26, "municipio paceño de Sorata"), d("atrapados", 35, "norte de La Paz"),
                          d("fallecidos", 9, "norte del departamento de La Paz", "las riadas dejaron nueve fallecidos"), d("fallecidos", 7, "Toda la emergencia", "las lluvias dejaron siete muertos"),
                          d("fallecidos", 1, "Sorata", "confirman la muerte de un minero")], ["Sorata, La Paz", "Mapiri, La Paz"])
        self.assertEqual(sorted(c), sorted([E.TOTAL, "Mina San Lorenzo de Luriacani"]), list(c))
        self.assertNotIn(1, [c[E.TOTAL]["fallecidos"]["v"]] + [o["v"] for o in c[E.TOTAL]["fallecidos"]["otras"]])

    def test_balance_general_autoridad_local_y_acumulados(self):
        def d(k, v, a, cita, ts=AHORA, m="A", quien="el medio"):
            return {"k": k, "v": v, "alcance": a, "cita": cita, "ts": ts, "m": m, "u": cita, "quien": quien, "oficial": bool(E.OFICIAL.search(E.IA.norm(quien)))}
        lus = ["Sorata, La Paz", "Mapiri, La Paz", "Tipuani, La Paz"]
        c = E.triangular([d("atrapados", 26, "mina San Lorenzo", "26 atrapados"),
                          d("fallecidos", 6, "Mapiri", "al menos seis muertos y 35 atrapados en una mina en Mapiri"),
                          d("fallecidos", 7, "Sorata", "siete fallecidos en Sorata", AHORA - 5 * H, "B", "viceministro de Defensa Civil"),
                          d("fallecidos", 4, "Sorata", "cuatro personas", AHORA - H, "C", "Concejo Municipal de Sorata"),
                          d("fallecidos", 5, "Tipuani", "cinco fallecidos", AHORA - 60 * H, "D", "alcalde de Tipuani"),
                          d("fallecidos", 1, "Tipuani", "una persona fallece al volcar una barcaza", AHORA, "E")], lus)
        self.assertNotIn("Mapiri", c)
        self.assertEqual(c["Sorata"]["fallecidos"]["v"], 4, "el Concejo Municipal es autoridad y es lo más reciente")
        self.assertEqual(c["Tipuani"]["fallecidos"]["v"], 5, "un caso aparte no rebaja el acumulado oficial")

    def test_fecha_imposible_de_la_pagina(self):
        ini = AHORA - 48 * H
        self.assertEqual(E.fecha_creible("https://a.bo/x", AHORA + 2 * H, ini, AHORA), AHORA)
        self.assertEqual(E.fecha_creible("https://a.bo/x", ini - 200 * 24 * H, ini, AHORA), ini)
        url = "https://a.bo/%s/pais/nota" % E.dt.datetime.fromtimestamp(AHORA / 1000, E.IA.TZ).strftime("%Y-%m-%d")
        self.assertLess(abs(E.fecha_creible(url, ini - 200 * 24 * H, ini, AHORA) - AHORA), 25 * H)

    def test_dos_expedientes_del_mismo_suceso_se_funden_si_el_modelo_lo_confirma(self):
        def exp(i, urls, tit):
            return {"id": i, "titulo": tit, "deps": ["La Paz"], "lugares": ["Sorata, La Paz"], "inicio": AHORA, "ultima": AHORA, "hechos": [i], "datos": [],
                    "notas": [{"u": u, "u0": u, "d": "mismo", "t": tit, "ts": AHORA} for u in urls]}
        llamadas = []

        def modelo(pg, pgh, sis):
            llamadas.append(sis)
            return ('{"grupos": [[1, 2]]}' if "mina" in pg else '{"grupos": []}'), "simulado", ""
        a = {"x": exp("x", ["u1", "u2", "u3"], "Riada en Sorata"), "y": exp("y", ["u4"], "Rescate en la mina de Sorata")}
        self.assertEqual(E.fundir(a, llamar=modelo, log=lambda *q: None), 1)
        self.assertEqual((list(a), len(a["x"]["notas"]), sorted(a["x"]["hechos"])), (["x"], 4, ["x", "y"]))
        b = {"x": exp("x", ["u1"], "Riada en Sorata"), "z": exp("z", ["u9"], "Choque en Sorata")}
        self.assertEqual(E.fundir(b, llamar=modelo, log=lambda *q: None), 0)
        E.fundir(b, llamar=modelo, log=lambda *q: None)
        self.assertEqual(len(llamadas), 2, "lo ya juzgado distinto no se vuelve a preguntar")

    def test_un_solo_informe_y_no_relee_lo_ya_visto(self):
        self.corre()
        vistas = len(self.m.decididas)
        e = self.corre(AHORA + H)["expedientes"]["h1"]
        self.assertEqual(len(self.m.decididas), vistas)
        self.assertEqual(self.m.redacciones, 1)
        self.assertTrue(e["informe"]["resumen"])

    def test_pedido_a_mano_vuelve_a_redactar(self):
        self.corre()
        E.actualizar(self.d, log=lambda *a: None, ahora=AHORA + H, llamar=self.m, buscar_fn=buscar, leer_fn=leer, solo="h1")
        self.assertEqual(self.m.redacciones, 2)

    def test_un_informe_de_formato_anterior_se_redacta_de_nuevo_solo(self):
        j = self.corre()
        j["expedientes"]["h1"]["informe"]["red"] = 1
        self.pon("expedientes.json", j)
        e = self.corre(AHORA + H)["expedientes"]["h1"]
        self.assertEqual((self.m.redacciones, e["informe"]["red"]), (2, E.REDACCION))

    def test_otro_hecho_con_las_mismas_notas_no_abre_otro_expediente(self):
        self.corre()
        self.pon("hechos.json", {"hechos": [hecho("h1", ["https://a.bo/1"]), hecho("h2", ["https://d.bo/4", "https://b.bo/2"], ti="Muertos en Mapiri")]})
        x = self.corre(AHORA + H)["expedientes"]
        self.assertEqual(list(x), ["h1"])
        self.assertIn("h2", x["h1"]["hechos"])


class OtraCosa(unittest.TestCase):
    def test_incomunicadas_y_ayuda_entregada_no_son_familias_afectadas(self):
        citas = [("al menos 4.000 familias se mantienen incomunicadas debido al desborde", 4000, True),
                 ("Paquetes de alimentos (fideo, aceite y azúcar) para 190 familias", 190, True),
                 ("450 familias afectadas y comunidades aisladas en Tipuani", 450, False),
                 ("cerca de 2.000 familias damnificadas y comunidades incomunicadas", 2000, False),
                 ("La riada dejó a 10 familias sin techo", 10, False)]
        for cita, v, fuera in citas:
            self.assertEqual(E._otra_cosa({"k": "familias", "v": v, "cita": cita}), fuera, cita)


class Alcance(unittest.TestCase):
    """El total del país no es la cifra de un suceso de un departamento."""

    def dato(self, v, cita, k="fallecidos", quien="Defensa Civil", medio="Unitel", h=2):
        return {"k": k, "v": v, "u": f"https://x.bo/{k}{v}{medio}", "m": medio, "ts": AHORA - h * H, "quien": quien, "cita": cita, "dicho": "", "oficial": True}

    def exp(self, datos, deps=("La Paz",)):
        return {"deps": list(deps), "lugares": ["Sorata", "Mapiri"], "datos": datos, "notas": [], "inicio": AHORA - 48 * H}

    def test_no_toma_el_total_nacional(self):
        e = self.exp([
            self.dato(10, "el departamento de La Paz registra la mayor cantidad de víctimas, con 10 fallecidos", medio="Erbol", h=5),
            self.dato(19, "Defensa Civil contabiliza 19 fallecidos a causa de las riadas y las altas temperaturas", h=2),
            self.dato(19, "Suben a 19 los fallecidos por eventos climáticos", medio="Fides", h=1),
            self.dato(9, "El Gobierno reportó 14 fallecidos en el país, nueve de ellos en el norte de La Paz.", medio="ABI", h=6),
            self.dato(5, "Bolivia suma 19 fallecidos y cinco desaparecidos", k="desaparecidos"),
        ])
        E.calcular(e, AHORA)
        c = e["cifras"][E.TOTAL]
        self.assertEqual(c["fallecidos"]["v"], 10)
        self.assertEqual([o["v"] for o in c["fallecidos"]["otras"]], [9])
        self.assertNotIn("desaparecidos", c)
        self.assertEqual(len(e["datos"]), 5)                       # nada se borra: solo no se usa para este suceso

    def test_un_suceso_de_varios_departamentos_si_usa_el_total(self):
        e = self.exp([self.dato(19, "Bolivia suma 19 fallecidos por las lluvias")], deps=("La Paz", "Beni"))
        E.calcular(e, AHORA)
        self.assertEqual(e["cifras"][E.TOTAL]["fallecidos"]["v"], 19)

    def test_un_parte_parcial_no_reemplaza_al_total_de_familias(self):
        datos = [self.dato(760, "hay 760 familias damnificadas", k="familias", medio=m, h=6) for m in ("Erbol", "Unitel", "Fides")]
        datos.append(self.dato(60, "afecciones que perjudican a casi 60 familias damnificadas", k="familias", quien="Sedes", medio="ABI", h=1))
        e = self.exp(datos)
        E.calcular(e, AHORA)
        self.assertEqual(e["cifras"][E.TOTAL]["familias"]["v"], 760)
        self.assertIn(60, [o["v"] for o in e["cifras"][E.TOTAL]["familias"]["otras"]])


if __name__ == "__main__":
    unittest.main()
