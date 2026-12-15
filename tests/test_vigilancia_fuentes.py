# -*- coding: utf-8 -*-
"""Pruebas de la vigilancia de fuentes (vigilancia_fuentes.py y ejecutar.guardar_estado_fuentes).

Protegen lo que falló en diciembre de 2026: una fuente dejó de leerse días o semanas y nadie se enteró porque el error solo quedaba en el
tablero. Reglas que se prueban:
  1. se avisa a las 12 h seguidas con error, no antes; el calendario de recordatorios es 12 h, +24 h, +72 h y luego cada 7 días;
  2. una lectura correcta reinicia la cuenta (una fuente que falla a ratos no avisa) y solo se avisa la recuperación si antes se avisó la caída;
  3. «sin acceso automático» no se avisa; sin canal (sin SLACK_WEBHOOK) no se marca nada como avisado;
  4. un solo mensaje agrupa todas las fuentes que tocan, con la hora de La Paz y el texto del error escapado para Slack;
  5. al empezar el seguimiento con una fuente ya caída se dice «al menos», porque se desconoce desde cuándo falla;
  6. el ciclo rápido conserva el historial de las fuentes que no volvió a leer."""
import datetime
import json
import os
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import vigilancia_fuentes as V  # noqa: E402
import ejecutar  # noqa: E402

H = V.HORA_MS
T0 = int(datetime.datetime(2026, 12, 14, 9, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)   # 05:00 en La Paz


def fuente(estado, ts, nombre="Sismos", **extra):
    e = {"nombre": nombre, "institucion": "Observatorio San Calixto", "estado": estado, "segundos": 1.0, "ts": ts,
         "detalle": "RuntimeError no se leyó ningún sismo (¿cambió la página?)" if estado == "error" else "25 sismos leídos"}
    e.update(extra)
    return e


class Calendario(unittest.TestCase):
    def test_no_avisa_antes_de_12_horas_y_si_a_las_12(self):
        previas = [fuente("ok", T0 - H)]
        f, msg = V.seguir([fuente("error", T0)], previas, T0)
        self.assertIsNone(msg)
        self.assertEqual(f[0]["desde"], T0)
        self.assertEqual(f[0]["ult_ok"], T0 - H, "recuerda la última lectura correcta")
        f, msg = V.seguir([fuente("error", T0 + 11 * H)], f, T0 + 11 * H)
        self.assertIsNone(msg)
        f, msg = V.seguir([fuente("error", T0 + 12 * H)], f, T0 + 12 * H)
        self.assertIn("*Sismos*", msg)
        self.assertIn("falla desde hace 12 h", msg)
        self.assertNotIn("al menos", msg, "se sabe exactamente desde cuándo")
        self.assertEqual((f[0]["avisos"], f[0]["avisada"]), (1, T0 + 12 * H))

    def test_recordatorios_a_las_12_36_108_y_luego_cada_7_dias(self):
        previas, avisos = [fuente("ok", T0 - H)], []
        t = T0
        while t <= T0 + 20 * 24 * H:
            previas, msg = V.seguir([fuente("error", t)], previas, t)
            if msg:
                avisos.append((t - T0) / H)
            t += H // 4   # un ciclo cada 15 minutos
        esperados = [12, 36, 108, 276, 444]
        self.assertEqual(len(avisos), len(esperados), avisos)
        for real, previsto in zip(avisos, esperados):
            self.assertAlmostEqual(real, previsto, delta=0.26)

    def test_una_lectura_correcta_reinicia_la_cuenta(self):
        previas, t = [fuente("ok", T0 - H)], T0
        for tramo in range(3):   # tres caídas de 10 h separadas por una lectura correcta: nunca 12 h seguidas
            for _ in range(40):
                previas, msg = V.seguir([fuente("error", t)], previas, t)
                self.assertIsNone(msg)
                t += H // 4
            previas, msg = V.seguir([fuente("ok", t)], previas, t)
            self.assertIsNone(msg, "recuperarse de una caída que no se avisó no genera mensaje")
            self.assertNotIn("desde", previas[0])
            t += H // 4

    def test_la_recuperacion_se_avisa_una_sola_vez_y_solo_si_se_avisó_la_caída(self):
        previas = [fuente("ok", T0 - H)]
        previas, _ = V.seguir([fuente("error", T0)], previas, T0)
        previas, msg = V.seguir([fuente("error", T0 + 13 * H)], previas, T0 + 13 * H)
        self.assertIn("falla desde hace 13 h", msg)
        previas, msg = V.seguir([fuente("ok", T0 + 14 * H)], previas, T0 + 14 * H)
        self.assertIn("Fuente recuperada", msg)
        self.assertIn("Sismos volvió a leerse tras 14 h con error", msg)
        self.assertEqual({"avisos", "avisada", "desde"} & set(previas[0]), set(), "al recuperarse se limpia el seguimiento")
        self.assertEqual(previas[0]["ult_ok"], T0 + 14 * H)
        previas, msg = V.seguir([fuente("ok", T0 + 15 * H)], previas, T0 + 15 * H)
        self.assertIsNone(msg, "no se repite")

    def test_una_fuente_ok_nunca_conserva_marcas_de_falla(self):
        sucia = fuente("ok", T0, desde=T0 - 5 * H, desde_aprox=True, avisos=2, avisada=T0 - H)
        f, msg = V.seguir([sucia], [], T0)
        self.assertEqual({"desde", "desde_aprox", "avisos", "avisada"} & set(f[0]), set())
        self.assertIsNone(msg)

    def test_sin_acceso_automatico_nunca_avisa(self):
        previas = [fuente("sin_acceso", T0, nombre="SENASAG")]
        for k in range(1, 200):
            previas, msg = V.seguir([fuente("sin_acceso", T0 + k * H, nombre="SENASAG")], previas, T0 + k * H)
            self.assertIsNone(msg)
        self.assertEqual({"desde", "avisos", "avisada", "ult_ok"} & set(previas[0]), set())

    def test_sin_canal_no_marca_nada_y_avisa_cuando_lo_hay(self):
        previas = [fuente("ok", T0 - H)]
        previas, _ = V.seguir([fuente("error", T0)], previas, T0)
        previas, msg = V.seguir([fuente("error", T0 + 13 * H)], previas, T0 + 13 * H, puede_avisar=False)
        self.assertIsNone(msg)
        self.assertNotIn("avisos", previas[0], "sin canal no se da por avisado")
        previas, msg = V.seguir([fuente("error", T0 + 14 * H)], previas, T0 + 14 * H, puede_avisar=True)
        self.assertIn("falla desde hace 14 h", msg)


class Arranque(unittest.TestCase):
    def test_fuente_ya_caida_cuando_empieza_el_seguimiento_se_dice_al_menos(self):
        previas = [fuente("error", T0 - 3 * H)]   # estado guardado antes de que existiera el seguimiento
        f, msg = V.seguir([fuente("error", T0)], previas, T0)
        self.assertEqual((f[0]["desde"], f[0]["desde_aprox"]), (T0 - 3 * H, True))
        self.assertIsNone(msg)
        f, msg = V.seguir([fuente("error", T0 + 9 * H)], f, T0 + 9 * H)
        self.assertIn("falla desde hace al menos 12 h", msg)
        self.assertIn("sin lectura correcta registrada", msg)

    def test_fuente_nueva_con_error(self):
        f, msg = V.seguir([fuente("error", T0)], [], T0)
        self.assertEqual(f[0]["desde"], T0)
        self.assertNotIn("desde_aprox", f[0])
        self.assertNotIn("ult_ok", f[0])

    def test_el_ciclo_rapido_no_toca_el_historial_de_lo_que_no_leyo(self):
        previas, _ = V.seguir([fuente("error", T0)], [fuente("ok", T0 - H)], T0)
        previas, _ = V.seguir([fuente("error", T0 + 13 * H)], previas, T0 + 13 * H)   # aviso n.º 1
        estado = json.loads(json.dumps(previas))
        # ciclo rápido: la fuente no se vuelve a leer y llega como el mismo objeto de las previas
        f, msg = V.seguir(estado, estado, T0 + 14 * H)
        self.assertIsNone(msg, "no se repite el aviso en cada ciclo")
        self.assertEqual((f[0]["desde"], f[0]["avisos"], f[0]["avisada"]), (T0, 1, T0 + 13 * H))


class Mensaje(unittest.TestCase):
    def test_un_solo_mensaje_agrupa_las_fuentes_y_escapa_el_error(self):
        previas = [fuente("ok", T0 - H), fuente("ok", T0 - H, nombre="Pronóstico de incendios")]
        previas, _ = V.seguir([fuente("error", T0), fuente("error", T0, nombre="Pronóstico de incendios", detalle="RuntimeError <b>tabla</b> & más")], previas, T0)
        previas, msg = V.seguir([dict(x, ts=T0 + 12 * H) for x in previas], previas, T0 + 12 * H, url="https://x.github.io/sala/")
        self.assertEqual(msg.count("• *"), 2)
        self.assertEqual(msg.count(":warning:"), 1, "un mensaje, no uno por fuente")
        self.assertIn("RuntimeError &lt;b&gt;tabla&lt;/b&gt; &amp; más", msg)
        self.assertNotIn("<b>", msg)
        self.assertIn("(14/12 05:00, hora de La Paz)", msg, "la hora se muestra en La Paz (UTC−4)")
        self.assertIn("última lectura correcta: 14/12 04:00", msg)
        self.assertTrue(msg.rstrip().endswith("Estado de cada fuente: https://x.github.io/sala/fuentes.html"))

    def test_duraciones_legibles(self):
        self.assertEqual(V._dur(30 * 60 * 1000), "menos de 1 h")
        self.assertEqual(V._dur(47 * H), "47 h")
        self.assertEqual(V._dur(96 * H), "4 días")


class Guardado(unittest.TestCase):
    """ejecutar.guardar_estado_fuentes: lo que se escribe en docs/estado_fuentes.json y lo que se manda a Slack."""

    def _guardar(self, d, fuentes, ahora, rapido=False, puede=True):
        enviados = []
        r = ejecutar.guardar_estado_fuentes(d, fuentes, rapido, ahora, enviados.append, puede)
        with open(os.path.join(d, "estado_fuentes.json"), encoding="utf-8") as f:
            return r, json.load(f), enviados

    def test_el_estado_guarda_el_seguimiento_y_avisa_despues_de_guardar(self):
        with tempfile.TemporaryDirectory() as d:
            self._guardar(d, [fuente("ok", T0 - H)], T0 - H)
            self._guardar(d, [fuente("error", T0)], T0)
            _, guardado, enviados = self._guardar(d, [fuente("error", T0 + 12 * H)], T0 + 12 * H)
            self.assertEqual(len(enviados), 1)
            self.assertIn("Sismos", enviados[0])
            e = guardado["fuentes"][0]
            self.assertEqual((e["desde"], e["avisos"], e["avisada"], e["ult_ok"]), (T0, 1, T0 + 12 * H, T0 - H))
            _, _, enviados = self._guardar(d, [fuente("error", T0 + 12 * H + H // 4)], T0 + 12 * H + H // 4)
            self.assertEqual(enviados, [], "el siguiente ciclo no repite el aviso")

    def test_ciclo_rapido_conserva_las_fuentes_pesadas_con_su_historial(self):
        with tempfile.TemporaryDirectory() as d:
            self._guardar(d, [fuente("ok", T0 - H, nombre="Pronóstico de incendios"), fuente("ok", T0 - H)], T0 - H)
            self._guardar(d, [fuente("error", T0, nombre="Pronóstico de incendios"), fuente("ok", T0)], T0)
            r, guardado, enviados = self._guardar(d, [fuente("ok", T0 + 13 * H)], T0 + 13 * H, rapido=True)
            nombres = [x["nombre"] for x in guardado["fuentes"]]
            self.assertEqual(sorted(nombres), ["Pronóstico de incendios", "Sismos"], "la fuente que no corrió sigue en el tablero")
            pesada = [x for x in guardado["fuentes"] if x["nombre"] == "Pronóstico de incendios"][0]
            self.assertEqual((pesada["estado"], pesada["desde"], pesada["ult_ok"]), ("error", T0, T0 - H))
            self.assertEqual(len(enviados), 1, "una fuente caída más de 12 h se avisa aunque el ciclo rápido no la vuelva a leer")
            self.assertIn("Pronóstico de incendios", enviados[0])

    def test_sin_estado_previo_ni_canal(self):
        with tempfile.TemporaryDirectory() as d:
            r, guardado, enviados = self._guardar(d, [fuente("error", T0)], T0, puede=False)
            self.assertEqual((len(r), enviados), (1, []))
            self.assertEqual(guardado["generado"], T0)


if __name__ == "__main__":
    unittest.main()
