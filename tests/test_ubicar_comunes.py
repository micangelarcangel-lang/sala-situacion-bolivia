# -*- coding: utf-8 -*-
"""«36 mineros atrapados en Sorata» se ubicaba en el municipio Mineros (Santa Cruz), a 450 km: el nombre de un municipio que también es una palabra común
solo cuenta como lugar si el titular lo presenta como lugar. Fecha del error: 22/12/2026 (desastre minero de Sorata, Tipuani y Mapiri)."""
import unittest
from shapely.geometry import Point, box
import busqueda
import unificar


def _geo():
    mun = [{"n": "Mineros", "d": "Santa Cruz", "_s": Point(-63.27, -17.05).buffer(.1)},
           {"n": "Sorata", "d": "La Paz", "_s": Point(-68.51, -15.77).buffer(.1)},
           {"n": "Tipuani", "d": "La Paz", "_s": Point(-67.8, -15.5).buffer(.1)},
           {"n": "Potosí", "d": "Potosí", "_s": Point(-65.75, -19.58).buffer(.1)},
           {"n": "Nuestra Señora de La Paz", "d": "La Paz", "_s": Point(-68.15, -16.5).buffer(.1)}]
    dep = [{"n": "La Paz", "_s": box(-70, -17.5, -66, -13)}, {"n": "Santa Cruz", "_s": box(-65, -20, -57, -14)}, {"n": "Potosí", "_s": box(-68, -22, -64, -18)}]
    return {"mun": mun, "dep": dep}


class _LimpiaIndice(unittest.TestCase):
    """El índice de municipios se guarda por id(geo); cada prueba arma su propio mapa, así que se vacía para no heredar el de otra."""
    def setUp(self):
        busqueda._IDX.clear()

    def tearDown(self):
        busqueda._IDX.clear()


class MunicipioConNombreComun(_LimpiaIndice):
    def _u(self, t):
        return busqueda.ubicar_por_nombre(_geo(), t)

    def test_los_titulos_del_22_de_diciembre_van_a_su_lugar(self):
        casos = {
            "Fuertes lluvias dejan dos muertos y un desaparecido en Sorata; hay 36 mineros atrapados en un socavón": "Sorata, La Paz",
            "“Están con vida”: activan rescate y movilizan helicóptero para auxiliar a mineros en Sorata": "Sorata, La Paz",
            "Más de 450 familias afectadas, 6 fallecidos y 35 mineros atrapados dejan las inundaciones en Tipuani, Mapiri y": "Tipuani, La Paz",
            "Tres cooperativistas mineros de una misma familia son asesinados en Sorata": "Sorata, La Paz",
            "20261222 dos mineros mueren y alistan rescate de otros 34 en sorata": "Sorata, La Paz",
            "Colapsa un dique de colas y derrama residuos mineros en Potosí (14:18)": "Potosí, Potosí",
        }
        for t, esperado in casos.items():
            self.assertEqual(self._u(t)[2], esperado, t)

    def test_la_palabra_sola_no_es_un_lugar(self):
        self.assertEqual(self._u("Mineros marchan")[0], None)
        self.assertEqual(self._u("Salvar vidas es la prioridad: así avanza el rescate de 35 mineros")[0], None)
        self.assertIn("departamento", self._u("Mineros bloquean carretera en La Paz")[2])
        self.assertEqual(self._u("Marchan mineros por la ciudad de La Paz")[2], "Nuestra Señora de La Paz, La Paz")

    def test_el_municipio_si_se_acepta_cuando_el_titular_lo_presenta_como_lugar(self):
        for t in ("Accidente en el municipio de Mineros, Santa Cruz deja dos heridos", "Choque en la localidad de Mineros", "Incendio en Mineros: bomberos controlan el fuego"):
            self.assertEqual(self._u(t)[2], "Mineros, Santa Cruz", t)

    def test_otros_municipios_no_cambian(self):
        self.assertEqual(self._u("Derrumbe en Potosí deja dos heridos")[2], "Potosí, Potosí")
        self.assertEqual(self._u("Inundación en Sorata y Tipuani")[2], "Tipuani, La Paz")        # gana el nombre más largo, como siempre


class Revalidar(_LimpiaIndice):
    def test_corrige_solo_los_que_quedaron_en_un_municipio_de_nombre_comun(self):
        evs = [{"id": "a", "origen": "prensa", "titulo": "Fuertes lluvias dejan dos muertos en Sorata; hay 36 mineros atrapados", "detalle": "", "lat": -17.05, "lon": -63.27,
                "lugar": "Mineros, Santa Cruz", "metodo": "nombre de municipio en el titular", "departamentos": ["Santa Cruz"]},
               {"id": "b", "origen": "prensa", "titulo": "Salvar vidas es la prioridad: avanza el rescate de 35 mineros", "detalle": "", "lat": -17.05, "lon": -63.27,
                "lugar": "Mineros, Santa Cruz", "metodo": "nombre de municipio en el titular", "departamentos": ["Santa Cruz"]},
               {"id": "c", "origen": "prensa", "titulo": "Derrumbe en Potosí", "detalle": "", "lat": -19.58, "lon": -65.75, "lugar": "Potosí, Potosí",
                "metodo": "nombre de municipio en el titular", "departamentos": ["Potosí"]},
               {"id": "d", "origen": "usgs", "titulo": "M 4 - Mineros", "detalle": "", "lat": -17.05, "lon": -63.27, "lugar": "Mineros, Santa Cruz", "metodo": "", "departamentos": ["Santa Cruz"]}]
        n = unificar.revalidar(evs, _geo())
        self.assertEqual(n, 2)
        self.assertEqual((evs[0]["lugar"], evs[0]["departamentos"]), ("Sorata, La Paz", ["La Paz"]))
        self.assertIsNone(evs[1]["lat"])                         # sin lugar en el texto: queda sin ubicar, no en el municipio equivocado
        self.assertEqual(evs[2]["lugar"], "Potosí, Potosí")      # lo demás no se toca
        self.assertEqual(evs[3]["lugar"], "Mineros, Santa Cruz")  # solo notas de prensa
        self.assertEqual(unificar.revalidar(evs, _geo()), 0)     # idempotente


if __name__ == "__main__":
    unittest.main()
