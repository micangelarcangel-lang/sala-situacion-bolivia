# -*- coding: utf-8 -*-
"""Pruebas de la autorreparación (autorreparacion.py y su conexión con ejecutar.guardar_estado_fuentes).

GitHub retrasa o salta las corridas programadas: el 15/12/2026 el aire (cada 30 min) y los derrumbes (cada 3 h) corrían una o dos veces al día. El ciclo
principal corre 3 o 4 veces por hora y relanza lo que se atrasa. Reglas que se prueban:
  1. solo se relanza lo que tiene una fecha confiable y ya pasó de su retraso (o de su límite), y solo si el registro lo permite («auto»);
  2. nunca se duplica: si hay una ejecución en cola o en curso, o si no se pudo consultar, no se lanza;
  3. la espera entre relanzamientos se duplica con cada intento sin éxito (1, 2, 4, 8, 16 h y luego 1 día): un flujo que falla de verdad no se relanza
     cada 15 min; un lanzamiento rechazado también cuenta como intento;
  4. cuando el dato avanza se reinicia la cuenta, pero se recuerda cuántas veces y cuándo se relanzó;
  5. lo hecho queda en la clave «relanzado» y el aviso de Slack lo cuenta; el token jamás aparece en lo que se guarda ni en el registro;
  6. una falla de red o de permisos queda anotada y nunca rompe el ciclo principal;
  7. el repositorio real lo permite: cada flujo automático admite lanzamiento manual sin pedir datos y sala.yml tiene el permiso y el token."""
import datetime
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import autorreparacion as A  # noqa: E402
import ejecutar  # noqa: E402
import frescura as F  # noqa: E402
import vigilancia_fuentes as V  # noqa: E402

H = F.HORA_MS
UTC = datetime.timezone.utc
T0 = int(datetime.datetime(2026, 12, 16, 9, 0, tzinfo=UTC).timestamp() * 1000)   # 05:00 en La Paz
PRUEBA = F.Flujo("Aire de prueba", "aire.yml", "aire.json", "actualizado", 0.5, 3, 36)
MANUAL = F.Flujo("Flujo manual", "lagos.yml", "lagos.json", "generado", 168, 192, 240, False)
TOKEN = "TOKEN-SECRETO-123"


def iso(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def publicar(d, nombre="aire.json", **contenido):
    with open(os.path.join(d, nombre), "w", encoding="utf-8") as f:
        json.dump(contenido, f)


def corrida(estado="completed", resultado="success", ms=T0 - H):
    return {"status": estado, "conclusion": resultado, "updated_at": iso(ms), "html_url": "https://github.com/o/r/actions/runs/1"}


class GitHubFalso:
    """La API de GitHub de mentira: devuelve las corridas que se le den por flujo y responde con el código que se pida; anota cada llamada."""

    def __init__(self, corridas=None, lanzar=204, consulta=200, falla_consulta=None, falla_lanzar=None):
        self.corridas, self.cod_lanzar, self.cod_consulta = corridas or {}, lanzar, consulta
        self.falla_consulta, self.falla_lanzar, self.llamadas = falla_consulta, falla_lanzar, []

    def __call__(self, metodo, url, token, cuerpo=None, timeout=20):
        self.llamadas.append((metodo, url, cuerpo, token))
        flujo = url.split("/workflows/")[1].split("/")[0]
        if metodo == "GET":
            if self.falla_consulta:
                raise self.falla_consulta
            return self.cod_consulta, ({"workflow_runs": self.corridas.get(flujo, [])} if self.cod_consulta == 200 else None)
        if self.falla_lanzar:
            raise self.falla_lanzar
        return self.cod_lanzar, None

    def lanzamientos(self):
        return [c for c in self.llamadas if c[0] == "POST"]


def ciclo(d, previas, t, gh, flujos=(PRUEBA,), ref="main", log=None):
    """Un ciclo del motor: mide la frescura y aplica la autorreparación."""
    return A.aplicar(F.revisar(d, t, "o/r", flujos), previas, t, "o/r", TOKEN, ref, gh, log or (lambda m: None))


class Espera(unittest.TestCase):
    def test_se_duplica_en_cada_intento_y_no_pasa_de_un_dia(self):
        self.assertEqual([A.espera_h(n) for n in range(0, 9)], [0, 1, 2, 4, 8, 16, 24, 24, 24])
        self.assertEqual(A.espera_h(60), 24)


class NoActua(unittest.TestCase):
    def test_un_flujo_al_dia_no_se_toca_ni_se_consulta(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - H))
            gh = GitHubFalso()
            e = ciclo(d, None, T0, gh)
            self.assertEqual(gh.llamadas, [])
            self.assertNotIn("relanzado", e[0])

    def test_un_flujo_fuera_del_registro_automatico_no_se_relanza_aunque_este_atrasado(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, "lagos.json", generado=iso(T0 - 400 * H))
            gh = GitHubFalso()
            e = ciclo(d, None, T0, gh, (MANUAL,))
            self.assertEqual(e[0]["estado"], "error")
            self.assertFalse(e[0]["auto"])
            self.assertEqual(gh.llamadas, [])

    def test_sin_fecha_confiable_no_hay_atraso_que_reparar(self):
        for contenido in (None, {"actualizado": "ayer"}, {"actualizado": iso(T0 + 10 * H)}):
            with tempfile.TemporaryDirectory() as d:
                if contenido is not None:
                    publicar(d, **contenido)
                gh = GitHubFalso()
                e = ciclo(d, None, T0, gh)
                self.assertEqual(e[0]["estado"], "error", contenido)
                self.assertEqual(gh.llamadas, [], contenido)
                self.assertNotIn("relanzado", e[0])


class Relanza(unittest.TestCase):
    def test_un_flujo_con_retraso_se_consulta_y_se_lanza_una_vez(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh, registro = GitHubFalso(), []
            e = ciclo(d, None, T0, gh, log=registro.append)
            self.assertEqual([(c[0], c[1]) for c in gh.llamadas], [
                ("GET", "https://api.github.com/repos/o/r/actions/workflows/aire.yml/runs?per_page=10"),
                ("POST", "https://api.github.com/repos/o/r/actions/workflows/aire.yml/dispatches")])
            self.assertEqual(gh.llamadas[1][2], {"ref": "main"})
            r = e[0]["relanzado"]
            self.assertEqual((r["intentos"], r["total"], r["ultimo_ms"], r["base_ms"], r["estado"]), (1, 1, T0, T0 - 4 * H, "lanzado"))
            self.assertTrue(any("aire.yml" in t for t in registro))

    def test_la_rama_es_la_del_ciclo(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh = GitHubFalso()
            ciclo(d, None, T0, gh, ref="v3-prueba-de-valor")
            self.assertEqual(gh.lanzamientos()[0][2], {"ref": "v3-prueba-de-valor"})

    def test_un_flujo_ya_sin_actualizar_tambien_se_relanza(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 40 * H))
            gh = GitHubFalso()
            e = ciclo(d, None, T0, gh)
            self.assertEqual(e[0]["estado"], "error")
            self.assertEqual(len(gh.lanzamientos()), 1)

    def test_si_ya_hay_una_ejecucion_en_cola_o_en_curso_no_se_duplica(self):
        for estado in ("queued", "in_progress", "waiting", "pending", "requested"):
            with self.subTest(estado=estado), tempfile.TemporaryDirectory() as d:
                publicar(d, actualizado=iso(T0 - 4 * H))
                gh = GitHubFalso({"aire.yml": [corrida(estado, None, T0), corrida()]})
                e = ciclo(d, None, T0, gh)
                self.assertEqual(gh.lanzamientos(), [])
                r = e[0]["relanzado"]
                self.assertEqual(r["estado"], "en_curso")
                self.assertNotIn("intentos", r, "esperar una ejecución en curso no es un intento")
                self.assertEqual(r["ejecucion"]["resultado"], "success", "se anota la última ejecución terminada")

    def test_se_anota_como_termino_la_ultima_ejecucion(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh = GitHubFalso({"aire.yml": [corrida("completed", "failure", T0 - 2 * H), corrida("completed", "success", T0 - 9 * H)]})
            e = ciclo(d, None, T0, gh)
            ej = e[0]["relanzado"]["ejecucion"]
            self.assertEqual((ej["resultado"], ej["ms"], ej["url"]), ("failure", T0 - 2 * H, "https://github.com/o/r/actions/runs/1"))

    def test_sin_ejecuciones_previas_igual_se_lanza(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh = GitHubFalso({"aire.yml": []})
            e = ciclo(d, None, T0, gh)
            self.assertEqual(len(gh.lanzamientos()), 1)
            self.assertNotIn("ejecucion", e[0]["relanzado"])


class EsperaCreciente(unittest.TestCase):
    def test_un_flujo_que_no_mejora_se_relanza_cada_vez_mas_espaciado(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))   # nunca se actualiza
            gh, previas, horas, t = GitHubFalso(), None, [], T0
            while t <= T0 + 100 * H:   # un ciclo cada 15 min, como en producción
                antes = len(gh.lanzamientos())
                previas = ciclo(d, previas, t, gh)
                if len(gh.lanzamientos()) > antes:
                    horas.append((t - T0) / H)
                t += H // 4
            self.assertEqual(horas, [0, 1, 3, 7, 15, 31, 55, 79])
            self.assertEqual(len(gh.llamadas), 16, "entre un intento y otro no se llama a la API")
            self.assertEqual((previas[0]["relanzado"]["intentos"], previas[0]["relanzado"]["total"]), (8, 8))

    def test_un_lanzamiento_rechazado_tambien_espera(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh = GitHubFalso(lanzar=403)
            e = ciclo(d, None, T0, gh)
            r = e[0]["relanzado"]
            self.assertEqual((r["estado"], r["intentos"], r.get("total", 0)), ("error", 1, 0))
            self.assertIn("HTTP 403", r["motivo"])
            antes = len(gh.llamadas)
            e = ciclo(d, e, T0 + H // 4, gh)
            self.assertEqual(len(gh.llamadas), antes, "no se insiste en el ciclo siguiente")
            self.assertEqual(e[0]["relanzado"]["estado"], "espera")

    def test_si_no_se_pudo_consultar_no_se_lanza_a_ciegas_y_se_reintenta_en_el_ciclo_siguiente(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh = GitHubFalso(consulta=500)
            e = ciclo(d, None, T0, gh)
            self.assertEqual(gh.lanzamientos(), [])
            self.assertEqual(e[0]["relanzado"]["estado"], "error")
            self.assertIn("No se pudo consultar GitHub", e[0]["relanzado"]["motivo"])
            self.assertNotIn("intentos", e[0]["relanzado"])
            gh2 = GitHubFalso()   # el ciclo siguiente: GitHub ya responde
            e = ciclo(d, e, T0 + H // 4, gh2)
            self.assertEqual(len(gh2.lanzamientos()), 1)

    def test_una_falla_de_red_queda_anotada_y_no_rompe(self):
        for gh in (GitHubFalso(falla_consulta=urllib.error.URLError("sin red")), GitHubFalso(falla_lanzar=TimeoutError("tiempo agotado")),
                   GitHubFalso(falla_consulta=ValueError("respuesta ilegible"))):
            with self.subTest(falla=gh.falla_consulta or gh.falla_lanzar), tempfile.TemporaryDirectory() as d:
                publicar(d, actualizado=iso(T0 - 4 * H))
                e = ciclo(d, None, T0, gh)
                self.assertEqual(e[0]["relanzado"]["estado"], "error")
                self.assertIn("No se pudo consultar GitHub", e[0]["relanzado"]["motivo"])


class ElDatoAvanza(unittest.TestCase):
    def test_se_reinicia_la_cuenta_pero_se_recuerda_lo_relanzado(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh = GitHubFalso()
            e = ciclo(d, None, T0, gh)
            e = ciclo(d, e, T0 + H, gh)   # segundo intento tras 1 h
            self.assertEqual(e[0]["relanzado"]["intentos"], 2)
            publicar(d, actualizado=iso(T0 + H + 5 * 60 * 1000))   # el flujo corrió y publicó
            antes = len(gh.llamadas)
            e = ciclo(d, e, T0 + H + 15 * 60 * 1000, gh)
            self.assertEqual(len(gh.llamadas), antes)
            self.assertEqual(e[0]["estado"], "ok")
            r = e[0]["relanzado"]
            self.assertEqual((r["intentos"], r["total"], r["ultimo_ms"]), (0, 2, T0 + H))
            for k in ("estado", "motivo", "ejecucion", "base_ms"):
                self.assertNotIn(k, r, "lo pasajero no se queda")

    def test_un_dato_que_avanzo_aunque_sea_anterior_al_lanzamiento_tambien_reinicia_la_serie(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh, e = GitHubFalso(), None
            for h in (0, 1, 3, 7):
                e = ciclo(d, e, T0 + h * H, gh)
            self.assertEqual(e[0]["relanzado"]["intentos"], 4, "la espera siguiente sería de 8 h")
            publicar(d, actualizado=iso(T0 - 30 * 60 * 1000))   # la corrida programada publicó un dato más nuevo, aunque anterior al primer lanzamiento
            e = ciclo(d, e, T0 + 8 * H, gh)
            self.assertEqual(len(gh.lanzamientos()), 5, "serie nueva: se relanza ya, sin esperar las 8 h de la serie anterior")
            self.assertEqual(e[0]["relanzado"]["intentos"], 1)

    def test_una_serie_nueva_empieza_de_cero(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh = GitHubFalso()
            e = ciclo(d, None, T0, gh)
            publicar(d, actualizado=iso(T0 + 10 * 60 * 1000))
            e = ciclo(d, e, T0 + H // 4, gh)
            e = ciclo(d, e, T0 + 5 * H, gh)   # 5 h después vuelve a estar atrasado
            self.assertEqual(len(gh.lanzamientos()), 2, "sin esperar la espera de la serie anterior")
            r = e[0]["relanzado"]
            self.assertEqual((r["intentos"], r["total"], r["base_ms"]), (1, 2, T0 + 10 * 60 * 1000))

    def test_si_deja_de_estar_atrasado_se_limpia_lo_pasajero(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh = GitHubFalso({"aire.yml": [corrida("in_progress", None, T0)]})
            e = ciclo(d, None, T0, gh)
            self.assertEqual(e[0]["relanzado"]["estado"], "en_curso")
            publicar(d, actualizado=iso(T0 + 60 * 1000))
            e = ciclo(d, e, T0 + H // 4, gh)
            self.assertNotIn("relanzado", e[0], "nunca se relanzó: no queda nada que mostrar")


class Seguridad(unittest.TestCase):
    def test_el_token_solo_va_a_la_api_y_nunca_a_lo_guardado_ni_al_registro(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            for gh in (GitHubFalso(), GitHubFalso(lanzar=403), GitHubFalso(consulta=500), GitHubFalso(falla_consulta=OSError("falla " + "x"))):
                registro = []
                e = ciclo(d, None, T0, gh, log=registro.append)
                self.assertNotIn(TOKEN, json.dumps(e))
                self.assertNotIn(TOKEN, "\n".join(registro))
                self.assertTrue(all(c[3] == TOKEN for c in gh.llamadas))
                self.assertTrue(all(TOKEN not in c[1] for c in gh.llamadas), "el token va en el encabezado, no en la dirección")

    def test_http_api_envia_el_token_en_el_encabezado_y_devuelve_el_codigo(self):
        class Resp:
            def __init__(self, estado, cuerpo):
                self.status, self._c = estado, cuerpo

            def read(self):
                return self._c

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        with mock.patch("urllib.request.urlopen", return_value=Resp(204, b"")) as m:
            self.assertEqual(A.http_api("POST", "https://api.github.com/x", TOKEN, {"ref": "main"}), (204, None))
            req = m.call_args[0][0]
            self.assertEqual(req.get_method(), "POST")
            self.assertEqual(req.get_header("Authorization"), "Bearer " + TOKEN)
            self.assertEqual(json.loads(req.data), {"ref": "main"})
            self.assertEqual(req.get_header("Content-type"), "application/json")
            self.assertNotIn(TOKEN, req.full_url)
        with mock.patch("urllib.request.urlopen", return_value=Resp(200, b'{"workflow_runs": []}')):
            self.assertEqual(A.http_api("GET", "https://api.github.com/x", TOKEN), (200, {"workflow_runs": []}))
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.HTTPError("u", 403, "Forbidden", {}, None)):
            self.assertEqual(A.http_api("GET", "https://api.github.com/x", TOKEN), (403, None))

    def test_los_motivos_de_error_dicen_que_pasa(self):
        self.assertIn("permiso", A.motivo_http(403))
        self.assertIn("permiso", A.motivo_http(401))
        self.assertIn("no encuentra", A.motivo_http(404))
        self.assertIn("lanzamiento manual", A.motivo_http(422))
        self.assertIn("HTTP 502", A.motivo_http(502))


class ElAvisoLoCuenta(unittest.TestCase):
    URL = "https://sala.github.io/s/"

    def test_el_aviso_de_slack_cuenta_los_intentos_y_como_termino_la_ultima_ejecucion(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh = GitHubFalso({"aire.yml": [corrida("completed", "failure", T0 - H)]})
            previas, mensajes, t = None, [], T0
            while t <= T0 + 40 * H:
                entradas = ciclo(d, previas, t, gh)
                previas, msg = V.seguir_flujos(entradas, previas, t, True, self.URL)
                if msg:
                    mensajes.append(msg)
                t += H // 4
            self.assertEqual(len(mensajes), 1)
            self.assertIn("se intentó relanzar solo 6 veces sin que el dato avanzara (el último intento, hace 1 h)", mensajes[0], "intentos a las 0, 1, 3, 7, 15 y 31 h; avisa a las 32 h")
            self.assertIn("su última ejecución terminó en «failure»", mensajes[0])

    def test_un_solo_intento_dice_una_vez(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 40 * H))
            e = ciclo(d, None, T0, GitHubFalso())
            _, msg = V.seguir_flujos(e, None, T0, True, self.URL)
            self.assertIn("se intentó relanzar solo 1 vez sin que el dato avanzara", msg)

    def test_sin_relanzamientos_el_aviso_no_cambia(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 40 * H))
            entradas = F.revisar(d, T0, "o/r", (PRUEBA,))
            _, msg = V.seguir_flujos(entradas, None, T0, True, self.URL)
            self.assertIn("*Datos sin actualizar*", msg)
            self.assertNotIn("relanzar", msg)

    def test_un_lanzamiento_rechazado_se_dice_en_el_aviso(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 40 * H))
            e = ciclo(d, None, T0, GitHubFalso(lanzar=403))
            _, msg = V.seguir_flujos(e, None, T0, True, self.URL)
            self.assertIn("no se pudo relanzar: el permiso del ciclo no alcanza (HTTP 403)", msg)


class ConElMotor(unittest.TestCase):
    """guardar_estado_fuentes: el estado se arrastra de un ciclo al siguiente a través del archivo, y relanzar nunca impide guardar."""

    def _guardar(self, d, ahora, reparar):
        enviados = []
        ejecutar.guardar_estado_fuentes(d, [], False, ahora, enviados.append, True, F.revisar(d, ahora, "o/r", (PRUEBA,)), reparar)
        with open(os.path.join(d, "estado_fuentes.json"), encoding="utf-8") as f:
            return json.load(f)["flujos"][0], enviados

    def test_el_estado_pasa_de_un_ciclo_al_siguiente_por_el_archivo(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            gh = GitHubFalso()
            reparar = lambda t: (lambda fl, ant: A.aplicar(fl, ant, t, "o/r", TOKEN, "main", gh))
            f1, _ = self._guardar(d, T0, reparar(T0))
            self.assertEqual(f1["relanzado"]["intentos"], 1)
            f2, _ = self._guardar(d, T0 + H // 4, reparar(T0 + H // 4))
            self.assertEqual((f2["relanzado"]["intentos"], f2["relanzado"]["estado"]), (1, "espera"))
            self.assertEqual(len(gh.lanzamientos()), 1, "el segundo ciclo respeta la espera leída del archivo")

    def test_si_relanzar_falla_igual_se_guarda_y_se_avisa(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 40 * H))
            def rota(fl, ant):
                raise RuntimeError("falla")
            f, enviados = self._guardar(d, T0, rota)
            self.assertEqual(f["estado"], "error")
            self.assertEqual(len(enviados), 1, "ya pasó su límite (40 h > 36 h): el seguimiento y el aviso siguen aunque relanzar falle")
            self.assertIn("*Datos sin actualizar*", enviados[0])

    def test_el_aviso_que_sale_del_motor_ya_cuenta_lo_relanzado(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 40 * H))
            gh = GitHubFalso()
            f, enviados = self._guardar(d, T0, lambda fl, ant: A.aplicar(fl, ant, T0, "o/r", TOKEN, "main", gh))
            self.assertEqual(len(enviados), 1)
            self.assertIn("se intentó relanzar solo 1 vez", enviados[0], "primero se relanza y después se hace el seguimiento, para que el aviso lo cuente")
            self.assertEqual(f["relanzado"]["intentos"], 1)

    def test_sin_reparar_no_se_agrega_nada(self):
        with tempfile.TemporaryDirectory() as d:
            publicar(d, actualizado=iso(T0 - 4 * H))
            f, _ = self._guardar(d, T0, None)
            self.assertNotIn("relanzado", f)

    def test_el_motor_solo_relanza_con_permiso_y_repositorio(self):
        with open(os.path.join(RAIZ, "ejecutar.py"), encoding="utf-8") as fh:
            fuente = fh.read()
        self.assertIn("autorreparacion.aplicar(", fuente)
        self.assertIn('os.environ.get("GITHUB_TOKEN"', fuente)
        self.assertIn("FLUJOS, REPARAR)", fuente, "el ciclo le pasa la reparación a guardar_estado_fuentes")


class Registro(unittest.TestCase):
    """El repositorio real: si alguien quita el lanzamiento manual de un flujo o el permiso del ciclo, la autorreparación dejaría de funcionar en silencio."""
    FLUJOS = os.path.join(RAIZ, ".github", "workflows")

    def _leer(self, nombre):
        with open(os.path.join(self.FLUJOS, nombre), encoding="utf-8") as f:
            return f.read()

    def test_cada_flujo_automatico_admite_lanzamiento_manual_sin_pedir_datos(self):
        import re
        autos = [f for f in F.FLUJOS if f.auto]
        self.assertGreaterEqual(len(autos), 1)
        for f in autos:
            t = self._leer(f.flujo)
            self.assertIn("workflow_dispatch", t, f.flujo)
            self.assertIsNone(re.search(r"required:\s*true", t), f.flujo + " pide un dato obligatorio: el relanzamiento fallaría con HTTP 422")

    def test_el_ciclo_principal_tiene_el_permiso_y_el_token(self):
        import re
        t = self._leer("sala.yml")
        self.assertRegex(t, r"actions:\s*write")
        self.assertRegex(t, r"GITHUB_TOKEN:\s*\$\{\{\s*(github\.token|secrets\.GITHUB_TOKEN)\s*\}\}")
        paso = t[t.index("name: Descargar datos y generar reportes"):]
        paso = paso[:paso.index("run: python ejecutar.py")]
        self.assertIn("GITHUB_TOKEN", paso, "el token debe llegar al paso que ejecuta el motor")
        self.assertIsNotNone(re.search(r"run: python ejecutar\.py", t))

    def test_cada_flujo_tiene_al_menos_tres_intentos_antes_de_avisar(self):
        """El aviso por Slack solo vale si el relanzamiento ya tuvo oportunidad: entre «retraso_h» y «limite_h» deben caber tres intentos con la espera creciente."""
        for f in F.FLUJOS:
            if not f.auto:
                continue
            hasta, t, cuantos = f.limite_h - f.retraso_h, 0.0, 0
            while t <= hasta and cuantos < 50:
                cuantos += 1
                t += A.espera_h(cuantos)
            self.assertGreaterEqual(cuantos, 3, "%s: entre %s h y %s h solo caben %d intentos" % (f.flujo, f.retraso_h, f.limite_h, cuantos))

    def test_el_registro_declara_cuales_se_relanzan(self):
        self.assertTrue(all(isinstance(f.auto, bool) for f in F.FLUJOS))
        nombres = {f.flujo for f in F.FLUJOS if f.auto}
        for esperado in ("aire.yml", "derrumbes.yml"):
            self.assertIn(esperado, nombres)


if __name__ == "__main__":
    unittest.main()
