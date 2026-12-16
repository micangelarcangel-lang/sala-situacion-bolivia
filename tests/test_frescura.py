# -*- coding: utf-8 -*-
"""Pruebas de la vigilancia de frescura (frescura.py, vigilancia_fuentes.seguir_flujos y ejecutar.guardar_estado_fuentes con flujos).

Protegen lo que falló en diciembre de 2026: el aprendizaje del clasificador no guardó su resultado del 3 al 15/12 y nadie lo vio, porque su flujo de
GitHub Actions corre aparte del ciclo principal. Reglas que se prueban:
  1. la edad del dato se mide con la fecha que el propio archivo trae (ISO 8601 o epoch), y un archivo ausente, roto o con fecha ilegible es un problema;
  2. «con retraso» desde retraso_h (sin aviso) y «sin actualizar» desde limite_h, que cuenta desde el último dato y avisa justo en el límite;
  3. el calendario de recordatorios es el de la vigilancia de fuentes (límite, +24 h, +72 h, luego cada 7 días) y una actualización reinicia la cuenta;
  4. un solo mensaje a Slack junta fuentes caídas y flujos sin actualizar, con la hora de La Paz y el texto escapado;
  5. el registro de flujos coincide con los archivos y los flujos reales del repositorio (si alguien cambia un nombre, la prueba lo dice);
  6. el flujo de aprendizaje agrega todo lo que escribe aprender.py (esa omisión fue la causa de la falla)."""
import datetime
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import frescura as F  # noqa: E402
import vigilancia_fuentes as V  # noqa: E402
import ejecutar  # noqa: E402

H = F.HORA_MS
UTC = datetime.timezone.utc
T0 = int(datetime.datetime(2026, 12, 14, 9, 0, tzinfo=UTC).timestamp() * 1000)   # 05:00 en La Paz
PRUEBA = F.Flujo("Aire de prueba", "aire.yml", "aire.json", "actualizado", 0.5, 3, 36)
ANUAL = F.Flujo("Red de prueba", "hidro_red.yml", "hidro.json", "meta.generado", 8760, 9120, 9840)


def iso(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def publicar(d, nombre="aire.json", **contenido):
    with open(os.path.join(d, nombre), "w", encoding="utf-8") as f:
        json.dump(contenido, f)


class Fechas(unittest.TestCase):
    BASE = int(datetime.datetime(2026, 12, 15, 2, 33, 36, tzinfo=UTC).timestamp() * 1000)

    def test_iso_con_y_sin_fracciones_ni_zona(self):
        self.assertEqual(F.a_ms("2026-12-15T02:33:36Z"), self.BASE)
        self.assertAlmostEqual(F.a_ms("2026-12-15T02:33:36.963501Z"), self.BASE + 963, delta=1)
        self.assertEqual(F.a_ms("2026-12-15T02:33:36+00:00"), self.BASE)
        self.assertEqual(F.a_ms("2026-12-14T22:33:36-04:00"), self.BASE, "convierte la zona horaria")
        self.assertEqual(F.a_ms("2026-12-15T02:33:36"), self.BASE, "sin zona se entiende UTC")

    def test_numeros_en_milisegundos_o_segundos(self):
        self.assertEqual(F.a_ms(self.BASE), self.BASE)
        self.assertEqual(F.a_ms(self.BASE // 1000), self.BASE // 1000 * 1000)
        self.assertEqual(F.a_ms(float(self.BASE)), self.BASE)

    def test_lo_que_no_es_una_fecha(self):
        for malo in (None, "", "ayer", "15/12/2026", True, False, 0, -5, float("nan"), float("inf"), [], {}, "2026-13-45T00:00:00Z"):
            self.assertIsNone(F.a_ms(malo), repr(malo))


class Lectura(unittest.TestCase):
    def test_campo_simple_y_anidado(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado="2026-12-15T02:33:36Z", meta={"generado": "2026-11-24T04:57:56Z"})
            self.assertEqual(F.leer_fecha(d, "aire.json", "actualizado"), (F.a_ms("2026-12-15T02:33:36Z"), None))
            self.assertEqual(F.leer_fecha(d, "aire.json", "meta.generado"), (F.a_ms("2026-11-24T04:57:56Z"), None))

    def test_motivos_por_los_que_no_se_puede_leer(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("no existe", F.leer_fecha(d, "aire.json", "actualizado")[1])
            with open(os.path.join(d, "roto.json"), "w") as f:
                f.write('{"actualizado": "2026-12-15T02:3')
            ms, motivo = F.leer_fecha(d, "roto.json", "actualizado")
            self.assertIsNone(ms)
            self.assertIn("No se pudo leer roto.json", motivo)
            publicar(d, otra="x", actualizado="no es fecha")
            self.assertIn("no trae una fecha legible en «generado»", F.leer_fecha(d, "aire.json", "generado")[1])
            self.assertIn("no trae una fecha legible en «actualizado»", F.leer_fecha(d, "aire.json", "actualizado")[1])
            publicar(d, "lista.json")
            with open(os.path.join(d, "lista.json"), "w") as f:
                json.dump([1, 2], f)
            self.assertIn("no trae una fecha legible", F.leer_fecha(d, "lista.json", "actualizado")[1], "un archivo que no es un objeto tampoco")


class Evaluacion(unittest.TestCase):
    def _una(self, edad_h, flujo=PRUEBA, repo="", **extra):
        with tempfile.TemporaryDirectory() as d:
            if edad_h is not None:
                fecha = iso(T0 - int(edad_h * H))
                publicar(d, flujo.archivo, **({"meta": {"generado": fecha}} if "." in flujo.campo else {flujo.campo: fecha}))
            return F.revisar(d, T0, repo, (flujo,))[0]

    def test_al_dia(self):
        e = self._una(1)
        self.assertEqual((e["estado"], e["retraso"]), ("ok", False))
        self.assertEqual(e["dato_ms"], T0 - H)
        self.assertNotIn("falla_desde", e)
        self.assertEqual(e["detalle"], "Se espera cada 30 min; el ciclo principal lo relanza solo desde 3 h y se avisa si pasa de 36 h sin actualizarse.")
        self.assertEqual((e["nombre"], e["flujo"], e["archivo"], e["cada"], e["limite"]), ("Aire de prueba", "aire.yml", "aire.json", "30 min", "36 h"))

    def test_un_flujo_que_no_se_relanza_lo_dice_en_su_detalle(self):
        manual = F.Flujo("Manual", "aire.yml", "aire.json", "actualizado", 0.5, 3, 36, False)
        e = self._una(1, manual)
        self.assertFalse(e["auto"])
        self.assertEqual(e["detalle"], "Se espera cada 30 min; se marca «Con retraso» desde 3 h y se avisa si pasa de 36 h sin actualizarse.")
        self.assertTrue(self._una(1)["auto"])

    def test_con_retraso_desde_retraso_h_sin_ser_falla(self):
        for edad in (3, 20, 35.75):
            e = self._una(edad)
            self.assertEqual((e["estado"], e["retraso"]), ("ok", True), edad)
            self.assertNotIn("falla_desde", e)

    def test_sin_actualizar_exactamente_en_el_limite(self):
        e = self._una(36)
        self.assertEqual(e["estado"], "error")
        self.assertEqual((e["falla_desde"], e["umbral_h"]), (T0 - 36 * H, 36), "la falla cuenta desde el último dato y avisa en el límite")
        self.assertEqual(self._una(35.99)["estado"], "ok")
        self.assertEqual(self._una(500)["estado"], "error")

    def test_archivo_ausente_es_un_problema_que_cuenta_desde_que_se_ve(self):
        e = self._una(None)
        self.assertEqual(e["estado"], "error")
        self.assertIn("no existe", e["detalle"])
        self.assertNotIn("falla_desde", e)
        self.assertNotIn("umbral_h", e, "sin fecha confiable rige el umbral general de 12 h")
        self.assertNotIn("dato_ms", e)

    def test_fecha_en_el_futuro(self):
        e = self._una(-3)
        self.assertEqual(e["estado"], "error")
        self.assertIn("adelantada", e["detalle"])
        e = self._una(-1)
        self.assertEqual((e["estado"], e["retraso"]), ("ok", False), "un pequeño adelanto del reloj no es problema")

    def test_campo_anidado_y_flujo_anual(self):
        self.assertEqual(self._una(24 * 40, ANUAL)["estado"], "ok")
        self.assertEqual(self._una(24 * 400, ANUAL)["estado"], "ok")
        self.assertTrue(self._una(24 * 400, ANUAL)["retraso"])
        self.assertEqual(self._una(24 * 411, ANUAL)["estado"], "error")

    def test_enlace_a_las_ejecuciones_solo_con_repositorio(self):
        self.assertNotIn("url_flujo", self._una(1))
        self.assertEqual(self._una(1, repo="o/r")["url_flujo"], "https://github.com/o/r/actions/workflows/aire.yml")

    def test_textos_de_cadencia_y_resumen(self):
        self.assertEqual([F.texto_cada(h) for h in (0.5, 3, 24, 47.6, 168, 240, 8760, 17520)], ["30 min", "3 h", "24 h", "48 h", "7 días", "10 días", "1 año", "2 años"])
        self.assertEqual([F.texto_cada(h) for h in (24 * 365, 24 * 366)], ["1 año", "1 año"])
        self.assertEqual([F.texto_cada(h) for h in (9840, 24 * 100, 24 * 368, 9096)], ["410 días", "100 días", "368 días", "379 días"], "368 o 379 días no se dicen «1 año»")
        with tempfile.TemporaryDirectory() as d:
            publicar(d, "a.json", actualizado=iso(T0 - H))
            publicar(d, "b.json", actualizado=iso(T0 - 5 * H))
            publicar(d, "c.json", actualizado=iso(T0 - 50 * H))
            fl = [F.Flujo(n, n + ".yml", n + ".json", "actualizado", 0.5, 3, 36) for n in "abc"]
            self.assertEqual(F.resumen(F.revisar(d, T0, "", fl)), "3 flujos: 1 al día, 1 con retraso, 1 sin actualizar")


class Registro(unittest.TestCase):
    """El registro contra el repositorio real: si un flujo cambia el nombre de su archivo o de su fecha, esta prueba lo dice antes de que el monitor avise por error."""
    DOCS = os.path.join(RAIZ, "docs")
    FLUJOS = os.path.join(RAIZ, ".github", "workflows")

    def test_cada_flujo_publica_un_archivo_con_fecha_legible(self):
        for f in F.FLUJOS:
            ms, motivo = F.leer_fecha(self.DOCS, f.archivo, f.campo)
            self.assertIsNone(motivo, f.flujo)
            self.assertGreater(ms, T0 - 2000 * 24 * H, f.flujo)

    def test_cada_flujo_existe_en_github_corre_programado_y_guarda_su_archivo(self):
        for f in F.FLUJOS:
            ruta = os.path.join(self.FLUJOS, f.flujo)
            self.assertTrue(os.path.exists(ruta), f.flujo)
            with open(ruta, encoding="utf-8") as fh:
                texto = fh.read()
            self.assertIn("schedule:", texto, f.flujo + " no tiene corrida programada")
            self.assertTrue(_agrega(texto, f.archivo), f"{f.flujo} no agrega docs/{f.archivo} al guardar")

    def test_la_calibracion_acordada_con_el_tablero(self):
        """Los números que se le dijeron al CCES: cuándo se relanza cada flujo y cuándo avisa por Slack. Si se cambian, que sea a propósito (y se actualice esto)."""
        acordado = {"aire.yml": (3, 12), "derrumbes.yml": (4, 12), "riesgo.yml": (26, 36), "lagos.yml": (192, 240), "aprender.yml": (30, 48),
                    "hidro_red.yml": (368 * 24, 379 * 24), "poblacion.yml": (368 * 24, 379 * 24)}
        self.assertEqual({f.flujo: (f.retraso_h, f.limite_h) for f in F.FLUJOS}, acordado)

    def test_los_numeros_son_coherentes_y_no_se_repite_nada(self):
        for f in F.FLUJOS:
            self.assertTrue(0 < f.cada_h <= f.retraso_h < f.limite_h, f.flujo)
        self.assertEqual(len({f.flujo for f in F.FLUJOS}), len(F.FLUJOS))
        self.assertEqual(len({f.nombre for f in F.FLUJOS}), len(F.FLUJOS))


def _agrega(texto_flujo, archivo):
    """¿El paso «git add» del flujo agrega docs/<archivo> (o todo docs)?"""
    for linea in re.findall(r"git add ([^\n]+)", texto_flujo):
        for t in linea.split():
            if t.rstrip("/") == "docs" or t == "docs/" + archivo:
                return True
    return False


class AprendizajeGuardaTodo(unittest.TestCase):
    def test_aprender_agrega_todo_lo_que_escribe_aprender_py(self):
        """Falló del 3 al 15/12/2026: aprender.py escribe también puerta_metricas.json y el flujo no lo agregaba; con un archivo modificado sin agregar,
        «git pull --rebase» se niega a correr y el resultado nunca se sube."""
        with open(os.path.join(RAIZ, "aprender.py"), encoding="utf-8") as f:
            codigo = f.read()
        with open(os.path.join(RAIZ, ".github", "workflows", "aprender.yml"), encoding="utf-8") as f:
            flujo = f.read()
        for escrito in ("ml_estado.json", "puerta_metricas.json"):
            self.assertIn(escrito, codigo, "aprender.py ya no escribe " + escrito + ": revisar esta prueba")
            self.assertTrue(_agrega(flujo, escrito), "aprender.yml no agrega docs/" + escrito)


class Seguimiento(unittest.TestCase):
    URL = "https://sala.github.io/s/"

    def _simular(self, d, desde, hasta, previas=None, puede=True, flujo=PRUEBA):
        """Un ciclo cada 15 min, como en producción. Devuelve (estado final, [(hora desde T0, mensaje)])."""
        avisos, t = [], desde
        while t <= hasta:
            flujos, msg = V.seguir_flujos(F.revisar(d, t, "o/r", (flujo,)), previas, t, puede, self.URL)
            if msg:
                avisos.append(((t - T0) / H, msg))
            previas, t = flujos, t + H // 4
        return previas, avisos

    def test_calendario_36_h_luego_24_h_72_h_y_cada_semana(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0))
            estado, avisos = self._simular(d, T0, T0 + 320 * H)
            self.assertEqual([h for h, _ in avisos], [36, 60, 132, 300])
            e = estado[0]
            self.assertEqual((e["estado"], e["desde"], e["avisos"], e["umbral_h"]), ("error", T0, 4, 36))
            self.assertNotIn("falla_desde", e, "la marca de entrada se consume al calcular «desde»")
            self.assertNotIn("desde_aprox", e)

    def test_un_limite_menor_de_12_horas_avisa_en_su_limite(self):
        """Si algún día se acerca el límite a la cadencia (p. ej. aire a 4 h), el aviso no debe esperar las 12 h generales de las fuentes."""
        rapido = F.Flujo("Aire estricto", "aire.yml", "aire.json", "actualizado", 0.5, 2, 4)
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0))
            _, avisos = self._simular(d, T0, T0 + 30 * H, flujo=rapido)
            self.assertEqual([h for h, _ in avisos], [4, 28])

    def test_no_avisa_un_cuarto_de_hora_antes_del_limite(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0))
            estado, avisos = self._simular(d, T0, T0 + 36 * H - H // 4)
            self.assertEqual(avisos, [])
            self.assertEqual((estado[0]["estado"], estado[0]["retraso"]), ("ok", True))

    def test_el_mensaje_dice_que_flujo_cuanto_y_desde_cuando(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0))
            _, avisos = self._simular(d, T0 + 35 * H, T0 + 36 * H)
            msg = avisos[0][1]
            self.assertIn("*Datos sin actualizar*", msg)
            self.assertIn("• *Aire de prueba* (aire.yml): sin actualizarse desde hace 36 h (14/12 05:00, hora de La Paz)", msg)
            self.assertIn("Se espera cada 30 min; el ciclo principal lo relanza solo desde 3 h y se avisa si pasa de 36 h sin actualizarse.", msg)
            self.assertIn("<https://github.com/o/r/actions/workflows/aire.yml|ver ejecuciones>", msg)
            self.assertIn("Estado de cada flujo: https://sala.github.io/s/fuentes.html", msg)

    def test_una_actualizacion_reinicia_la_cuenta_y_avisa_el_regreso(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0))
            estado, avisos = self._simular(d, T0 + 30 * H, T0 + 40 * H)
            self.assertEqual(len(avisos), 1)
            publicar(d, actualizado=iso(T0 + 40 * H))
            estado, avisos = self._simular(d, T0 + 41 * H, T0 + 41 * H, previas=estado)
            self.assertEqual(len(avisos), 1)
            self.assertIn("*Datos al día de nuevo*: Aire de prueba volvió a actualizarse tras 41 h sin renovarse", avisos[0][1])
            e = estado[0]
            self.assertEqual((e["estado"], e["retraso"]), ("ok", False))
            for k in ("desde", "avisos", "avisada", "umbral_h", "falla_desde"):
                self.assertNotIn(k, e)
            _, avisos = self._simular(d, T0 + 42 * H, T0 + 60 * H, previas=estado)
            self.assertEqual(avisos, [], "después de recuperarse no se repite nada")

    def test_sin_canal_no_se_marca_nada_y_al_haberlo_se_avisa(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0))
            estado, avisos = self._simular(d, T0 + 36 * H, T0 + 48 * H, puede=False)
            self.assertEqual(avisos, [])
            self.assertNotIn("avisada", estado[0])
            estado, avisos = self._simular(d, T0 + 49 * H, T0 + 49 * H, previas=estado, puede=True)
            self.assertEqual([h for h, _ in avisos], [49], "apenas hay canal se avisa lo que seguía vencido")
            self.assertEqual(estado[0]["avisos"], 1)

    def test_sin_canal_una_actualizacion_no_dispara_aviso_de_regreso(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0))
            estado, _ = self._simular(d, T0 + 36 * H, T0 + 40 * H, puede=False)
            publicar(d, actualizado=iso(T0 + 41 * H))
            estado, avisos = self._simular(d, T0 + 42 * H, T0 + 42 * H, previas=estado, puede=True)
            self.assertEqual(avisos, [], "nunca se avisó la caída, así que no se avisa el regreso")
            self.assertEqual(estado[0]["estado"], "ok")

    def test_un_archivo_ilegible_avisa_a_las_12_horas_como_cualquier_fuente(self):
        with tempfile.TemporaryDirectory() as d:   # no existe aire.json
            estado, avisos = self._simular(d, T0, T0 + 20 * H)
            self.assertEqual([h for h, _ in avisos], [12])
            self.assertIn("El archivo aire.json no existe", avisos[0][1])
            self.assertEqual(estado[0]["desde"], T0)

    def test_el_texto_que_viene_del_registro_se_escapa_para_slack(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0))
            raro = F.Flujo("Aire <b>&co", "a&b.yml", "aire.json", "actualizado", 0.5, 3, 36)
            _, avisos = self._simular(d, T0 + 36 * H, T0 + 36 * H, flujo=raro)
            self.assertIn("*Aire &lt;b&gt;&amp;co* (a&amp;b.yml)", avisos[0][1])

    def test_un_flujo_al_dia_nunca_conserva_marcas_de_falla(self):
        sucio = {"nombre": "A", "estado": "ok", "ts": T0, "desde": T0 - H, "desde_aprox": True, "avisos": 2, "avisada": T0 - H, "falla_desde": T0 - H, "umbral_h": 36}
        f, msg = V.seguir_flujos([sucio], [], T0)
        for k in ("desde", "desde_aprox", "avisos", "avisada", "falla_desde", "umbral_h"):
            self.assertNotIn(k, f[0])
        self.assertIsNone(msg)

    def test_las_fuentes_siguen_con_su_calendario_de_12_horas(self):
        f = [{"nombre": "Sismos", "institucion": "OSC", "estado": "error", "ts": T0, "detalle": "x"}]
        f, msg = V.seguir(f, [], T0)
        self.assertIsNone(msg)
        f, msg = V.seguir([{"nombre": "Sismos", "institucion": "OSC", "estado": "error", "ts": T0 + 12 * H, "detalle": "x"}], f, T0 + 12 * H)
        self.assertIn("*Fuentes sin poder leerse*", msg)
        self.assertNotIn("Datos sin actualizar", msg)


class Guardado(unittest.TestCase):
    def _fuente(self, estado, ts):
        return {"nombre": "Sismos", "institucion": "OSC", "estado": estado, "segundos": 1, "ts": ts, "detalle": "x"}

    def _guardar(self, d, fuentes, ahora, flujos, puede=True):
        enviados = []
        ejecutar.guardar_estado_fuentes(d, fuentes, False, ahora, enviados.append, puede, flujos)
        with open(os.path.join(d, "estado_fuentes.json"), encoding="utf-8") as f:
            return json.load(f), enviados

    def test_un_solo_mensaje_junta_la_fuente_caida_y_el_flujo_sin_actualizar(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, "aire.json", actualizado=iso(T0 - 14 * H))
            fl = lambda t: F.revisar(d, t, "o/r", (PRUEBA,))
            guardado, enviados = self._guardar(d, [self._fuente("error", T0 + 10 * H)], T0 + 10 * H, fl(T0 + 10 * H))
            self.assertEqual(enviados, [])
            self.assertEqual(set(guardado), {"generado", "fuentes", "flujos"})
            guardado, enviados = self._guardar(d, [self._fuente("error", T0 + 22 * H)], T0 + 22 * H, fl(T0 + 22 * H))
            self.assertEqual(len(enviados), 1, "un solo mensaje, no uno por cada tipo")
            self.assertIn("*Fuentes sin poder leerse*", enviados[0])
            self.assertIn("*Datos sin actualizar*", enviados[0])
            self.assertEqual((guardado["flujos"][0]["avisos"], guardado["flujos"][0]["desde"]), (1, T0 - 14 * H))
            _, enviados = self._guardar(d, [self._fuente("error", T0 + 23 * H)], T0 + 23 * H, fl(T0 + 23 * H))
            self.assertEqual(enviados, [])

    def test_si_no_se_pudo_revisar_la_frescura_se_conserva_lo_anterior_sin_avisar(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, "aire.json", actualizado=iso(T0))
            antes, _ = self._guardar(d, [self._fuente("ok", T0)], T0, F.revisar(d, T0, "", (PRUEBA,)))
            despues, enviados = self._guardar(d, [self._fuente("ok", T0 + 100 * H)], T0 + 100 * H, None)
            self.assertEqual(despues["flujos"], antes["flujos"])
            self.assertEqual(enviados, [])

    def test_un_fallo_en_el_seguimiento_de_flujos_no_impide_guardar(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, "aire.json", actualizado=iso(T0))
            with mock.patch.object(V, "seguir_flujos", side_effect=RuntimeError("falla")):
                guardado, enviados = self._guardar(d, [self._fuente("ok", T0)], T0, F.revisar(d, T0, "", (PRUEBA,)))
            self.assertEqual(guardado["fuentes"][0]["nombre"], "Sismos")
            self.assertEqual(len(guardado["flujos"]), 1)

    def test_el_estado_viejo_sin_flujos_se_lee_bien(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "estado_fuentes.json"), "w", encoding="utf-8") as f:
                json.dump({"generado": T0 - H, "fuentes": [self._fuente("ok", T0 - H)]}, f)
            publicar(d, "aire.json", actualizado=iso(T0))
            guardado, enviados = self._guardar(d, [self._fuente("ok", T0)], T0, F.revisar(d, T0, "", (PRUEBA,)))
            self.assertEqual((len(guardado["flujos"]), enviados), (1, []))


if __name__ == "__main__":
    unittest.main()
