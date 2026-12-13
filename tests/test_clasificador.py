# -*- coding: utf-8 -*-
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import sklearn  # noqa
    HAY = True
except Exception:
    HAY = False
import clasificador as C
import motor_hechos as M

CASOS = [("Tipuani se declara en zona de desastre por inundaciones", "hidrológica"), ("Sismo de magnitud 4,5 sacude Potosí", "geológica"),
         ("Granizada destruye cultivos en Tarabuco", "meteorológica"), ("Incendio forestal consume 5.000 hectáreas en San Matías", "climatológica"),
         ("Explosión de garrafa deja tres heridos en El Alto", "tecnológica"), ("Vuelco de bus deja dos fallecidos en la ruta Oruro-Potosí", "antropogénica"),
         ("Confirman brote de sarampión en Santa Cruz", "biológica"), ("Real Oruro empata 1 a 1 con Nacional Potosí", "ninguno")]


class T(unittest.TestCase):
    def test_estado_regla(self):
        self.assertEqual(C.estado_regla("Limpian cámaras desarenadoras para prevenir inundaciones")[0], "prevencion")
        self.assertEqual(C.estado_regla("Dos fallecidos deja el vuelco de un bus")[0], "ocurrido")

    @unittest.skipUnless(HAY, "falta scikit-learn")
    def test_modelo_reconoce_casos_claros(self):
        m = C.Clasificador().entrenar([])          # solo con lo revisado (sin notas de prensa)
        p = m.predecir([c[0] for c in CASOS])
        fallos = [(c[0], c[1], q["tipo"]) for c, q in zip(CASOS, p) if q["tipo"] != c[1]]
        self.assertLessEqual(len(fallos), 1, fallos)

    @unittest.skipUnless(HAY, "falta scikit-learn")
    def test_hay_ejemplos_revisados_suficientes(self):
        self.assertGreaterEqual(len(C.cargar_gold()), 300)

    def test_extranjero(self):
        self.assertTrue(M.extranjero("Inundaciones en la ciudad peruana de Piura por El Niño"))
        self.assertFalse(M.extranjero("Inundaciones en Cochabamba dejan 50 familias afectadas"))
        self.assertFalse(M.extranjero("Bolivia y Perú coordinan ayuda tras las lluvias en Santa Cruz"))

    def test_hecho_agrupa_notas_y_reporte_oficial(self):
        ah = 1_800_000_000_000
        mk = lambda i, t, ts, **k: dict({"id": i, "origen": "prensa", "titulo": t, "ts": ts, "ts_ult": ts, "lugar": "Tipuani", "departamentos": ["La Paz"], "lat": -15.5, "lon": -68, "medios": ["Unitel"], "cifras": {}}, **k)
        ev = [mk("a", "Tipuani bajo el agua por la inundación del río", ah - 3600000), mk("b", "Inundación en Tipuani: familias afectadas por el desborde", ah - 1800000, medios=["Opinión"]),
              mk("c", "Tipuani se declara en zona de desastre por inundaciones", ah - 900000, origen="reporte", categoria="hidrológica", cifras={"familias": 180, "declaratoria": True}, nivel=2, nivel_txt="Naranja"),
              mk("d", "Pronostican lluvias intensas en Tipuani", ah - 600000)]
        pr = {"a": {"tipo": "hidrológica", "p_tipo": .9, "alt": "meteorológica", "estado": "ocurrido", "p_estado": .9},
              "b": {"tipo": "hidrológica", "p_tipo": .9, "alt": "meteorológica", "estado": "ocurrido", "p_estado": .9},
              "d": {"tipo": "meteorológica", "p_tipo": .9, "alt": "hidrológica", "estado": "alerta", "p_estado": .9}}
        H = M.construir(ev, pr, ahora=ah)
        self.assertEqual(len(H), 1)                       # el pronóstico (alerta) no es un hecho; las 3 notas son un solo hecho
        self.assertTrue(H[0]["of"]); self.assertEqual(H[0]["fam"], 180)
        self.assertEqual((H[0]["nc"], H[0]["fi"]), ("Alta", 3))     # reporte oficial + 2 medios con titulares distintos = 3 fuentes independientes
        self.assertNotIn("cf", H[0])                                # la escala confirmado/probable/sin corroborar ya no existe

    def test_notificar_no_repite(self):
        import notificar as N
        h = {"k": "x1", "tu": 1000, "pr": 60, "nv": 2, "nc": "Alta", "of": False}
        av, est = N.decidir([h], {}, 2000)
        self.assertEqual(len(av), 1)
        av2, est2 = N.decidir([h], est, 3000)
        self.assertEqual(av2, [])
        h2 = dict(h, nv=3)
        av3, _ = N.decidir([h2], est2, 4000)
        self.assertEqual(len(av3), 1)
        av4, _ = N.decidir([h], {}, 2000, inicial=True)
        self.assertEqual(av4, [])


if __name__ == "__main__":
    unittest.main()
