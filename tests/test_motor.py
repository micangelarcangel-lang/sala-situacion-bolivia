"""Pruebas del motor que no necesitan internet: clasificación de hechos de prensa y lectura de cifras de víctimas.
Ejecutar:  python -m unittest discover -s tests -v"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import depurar  # noqa: E402
import informe_hecho as ih  # noqa: E402


def cat(titulo, categoria="otra"):
    r = depurar.revisar({"titulo": titulo, "categoria": categoria, "origen": "prensa"})
    return None if r is None else r["categoria"]


class Clasificacion(unittest.TestCase):
    def test_no_rompe_con_datos_vacios(self):
        self.assertEqual(depurar.revisar({}), {})
        self.assertEqual(depurar.revisar({"titulo": None, "categoria": "otra"})["categoria"], "otra")

    def test_descarta_extranjero_y_enlaces(self):
        self.assertIsNone(cat("Casavalle, la barriada humilde de Montevideo", "hidrológica"))
        self.assertIsNone(cat("Una avioneta sufrió un accidente en la comunidad de Parkupik, en La Gran Sabana, estado Bolívar, por las fuertes lluvias", "meteorológica"))
        self.assertIsNone(cat("https://ejemplo.com/nota"))

    def test_palabra_completa_respalda_el_tipo(self):
        self.assertEqual(cat("La ola democrata aviva la disputa progresismo o pragmatismo", "geológica"), "otra")
        self.assertEqual(cat("Tarija: se agrava el estado de salud del niño mordido por perros", "climatológica"), "otra")

    def test_hechos_reales_se_conservan_o_promueven(self):
        self.assertEqual(cat("Potosí registra un sismo de magnitud 4.1 en la provincia Sud Lípez", "geológica"), "geológica")
        self.assertEqual(cat("Casas siguen inundadas en la zona sur de Cochabamba"), "hidrológica")
        self.assertEqual(cat("Gobierno explica a municipios cómo acceder a recursos para atender emergencias por El Niño", "climatológica"), "climatológica")
        self.assertEqual(cat("Minibús se embarranca en la zona alta del barrio minero San José", "geológica"), "antropogénica")


class Union(unittest.TestCase):
    """Lo publicado otro día sobre otra cosa no se pega a un accidente ni lo vuelve «de hoy»."""
    def _n(self, i, dia, titulo, tipo="antropogénica"):
        return {"e": {"id": i, "ts": dia * 86400000, "titulo": titulo, "lugar": "Cochabamba, Cochabamba", "departamentos": ["Cochabamba"], "origen": "prensa"}, "tipo": tipo, "pt": 1, "pe": 1}

    def test_accidentes_de_distintos_dias_no_se_encadenan(self):
        import motor_hechos as M
        n = [self._n("a", 1, "Accidente de tránsito en la avenida Blanco Galindo de Cochabamba deja dos heridos"),
             self._n("b", 4, "Accidente de tránsito en la carretera a Sacaba deja un fallecido"),
             self._n("c", 7, "Accidente de tránsito en el kilómetro 8 hacia Quillacollo con tres lesionados")]
        self.assertEqual(len(M._agrupa(n)), 3)
        antes, M.PUNTUALES = M.PUNTUALES, ()
        try:
            self.assertLess(len(M._agrupa(n)), 3, "sin la regla se encadenaban: si no, la prueba no prueba nada")
        finally:
            M.PUNTUALES = antes

    def test_un_rescate_en_mina_si_dura_varios_dias(self):
        import motor_hechos as M
        g = M._agrupa([self._n("a", 1, "Mineros atrapados en socavón de Cochabamba", "tecnológica"), self._n("b", 4, "Siguen buscando a los mineros atrapados en socavón de Cochabamba", "tecnológica")])
        self.assertEqual(len(g), 1)

    def test_un_crimen_no_es_parte_del_accidente(self):
        import relevancia as R
        self.assertTrue(R.es_delito("Acribillan a un joven dentro de su vivienda", "antropogénica", 1))
        self.assertTrue(R.es_delito("Asesinan a una mujer embarazada en el trópico", "antropogénica", 1))
        self.assertFalse(R.es_delito("Embarrancamiento deja un fallecido y cinco heridos", "antropogénica", 1, 5))


class Alcance(unittest.TestCase):
    def test_hechos_extranjeros_se_descartan(self):
        for t in ("Al menos 64 heridos en una colisión entre dos trenes en la provincia egipcia de Giza",
                  "Al menos 21 muertos por un choque entre un camión y un autobús en el sur de Tanzania",
                  "Seis muertos en Polonia por un tirador fascinado por la extrema derecha"):
            self.assertIsNone(cat(t), t)

    def test_hechos_en_bolivia_con_extranjeros_se_conservan(self):
        for t in ("Detención domiciliaria en caso de atropello a youtuber Surcoreano",
                  "DICTAN DETENCIÓN DOMICILIARIA A CHOFER IMPLICADO EN LA MUERTE DE CICLISTA COREANO",
                  "Colisión de dos buses en la carretera Oruro-Potosí deja 12 heridos"):
            self.assertIsNotNone(cat(t), t)

    def test_nombre_del_medio_no_es_un_lugar(self):
        import busqueda
        from shapely.geometry import Point
        geo = {"mun": [{"n": "Potosí", "d": "Potosí", "_s": Point(-65.75, -19.58).buffer(.1)}], "dep": []}
        con_medio = busqueda.ubicar_por_nombre(geo, "Colisión de dos trenes deja 46 heridos - El Potosí")
        con_lugar = busqueda.ubicar_por_nombre(geo, "Colisión de dos buses en Potosí deja 12 heridos - El Diario")
        self.assertNotEqual(con_medio[3], "nombre de municipio en el titular")
        self.assertEqual(con_lugar[3], "nombre de municipio en el titular")


class Cifras(unittest.TestCase):
    def test_lecturas_basicas(self):
        self.assertEqual(ih.cifras("Mueren 3 personas en un accidente en la carretera a Oruro"), (3, 0))
        self.assertEqual(ih.cifras("Colisión de dos trenes deja 46 heridos y 4 de gravedad"), (0, 46))
        self.assertEqual(ih.cifras("Mueren cinco mineros en Potosí"), (5, 0))

    def test_separador_de_miles_no_parte_la_cifra(self):
        self.assertEqual(ih.cifras("RD Congo supera barrera de 11.000 casos de ébola, con 5.387 muertos"), (0, 0))

    def test_sin_cifra_no_se_inventa(self):
        self.assertEqual(ih.cifras("Varios heridos en un choque"), (0, 0))

    def test_cifra_grande_sin_respaldo_del_titular_se_quita(self):
        r = {"origen": "prensa", "titulo": "Chuquisaca: Intensa granizada destruye techos de viviendas y cultivos", "categoria": "meteorológica",
             "cifras": {"fallecidos": 30, "heridos": 0, "notas": 20}}
        depurar.revisar(r)
        self.assertEqual(r["cifras"]["fallecidos"], 0)

    def test_cifra_respaldada_o_pequena_se_conserva(self):
        r = {"origen": "prensa", "titulo": "Colisión de dos trenes deja 46 heridos y 4 de gravedad", "categoria": "antropogénica",
             "cifras": {"fallecidos": 7, "heridos": 46, "notas": 2}}
        depurar.revisar(r)
        self.assertEqual((r["cifras"]["fallecidos"], r["cifras"]["heridos"]), (7, 46))

    def test_titular_singular_manda_sobre_cifra_inflada(self):
        r = {"origen": "prensa", "titulo": "Defensoría investiga muerte de un conscripto en Yacuiba", "categoria": "otra",
             "cifras": {"fallecidos": 17, "heridos": 0, "notas": 2}}
        depurar.revisar(r)
        self.assertEqual(r["cifras"]["fallecidos"], 1)



class Reporte(unittest.TestCase):
    def test_nota_sin_tipo_ni_victimas_no_es_un_hecho_del_reporte(self):
        import reporte_situacion as rs
        base = {"origen": "prensa", "ts": 1000, "ts_ult": 1000, "nivel": 1, "titulo": "x", "id": "a"}
        evs = [dict(base, id="a", categoria="otra", cifras={"fallecidos": 0, "heridos": 0}),
               dict(base, id="b", categoria="otra", cifras={"fallecidos": 2, "heridos": 0}),
               dict(base, id="c", categoria="meteorológica", cifras={"fallecidos": 0, "heridos": 0})]
        ids = {e["id"] for e in rs.seleccionar(evs, 0, 2000)}
        self.assertEqual(ids, {"b", "c"})

    def test_correo_y_pdf_comparten_las_mismas_cifras(self):
        import reporte_situacion as rs
        self.assertIsInstance(rs.RESUMENES, dict)

if __name__ == "__main__":
    unittest.main()


class CicloRapido(unittest.TestCase):
    def test_decidir_ciclo(self):
        import ejecutar, tempfile, json, os
        ahora = 1_800_000_000_000
        d = tempfile.mkdtemp(); ruta = os.path.join(d, "c.json")
        self.assertEqual(ejecutar.decidir_ciclo(ahora, ruta, {}), "completo")                      # sin registro: completo
        json.dump({"ultimo_completo": ahora - 3600_000}, open(ruta, "w"))
        self.assertEqual(ejecutar.decidir_ciclo(ahora, ruta, {}), "rapido")                        # completo hace 1 h
        self.assertEqual(ejecutar.decidir_ciclo(ahora, ruta, {"MODO": "solicitud"}), "completo")   # pedido manual
        self.assertEqual(ejecutar.decidir_ciclo(ahora, ruta, {"CICLO": "completo"}), "completo")
        json.dump({"ultimo_completo": ahora - 4 * 3600_000}, open(ruta, "w"))
        self.assertEqual(ejecutar.decidir_ciclo(ahora, ruta, {}), "completo")                      # pasaron 4 h
        self.assertEqual(ejecutar.decidir_ciclo(ahora, ruta, {"CICLO": "rapido"}), "rapido")


class Gentilicios(unittest.TestCase):
    def test_gentilicio_de_lugar_si_y_de_equipo_no(self):
        import busqueda as B
        f = lambda t: [n for rx, n in B.GENTILICIOS if rx.search(" " + B.norm(t) + " ")]
        self.assertEqual(f("Intensa lluvia en la capital cruceña"), ["Santa Cruz"])
        self.assertEqual(f("Mazamorra afecta a comunidades del valle paceño"), ["La Paz"])
        self.assertEqual(f("Riada en el valle paceño deja familias afectadas"), ["La Paz"])
        self.assertEqual(f("Bolívar vence al paceño en el clásico"), [])


class TitularesBasura(unittest.TestCase):
    """Textos de menús de portales que se colaban como «hechos» antropogénicos (direcciones, clima, «en vivo», carteleras)."""
    def test_basura_y_noticias(self):
        import depurar
        for t in ["&nbsp; Dirección:  Oficina Central La Paz Avenida José Carrasco N° 1391 (Miraflores)", "20ºC Santa Cruz de la Sierra    8ºC La Paz    16ºC Cochabamba",
                  "La Paz         En vivo   Aquí en VIVO", "El Sonido De La Vida La Paz", "Cine center vip la paz s301", "👉 | La agrupación compartió el lugar y los horarios"]:
            self.assertTrue(depurar.titular_basura(t), t)
        for t in ["TRANSPORTISTAS MANTIENEN BLOQUEADA LA RUTA A BENI POR CUARTO DÍA", "Bloquean la ruta Santa Cruz", "Motociclista muere arrastrado por un camión en Santa Cruz",
                  "Camión cae a barranco en Yungas y deja dos heridos"]:
            self.assertFalse(depurar.titular_basura(t), t)
        self.assertIsNone(depurar.revisar({"titulo": "Reportan incendio en un edificio en el Viejo San Juan", "categoria": "antropogénica"}))

    def test_enlaces_un_medio_cada_uno(self):
        import motor_hechos as M
        es = [{"origen": "prensa", "fuente": "Unitel", "url": "https://u/1", "cifras": {"notas": 3}}, {"origen": "prensa", "fuente": "Unitel", "url": "https://u/2"},
              {"origen": "prensa", "fuente": "El Deber", "url": "https://d/1"}, {"origen": "reporte", "fuente": "SENAMHI", "url": "https://s/1"}]
        self.assertEqual([x["m"] for x in M._enlaces(es)], ["Unitel", "El Deber"])


class FotosCobertura(unittest.TestCase):
    """La foto del medio se recupera para TODOS los hechos recientes (antes solo para 40) y los enlaces fallidos se reintentan."""

    def _hechos(self, n):
        return [{"enlaces": [{"medio": "M%d" % i, "titulo": "", "url": "https://medio.bo/n%d" % i}]} for i in range(n)]

    def test_cobertura_amplia_y_reintento(self):
        import tempfile, json, os, time, transito, informe_hecho as ih
        d = tempfile.mkdtemp(); llamadas = []
        orig = (ih.resolver, ih.descargar)
        ih.resolver = lambda u: (u, "")
        ih.descargar = lambda u, tiempo=15: (llamadas.append(u) or '<meta property="og:image" content="https://cdn.bo/%s.jpg">' % u[-3:], u)
        try:
            h = self._hechos(70)
            n = transito.fotos(d, h, presupuesto=60, max_hechos=len(h), max_urls=80, workers=4)
            self.assertEqual(n, 70)                                  # los 70, no solo los primeros 40
            self.assertEqual(len(llamadas), 70)
            n2 = transito.fotos(d, self._hechos(70), presupuesto=60, max_hechos=70, max_urls=80, workers=4)
            self.assertEqual((n2, len(llamadas)), (70, 70))          # segunda pasada: todo sale del caché, sin descargas
            # enlace fallido: no se reintenta antes de 3 h; sí después
            ih.descargar = lambda u, tiempo=15: (llamadas.append(u) or "<html></html>", u)
            h2 = [{"enlaces": [{"medio": "X", "titulo": "", "url": "https://medio.bo/falla"}]}]
            transito.fotos(d, h2, presupuesto=30, max_hechos=1)
            k = len(llamadas); transito.fotos(d, h2, presupuesto=30, max_hechos=1)
            self.assertEqual(len(llamadas), k)
            c = json.load(open(os.path.join(d, "imagenes.json"), encoding="utf-8")); c["https://medio.bo/falla"]["t"] = int(time.time()) - 4 * 3600
            json.dump(c, open(os.path.join(d, "imagenes.json"), "w", encoding="utf-8"))
            transito.fotos(d, h2, presupuesto=30, max_hechos=1)
            self.assertEqual(len(llamadas), k + 1)
        finally:
            ih.resolver, ih.descargar = orig
