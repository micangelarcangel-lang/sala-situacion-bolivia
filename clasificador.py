# -*- coding: utf-8 -*-
"""Clasificador de hechos (aprendizaje automático supervisado débilmente) para TODOS los módulos.

Qué hace: para cada nota de prensa o reporte decide
  · TIPO de peligro: geológica, meteorológica, hidrológica, climatológica, biológica, tecnológica, antropogénica o ninguno;
  · ESTADO del hecho en el titular: ocurrido (ya pasó o está pasando), alerta (aviso, pronóstico, riesgo), prevencion (gestión, simulacros,
    inversión) u opinion (explicativa, seguimiento, no es un hecho nuevo).

De dónde aprende (en orden de peso):
  1. Correcciones de las personas (datos_ml/correcciones.csv): pesan 20.
  2. Ejemplos revisados a mano (datos_ml/gold.csv, sembrados con titulares reales): pesan 5.
  3. Definiciones de cada tipo (datos_ml/taxonomia.json): frases de ejemplo; es conocimiento experto editable. Pesan 2.
  4. Etiquetas débiles: la categoría que ya asignan las reglas a toda la prensa guardada (y, si una fuente oficial o satélite
     corrobora el hecho, pesa 3). Son ruidosas: por eso pesan poco.
Modelo: TF-IDF de palabras (1-2) y de fragmentos de letras (3-5, así «se inunda» se parece a «inundación») + regresión logística.
Límites honestos: sin personas que corrijan, el modelo solo generaliza lo que ya saben las reglas y las definiciones; su calidad
se mide con ejemplos revisados (ml_estado.json) y mejora a medida que se agregan correcciones.
"""
import os, re, csv, json, time, unicodedata, html

AQUI = os.path.dirname(os.path.abspath(__file__))
DIR_ML = os.path.join(AQUI, "datos_ml")
TIPOS = ["geológica", "meteorológica", "hidrológica", "climatológica", "biológica", "tecnológica", "antropogénica", "ninguno"]
ESTADOS = ["ocurrido", "alerta", "prevencion", "opinion"]
VERSION = "1"
# pesos de entrenamiento: lo revisado por personas pesa mucho más que las etiquetas automáticas (reglas), que son ruidosas
W = {"gold": 20., "gold_ninguno": 25., "corr": 40., "debil": .5, "debil_corro": 1., "debil_ninguno": .25, "frase": 3.}


def destapa(t):
    """Algunos medios disfrazan palabras para esquivar la moderación de las redes («f^llec¡das»): se restituyen las letras."""
    return re.sub(r"(?<=[a-záéíóúñ])¡(?=[a-záéíóúñ])", "i", re.sub(r"(?<=[a-záéíóúñ])[\^@](?=[a-záéíóúñ])", "a", str(t or ""), flags=re.I), flags=re.I)


def norm(t):
    t = destapa(html.unescape(str(t or "")))
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"\s[-–—|]\s[^-–—|]{2,40}$", "", t)          # «… - Nombre del medio»
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9ñ ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# ---------- etiquetas débiles de ESTADO (reglas) ----------
RX_OCURRIDO = re.compile(r"\b(deja|dejan|dejo|dejaron|causa|causan|causo|provoca|provocan|provoco|muere|mueren|murio|murieron|fallece|fallecen|fallecio|mata|mato|hiere|herid\w*|afecta|afectan|afecto|afectad\w*|damnificad\w*|arrasa|arraso|destruye|destruyo|inunda|inundan|inundo|anega|anegad\w*|desbordo|colapso|colapsa|incendia|incendio|explot\w*|explosion|registra|registro|registran|ocurrio|produjo|produce|azota|azoto|sepulta|arrastr\w*|evacu\w*|rescat\w*|hallan|hallaron|controlan|sofocan|sofoco|declara|declaro|declaran|declararon|bajo el agua|sin vida|calcinad\w*|cae|cayo|desplom\w*|embarranc\w*|vuelc\w*|chocan|choco|atropell\w*|bloquea|bloquean|bloqueo|aisla|aislada\w*|se entra|entrando)\b")
RX_ALERTA = re.compile(r"\b(alerta|alertas|aviso|avisos|pronostic\w*|preve|prevén|se espera|podria|podrian|posible|posibles|riesgo|riesgos|amenaza|advierte|advierten|temen|temor|probable|habra|tendra|podra|vigilancia|proyecta)\b")
RX_PREV = re.compile(r"(prevenir|prevencion|simulacro|capacitacion|plan de contingencia|contingencia|preparacion|prepar\w*|limpian|refuerzan|financiamiento|inversion|proyecto|mitigar|mitigacion|campana de|vacunacion|jornada|taller|socializ\w*|sensibiliz\w*)")
RX_OPINION = re.compile(r"(consejos|\bque es\b|como (evitar|prevenir|actuar|identificar|saber)|entrevista|analisis|\bopinion\b|columna|editorial|a (casi )?(dos|tres|cuatro|\d+) meses|interpelacion|explicamos|\bguia\b|recomendaciones|sepa como|asi puedes|puedes identificar|estamos rumbo)")


def estado_regla(t):
    """(estado, fuerza 0-1) según reglas simples: sirven solo para sembrar el aprendizaje."""
    n = norm(t)
    oc, al, pr, op = bool(RX_OCURRIDO.search(n)), bool(RX_ALERTA.search(n)), bool(RX_PREV.search(n)), bool(RX_OPINION.search(n))
    if op:
        return "opinion", .8
    if pr and not oc:
        return "prevencion", .7
    if al and not oc:
        return "alerta", .8
    if oc:
        return "ocurrido", 1. if not al else .5
    return "ocurrido", .25


# ---------- carga de datos de entrenamiento ----------
def _csv(ruta):
    if not os.path.exists(ruta):
        return []
    lineas = [l for l in open(ruta, encoding="utf-8-sig", newline="").read().splitlines() if l.strip()]
    return list(csv.DictReader(lineas))


def cargar_taxonomia():
    try:
        return json.load(open(os.path.join(DIR_ML, "taxonomia.json"), encoding="utf-8"))
    except Exception:
        return {"tipos": {}, "estados": {}}


def cargar_gold():
    return [r for r in _csv(os.path.join(DIR_ML, "gold.csv")) if r.get("titulo")]


def cargar_correcciones():
    return [r for r in _csv(os.path.join(DIR_ML, "correcciones.csv")) if r.get("titulo")]


def _familias(e):
    return set((e.get("confianza") or {}).get("familias") or [])


def datos(eventos, excluir=None):
    """Listas paralelas de entrenamiento. excluir = conjunto de textos normalizados que no deben entrar (para validar)."""
    excluir = excluir or set()
    X, yt, wt, ye, we = [], [], [], [], []
    def add(texto, tipo=None, wtipo=1., est=None, west=1.):
        if norm(texto) in excluir:
            return
        X.append(texto); yt.append(tipo); wt.append(wtipo if tipo else 0.); ye.append(est); we.append(west if est else 0.)
    tx = cargar_taxonomia()
    for tipo, d in (tx.get("tipos") or {}).items():
        for fr in d.get("frases", []):
            add(fr, tipo, W["frase"])
    for est, frs in (tx.get("estados") or {}).items():
        for fr in frs:
            add(fr, None, 0, est, 2.)
    for r in cargar_gold():
        add(r["titulo"], r.get("tipo") if r.get("tipo") in TIPOS else None, W["gold_ninguno"] if r.get("tipo") == "ninguno" else W["gold"], r.get("estado") if r.get("estado") in ESTADOS else None, W["gold"])
    for r in cargar_correcciones():
        add(r["titulo"], r.get("tipo") if r.get("tipo") in TIPOS else None, W["corr"], r.get("estado") if r.get("estado") in ESTADOS else None, W["corr"])
    for e in eventos:
        if e.get("origen") != "prensa":
            continue
        t = re.sub(r"\s[-–—|]\s[^-–—|]{2,40}$", "", e.get("titulo") or "")
        cat = e.get("categoria") or "otra"
        tipo = "ninguno" if cat == "otra" else cat
        corro = _familias(e) - {"Prensa"}
        w = W["debil_ninguno"] if tipo == "ninguno" else (W["debil_corro"] if corro else W["debil"])
        est, f = estado_regla(t)
        add(t, tipo if tipo in TIPOS else None, w, est if tipo != "ninguno" else None, f)
    return X, yt, wt, ye, we


def _modelo():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline, make_union
    vec = make_union(TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True, min_df=1, preprocessor=norm),
                     TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=2, preprocessor=norm))
    return make_pipeline(vec, LogisticRegression(C=6., max_iter=2000, class_weight="balanced"))


class Clasificador:
    def __init__(self):
        self.mt = self.me = None

    def entrenar(self, eventos, excluir=None):
        X, yt, wt, ye, we = datos(eventos, excluir)
        it = [i for i, y in enumerate(yt) if y]; ie = [i for i, y in enumerate(ye) if y]
        wt = self._limpia([X[i] for i in it], [yt[i] for i in it], [wt[i] for i in it])
        we = self._limpia([X[i] for i in ie], [ye[i] for i in ie], [we[i] for i in ie])
        self.mt = _modelo(); self.me = _modelo()
        self.mt.fit([X[i] for i in it], [yt[i] for i in it], logisticregression__sample_weight=wt)
        self.me.fit([X[i] for i in ie], [ye[i] for i in ie], logisticregression__sample_weight=we)
        self.n = {"tipo": len(it), "estado": len(ie), "gold": len(cargar_gold()), "correcciones": len(cargar_correcciones())}
        return self

    @staticmethod
    def _limpia(X, y, w, k=3):
        """Limpieza de etiquetas ruidosas (confident learning): con validación cruzada, las etiquetas débiles (peso <= 3) que el modelo contradice
        con más de 75 % de seguridad pasan a pesar 0,1. Las revisadas por personas (peso > 3) nunca se tocan."""
        import numpy as np
        from sklearn.model_selection import cross_val_predict, StratifiedKFold
        try:
            m = _modelo()
            cl = sorted(set(y)); cnt = {c: y.count(c) for c in cl}
            if min(cnt.values()) < k:
                return w
            P = cross_val_predict(m, X, y, cv=StratifiedKFold(k, shuffle=True, random_state=3), method="predict_proba", fit_params={"logisticregression__sample_weight": w})
        except Exception:
            return w
        out = list(w)
        for i, yi in enumerate(y):
            if w[i] > 3:
                continue
            j = int(np.argmax(P[i]))
            if cl[j] != yi and P[i][j] > .75:
                out[i] = w[i] * .1
        return out

    def predecir(self, textos):
        """Para cada texto: {tipo, p_tipo, estado, p_estado, alt}. alt = segunda opción de tipo (sirve para revisar los dudosos)."""
        import numpy as np
        if not textos:
            return []
        pt, pe = self.mt.predict_proba(textos), self.me.predict_proba(textos)
        ct, ce = list(self.mt.classes_), list(self.me.classes_)
        out = []
        for i in range(len(textos)):
            o = np.argsort(-pt[i])
            out.append({"tipo": ct[o[0]], "p_tipo": float(pt[i][o[0]]), "alt": ct[o[1]] if len(o) > 1 else "", "estado": ce[int(np.argmax(pe[i]))], "p_estado": float(pe[i].max())})
        return out


def limpia_titulo(t):
    return re.sub(r"\s[-–—|]\s[^-–—|]{2,40}$", "", re.sub(r"\s*https?://\S+", "", destapa(t))).strip()


def aplicar(eventos, modelo=None):
    """Predicciones para todas las notas de prensa: {id: {...}}."""
    modelo = modelo or Clasificador().entrenar(eventos)
    ev = [e for e in eventos if e.get("origen") == "prensa"]
    pr = modelo.predecir([limpia_titulo(e.get("titulo")) for e in ev])   # se entrena con titulares: se predice con titulares
    return {e["id"]: p for e, p in zip(ev, pr)}


def evaluar(eventos, k=5, semilla=7):
    """Calidad medida con los ejemplos revisados (gold + correcciones), con validación cruzada: en cada vuelta los ejemplos
    de prueba se sacan del entrenamiento. Devuelve exactitud y F1 por tipo y por estado. No inventa cifras: con pocos ejemplos lo dice."""
    import random
    from sklearn.metrics import f1_score, accuracy_score
    rev = [r for r in cargar_gold() + cargar_correcciones()]
    if len(rev) < 10:
        return {"n_revisados": len(rev), "nota": "Muy pocos ejemplos revisados para medir calidad."}
    idx = list(range(len(rev))); random.Random(semilla).shuffle(idx)
    pt, rt, pe, re_ = [], [], [], []
    for f in range(k):
        prueba = [rev[i] for i in idx[f::k]]
        ex = {norm(r["titulo"]) for r in prueba}
        m = Clasificador().entrenar(eventos, excluir=ex)
        pr = m.predecir([r["titulo"] for r in prueba])
        for r, p in zip(prueba, pr):
            if r.get("tipo") in TIPOS:
                rt.append(r["tipo"]); pt.append(p["tipo"])
            if r.get("estado") in ESTADOS:
                re_.append(r["estado"]); pe.append(p["estado"])
    por = lambda y, p: {c: round(float(f1_score([a == c for a in y], [b == c for b in p])), 3) for c in sorted(set(y))}
    return {"n_revisados": len(rev), "validacion": f"{k} vueltas; los ejemplos de prueba no se usan para entrenar en esa vuelta",
            "tipo": {"exactitud": round(accuracy_score(rt, pt), 3), "f1_macro": round(float(f1_score(rt, pt, average="macro")), 3), "f1_por_clase": por(rt, pt)},
            "estado": {"exactitud": round(accuracy_score(re_, pe), 3), "f1_macro": round(float(f1_score(re_, pe, average="macro")), 3), "f1_por_clase": por(re_, pe)}}


if __name__ == "__main__":
    import sys
    docs = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "docs")
    ev = json.load(open(os.path.join(docs, "eventos_unificados.json"), encoding="utf-8"))["eventos"]
    t = time.time(); print(json.dumps(evaluar(ev), ensure_ascii=False, indent=1)); print("segundos", round(time.time() - t))
