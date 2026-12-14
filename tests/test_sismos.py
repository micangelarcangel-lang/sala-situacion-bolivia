# -*- coding: utf-8 -*-
"""Pruebas del lector de sismos del Observatorio San Calixto (sismos.py) y del aviso por correo (alerta_sismo.py).

En diciembre de 2026 la tabla de la página cambió de formato (la región perdió el «Prov.» y las coordenadas pasaron de 3 a 2 decimales)
y el lector dejó de reconocer filas: los sismos oficiales quedaron congelados 4 días sin que nadie lo notara. Estas pruebas protegen:
  1. que se lean el formato actual (filas con siete celdas, incluso sin </tr>) y el anterior (texto corrido con «Prov.»);
  2. que una página sin tabla falle con un mensaje claro en vez de guardar nada;
  3. que un sismo ya guardado no se duplique aunque la página lo escriba con menos decimales;
  4. que no se avise por Slack ni por correo un sismo de más de 48 h (tras una caída llegan juntos los de varios días).
Las filas del formato actual reproducen la estructura real de la página (se obtuvo con la «Sonda de sismos» el 14/12/2026)."""
import contextlib
import datetime
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import sismos as S  # noqa: E402
import alerta_sismo as A  # noqa: E402

ENCABEZADO = "<tr class='text-highlight'>" + "".join(
    "<td align='center' style='color:#FFFFFF' bgcolor='#0D2C48'><b> %s</b></td>" % t
    for t in ("Fecha", "Hora local", "Latitud", "Longitud", "Profundidad (Km)", "Magnitud (M)", "Región")) + "</tr>"
FILTRO = ("<tr> <td><img src=\"/images/imagenes/leyenda_sismos.png\" border=\"0\" width=\"400px\"></td> <td> </td> <td><P ALIGN=right> <form method=post> "
          "<select name=\"fechas\">' <option selected=\"selected\" value=\"1s\">Última semana</option> <option value=\"1m\">Último mes</option> </select> "
          "<input type=submit value=\"Mostrar\"> </form></p></td> </tr>")


def fila(f, h, la, lo, pr, mg, reg, n, cierra=True):
    return ("<tr data-href='https://www.osc.org.bo/index.php?option=com_content&view=article&id=50&ID=%d' onmouseover='OnMouseIn (this)' onmouseout='OnMouseOut (this)'> "
            "<td align='center'>%s</td><td align='center'>%s </td><td align='center'>%s </td><td align='center'>%s</td><td align='center'>%s </td>"
            "<td align='center'>%s </td><td align='center'>%s </td>%s" % (n, f, h, la, lo, pr, mg, reg, "</tr>" if cierra else ""))


def pagina(*filas):
    return "<html><head><title>Sismos en Bolivia</title></head><body><table>" + FILTRO + ENCABEZADO + "".join(filas) + "</table><p>Pie de página</p></body></html>"


FILAS = [fila("11/12/2026", "22:20:12", "-20.45", "-67.19", "210.3", "3.4", "Daniel Campos, Potosí", 5589),
         fila("11/12/2026", "10:39:55", "-19.18", "-67.57", "215.2", "4.3", "Ladislao Cabrera, Oruro", 5587, cierra=False),  # la página real no cierra algunas filas
         fila("11/12/2026", "01:09:17", "-21.37", "-67.97", "149.6", "3.2", "Nor Lípez, Potosí", 5586),
         fila("10/12/2026", "19:00:49", "-20.89", "-67.87", "168.9", "3.5", "Nor Lípez, Potosí", 5585)]
PAGINA = pagina(*FILAS)


class Lectura(unittest.TestCase):
    def test_formato_actual_por_filas(self):
        ev = S.leer(PAGINA)
        self.assertEqual(len(ev), 4, "ni el encabezado ni la fila de filtros son sismos; la fila sin </tr> sí cuenta")
        e = ev[0]
        self.assertEqual((e["fecha_local"], e["lat"], e["lon"], e["prof_km"], e["mag"]), ("2026-12-11 22:20:12", -20.45, -67.19, 210.3, 3.4))
        self.assertEqual((e["provincia"], e["departamento"]), ("Daniel Campos", "Potosí"), "la región ya no trae «Prov.»")
        self.assertEqual(e["id"], "20261211T222012_-20.45_-67.19")
        self.assertEqual(e["fuente"], "Observatorio San Calixto")
        self.assertTrue(e["url"].startswith("https://www.osc.org.bo/") and e["url"].endswith("ID=5589"), "cada sismo conserva su enlace de origen")
        self.assertIn("&view=article", e["url"], "el enlace sale tal cual lo escribe la página")
        self.assertFalse(e["probable_sentido"], "210 km de profundidad: poco probable que se sienta")
        self.assertEqual((ev[1]["mag"], ev[1]["departamento"]), (4.3, "Oruro"))
        self.assertEqual([x["fecha_local"] for x in ev], ["2026-12-11 22:20:12", "2026-12-11 10:39:55", "2026-12-11 01:09:17", "2026-12-10 19:00:49"])

    def test_formato_anterior_en_tabla_con_prov(self):
        ev = S.leer(pagina(fila("11/12/2026", "22:20:12", "-20.452", "-67.193", "210.3", "3.4", "Prov. Daniel Campos, Potosí", 1)))
        self.assertEqual(len(ev), 1)
        self.assertEqual((ev[0]["provincia"], ev[0]["departamento"], ev[0]["id"]), ("Daniel Campos", "Potosí", "20261211T222012_-20.452_-67.193"))

    def test_formato_anterior_en_texto_corrido(self):
        t = ("<html><body><div>Sismos de la última semana 11/12/2026 22:20:12 -20.452 -67.193 210.3 3.4 Prov. Daniel Campos, Potosí "
             "11/12/2026 10:39:55 -19.181 -67.571 15.2 4.3 Prov. Ladislao Cabrera, Oruro</div></body></html>")
        ev = S.leer(t)
        self.assertEqual([(e["provincia"], e["departamento"], e["mag"]) for e in ev], [("Daniel Campos", "Potosí", 3.4), ("Ladislao Cabrera", "Oruro", 4.3)])
        self.assertTrue(ev[1]["probable_sentido"], "M 4,3 a 15 km: probablemente sentido")
        self.assertNotIn("url", ev[0], "el formato anterior no traía enlace por sismo")

    def test_pagina_sin_tabla_no_inventa_sismos(self):
        self.assertEqual(S.leer("<html><body>Sitio en mantenimiento</body></html>"), [])
        self.assertEqual(S.leer(pagina()), [], "solo encabezado y filtros")
        self.assertEqual(S.leer(""), [])

    def test_filas_ajenas_o_incompletas_se_descartan_sin_comerse_las_de_datos(self):
        raras = fila("fecha", "hora", "x", "y", "z", "w", "Algo", 9) + "<tr><td>1</td><td>2</td></tr>"
        ev = S.leer(pagina(raras, *FILAS))
        self.assertEqual(len(ev), 4, "una fila corta o con texto no se pega con las de datos que siguen")

    def test_entidades_html_en_la_region(self):
        ev = S.leer(pagina(fila("11/12/2026", "22:20:12", "-20.45", "-67.19", "210.3", "3.4", "Daniel Campos, Potos&iacute;", 1)))
        self.assertEqual(ev[0]["departamento"], "Potosí")

    def test_misma_fila_repetida_se_lee_una_vez(self):
        self.assertEqual(len(S.leer(pagina(FILAS[0], FILAS[0]))), 1)


def _previo():
    return [{"id": "20261211T222012_-20.452_-67.193", "fecha_local": "2026-12-11 22:20:12", "lat": -20.452, "lon": -67.193, "prof_km": 210.3, "mag": 3.3,
             "provincia": "Daniel Campos", "departamento": "Potosí", "fuente": "Observatorio San Calixto", "probable_sentido": False}]


class Fusion(unittest.TestCase):
    def test_no_duplica_un_sismo_guardado_con_otra_precision(self):
        todos, nuevos = S.fusionar(_previo(), S.leer(PAGINA))
        self.assertEqual((len(todos), len(nuevos)), (4, 3))
        ya = [e for e in todos if e["fecha_local"] == "2026-12-11 22:20:12"]
        self.assertEqual(len(ya), 1, "es el mismo sismo, escrito con 2 decimales en vez de 3")
        self.assertEqual((ya[0]["id"], ya[0]["lat"], ya[0]["lon"]), ("20261211T222012_-20.452_-67.193", -20.452, -67.193), "conserva identificador y coordenadas finas")
        self.assertEqual(ya[0]["mag"], 3.4, "toma la magnitud revisada por el Observatorio")
        self.assertTrue(ya[0]["url"].endswith("ID=5589"), "gana el enlace de origen")

    def test_mismo_segundo_pero_lejos_es_otro_sismo(self):
        lejos = [dict(_previo()[0], lat=-18.0, id="otro")]
        _, nuevos = S.fusionar(lejos, S.leer(PAGINA))
        self.assertEqual(len(nuevos), 4)

    def test_leer_dos_veces_lo_mismo_no_agrega_nada(self):
        t1, n1 = S.fusionar([], S.leer(PAGINA))
        t2, n2 = S.fusionar(t1, S.leer(PAGINA))
        self.assertEqual((len(t1), len(n1), len(t2), len(n2)), (4, 4, 4, 0))


class Aviso(unittest.TestCase):
    AHORA = datetime.datetime(2026, 12, 14, 21, 0, 0)  # UTC; en Bolivia son las 17:00

    def test_reciente_usa_la_hora_local_de_bolivia(self):
        self.assertTrue(S.reciente({"fecha_local": "2026-12-14 12:00:00"}, self.AHORA), "las 12:00 locales son las 16:00 UTC: hace 5 h")
        self.assertTrue(S.reciente({"fecha_local": "2026-12-12 17:30:00"}, self.AHORA), "hace 47,5 h")
        self.assertFalse(S.reciente({"fecha_local": "2026-12-12 12:00:00"}, self.AHORA), "hace 53 h")
        self.assertFalse(S.reciente({"fecha_local": "2026-12-09 10:00:00"}, self.AHORA))

    def _actualizar(self, previo, filas, avisar):
        with tempfile.TemporaryDirectory() as d:
            if previo is not None:
                with open(os.path.join(d, "sismos_oficiales.json"), "w", encoding="utf-8") as f:
                    json.dump({"sismos": previo}, f)
            with mock.patch.object(S, "_descargar", return_value=pagina(*filas)):
                r = S.actualizar(d, avisar, ahora=self.AHORA)
            with open(os.path.join(d, "sismos_oficiales.json"), encoding="utf-8") as f:
                return r, json.load(f)["sismos"]

    def test_solo_se_avisa_lo_reciente_que_cumple_el_criterio(self):
        filas = [fila("14/12/2026", "14:00:00", "-16.50", "-68.15", "20.0", "4.5", "Murillo, La Paz", 1),      # reciente, somero, M 4,5 → avisa
                 fila("09/12/2026", "10:00:00", "-17.00", "-66.00", "25.0", "4.6", "Chapare, Cochabamba", 2),  # igual de fuerte pero de hace 5 días → no avisa
                 fila("14/12/2026", "13:00:00", "-19.18", "-67.57", "215.2", "4.3", "Ladislao Cabrera, Oruro", 3),  # profundo → no cumple el criterio
                 fila("14/12/2026", "15:00:00", "-20.00", "-67.00", "10.0", "3.1", "Daniel Campos, Potosí", 4)]    # débil → no cumple
        avisos = []
        r, guardados = self._actualizar(_previo(), filas, avisos.append)
        self.assertEqual(len(avisos), 1)
        self.assertIn("M 4.5", avisos[0])
        self.assertIn("Murillo, La Paz", avisos[0])
        self.assertIn("1 a Slack", r)
        self.assertIn("1 sin aviso por tener más de 48 h", r)
        self.assertEqual(len(guardados), 5, "se guardan todos, también los que no se avisan")

    def test_la_primera_lectura_solo_toma_la_linea_base(self):
        avisos = []
        r, guardados = self._actualizar(None, [fila("14/12/2026", "14:00:00", "-16.50", "-68.15", "20.0", "4.5", "Murillo, La Paz", 1)], avisos.append)
        self.assertEqual(avisos, [])
        self.assertEqual(len(guardados), 1)
        self.assertIn("(línea base)", r)

    def test_si_la_pagina_no_trae_sismos_falla_con_mensaje_claro(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "_descargar", return_value="<html>Mantenimiento</html>"):
            with self.assertRaisesRegex(RuntimeError, "no se leyó ningún sismo"):
                S.actualizar(d, lambda m: None)
            self.assertFalse(os.path.exists(os.path.join(d, "sismos_oficiales.json")), "no se escribe nada si no se leyó nada")


class AlertaPorCorreo(unittest.TestCase):
    def test_no_avisa_sismos_atrasados_pero_los_marca_como_vistos(self):
        bo = S._ahora_utc() - datetime.timedelta(hours=4)  # hora local de Bolivia
        fmt = "%Y-%m-%d %H:%M:%S"

        def sismo(id_, cuando, mag):
            return {"id": id_, "fecha_local": cuando.strftime(fmt), "lat": -20.05, "lon": -67.05, "prof_km": 20.0, "mag": mag,
                    "provincia": "Daniel Campos", "departamento": "Potosí", "fuente": "Observatorio San Calixto"}
        sis = [sismo("reciente", bo - datetime.timedelta(hours=3), 4.5), sismo("atrasado", bo - datetime.timedelta(days=5), 4.6),
               sismo("ya_visto", bo - datetime.timedelta(hours=2), 4.4)]
        muni = {"features": [{"geometry": {"type": "Polygon", "coordinates": [[[-67.0, -20.0], [-67.0, -20.1], [-67.1, -20.1], [-67.0, -20.0]]]},
                              "properties": {"n": "Municipio de prueba", "d": "Potosí"}}]}
        previo = os.getcwd()
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "docs"))
            for nombre, dato in (("sismos_oficiales.json", {"sismos": sis}), ("geo_mun.geojson", muni), ("alerta_sismo_estado.json", ["ya_visto"])):
                with open(os.path.join(d, "docs", nombre), "w", encoding="utf-8") as f:
                    json.dump(dato, f)
            salida = io.StringIO()
            try:
                os.chdir(d)
                with mock.patch.object(sys, "argv", ["alerta_sismo.py"]), mock.patch.dict(os.environ, {"GMAIL_USER": ""}), contextlib.redirect_stdout(salida):
                    A.main()
                with open(os.path.join(d, "docs", "alerta_sismo_estado.json"), encoding="utf-8") as f:
                    estado = json.load(f)
            finally:
                os.chdir(previo)
        texto = salida.getvalue()
        self.assertIn("sismos avisados: 1", texto)
        self.assertIn("sin aviso por tener más de 48 h: 1", texto)
        self.assertEqual(texto.count("ALERTA SÍSMICA"), 1, "un solo aviso: el reciente")
        self.assertIn((bo - datetime.timedelta(hours=3)).strftime(fmt), texto)
        self.assertNotIn((bo - datetime.timedelta(days=5)).strftime(fmt), texto)
        self.assertEqual(sorted(estado), ["atrasado", "reciente", "ya_visto"], "el atrasado se marca como visto para no insistir")


if __name__ == "__main__":
    unittest.main()
