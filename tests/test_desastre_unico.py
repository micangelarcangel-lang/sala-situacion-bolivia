"""Un mismo desastre no puede salir partido en varios hechos, ni los pueblos vecinos quedarse con sus cifras (caso Mapiri–Tipuani–Sorata, 23/12).
Sin internet ni modelo: las predicciones se dan hechas."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import clasificador as C  # noqa: E402
import motor_hechos as M  # noqa: E402

AHORA = 1798061766000          # 23/12/2026
H = 3600000
PUNTO = {"Mapiri": (-15.38, -68.25), "Tipuani": (-15.55, -68.00), "Sorata": (-15.77, -68.65), "Chuma": (-15.40, -68.98), "Warnes": (-17.51, -63.17)}


def ev(i, tipo, titulo, mun, horas, fam=0, fal=0, notas=(), dep="La Paz", lugar=None):
    la, lo = PUNTO.get(mun, (None, None))
    ts = AHORA - horas * H
    return {"id": i, "origen": "prensa", "categoria": tipo, "titulo": titulo, "ts": ts, "ts_ult": ts, "lugar": lugar or f"{mun}, {dep}", "departamentos": [dep], "lat": la, "lon": lo,
            "fuente": "El Deber", "medios": ["El Deber"], "url": "https://ejemplo.bo/" + i, "nivel": 2, "nivel_txt": "Naranja (preliminar)",
            "cifras": {"fallecidos": fal, "heridos": 0, "notas": max(1, len(notas)), "familias": fam},
            "notas": [[m, int((AHORA - h * H) / 1000), C.norm(t)] for m, h, t in notas]}


def hechos(eventos):
    preds = {e["id"]: {"tipo": e["categoria"], "p_tipo": .99, "estado": "ocurrido", "p_estado": .99, "alt": "ninguno"} for e in eventos}
    return M.construir(eventos, preds, AHORA)


def desastre():
    return [
        ev("a", "hidrológica", "Crecida del río destruye un puente en Mapiri", "Mapiri", 50, fam=910,
           notas=[("ABI", 9, "Más de 910 familias damnificadas en el norte paceño"), ("Unitel", 8, "Seis fallecidos por las riadas en el norte paceño")]),
        ev("b", "meteorológica", "Lluvias afectan a Mapiri y Tipuani con familias damnificadas", "Tipuani", 30, fam=450,
           notas=[("Erbol", 6, "Riadas en el norte paceño dejan 450 familias damnificadas")]),
        ev("c", "geológica", "Derrumbe deja 35 mineros atrapados en Sorata y Tipuani", "Sorata", 20, fal=6,
           notas=[("La Razón", 5, "Fuertes lluvias: 35 mineros atrapados en Sorata y Tipuani")]),
    ]


class DesastreUnico(unittest.TestCase):
    def grande(self, hs):
        return [h for h in hs if h.get("lus")]

    def test_lluvia_riada_y_derrumbe_en_tres_municipios_son_un_hecho(self):
        hs = hechos(desastre())
        self.assertEqual(len(hs), 1, [h["ti"] for h in hs])
        for mun in ("Mapiri", "Tipuani", "Sorata"):
            self.assertIn(mun, hs[0]["ti"])
        self.assertEqual(hs[0]["atr"], 35)

    def test_las_cifras_que_chocan_se_ven_con_su_medio(self):
        cx = hechos(desastre())[0]["cx"]["fam"]
        self.assertEqual({(v, m) for v, m, _ in cx}, {(910, "ABI"), (450, "Erbol")})

    def test_reporte_general_sin_municipio_se_suma(self):
        general = ev("g", "hidrológica", "Inundaciones en el norte paceño dejan siete fallecidos", "", 7, fam=910, lugar="La Paz, La Paz")
        hs = hechos(desastre() + [general])
        self.assertEqual(len(hs), 1, [h["ti"] for h in hs])
        self.assertNotIn("La Paz, La Paz", hs[0]["lus"])

    def test_muerto_en_la_mina_del_mismo_municipio_se_suma(self):
        muerte = ev("m", "tecnológica", "Ministro confirma una persona fallecida en mina en Sorata", "Sorata", 25, fal=1)
        hs = hechos(desastre() + [muerte])
        self.assertEqual(len(hs), 1, [h["ti"] for h in hs])

    def test_no_se_mezclan_hechos_distintos(self):
        otros = [
            ev("h", "antropogénica", "Tres cooperativistas mineros son asesinados en Sorata", "Sorata", 25),
            ev("s", "geológica", "Sismo de magnitud 4 se siente en Sorata", "Sorata", 25),
            ev("w", "hidrológica", "Inundaciones en Warnes dejan barrios anegados", "Warnes", 25, dep="Santa Cruz"),
            ev("v", "hidrológica", "Riada en Mapiri afecta cultivos de la zona", "Mapiri", 24 * 9),
        ]
        hs = hechos(desastre() + otros)
        self.assertEqual(len(hs), 4, [h["ti"] for h in hs])                  # el homicidio no es un hecho de la Sala
        self.assertNotIn("h", [i for h in hs for i in h["ids"]])
        self.assertTrue(set(self.grande(hs)[0]["ids"]) == {"a", "b", "c"})

    def test_pueblo_vecino_no_hereda_la_cifra_del_desastre(self):
        chuma = ev("k", "hidrológica", "Defensa Civil coordina acciones con Chuma ante afectaciones por lluvias", "Chuma", 40, fal=6,
                   notas=[("ABI", 40, "Defensa Civil coordina acciones con Chuma ante afectaciones por lluvias"), ("Unitel", 8, "Seis fallecidos por las riadas en el norte paceño")])
        h = [h for h in hechos(desastre() + [chuma]) if h["lu"].startswith("Chuma")][0]
        self.assertEqual(h["fal"], 0)

    def test_pueblo_vecino_conserva_su_propia_cifra(self):
        chuma = ev("k", "hidrológica", "Riada en Chuma deja seis fallecidos", "Chuma", 10, fal=6, notas=[("ABI", 10, "Riada en Chuma deja seis fallecidos")])
        h = [h for h in hechos(desastre() + [chuma]) if h["lu"].startswith("Chuma")][0]
        self.assertEqual(h["fal"], 6)


class MandaElExpediente(unittest.TestCase):
    """Cuando el agente de IA ya juzgó nota por nota un suceso grande, el panel no puede repartirlo en varios hechos."""
    def sucesos(self):
        lejos = ev("x", "hidrológica", "Rescatan a 26 mineros tras una riada en Bolivia", "", 5, fal=1, dep="Santa Cruz", lugar="San Rafael, Santa Cruz")
        return desastre() + [lejos]

    def expediente(self, relleno):
        return {"id": "c", "hechos": ["c"], "lugares": ["Sorata, La Paz", "Mapiri, La Paz", "Tipuani, La Paz"],
                "notas": [{"d": "mismo", "u": "https://ejemplo.bo/" + i} for i in ("a", "b", "c", "x")] + [{"d": "mismo", "u": f"https://otro.bo/{n}"} for n in range(relleno)],
                "cifras": {"Toda la emergencia": {"fallecidos": {"v": 9}, "familias": {"v": 700}}}}

    def construir(self, expedientes):
        es = self.sucesos()
        preds = {e["id"]: {"tipo": e["categoria"], "p_tipo": .99, "estado": "ocurrido", "p_estado": .99, "alt": "ninguno"} for e in es}
        return M.construir(es, preds, AHORA, expedientes=expedientes)

    def test_suceso_grande_un_solo_hecho_con_sus_cifras_y_su_departamento(self):
        self.assertEqual(len(self.construir(())), 2)              # sin expediente, el titular mal ubicado queda aparte
        hs = self.construir([self.expediente(40)])
        self.assertEqual(len(hs), 1, [h["ti"] for h in hs])
        self.assertEqual((hs[0]["fal"], hs[0]["fam"], hs[0]["d"]), (9, 700, ["La Paz"]))
        self.assertNotIn("San Rafael, Santa Cruz", hs[0]["lus"])

    def test_un_expediente_pequeno_no_manda(self):
        self.assertEqual(len(self.construir([self.expediente(3)])), 2)


if __name__ == "__main__":
    unittest.main()
