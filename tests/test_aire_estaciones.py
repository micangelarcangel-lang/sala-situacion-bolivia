"""Pruebas de aire_estaciones.py SIN internet: respuestas simuladas de «Sensor.Community» y «OpenAQ» (nada de esto se publica)."""
import contextlib
import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import aire_estaciones as A  # noqa: E402

AHORA = dt.datetime(2026, 11, 29, 12, 0, 0, tzinfo=dt.timezone.utc)
RECIENTE = "2026-11-29 11:55:00"          # hace 5 min


def hace(horas, minutos=0):
    """Marca de hora de Sensor.Community ('YYYY-MM-DD HH:MM:SS', UTC) de hace tantas horas."""
    return (AHORA - dt.timedelta(hours=horas, minutes=minutos)).strftime("%Y-%m-%d %H:%M:%S")


def lectura(loc, sensor, lat, lon, pm25, pm10="30", ts=RECIENTE, pais="BO", modelo="SDS011", alt="2560.0", valores=None):
    """Una lectura como la devuelve data.sensor.community (P1 = PM10, P2 = PM2,5)."""
    sv = valores if valores is not None else [{"value_type": "P1", "value": str(pm10)}, {"value_type": "P2", "value": str(pm25)}]
    ubic = {"id": loc, "latitude": str(lat), "longitude": str(lon), "altitude": alt}
    if pais is not None:
        ubic["country"] = pais
    return {"id": 1000 + sensor, "timestamp": ts, "location": ubic, "sensor": {"id": sensor, "sensor_type": {"name": modelo}}, "sensordatavalues": sv}


def temperatura(loc, sensor, lat, lon):
    """Sensor de temperatura/humedad en el mismo lugar: no trae partículas y debe ignorarse."""
    return lectura(loc, sensor, lat, lon, 0, valores=[{"value_type": "temperature", "value": "14.2"}, {"value_type": "humidity", "value": "55"}], modelo="BME280")


def ciudad_de_url(url):
    """Ciudad de CIUDADES cuya consulta area=LAT,LON,25 es esta URL."""
    for n, la, lo in A.CIUDADES:
        if url == f"https://data.sensor.community/airrohr/v1/filter/area={la},{lo},25":
            return n
    raise AssertionError(f"URL inesperada: {url}")


def servidor_sc(por_ciudad=None, caen=(), todas=None):
    """descarga_json simulada: por_ciudad = {ciudad: [lecturas]}, `caen` = ciudades que lanzan error, `todas` = lecturas para toda ciudad."""
    llamadas = []

    def descarga(url, cabeceras=None, **kw):
        c = ciudad_de_url(url)
        llamadas.append(c)
        if c in caen:
            raise RuntimeError(f"sin respuesta de {c}")
        return list((por_ciudad or {}).get(c, todas or []))
    descarga.llamadas = llamadas
    return descarga


@contextlib.contextmanager
def entorno(clave=None):
    """Entorno sin pausas y con OPENAQ_API_KEY controlada (None = sin variable)."""
    with mock.patch.object(A, "PAUSA_SC", 0), mock.patch.object(A, "PAUSA_OAQ", 0), mock.patch.dict(os.environ):
        os.environ.pop("OPENAQ_API_KEY", None)
        if clave is not None:
            os.environ["OPENAQ_API_KEY"] = clave
        yield


def guardado(d):
    with open(os.path.join(d, "aire_estaciones.json"), encoding="utf-8") as f:
        return json.load(f)


def por_id(sal):
    return {e["id"]: e for e in sal["estaciones"]}


class Utilidades(unittest.TestCase):
    def test_aqi_pm25_cortes(self):
        casos = [(0, "Dentro de la guía OMS"), (15, "Dentro de la guía OMS"), (15.1, "Moderada"), (35, "Moderada"), (35.1, "Alta"), (55, "Alta"),
                 (55.1, "Muy alta"), (150, "Muy alta"), (150.1, "Peligrosa"), (999, "Peligrosa"), ("22,5", None), (None, None), (-1, None), (float("nan"), None)]
        for v, esperado in casos:
            self.assertEqual(A.aqi_pm25(v), esperado, v)
        self.assertEqual(A.aqi_pm25("40"), "Alta")

    def test_ciudad_mas_cercana(self):
        self.assertEqual(A.ciudad_mas_cercana(-17.39, -66.16), "Cochabamba")
        self.assertEqual(A.ciudad_mas_cercana(-17.405, -66.285), "Quillacollo")       # más cerca de Quillacollo que de Cochabamba
        self.assertEqual(A.ciudad_mas_cercana(-16.51, -68.19), "El Alto")
        self.assertEqual(A.ciudad_mas_cercana(-18.40, -66.00), None)                  # lejos de cualquier ciudad de la lista (> 35 km)

    def test_mediana_numero_y_hora(self):
        self.assertEqual(A.mediana([5, 1, 3]), 3)
        self.assertEqual(A.mediana([20, 30]), 25)
        self.assertIsNone(A.mediana([]))
        self.assertIsNone(A.a_numero("abc")); self.assertIsNone(A.a_numero("NaN")); self.assertIsNone(A.a_numero(True)); self.assertEqual(A.a_numero("12.3"), 12.3)
        self.assertEqual(A.parsea_utc("2026-11-29 11:55:00"), dt.datetime(2026, 11, 29, 11, 55, tzinfo=dt.timezone.utc))
        self.assertEqual(A.parsea_utc("2026-11-29T11:55:00Z"), dt.datetime(2026, 11, 29, 11, 55, tzinfo=dt.timezone.utc))
        self.assertIsNone(A.parsea_utc("ayer")); self.assertIsNone(A.parsea_utc(None))


class SensorCommunity(unittest.TestCase):
    def test_sensores_duplicados_en_un_lugar_dan_la_mediana(self):
        datos = [lectura(100, 501, -17.3930, -66.1570, 20, 40, ts="2026-11-29 11:50:00"),
                 lectura(100, 502, -17.3930, -66.1570, 30, 60, ts="2026-11-29 11:58:00", modelo="PMS5003"),
                 lectura(100, 501, -17.3930, -66.1570, 99, 99, ts="2026-11-29 11:00:00"),      # misma lectura de hace rato del sensor 501: manda la más reciente
                 temperatura(100, 503, -17.3930, -66.1570)]
        est = A.estaciones_sc(datos, AHORA)
        self.assertEqual(len(est), 1)
        e = est[0]
        self.assertEqual(e["id"], "sc:100"); self.assertEqual(e["fuente"], "Sensor.Community")
        self.assertEqual(e["pm25"], 25.0); self.assertEqual(e["pm10"], 50.0)
        self.assertEqual(e["hora"], "2026-11-29T11:58:00Z"); self.assertEqual(e["ciudad"], "Cochabamba")
        self.assertEqual(e["tipo"], "sensor ciudadano de bajo costo (sin calibrar)")
        self.assertEqual(e["alt"], 2560.0); self.assertEqual(e["lat"], -17.393); self.assertIn("PMS5003", e["nombre"]); self.assertIn("SDS011", e["nombre"])

    def test_lugar_solo_con_temperatura_no_es_estacion(self):
        self.assertEqual(A.estaciones_sc([temperatura(7, 1, -17.39, -66.16)], AHORA), [])

    def test_descarta_valores_absurdos_y_lecturas_viejas(self):
        datos = [lectura(1, 11, -17.39, -66.16, 18),                                               # válida
                 lectura(2, 12, -17.39, -66.16, 1500),                                             # PM2,5 > 1000
                 lectura(3, 13, -17.39, -66.16, "abc"),                                            # no numérico
                 lectura(4, 14, -17.39, -66.16, -5),                                               # negativo
                 lectura(5, 15, -17.39, -66.16, 10, pm10="NaN"),                                   # NaN
                 lectura(6, 16, -17.39, -66.16, 10, ts=hace(3, 1)),                                # 3 h 1 min: vieja
                 lectura(7, 17, -17.39, -66.16, 11, ts=hace(2, 59)),                               # 2 h 59 min: se acepta
                 lectura(8, 18, -17.39, -66.16, 10, ts="no es una fecha"),                         # hora ilegible
                 lectura(9, 19, -17.39, -66.16, 10, ts=hace(-5)),                                  # hora adelantada 5 h
                 lectura(10, 20, "x", "y", 10),                                                    # coordenadas ilegibles
                 {"location": {"id": 11}}, "basura", None]                                         # registros mal formados
        ids = sorted(e["id"] for e in A.estaciones_sc(datos, AHORA))
        self.assertEqual(ids, ["sc:1", "sc:7"])

    def test_pais_distinto_de_bo(self):
        datos = [lectura(1, 1, -17.39, -66.16, 10, pais="BO"),
                 lectura(2, 2, -17.39, -66.16, 10, pais="PE"),                                    # país distinto, aunque las coordenadas caigan en Bolivia
                 lectura(3, 3, -17.39, -66.16, 10, pais="bo"),                                    # minúsculas: es BO
                 lectura(4, 4, -17.39, -66.16, 10, pais=None),                                    # sin país, dentro del rectángulo: se acepta
                 lectura(5, 5, -12.05, -77.04, 10, pais=None),                                    # sin país, Lima: fuera del rectángulo
                 lectura(6, 6, -34.60, -58.38, 10, pais=None),                                    # sin país, Buenos Aires
                 lectura(7, 7, -17.39, -66.16, 10, pais="")]                                      # país vacío = sin país
        ids = sorted(e["id"] for e in A.estaciones_sc(datos, AHORA))
        self.assertEqual(ids, ["sc:1", "sc:3", "sc:4", "sc:7"])

    def test_asigna_la_ciudad_mas_cercana_o_ninguna(self):
        datos = [lectura(1, 1, -17.393, -66.157, 10),          # Cochabamba
                 lectura(2, 2, -17.405, -66.285, 10),          # Quillacollo
                 lectura(3, 3, -17.80, -63.20, 10),            # Santa Cruz de la Sierra
                 lectura(4, 4, -18.40, -66.00, 10)]            # rural, a más de 35 km de toda ciudad: queda sin ciudad pero se conserva
        c = {e["id"]: e["ciudad"] for e in A.estaciones_sc(datos, AHORA)}
        self.assertEqual(c, {"sc:1": "Cochabamba", "sc:2": "Quillacollo", "sc:3": "Santa Cruz de la Sierra", "sc:4": None})

    def test_consulta_las_14_ciudades_con_la_url_indicada_y_no_duplica(self):
        misma = lectura(100, 501, -16.505, -68.17, 22)                              # sensor entre La Paz y El Alto: lo devuelven las dos consultas
        srv = servidor_sc(por_ciudad={"La Paz": [misma], "El Alto": [misma], "Cochabamba": [lectura(200, 601, -17.39, -66.16, 40)]})
        with entorno(), mock.patch.object(A, "descarga_json", srv):
            est, error, _ = A.lee_sensor_community(AHORA)
        self.assertEqual(srv.llamadas, [c[0] for c in A.CIUDADES])
        self.assertEqual(len(A.CIUDADES), 14)
        self.assertEqual(sorted(e["id"] for e in est), ["sc:100", "sc:200"])
        self.assertEqual(error, "")

    def test_respuesta_que_no_es_lista_cuenta_como_fallo_de_esa_ciudad(self):
        def descarga(url, cabeceras=None, **kw):
            return {"error": "mantenimiento"} if ciudad_de_url(url) == "Oruro" else []
        with entorno(), mock.patch.object(A, "descarga_json", descarga):
            est, error, _ = A.lee_sensor_community(AHORA)
        self.assertEqual(est, []); self.assertIn("Oruro", error); self.assertIn("1 de 14", error)

    def test_si_ninguna_ciudad_responde_es_fallo_total(self):
        with entorno(), mock.patch.object(A, "descarga_json", servidor_sc(caen=[c[0] for c in A.CIUDADES])):
            with self.assertRaises(RuntimeError):
                A.lee_sensor_community(AHORA)


class OpenAQ(unittest.TestCase):
    UBICACIONES = {"results": [
        {"id": 11, "name": "Estación El Alto Ceja", "coordinates": {"latitude": -16.512, "longitude": -68.195}, "datetimeLast": {"utc": "2026-11-29T11:30:00Z"},
         "sensors": [{"id": 111, "parameter": {"name": "pm25"}}, {"id": 112, "parameter": {"name": "pm10"}}, {"id": 113, "parameter": {"name": "temperature"}}]},
        {"id": 12, "name": "Estación Cochabamba Centro", "coordinates": {"latitude": -17.39, "longitude": -66.16}, "datetimeLast": None,
         "sensors": [{"id": 121, "parameter": {"name": "pm25"}}]},
        {"id": 13, "name": "Solo gases", "coordinates": {"latitude": -17.0, "longitude": -66.0}, "sensors": [{"id": 131, "parameter": {"name": "no2"}}]},
        {"id": 14, "name": "Estación parada", "coordinates": {"latitude": -17.8, "longitude": -63.2}, "datetimeLast": {"utc": "2026-11-20T00:00:00Z"},
         "sensors": [{"id": 141, "parameter": {"name": "pm25"}}]},
        {"id": 15, "name": "Sin coordenadas", "coordinates": None, "sensors": [{"id": 151, "parameter": {"name": "pm25"}}]},
    ]}
    ULTIMOS = {
        11: {"results": [{"datetime": {"utc": "2026-11-29T11:30:00Z"}, "value": 33.46, "sensorsId": 111},
                         {"datetime": {"utc": "2026-11-29T11:30:00Z"}, "value": 61.0, "sensorsId": 112},
                         {"datetime": {"utc": "2026-11-29T11:30:00Z"}, "value": 14.0, "sensorsId": 113}]},       # temperatura: se ignora
        12: {"results": [{"datetime": {"utc": "2026-11-29T05:00:00Z"}, "value": 25.0, "sensorsId": 121}]},       # de hace 7 h: se descarta
    }

    def servidor(self, capturas):
        def descarga(url, cabeceras=None, **kw):
            capturas.append((url, dict(cabeceras or {})))
            if url == A.URL_OAQ_UBICACIONES:
                return self.UBICACIONES
            i = int(url.split("/locations/")[1].split("/")[0])
            return self.ULTIMOS[i]
        return descarga

    def test_sin_clave_no_se_consulta(self):
        llamadas = []
        with tempfile.TemporaryDirectory() as d, entorno(), mock.patch.object(A, "descarga_json", servidor_sc(todas=[])) as _:
            with mock.patch.object(A, "lee_openaq", side_effect=lambda *a, **k: llamadas.append(1)):
                sal = A.actualiza(d, ahora=AHORA)
            self.assertEqual(sal["fuentes"]["openaq"], {"estado": "sin_clave", "n": 0, "error": ""})
            self.assertEqual(llamadas, [])
            self.assertEqual(guardado(d)["fuentes"]["openaq"]["estado"], "sin_clave")

    def test_clave_vacia_equivale_a_sin_clave(self):
        with tempfile.TemporaryDirectory() as d, entorno(clave="  "), mock.patch.object(A, "descarga_json", servidor_sc(todas=[])):
            self.assertEqual(A.actualiza(d, ahora=AHORA)["fuentes"]["openaq"]["estado"], "sin_clave")

    def test_con_clave_lee_pm_relaciona_sensores_y_descarta_lo_viejo(self):
        capturas = []
        with entorno(), mock.patch.object(A, "descarga_json", self.servidor(capturas)):
            est, error, _ = A.lee_openaq("CLAVE-DE-PRUEBA", AHORA)
        self.assertEqual(error, "")
        self.assertEqual(len(est), 1)                                    # 12: lectura de 7 h; 13: sin PM; 14: última lectura vieja; 15: sin coordenadas
        e = est[0]
        self.assertEqual((e["id"], e["fuente"], e["nombre"], e["ciudad"]), ("oaq:11", "OpenAQ", "Estación El Alto Ceja", "El Alto"))
        self.assertEqual((e["pm25"], e["pm10"]), (33.5, 61.0))
        self.assertEqual(e["hora"], "2026-11-29T11:30:00Z"); self.assertEqual(e["tipo"], "estación (OpenAQ)"); self.assertIsNone(e["alt"])
        self.assertTrue(all(c[1].get("X-API-Key") == "CLAVE-DE-PRUEBA" for c in capturas))
        urls = [c[0] for c in capturas]
        self.assertEqual(urls[0], "https://api.openaq.org/v3/locations?iso=BO&limit=1000")
        self.assertEqual(urls[1:], ["https://api.openaq.org/v3/locations/11/latest", "https://api.openaq.org/v3/locations/12/latest"])

    def test_maximo_120_ubicaciones(self):
        muchas = {"results": [{"id": i, "name": f"E{i}", "coordinates": {"latitude": -17.39, "longitude": -66.16}, "sensors": [{"id": i * 10, "parameter": {"name": "pm25"}}]}
                              for i in range(1, 201)]}
        pedidas = []

        def descarga(url, cabeceras=None, **kw):
            if url == A.URL_OAQ_UBICACIONES:
                return muchas
            pedidas.append(url)
            return {"results": []}
        with entorno(), mock.patch.object(A, "descarga_json", descarga):
            est, error, _ = A.lee_openaq("k", AHORA)
        self.assertEqual(len(pedidas), 120); self.assertEqual(est, [])

    def test_error_en_la_lista_de_ubicaciones_es_fallo_total(self):
        def descarga(url, cabeceras=None, **kw):
            raise RuntimeError("api.openaq.org/v3/locations: HTTP 401")
        with entorno(), mock.patch.object(A, "descarga_json", descarga):
            with self.assertRaises(RuntimeError):
                A.lee_openaq("mala", AHORA)

    def test_error_en_una_ubicacion_conserva_la_guardada(self):
        def descarga(url, cabeceras=None, **kw):
            if url == A.URL_OAQ_UBICACIONES:
                return self.UBICACIONES
            if "/locations/12/" in url:
                raise RuntimeError("HTTP 429")
            return self.ULTIMOS[11]
        previa = {"id": "oaq:12", "fuente": "OpenAQ", "nombre": "Estación Cochabamba Centro", "ciudad": "Cochabamba", "lat": -17.39, "lon": -66.16, "alt": None,
                  "pm25": 41.0, "pm10": None, "hora": "2026-11-29T10:00:00Z", "tipo": "estación (OpenAQ)"}
        with tempfile.TemporaryDirectory() as d, entorno(clave="k"), mock.patch.object(A, "descarga_json", descarga):
            sal0 = {"actualizado": "2026-11-29T10:12:00Z", "fuentes": {}, "estaciones": [previa], "aviso": A.AVISO}
            with open(os.path.join(d, "aire_estaciones.json"), "w", encoding="utf-8") as f:
                f.write(A.serializa(sal0))
            sal = A.actualiza(d, ahora=AHORA)
        self.assertEqual(sorted(por_id(sal)), ["oaq:11", "oaq:12"])
        self.assertEqual(sal["fuentes"]["openaq"]["estado"], "ok")
        self.assertIn("1 de 2 ubicaciones", sal["fuentes"]["openaq"]["error"]); self.assertIn("se conservan 1", sal["fuentes"]["openaq"]["error"])


class Actualiza(unittest.TestCase):
    def test_salida_con_el_formato_acordado(self):
        srv = servidor_sc(por_ciudad={"Cochabamba": [lectura(200, 601, -17.39312345, -66.15678901, 40.04, pm10="55.55")],
                                      "Sucre": [lectura(300, 701, -19.04, -65.26, 8)],
                                      "Quillacollo": [lectura(250, 651, -17.40, -66.28, 12), lectura(251, 652, -17.41, -66.29, 14)]})
        with tempfile.TemporaryDirectory() as d, entorno(), mock.patch.object(A, "descarga_json", srv):
            sal = A.actualiza(d, ahora=AHORA)
            j = guardado(d)
            self.assertEqual(j, sal)
            self.assertFalse(os.path.exists(os.path.join(d, "aire_estaciones.json.tmp")))
        self.assertEqual(list(j), ["actualizado", "fuentes", "estaciones", "aviso"])
        self.assertEqual(j["actualizado"], "2026-11-29T12:00:00Z")
        self.assertEqual(j["fuentes"]["sensor_community"], {"estado": "ok", "n": 4, "error": ""})
        self.assertEqual(j["fuentes"]["openaq"], {"estado": "sin_clave", "n": 0, "error": ""})
        self.assertIn("no un promedio de la ciudad", j["aviso"]); self.assertIn("sobrestimar con humedad alta", j["aviso"])
        # ordenadas por ciudad y luego por id
        self.assertEqual([(e["ciudad"], e["id"]) for e in j["estaciones"]],
                         [("Cochabamba", "sc:200"), ("Quillacollo", "sc:250"), ("Quillacollo", "sc:251"), ("Sucre", "sc:300")])
        e = j["estaciones"][0]
        self.assertEqual(list(e), ["id", "fuente", "nombre", "ciudad", "lat", "lon", "alt", "pm25", "pm10", "hora", "tipo"])
        self.assertEqual((e["lat"], e["lon"], e["pm25"], e["pm10"]), (-17.39312, -66.15679, 40.0, 55.5))   # 5 y 1 decimales

    def test_sin_datos(self):
        with tempfile.TemporaryDirectory() as d, entorno(), mock.patch.object(A, "descarga_json", servidor_sc(todas=[])):
            sal = A.actualiza(d, ahora=AHORA)
        self.assertEqual(sal["fuentes"]["sensor_community"], {"estado": "sin_datos", "n": 0, "error": ""}); self.assertEqual(sal["estaciones"], [])

    def test_fallo_de_una_fuente_conserva_lo_guardado_si_tiene_6_h_o_menos(self):
        def previa(i, hora, fuente="Sensor.Community", ciudad="Cochabamba"):
            return {"id": i, "fuente": fuente, "nombre": i, "ciudad": ciudad, "lat": -17.39, "lon": -66.16, "alt": None, "pm25": 30.0, "pm10": 50.0, "hora": hora, "tipo": "x"}
        viejas = [previa("sc:reciente", "2026-11-29T09:00:00Z"),            # 3 h: se conserva
                  previa("sc:limite", "2026-11-29T06:00:00Z"),              # 6 h justas: se conserva
                  previa("sc:vieja", "2026-11-29T05:59:00Z"),               # 6 h 1 min: se pierde
                  previa("oaq:otra", "2026-11-29T09:00:00Z", fuente="OpenAQ")]
        caido = servidor_sc(caen=[c[0] for c in A.CIUDADES])
        with tempfile.TemporaryDirectory() as d, entorno(), mock.patch.object(A, "descarga_json", caido):
            with open(os.path.join(d, "aire_estaciones.json"), "w", encoding="utf-8") as f:
                f.write(A.serializa({"actualizado": "2026-11-29T09:12:00Z", "fuentes": {}, "estaciones": viejas, "aviso": A.AVISO}))
            sal = A.actualiza(d, ahora=AHORA)
        f = sal["fuentes"]["sensor_community"]
        self.assertEqual(f["estado"], "error"); self.assertEqual(f["n"], 2); self.assertIn("se conservan 2", f["error"]); self.assertIn("sin respuesta", f["error"])
        self.assertEqual(sorted(por_id(sal)), ["sc:limite", "sc:reciente"])          # la de OpenAQ no se conserva: no hay clave (la fuente no se consultó)
        self.assertEqual(sal["fuentes"]["openaq"]["estado"], "sin_clave")

    def test_una_fuente_cae_y_la_otra_sigue(self):
        previa_sc = {"id": "sc:9", "fuente": "Sensor.Community", "nombre": "x", "ciudad": "Oruro", "lat": -17.97, "lon": -67.11, "alt": None, "pm25": 9.0, "pm10": 20.0,
                     "hora": "2026-11-29T10:30:00Z", "tipo": "x"}
        ubic = OpenAQ.UBICACIONES
        ult = OpenAQ.ULTIMOS

        def descarga(url, cabeceras=None, **kw):
            if url.startswith("https://data.sensor.community"):
                raise RuntimeError("Sensor.Community caído")
            return ubic if url == A.URL_OAQ_UBICACIONES else ult[int(url.split("/locations/")[1].split("/")[0])]
        with tempfile.TemporaryDirectory() as d, entorno(clave="k"), mock.patch.object(A, "descarga_json", descarga):
            with open(os.path.join(d, "aire_estaciones.json"), "w", encoding="utf-8") as f:
                f.write(A.serializa({"actualizado": "x", "fuentes": {}, "estaciones": [previa_sc], "aviso": A.AVISO}))
            sal = A.actualiza(d, ahora=AHORA)
        self.assertEqual(sal["fuentes"]["sensor_community"]["estado"], "error")
        self.assertEqual(sal["fuentes"]["openaq"]["estado"], "ok")
        self.assertEqual(sorted(por_id(sal)), ["oaq:11", "sc:9"])

    def test_ciudad_que_falla_conserva_solo_sus_estaciones_guardadas(self):
        previas = [{"id": "sc:A", "fuente": "Sensor.Community", "nombre": "a", "ciudad": "Oruro", "lat": -17.97, "lon": -67.11, "alt": None, "pm25": 9.0, "pm10": None, "hora": "2026-11-29T10:30:00Z", "tipo": "x"},
                   {"id": "sc:B", "fuente": "Sensor.Community", "nombre": "b", "ciudad": "Sucre", "lat": -19.04, "lon": -65.26, "alt": None, "pm25": 7.0, "pm10": None, "hora": "2026-11-29T10:30:00Z", "tipo": "x"}]
        srv = servidor_sc(por_ciudad={"Sucre": [lectura(300, 701, -19.04, -65.26, 8)]}, caen=["Oruro"])
        with tempfile.TemporaryDirectory() as d, entorno(), mock.patch.object(A, "descarga_json", srv):
            with open(os.path.join(d, "aire_estaciones.json"), "w", encoding="utf-8") as f:
                f.write(A.serializa({"actualizado": "x", "fuentes": {}, "estaciones": previas, "aviso": A.AVISO}))
            sal = A.actualiza(d, ahora=AHORA)
        f = sal["fuentes"]["sensor_community"]
        self.assertEqual(f["estado"], "ok"); self.assertIn("Oruro", f["error"])
        self.assertEqual(sorted(por_id(sal)), ["sc:300", "sc:A"])             # sc:A (Oruro, falló) se conserva; sc:B (Sucre, respondió) se reemplaza por lo nuevo

    def test_archivo_guardado_danado_no_rompe(self):
        with tempfile.TemporaryDirectory() as d, entorno(), mock.patch.object(A, "descarga_json", servidor_sc(caen=[c[0] for c in A.CIUDADES])):
            with open(os.path.join(d, "aire_estaciones.json"), "w", encoding="utf-8") as f:
                f.write("{esto no es json")
            sal = A.actualiza(d, ahora=AHORA)
        self.assertEqual(sal["fuentes"]["sensor_community"]["estado"], "error"); self.assertEqual(sal["estaciones"], [])

    def test_serializa_ida_y_vuelta(self):
        vacio = {"actualizado": None, "fuentes": {"a": {"estado": "sin_datos", "n": 0, "error": ""}}, "estaciones": [], "aviso": "ñandú · acentos"}
        self.assertEqual(json.loads(A.serializa(vacio)), vacio)
        lleno = dict(vacio, estaciones=[{"id": "sc:1", "nombre": "Potosí", "pm25": 1.5}, {"id": "sc:2", "nombre": "Cobija", "pm25": None}])
        self.assertEqual(json.loads(A.serializa(lleno)), lleno)


class Principal(unittest.TestCase):
    def ejecuta(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as salida:
            codigo = A.main(*args)
        return codigo, salida.getvalue()

    def test_main_con_todo_caido_no_lanza_y_devuelve_0(self):
        def cae(*a, **k):
            raise RuntimeError("sin internet")
        with tempfile.TemporaryDirectory() as d, entorno(clave="k"), mock.patch.object(A, "descarga_json", cae):
            codigo, texto = self.ejecuta([d])
            j = guardado(d)
        self.assertEqual(codigo, 0)
        self.assertEqual(j["fuentes"]["sensor_community"]["estado"], "error"); self.assertEqual(j["fuentes"]["openaq"]["estado"], "error")
        self.assertIn("sensor_community: error", texto)

    def test_main_con_error_inesperado_no_lanza(self):
        with mock.patch.object(A, "actualiza", side_effect=ValueError("fallo raro")):
            codigo, texto = self.ejecuta(["docs"])
        self.assertEqual(codigo, 0); self.assertIn("fallo raro", texto)

    def test_main_con_carpeta_imposible_no_lanza(self):
        with tempfile.TemporaryDirectory() as d, entorno(), mock.patch.object(A, "descarga_json", servidor_sc(todas=[])):
            archivo = os.path.join(d, "es_un_archivo")
            open(archivo, "w").close()
            codigo, texto = self.ejecuta([os.path.join(archivo, "docs")])         # no se puede crear una carpeta dentro de un archivo
        self.assertEqual(codigo, 0); self.assertIn("error inesperado", texto)

    def test_main_normal_escribe_el_archivo(self):
        ts = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")       # main usa el reloj real
        with tempfile.TemporaryDirectory() as d, entorno(), mock.patch.object(A, "descarga_json", servidor_sc(todas=[lectura(1, 1, -17.39, -66.16, 20, ts=ts)])):
            # con todas las ciudades devolviendo la misma lectura (mismo sensor) debe quedar UNA estación
            codigo, texto = self.ejecuta([d])
            j = guardado(d)
        self.assertEqual(codigo, 0); self.assertEqual(len(j["estaciones"]), 1); self.assertIn("total: 1 estaciones", texto)


class Descarga(unittest.TestCase):
    class Resp:
        def __init__(self, cuerpo):
            self.cuerpo = cuerpo

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n=-1):
            return self.cuerpo

    def error(self, codigo, cabeceras=None):
        return urllib.error.HTTPError("https://x", codigo, "x", cabeceras or {}, None)

    def test_reintenta_fallos_de_red_y_5xx_y_devuelve_json(self):
        respuestas = [urllib.error.URLError("sin ruta"), self.error(503), self.Resp(b'[{"a": 1}]')]
        usadas = []

        def abre(rq, t):
            usadas.append((rq.full_url, rq.get_header("User-agent"), rq.get_header("X-api-key"), t))
            r = respuestas[len(usadas) - 1]
            if isinstance(r, Exception):
                raise r
            return r
        with mock.patch.object(A.time, "sleep"):
            r = A.descarga_json("https://data.sensor.community/airrohr/v1/filter/area=-17.39,-66.16,25", {"X-API-Key": "k"}, abre=abre)
        self.assertEqual(r, [{"a": 1}]); self.assertEqual(len(usadas), 3)
        self.assertTrue(all(u[1].startswith("sala-situacion-bolivia") and u[2] == "k" and u[3] == 40 for u in usadas))

    def test_no_reintenta_un_403_y_el_error_no_filtra_la_clave(self):
        usadas = []

        def abre(rq, t):
            usadas.append(1)
            raise self.error(403)
        with mock.patch.object(A.time, "sleep"), self.assertRaises(RuntimeError) as cm:
            A.descarga_json("https://api.openaq.org/v3/locations?iso=BO&limit=1000", {"X-API-Key": "SECRETA"}, abre=abre)
        self.assertEqual(len(usadas), 1); self.assertIn("HTTP 403", str(cm.exception)); self.assertNotIn("SECRETA", str(cm.exception))

    def test_agota_los_reintentos(self):
        usadas = []

        def abre(rq, t):
            usadas.append(1)
            raise TimeoutError("tiempo agotado")
        with mock.patch.object(A.time, "sleep"), self.assertRaises(RuntimeError) as cm:
            A.descarga_json("https://x.org/a", abre=abre)
        self.assertEqual(len(usadas), 3); self.assertIn("TimeoutError", str(cm.exception))

    def test_json_truncado_se_reintenta(self):
        respuestas = [self.Resp(b'[{"a":'), self.Resp(b"[]")]
        with mock.patch.object(A.time, "sleep"):
            self.assertEqual(A.descarga_json("https://x.org/a", abre=lambda rq, t: respuestas.pop(0)), [])


if __name__ == "__main__":
    unittest.main()
