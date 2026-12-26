# -*- coding: utf-8 -*-
"""Informe de un hecho redactado por IA con las notas reales de la prensa. Lo hace el propio sistema, en cada ciclo, sin que nadie lo pida.

Tres agentes en cadena:
  1. LECTOR  — reúne las notas del hecho (las que el sistema ya tiene + una búsqueda dirigida en Google Noticias), lee el TEXTO COMPLETO de hasta
               12 notas de medios distintos y toma la fotografía principal (og:image) de cada una. El texto completo se usa en memoria: no se guarda en el repositorio.
  2. REDACTOR — un modelo de lenguaje (Gemini; GitHub Models como respaldo) escribe el informe SOLO con lo que dicen esas notas y cita el número de nota de cada dato.
  3. VERIFICADOR — comprueba cada afirmación contra el texto de las notas citadas (cifras, nombres propios, citas textuales, palabras); lo que no aparece en ellas
               se descarta y queda anotado en «advertencias». Una cifra que ninguna nota da se publica como «no informado», nunca como cero.

Salida: docs/informes_ia.json. Sin clave de IA no hace nada y el sistema sigue igual. Uso manual: python informe_ia.py [--hecho ID] [--forzar]"""
import os, re, json, time, hashlib, unicodedata, threading, datetime as dt
import concurrent.futures as cf

AQUI = os.path.dirname(os.path.abspath(__file__))
TZ = dt.timezone(dt.timedelta(hours=-4))
DIA = 86400000
VENTANA_H = 72                 # solo hechos con actividad en las últimas 72 h
MAX_POR_CICLO = int(os.environ.get("INFORME_IA_MAX", "2") or 2)
MAX_NOTAS = 12                 # notas con texto que lee el redactor (medios distintos)
MAX_SOLO_TITULAR = 4
TOPE_S = int(os.environ.get("INFORME_IA_TOPE_S", "230") or 230)   # tiempo máximo de todo el agente en un ciclo
RETENCION_DIAS = 7
MAX_INFORMES = 40
PERIODO_MIN = 30               # un informe no se rehace antes de 30 min…
NUEVAS_PARA_REHACER = 3        # …salvo que el hecho tenga al menos 3 notas más que cuando se redactó
EDAD_MAX_H = 6                 # un hecho activo se rehace como máximo cada 6 h aunque no cambie
REINTENTO_MIN = 20
MAX_INTENTOS = 3
EVIDENCIA_GEMINI = 36000       # caracteres de notas que se entregan al redactor (Gemini admite mucho más)
EVIDENCIA_GITHUB = 14000       # el plan gratuito de GitHub Models admite unos 8 000 tokens de entrada

SISTEMA = ("Eres analista de la Sala de Situación de Bolivia (epidemiología y gestión de riesgos). Redactas el informe de UN hecho con las notas de prensa numeradas que se te entregan.\n"
           "Reglas, sin excepción:\n"
           "1. Usa SOLO lo que dicen las notas. Ningún conocimiento propio, ninguna suposición. Si un dato no está en las notas, déjalo fuera o pon null; nunca lo completes.\n"
           "2. Cada afirmación lleva en «n» los números de las notas que la sustentan.\n"
           "3. Las cifras van en dígitos y exactamente como las da la nota. Si las notas difieren, no promedies ni elijas: anótalo en «discrepancias».\n"
           "4. Distingue quién lo dice: una autoridad (Bomberos, Policía, Alcaldía, Ministerio…) o un testimonio de vecinos o de un solo medio. Escribe «según [fuente]» cuando la nota atribuye el dato.\n"
           "5. Nombres de personas, cargos, hospitales, instituciones y lugares: cópialos tal como aparecen en las notas. No los inventes, no los completes, no los corrijas.\n"
           "6. Una declaración entre comillas debe ser una copia LITERAL de la nota (máximo 220 caracteres).\n"
           "7. Si una nota trata de otro hecho distinto, ignórala y pon su número en «ignoradas».\n"
           "8. Español claro, tono técnico e institucional, frases completas, sin adjetivos ni valoraciones propias.\n"
           "9. Responde SOLO con un objeto JSON válido con el esquema pedido, sin texto antes ni después.")

ESQUEMA = """{
 "titulo": "titular descriptivo y neutro del hecho, máximo 110 caracteres",
 "resumen": [{"t": "afirmación completa con sus datos", "n": [1, 2]}],
 "cronologia": [{"h": "momento tal como lo da la nota (hora, «madrugada», «mediodía»…)", "t": "qué ocurrió", "n": [3]}],
 "afectacion": {
  "fallecidos": {"v": 0, "t": "frase que lo respalda", "n": [1]},
  "heridos": {"v": null, "t": "", "n": []},
  "evacuados": {"v": null, "t": "", "n": []},
  "damnificados": {"v": null, "t": "", "n": []},
  "danos": [{"t": "daño material o ambiental descrito", "n": [2]}]
 },
 "atencion_medica": [{"t": "qué heridos o afectados hay y en qué hospital o centro de salud los atienden", "n": [4]}],
 "respuesta": [{"t": "institución que actuó y qué hizo", "n": [2]}],
 "declaraciones": [{"quien": "nombre y cargo tal como aparecen", "cita": "frase LITERAL de la nota", "n": 5}],
 "causa": {"estado": "determinada | en investigación | no informada", "t": "qué dicen las notas sobre la causa", "n": []},
 "situacion_actual": {"t": "cómo estaba el hecho en la última nota", "n": [6]},
 "discrepancias": [{"t": "en qué difieren las notas", "n": [1, 3]}],
 "ignoradas": []
}
Indicaciones: «resumen» 3 a 6 afirmaciones (qué ocurrió, dónde, cuándo, magnitud, estado actual). «cronologia» 3 a 10 hitos en orden. «v» es un entero o null (null = ninguna nota da la cifra; 0 solo si una nota dice expresamente que no hubo). En «respuesta» incluye también las dificultades que las notas informen (falta de agua o de hidrantes, accesos cortados, falta de equipos). Omite lo que ninguna nota informe."""

LISTAS = ("resumen", "cronologia", "atencion_medica", "respuesta", "declaraciones", "discrepancias")
CIFRAS = ("fallecidos", "heridos", "evacuados", "damnificados")


# ------------------------------------------------------------------ utilidades
def norm(t):
    t = "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


def _j(ruta, d):
    try:
        return json.load(open(ruta, encoding="utf-8"))
    except Exception:
        return d


def _local(ms):
    try:
        return dt.datetime.fromtimestamp(ms / 1000, tz=TZ).strftime("%d/%m %H:%M")
    except Exception:
        return ""


def _sin_medio(t):
    return re.sub(r"\s+[-–|]\s+[^-–|]{2,40}$", "", (t or "").strip())


GENERICAS = set(norm("""incendio incendios fuego llamas accidente accidentes bloqueo bloqueos derrumbe derrumbes deslizamiento inundacion inundaciones desborde riada crecida
sismo temblor choque vuelco explosion explosiones alerta alarma vecinos vecino personas hombre mujer joven menor policia bomberos bombero noticias
bolivia boliviano boliviana segun sobre desde hasta entre tras ante bajo otra otro luego nuevo nueva genera generan deja dejan reportan reportan registran registro registra
causa causan provoca alto zona ciudad centro sector paz cruz santa cochabamba oruro potosi sucre tarija beni pando departamento municipio provincia carretera ruta camino via
magnitud gran grande fuerte intenso afecta afectan afectados afectadas controlado controlan controlar sofocan atienden atiende alertan preocupacion riesgo muertos heridos hecho
fallece muere mueren fallecen registran reportan reporta informa informan tras luego durante mientras""").split())


def _ed1(a, b):
    """¿Difieren en una sola letra (sustitución, inserción o supresión)? Une «Seqüencoma» y «Seguencoma»."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    i = 0
    while i < min(la, lb) and a[i] == b[i]:
        i += 1
    if la == lb:
        return a[i + 1:] == b[i + 1:]
    return a[i + 1:] == b[i:] if la > lb else a[i:] == b[i + 1:]


def _igual(a, b):
    return a == b or (min(len(a), len(b)) >= 7 and _ed1(a, b))


def _toks(t):
    return [w for w in norm(t).split() if len(w) >= 5]


def claves_del_hecho(h, huellas=()):
    """Palabras que identifican el hecho: las del titular (base) y las que más repiten las notas (extra: otras grafías del lugar, otros nombres del suceso)."""
    base = list(dict.fromkeys(_toks(h.get("ti")) + _toks((h.get("lu") or "").split(",")[0])))
    frec = {}
    for s in list(huellas) + [h.get("ti") or ""]:
        for w in set(_toks(s)):
            frec[w] = frec.get(w, 0) + 1
    extra = [w for w, c in sorted(frec.items(), key=lambda x: (-x[1], x[0])) if c >= 2][:8]
    return base, extra


def relevancia(titulo, base, extra=()):
    """(coincidencias, coincidencias distintivas) entre el titular de una nota y las palabras del hecho."""
    tw = _toks(titulo)
    n = d = 0
    for w in dict.fromkeys(list(base) + list(extra)):
        if any(_igual(w, x) for x in tw):
            n += 1
            if w not in GENERICAS:
                d += 1
    return n, d


def es_del_hecho(titulo, base, extra=()):
    n, d = relevancia(titulo, base, extra)
    return (n >= 2 and d >= 1) or n >= 3


def consultas(h, base, extra):
    """Hasta dos consultas para Google Noticias: con las palabras que más repiten las notas y con las del titular (así se cubren las dos grafías del lugar)."""
    ev = next((w for w in _toks(h.get("ti")) if w.startswith(("incend", "accid", "bloqu", "derrum", "inunda", "explos", "sismo", "temblor", "choque", "vuelco", "crecida", "riada", "desliz", "desborde"))), "")
    dis_f = [w for w in extra if w not in GENERICAS][:2]
    dis_t = sorted((w for w in base if w not in GENERICAS), key=lambda w: (-len(w), w))[:2]
    q = []
    for lista in (dis_f, dis_t):
        if lista:
            c = " ".join(([ev] if ev else []) + lista)
            if c not in q:
                q.append(c)
    return q


# ------------------------------------------------------------------ LECTOR
def _indices(docs):
    """Notas con enlace que el sistema ya conoce, por id de nota (data.json, prensa_medios.json, tránsito) y eventos unificados por id."""
    notas = {}
    for f in ("data.json", "prensa_medios.json"):
        for e in _j(os.path.join(docs, f), {}).get("eventos", []):
            if (e.get("url") or "").startswith("http"):
                notas[e["id"]] = {"medio": e.get("fuente") or "", "titulo": _sin_medio(e.get("titulo")), "url": e["url"], "ts": e.get("ts") or 0}
    for t in _j(os.path.join(docs, "transito.json"), {}).get("hechos", []):
        for n in t.get("notas", []):
            if (n.get("url") or "").startswith("http"):
                notas[str(n["id"])] = {"medio": n.get("medio") or "", "titulo": n.get("titulo") or "", "url": n["url"], "ts": n.get("ts") or 0}
    ev = {e["id"]: e for e in _j(os.path.join(docs, "eventos_unificados.json"), {}).get("eventos", []) if e.get("origen") == "prensa"}
    return notas, ev


def conocidas(h, notas, ev):
    """Notas con enlace del hecho que ya están en la base (los enlaces del hecho, los eventos que lo forman y sus alias) y las huellas de titular de todas sus notas."""
    out, vistos, huellas = [], set(), []
    for x in h.get("en") or []:
        if (x.get("u") or "").startswith("http") and x["u"] not in vistos:
            vistos.add(x["u"]); out.append({"medio": x.get("m") or "", "titulo": "", "url": x["u"], "ts": 0, "origen": "sistema"})
    for i in h.get("ids") or []:
        e = ev.get(i)
        ids = [i] + list((e or {}).get("alias") or [])
        for n in (e or {}).get("notas") or []:
            if isinstance(n, (list, tuple)) and len(n) > 2 and isinstance(n[2], str):
                huellas.append(n[2])
        if e:
            huellas.append(e.get("titulo") or "")
        for j in ids:
            n = notas.get(j)
            if n and n["url"] not in vistos:
                vistos.add(n["url"]); out.append(dict(n, origen="sistema"))
    return out, huellas


def _rss_busqueda(q, d0, d1):
    import tema
    return tema._rss(q, d0, d1, None)


def buscar(h, notas, ev, ahora, rss=None, log=print):
    """Búsqueda dirigida del hecho: notas que el sistema ya tiene + Google Noticias con las palabras del hecho. Devuelve candidatas ordenadas por relevancia."""
    rss = rss or _rss_busqueda
    ya, huellas = conocidas(h, notas, ev)
    base, extra = claves_del_hecho(h, huellas)
    cand, vistos = [], set()
    for n in ya:
        n["rel"] = 9                                           # ya pertenecen al hecho por construcción
        cand.append(n); vistos.add(n["url"])
    d0 = dt.datetime.fromtimestamp(max(0, h["ts"] / 1000 - 86400), tz=TZ)
    d1 = dt.datetime.fromtimestamp(ahora / 1000, tz=TZ) + dt.timedelta(days=1)
    errores = []
    for q in consultas(h, base, extra):
        try:
            res = rss(q, d0, d1)
        except Exception as e:
            errores.append(f"{q!r}: {type(e).__name__} {str(e)[:60]}"); continue
        for r in res:
            tit = _sin_medio(r["titulo"])
            if r["url"] in vistos or not es_del_hecho(tit, base, extra):
                continue
            if r["ts"] < h["ts"] - DIA:
                continue
            vistos.add(r["url"])
            n, d = relevancia(tit, base, extra)
            cand.append({"medio": r.get("fuente") or "", "titulo": tit, "url": r["url"], "ts": r["ts"], "origen": "búsqueda", "rel": n + d})
    cand.sort(key=lambda n: (-n.get("rel", 0), n.get("ts") or 0))
    return cand, errores


def _fecha_pub(html):
    m = re.search(r'<meta[^>]+(?:property|name)=["\'](?:article:published_time|og:article:published_time|datePublished|pubdate)["\'][^>]+content=["\']([^"\']+)', html or "", re.I)
    if not m:
        m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', html or "")
    if m:
        try:
            d = dt.datetime.fromisoformat(m.group(1).strip().replace("Z", "+00:00"))
            if d.tzinfo is None:
                d = d.replace(tzinfo=TZ)
            return int(d.timestamp() * 1000)
        except Exception:
            return 0
    return 0


def leer(n, fin):
    """Descarga una nota: texto completo + fotografía principal. Nunca lanza excepción. El texto queda en memoria."""
    r = dict(n, texto="", imagen="", estado="")
    if time.time() > fin:
        r["estado"] = "sin leer (tiempo agotado)"; return r
    try:
        import informe_hecho as ih
        import transito as T
        real, msg = ih.resolver(n["url"])
        if not real:
            r["estado"] = "sin enlace real: " + (msg or "")[:80]; return r
        html, final = ih.descargar(real, tiempo=15)
        t = (ih.texto_principal(html) or "").strip()
        r["url"] = final or real
        r["imagen"] = T._og_image(html or "")
        pub = _fecha_pub(html)
        if pub:
            r["ts_pub"] = pub
        if not r.get("titulo"):
            m = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', html or "", re.I)
            r["titulo"] = _sin_medio((m.group(1) if m else "").replace("&amp;", "&").replace("&quot;", '"').replace("&#039;", "'"))[:200]
        if len(t) >= 400:
            r["texto"] = t; r["estado"] = "texto completo"
        elif len(t) >= 150:
            r["texto"] = t; r["estado"] = "texto parcial"
        else:
            r["estado"] = "solo titular (la página no entregó el texto)"
    except Exception as e:
        r["estado"] = f"no se pudo abrir la nota ({type(e).__name__} {str(e)[:50]})"
    return r


def clave_medio(nombre):
    try:
        import triangulacion as TRI
        return TRI.clave_medio(nombre) or norm(nombre)
    except Exception:
        return norm(nombre)


def reunir(h, cand, fin, leer_fn=leer, workers=6, max_leer=30):
    """Lee en paralelo las candidatas hasta tener MAX_NOTAS con texto de medios distintos (o hasta agotar el tiempo). Devuelve las notas leídas, en orden cronológico."""
    ok, titulares, medios = [], [], set()
    parada = {"v": False}

    def uno(n):
        if parada["v"]:
            return None
        return leer_fn(n, fin)
    pend = [n for n in cand][:max_leer]
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        fut = [ex.submit(uno, n) for n in pend]
        for f in cf.as_completed(fut):
            try:
                r = f.result()
            except Exception:
                continue
            if not r:
                continue
            k = clave_medio(r.get("medio"))
            if r.get("texto"):
                if k in medios:
                    continue
                medios.add(k); ok.append(r)
                if len(ok) >= MAX_NOTAS:
                    parada["v"] = True
            elif r.get("titulo") and k not in medios:
                titulares.append(r)
            if time.time() > fin:
                parada["v"] = True
    vistos = {clave_medio(r.get("medio")) for r in ok}
    tit = []
    for r in titulares:
        k = clave_medio(r.get("medio"))
        if k not in vistos and len(tit) < MAX_SOLO_TITULAR:
            vistos.add(k); tit.append(r)
    todas = ok + tit
    todas.sort(key=lambda r: (r.get("ts_pub") or r.get("ts") or 0, r.get("medio") or "", r.get("url") or ""))   # orden estable aunque lleguen en otro orden
    return todas


CLAVES_DATO = re.compile(r"herid|lesion|fallec|muert|victim|hospital|clinica|trasladad|atendid|atencion medica|evacu|damnific|desalojad|intoxic|quemadur|inhal|causa|origen|investig|fiscal|"
                         r"bombero|policia|alcaldia|gobernacion|defensa civil|sedes|coronel|comandante|capitan|teniente|director|secretari|ministro|vocero|declar|afirm|explic|"
                         r"indic|aseguro|control|sofoc|apag|extingu|dano|perdida|bolivianos|dolares|hectarea|metros|litros|toneladas|riesgo|explosi")


def extracto(texto, tope=2400, cabeza=900):
    """Cabeza de la nota + las frases con datos duros (heridos, hospitales, instituciones, declaraciones, causa), en su orden original."""
    t = re.sub(r"\s+", " ", texto or "").strip()
    if len(t) <= tope:
        return t
    frases = re.split(r"(?<=[.!?])\s+", t)
    usados, n = set(), 0
    for i, f in enumerate(frases):
        if n + len(f) > cabeza and usados:
            break
        usados.add(i); n += len(f) + 1
    for i, f in enumerate(frases):
        if i not in usados and CLAVES_DATO.search(norm(f)) and n + len(f) <= tope:
            usados.add(i); n += len(f) + 1
    return " ".join(frases[i] for i in sorted(usados))


# ------------------------------------------------------------------ REDACTOR
def armar_prompt(h, notas, tope, ahora):
    por = max(700, min(2600, tope // max(1, sum(1 for n in notas if n.get("texto")) or 1)))
    partes = []
    for i, n in enumerate(notas, 1):
        cab = f"[{i}] {n.get('medio') or 'medio'} · {_local(n.get('ts_pub') or n.get('ts'))} · «{n.get('titulo') or ''}»"
        cuerpo = extracto(n["texto"], por) if n.get("texto") else "(solo se conoce el titular)"
        partes.append(cab + "\n" + cuerpo)
    lug = h.get("lu") or ""
    return (f"HECHO SEGÚN EL SISTEMA: {h.get('ti')} · tipo: {h.get('t')}/{h.get('s')} · lugar: {lug} · primera nota: {_local(h.get('ts'))} · última: {_local(h.get('tu'))}\n"
            f"Ahora (Bolivia): {_local(ahora)}\n\nNOTAS DE PRENSA (hora de Bolivia):\n\n" + "\n\n".join(partes) + "\n\nEsquema JSON de la respuesta:\n" + ESQUEMA)


def parsear(txt):
    """El modelo devuelve JSON; se tolera una cerca de código o texto alrededor."""
    s = (txt or "").strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s)
    try:
        j = json.loads(s)
    except Exception:
        i, k = s.find("{"), s.rfind("}")
        try:
            j = json.loads(s[i:k + 1]) if i >= 0 and k > i else None
        except Exception:
            j = None
    return j if isinstance(j, dict) else None


# ------------------------------------------------------------------ VERIFICADOR
NUM = {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14,
       "quince": 15, "veinte": 20, "treinta": 30, "cuarenta": 40, "cincuenta": 50, "cien": 100, "ciento": 100}
MESES = set(norm("enero febrero marzo abril mayo junio julio agosto septiembre setiembre octubre noviembre diciembre lunes martes miercoles jueves viernes sabado domingo").split())
FUNCION = set(norm("""segun ademas tambien mientras durante despues antes entre sobre hacia desde hasta porque aunque donde cuando cuyo cuya estos estas ellos ellas
informo indico senalo explico afirmo aseguro manifesto agrego dijo detallo precisaron reporto reportaron informaron indicaron senalaron nota notas medio medios
hecho hechos ocurrio ocurrido ocurrieron momento personas persona lugar zona area parte forma tiempo horas hora minutos dias semana""").split())


def _num_norm(x):
    x = x.replace(",", ".")
    try:
        f = float(x)
        return str(int(f)) if f == int(f) else str(f)
    except Exception:
        return x


def numeros(t, fuente=False):
    """Cifras de un texto: dígitos (sin separador de miles) y número en palabras (de «dos» en adelante). En una nota fuente, «un/una/uno» cuenta como 1."""
    s = re.sub(r"(?<=\d)[.,](?=\d{3}(?!\d))", "", t or "")
    out = {_num_norm(x) for x in re.findall(r"\d+(?:[.,]\d+)?", s)}
    for w in norm(s).split():
        if w in NUM:
            out.add(str(NUM[w]))
        elif fuente and w in ("un", "uno", "una"):
            out.add("1")
    return out


def _fechas_permitidas(ts_list):
    """Día, mes y año de la publicación de las notas citadas (y el día anterior): el redactor puede escribir «el 21 de diciembre» sin que el texto lo repita."""
    out = set()
    for ts in ts_list:
        if not ts:
            continue
        d = dt.datetime.fromtimestamp(ts / 1000, tz=TZ)
        for x in (d, d - dt.timedelta(days=1)):
            out |= {str(x.day), str(x.month), str(x.year), f"{x.hour}", f"{x.minute}"}
    return out


NEGACION = re.compile(r"\b(sin|ningun[oa]?|no\s+(?:se\s+)?(?:reporto|reportaron|reportan|registro|registraron|registran|hubo|hay|existen|tuvo|tienen|habia|dejo|dejaron|causo|causaron|produjo|lamento|lamentan|informo|han\s+reportado)|"
                      r"sin\s+victimas|sin\s+heridos|cero)\b.{0,60}\b(herid|victim|fallec|muert|lesion|damnific|evacu|afectad|persona|desgracia)", re.S)


def _corpus(n):
    t = norm((n.get("titulo") or "") + " " + (n.get("texto") or ""))
    return {"norm": t, "pal": set(t.split()), "raices": {w[:6] for w in t.split() if len(w) >= 6},
            "nums": numeros((n.get("titulo") or "") + " " + (n.get("texto") or ""), fuente=True), "neg": bool(NEGACION.search(t))}


def _propios(t, primera=False):
    """Palabras con mayúscula inicial que no abren frase: nombres de personas, hospitales, instituciones y lugares. Con primera=True también la primera palabra (un nombre propio suelto)."""
    out = []
    for frase in re.split(r"(?<=[.!?;:])\s+|\n", t or ""):
        pal = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]+", frase)
        for i, w in enumerate(pal):
            if (i or primera) and len(w) > 2 and w[0].isupper() and not w.isdigit():
                k = norm(w)
                if k and k not in MESES:
                    out.append(k)
    return out


def _citas(n, N):
    """Números de nota citados, válidos (1..N). Tolera un entero suelto, una lista, o cifras escritas como texto («1», «[1, 2]»)."""
    if isinstance(n, str):
        n = [int(x) for x in re.findall(r"\d+", n)[:12]]
    elif isinstance(n, (int, float)) and not isinstance(n, bool):
        n = [n]
    if not isinstance(n, list):
        return []
    out = set()
    for x in n[:20]:
        if isinstance(x, str) and x.strip().isdigit():
            x = int(x.strip())
        if isinstance(x, (int, float)) and not isinstance(x, bool) and 1 <= int(x) <= N:
            out.add(int(x))
    return sorted(out)


def _revisar_texto(t, cit, corp, meta, notas, minimo=0.5):
    """(¿aceptada?, motivo). Cada cifra, cada nombre propio y la mayoría de las palabras de la afirmación deben estar en las notas que cita."""
    if not isinstance(t, str) or len(t.strip()) < 8:
        return False, "vacía"
    if not cit:
        return False, "sin nota citada"
    fuente_n = set().union(*(corp[i]["nums"] for i in cit)) | _fechas_permitidas([notas[i - 1].get("ts_pub") or notas[i - 1].get("ts") for i in cit]) | meta["nums"]
    pal = set().union(*(corp[i]["pal"] for i in cit)) | meta["pal"]
    for x in numeros(t):
        if x not in fuente_n:
            return False, f"la cifra {x} no está en la(s) nota(s) {cit}"
    for p in _propios(t):
        if not _en_vocabulario(p, pal):
            return False, f"«{p}» no aparece en la(s) nota(s) {cit}"
    raices = set().union(*(corp[i]["raices"] for i in cit)) | meta["raices"]
    cont = [w for w in norm(t).split() if len(w) >= 7 and w not in FUNCION and w not in MESES and not w.isdigit()]
    if len(cont) >= 4:
        ap = sum(1 for w in cont if w[:6] in raices)
        if ap / len(cont) < minimo:
            return False, f"solo {ap} de {len(cont)} palabras clave están en la(s) nota(s) {cit}"
    return True, ""


def _en_vocabulario(p, pal):
    return p in pal or any(_igual(p, q) for q in pal if abs(len(q) - len(p)) <= 1)


def _titulo_ok(tit, meta, corp, h):
    """Titular del modelo solo si sus cifras y nombres propios salen de las notas o del hecho; si no, el titular del sistema."""
    base = (h.get("ti") or "")[:140]
    if not isinstance(tit, str) or len(tit.strip()) < 8:
        return base
    pal = set(meta["pal"]).union(*(c["pal"] for c in corp.values()))
    nums = set(meta["nums"]).union(*(c["nums"] for c in corp.values()))
    if any(not _en_vocabulario(p, pal) for p in _propios(tit)) or any(x not in nums for x in numeros(tit)):
        return base
    return tit.strip()[:140]


def verificar(j, notas, h):
    """Devuelve (informe_limpio, advertencias, (aceptadas, total)). Descarta lo que las notas citadas no respaldan; nada se corrige a ojo."""
    N = len(notas)
    corp = {i: _corpus(n) for i, n in enumerate(notas, 1)}
    meta_t = norm(f"{h.get('ti')} {h.get('lu')} {h.get('t')} {h.get('s')} {' '.join(h.get('d') or [])} bolivia boliviano boliviana bolivianos")
    meta = {"pal": set(meta_t.split()), "raices": {w[:6] for w in meta_t.split() if len(w) >= 6}, "nums": set()}
    adv, cont = [], {"ac": 0, "tot": 0}
    out = {}

    def ver(item, etiqueta, minimo=0.5):
        cont["tot"] += 1
        if not isinstance(item, dict):
            adv.append(f"{etiqueta}: formato inválido"); return None
        cit = _citas(item.get("n"), N)
        ok, mot = _revisar_texto(item.get("t"), cit, corp, meta, notas, minimo)
        if not ok:
            adv.append(f"{etiqueta} descartada: {mot} — «{str(item.get('t'))[:90]}»"); return None
        cont["ac"] += 1
        return {"t": re.sub(r"\s+", " ", item["t"]).strip()[:600], "n": cit}

    out["titulo"] = _titulo_ok(j.get("titulo"), meta, corp, h)
    for k in LISTAS:
        lst = j.get(k)
        res = []
        for it in (lst if isinstance(lst, list) else [])[:12]:
            if k == "declaraciones":
                cont["tot"] += 1
                if not isinstance(it, dict):
                    continue
                cit = _citas(it.get("n"), N)
                cita = re.sub(r"\s+", " ", str(it.get("cita") or "")).strip().strip("«»\"“”")
                quien = re.sub(r"\s+", " ", str(it.get("quien") or "")).strip()
                if len(cita) < 15 or len(cita) > 260 or not cit:
                    adv.append(f"declaración descartada (cita ausente o fuera de medida) — «{cita[:70]}»"); continue
                if not any(norm(cita) in corp[i]["norm"] for i in cit):
                    adv.append(f"declaración descartada: la cita no es literal en la(s) nota(s) {cit} — «{cita[:70]}»"); continue
                pal = set().union(*(corp[i]["pal"] for i in cit))
                if not quien or any(not _en_vocabulario(p, pal) for p in _propios(quien, primera=True)):
                    adv.append(f"declaración descartada: «{quien[:60]}» no aparece en la(s) nota(s) {cit}"); continue
                cont["ac"] += 1
                res.append({"quien": quien[:120], "cita": cita, "n": cit})
            else:
                r = ver(it, k + (" (hito)" if k == "cronologia" else ""))
                if r:
                    if k == "cronologia":
                        r["h"] = re.sub(r"\s+", " ", str(it.get("h") or "")).strip()[:40]
                    res.append(r)
        out[k] = res
    a = j.get("afectacion") if isinstance(j.get("afectacion"), dict) else {}
    af = {}
    for k in CIFRAS:
        it = a.get(k) if isinstance(a.get(k), dict) else {}
        v = it.get("v")
        cit = _citas(it.get("n"), N)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 or v > 100000 or not cit:
            af[k] = {"v": None}
            continue
        v = int(v)
        cont["tot"] += 1
        en = [i for i in cit if corp[i]["neg"]] if v == 0 else [i for i in cit if str(v) in corp[i]["nums"]]
        if not en:
            adv.append(f"afectación «{k}» = {v} descartada: la(s) nota(s) {cit} no lo dicen" + (" (un cero solo se acepta si la nota dice que no hubo)" if v == 0 else ""))
            af[k] = {"v": None}
            continue
        cont["ac"] += 1
        af[k] = {"v": v, "t": re.sub(r"\s+", " ", str(it.get("t") or "")).strip()[:300], "n": en}
    af["danos"] = [r for r in (ver(x, "daño") for x in (a.get("danos") if isinstance(a.get("danos"), list) else [])[:8]) if r]
    out["afectacion"] = af
    c = j.get("causa") if isinstance(j.get("causa"), dict) else {}
    est = norm(c.get("estado")) if isinstance(c.get("estado"), str) else ""
    est = {"determinada": "determinada", "en investigacion": "en investigación"}.get(est, "no informada")
    cc = ver(c, "causa") if est != "no informada" and c.get("t") else None
    out["causa"] = {"estado": est if cc else "no informada", "t": cc["t"] if cc else "", "n": cc["n"] if cc else []}
    s_ = j.get("situacion_actual") if isinstance(j.get("situacion_actual"), dict) else {}
    ss = ver(s_, "situación actual") if s_.get("t") else None
    out["situacion_actual"] = ss or {"t": "", "n": []}
    out["ignoradas"] = _citas(j.get("ignoradas"), N)
    return out, adv, (cont["ac"], cont["tot"])


# ------------------------------------------------------------------ orquestación
IMAGEN_MALA = re.compile(r"logo|default|placeholder|sprite|icon|avatar|blank|noimage|no-image|share[_-]?default|favicon|banner|portada[_-]?default", re.I)


def imagenes(notas):
    """Fotografías (og:image) de las notas leídas: máximo 6, una por medio, sin logos ni repetidas. Solo se enlazan, con su crédito."""
    out, vistos, medios = [], set(), set()
    for i, n in enumerate(notas, 1):
        u = n.get("imagen") or ""
        k = clave_medio(n.get("medio"))
        base = u.split("?")[0].rsplit("/", 1)[-1]
        if not u.startswith("http") or IMAGEN_MALA.search(u) or u in vistos or base in vistos or k in medios:
            continue
        vistos |= {u, base}; medios.add(k)
        out.append({"u": u, "medio": n.get("medio") or "", "n": i})
        if len(out) >= 6:
            break
    return out


def _llamar_modelo(h, notas, ahora, fin, llamar=None, clave=None):
    """Gemini primero con las notas completas; si no responde, GitHub Models con un extracto menor. Devuelve (texto, modelo, error)."""
    import agente_ia as A
    clave = clave if clave is not None else os.environ.get("GEMINI_API_KEY", "").strip()
    if llamar:
        return llamar(armar_prompt(h, notas, EVIDENCIA_GEMINI, ahora), armar_prompt(h, notas, EVIDENCIA_GITHUB, ahora))
    err = ""
    if clave:
        t, m, e = A._llamar(clave, armar_prompt(h, notas, EVIDENCIA_GEMINI, ahora), t=75, fin=fin, sis=SISTEMA, salida=5000)
        if t:
            return t, m, ""
        err = e
    tok = A._token_github()
    if tok and time.time() < fin:
        t, m, e = A._llamar_github(tok, armar_prompt(h, notas, EVIDENCIA_GITHUB, ahora), t=75, fin=fin, sis=SISTEMA, salida=3500)
        if t:
            return t, m, ""
        err = " · ".join(x for x in (err, e) if x)
    return "", "", err or "sin proveedor de IA"


def generar_uno(h, docs_idx, ahora, fin, buscar_fn=buscar, leer_fn=leer, llamar=None, rss=None, clave=None, log=print):
    """Lector → redactor → verificador para un hecho. Devuelve (informe | None, diagnóstico)."""
    notas_i, ev_i = docs_idx
    diag = {"id": h["id"]}
    cand, errores = buscar_fn(h, notas_i, ev_i, ahora, rss=rss, log=log)
    diag["candidatas"] = len(cand)
    if errores:
        diag["errores_busqueda"] = errores
    leidas = reunir(h, cand, min(fin, time.time() + 110), leer_fn=leer_fn)
    con_texto = [n for n in leidas if n.get("texto")]
    diag["leidas"] = len(con_texto)
    diag["solo_titular"] = len(leidas) - len(con_texto)
    if len(con_texto) < 2:
        diag["error"] = f"solo {len(con_texto)} nota(s) con texto legible: no alcanza para un informe"
        diag["estados"] = [n.get("estado") for n in leidas][:8]
        return None, diag
    txt, modelo, err = _llamar_modelo(h, leidas, ahora, fin, llamar=llamar, clave=clave)
    diag["modelo"] = modelo
    if not txt:
        diag["error"] = "el modelo no respondió: " + (err or "")[:200]
        return None, diag
    j = parsear(txt)
    if not j:
        diag["error"] = "la respuesta del modelo no es JSON"; diag["crudo"] = txt[:600]
        return None, diag
    inf, adv, (ac, tot) = verificar(j, leidas, h)
    diag["afirmaciones"] = tot; diag["aceptadas"] = ac; diag["advertencias"] = len(adv)
    if not inf["resumen"]:
        diag["error"] = "ninguna afirmación del resumen pasó la verificación"; diag["advertencias_detalle"] = adv[:8]
        return None, diag
    huella = hashlib.sha1("|".join(sorted(n["url"] for n in leidas)).encode()).hexdigest()[:12]
    inf.update({"id": h["id"], "generado": ahora, "modelo": modelo, "huella": huella, "n_hecho": h.get("n", 0), "m_hecho": h.get("m", 0), "tu": h.get("tu", 0),
                "notas": [{"n": i, "medio": n.get("medio") or "", "titulo": (n.get("titulo") or "")[:200], "url": n["url"], "ts": n.get("ts_pub") or n.get("ts") or 0,
                           "estado": n.get("estado") or "", "largo": len(n.get("texto") or "")} for i, n in enumerate(leidas, 1)],
                "imagenes": imagenes(leidas), "advertencias": adv[:15], "verificacion": {"afirmaciones": tot, "aceptadas": ac}})
    return inf, diag


def candidatos(hechos, informes, ahora, solo=None, forzar=False):
    """Hechos que necesitan informe, los más importantes primero: ≥3 medios, o víctimas, con actividad en las últimas 72 h."""
    out = []
    for h in hechos:
        if solo and h["id"] != solo:
            continue
        if not solo and (h["tu"] < ahora - VENTANA_H * 3600000 or not (h.get("m", 0) >= 3 or h.get("fal", 0) > 0 or h.get("her", 0) >= 3)):
            continue
        e = informes.get(h["id"])
        if e and not forzar:
            ult = e.get("intento", 0)
            if ult and (ahora - ult < REINTENTO_MIN * 60000 or (e.get("intentos", 0) >= MAX_INTENTOS and ahora - ult < 6 * 3600000)):
                continue                                       # un intento fallido no se repite en cada ciclo
            if e.get("resumen") is not None:
                edad = ahora - e.get("generado", 0)
                nuevas = h.get("n", 0) - e.get("n_hecho", 0)
                if edad < PERIODO_MIN * 60000:
                    continue
                if nuevas < NUEVAS_PARA_REHACER and edad < EDAD_MAX_H * 3600000:
                    continue
                if nuevas <= 0 and h["tu"] <= e.get("tu", 0):
                    continue
        puntos = h.get("m", 0) * 3 + min(h.get("n", 0), 60) + h.get("fal", 0) * 6 + h.get("her", 0) * 2 + (4 if h.get("dec") else 0) - (ahora - h["tu"]) / 3600000 / 6
        out.append((-puntos, h))
    out.sort(key=lambda x: x[0])
    return [h for _, h in out]


def _escribir(ruta, obj):
    tmp = ruta + ".tmp"
    json.dump(obj, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, ruta)


def actualizar(docs, log=print, ahora=None, solo=None, forzar=False, clave=None, llamar=None, buscar_fn=buscar, leer_fn=leer, rss=None):
    """Genera (o renueva) los informes IA de los hechos que lo necesitan y escribe docs/informes_ia.json. Nunca lanza excepción hacia el ciclo."""
    t0 = time.time()
    ahora = ahora or int(time.time() * 1000)
    ruta = os.path.join(docs, "informes_ia.json")
    previo = _j(ruta, {})
    informes = dict(previo.get("informes") or {})
    import agente_ia as A
    clave = clave if clave is not None else os.environ.get("GEMINI_API_KEY", "").strip()
    est = {"modelo": (previo.get("estado") or {}).get("modelo", ""), "error": "", "clave": bool(clave), "github_models": bool(A._token_github()), "procesados": 0, "pendientes": 0, "segundos": 0, "diagnostico": []}
    if not (clave or A._token_github() or llamar):
        est["error"] = "sin clave de IA (GEMINI_API_KEY) ni GitHub Models: no se redactan informes"
        _guardar(ruta, previo, informes, est, ahora)
        return est["error"]
    hechos = _j(os.path.join(docs, "hechos.json"), {}).get("hechos", [])
    cand = candidatos(hechos, informes, ahora, solo=solo, forzar=forzar)
    est["pendientes"] = len(cand)
    fin = t0 + TOPE_S
    idx = _indices(docs) if cand else ({}, {})
    hechos_ok = 0
    for h in cand[:max(MAX_POR_CICLO, 1) if not solo else 1]:
        if fin - time.time() < 100:
            break
        try:
            inf, diag = generar_uno(h, idx, ahora, fin, buscar_fn=buscar_fn, leer_fn=leer_fn, llamar=llamar, rss=rss, clave=clave, log=log)
        except Exception as e:
            inf, diag = None, {"id": h["id"], "error": f"{type(e).__name__} {str(e)[:120]}"}
        est["procesados"] += 1
        est["diagnostico"].append({k: v for k, v in diag.items() if k != "id"} | {"hecho": h["id"], "titulo": (h.get("ti") or "")[:80]})
        if inf:
            informes[h["id"]] = inf; est["modelo"] = inf["modelo"]; hechos_ok += 1
            log(f"  informe IA «{h['ti'][:60]}»: {diag.get('leidas')} notas leídas, {diag.get('aceptadas')}/{diag.get('afirmaciones')} afirmaciones verificadas ({inf['modelo']})")
        else:
            e = informes.get(h["id"]) or {}
            if e.get("resumen") is not None:                   # se conserva el informe anterior; solo se anota el intento
                informes[h["id"]] = dict(e, intento=ahora, intentos=e.get("intentos", 0) + 1, error=diag.get("error", ""))
            else:
                informes[h["id"]] = {"id": h["id"], "estado": "error", "error": diag.get("error", ""), "intento": ahora, "intentos": e.get("intentos", 0) + 1,
                                     "tu": h.get("tu", 0), "generado": 0, "n_hecho": 0}
            est["error"] = diag.get("error", "")
            log(f"  informe IA «{h['ti'][:60]}»: {diag.get('error')}")
    est["segundos"] = round(time.time() - t0)
    _podar(informes, ahora)
    _guardar(ruta, previo, informes, est, ahora)
    return f"{hechos_ok} informe(s) redactado(s) y verificado(s), {len(cand) - est['procesados']} pendiente(s), {len([i for i in informes.values() if i.get('resumen')])} en total" + (f" · último error: {est['error']}" if est["error"] else "")


def _podar(informes, ahora):
    for k in [k for k, v in informes.items() if v.get("tu", 0) < ahora - RETENCION_DIAS * DIA]:
        informes.pop(k)
    if len(informes) > MAX_INFORMES:
        for k in sorted(informes, key=lambda k: informes[k].get("generado", 0))[:len(informes) - MAX_INFORMES]:
            informes.pop(k)


def _guardar(ruta, previo, informes, est, ahora):
    nuevo = {"estado": est, "informes": informes}
    ant = {"estado": dict(previo.get("estado") or {}, segundos=0), "informes": previo.get("informes") or {}}
    if json.dumps({"estado": dict(est, segundos=0), "informes": informes}, sort_keys=True, ensure_ascii=False) == json.dumps(ant, sort_keys=True, ensure_ascii=False):
        return
    _escribir(ruta, dict(nuevo, generado=ahora))


def actualizar_seguro(docs, log=print, **kw):
    """Para el ciclo principal: nunca lanza excepción y nunca lo retiene más de TOPE_S + 40 s (si el modelo o una página se cuelgan, el ciclo sigue sin el informe)."""
    res = {}

    def f():
        try:
            res["m"] = actualizar(docs, log=log, **kw)
        except Exception as e:
            res["m"] = f"error {type(e).__name__} {str(e)[:100]}"
    th = threading.Thread(target=f, daemon=True)
    th.start()
    th.join(TOPE_S + 40)
    return res.get("m") or "tiempo agotado: el ciclo sigue sin el informe IA"


if __name__ == "__main__":
    import sys
    a = sys.argv[1:]
    solo = a[a.index("--hecho") + 1] if "--hecho" in a else None
    docs = os.path.join(AQUI, "docs")
    print(actualizar(docs, solo=solo or None, forzar="--forzar" in a))
    est = _j(os.path.join(docs, "informes_ia.json"), {}).get("estado", {})
    for d in est.get("diagnostico", []):                      # lo que se ve en el registro de la ejecución
        print("  ·", json.dumps(d, ensure_ascii=False)[:1500])
