# -*- coding: utf-8 -*-
"""Recuperación de información epidemiológica desde plataformas institucionales de Bolivia y de fuera, SIN esperar a que estén «abiertas».

Para cada fuente se prueban, en orden, un RSS (el indicado o el que la propia página anuncie), el listado de enlaces de la página y, si el enlace
es un PDF (boletines semanales), se descarga y se lee con pypdf para sacar enfermedades, departamentos y frases clave.
Cada fuente deja su estado (cuántos ítems, error) en est["fuentes"]; lo que no responda se ve ahí y se corrige o se retira.
Límites honestos: los portales que cargan con JavaScript o bloquean a servidores quedan «sin lectura» (no se inventa nada); los PDF escaneados sin texto
no se leen; el resumen son frases del propio documento, no interpretación."""
import re, io, ssl, time, json, datetime, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
DEPS = ["La Paz", "Cochabamba", "Santa Cruz", "Oruro", "Potosí", "Chuquisaca", "Tarija", "Beni", "Pando"]
ENFERMEDADES = ["dengue", "chikungunya", "zika", "oropouche", "sarampión", "rubéola", "fiebre amarilla", "malaria", "paludismo", "leishmaniasis", "chagas", "rabia", "tos ferina", "tosferina",
                "difteria", "influenza", "gripe aviar", "h5n1", "covid", "virus sincicial", "neumonía", "diarrea", "cólera", "hepatitis", "leptospirosis", "hantavirus", "encefalitis",
                "fiebre aftosa", "botulismo", "mpox", "viruela símica", "poliomielitis", "meningitis", "tuberculosis", "miasis", "ébola", "marburgo", "nipah", "carbunco", "brucelosis",
                "peste", "fiebre hemorrágica", "intoxicación", "infecciones respiratorias", "varicela", "escarlatina", "triquinosis", "fiebre tifoidea", "salmonelosis"]
RX_ENF = re.compile("|".join(re.escape(e) for e in ENFERMEDADES), re.I)
RX_DOC = re.compile(r"bolet[ií]n|boletim|alerta|actualizaci[oó]n epidemiol|situaci[oó]n epidemiol|informe epidemiol|comunicado|brote|vigilancia|epidemiol|sala situacional|dengue|sarampi|"
                    r"influenza|fiebre amarilla|rabia|aftosa|aviar|health alert|outbreak|threats report|travel (health )?notice", re.I)
RX_BOL = re.compile(r"\bBolivia\b|boliviano|\bSEDES\b|Min(isterio)? de Salud y Deportes|\bMSyD\b|\bSENASAG\b", re.I)
RX_REGION = re.compile(r"Am[eé]ricas|Sudam[eé]rica|South America|Latin America|Latinoam|Brasil|Brazil|Argentina|Per[uú]\b|Paraguay|Chile\b", re.I)
RX_CLAVE = re.compile(r"incremento|aument|brote|alerta|nuevos? casos|casos confirmados|casos de|defunci|fallec|descenso|disminuci|circulaci[oó]n|epidemi|tendencia", re.I)
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}

# ámbito: Bolivia | Región (vecinos y Américas) | Mundial. tipo: rss | pagina (listado de enlaces).
FUENTES = [
    {"id": "msd", "nombre": "Ministerio de Salud y Deportes — boletines epidemiológicos", "ambito": "Bolivia", "pagina": "https://www.minsalud.gob.bo/9104-boletines-epidemiologicos-2026"},
    {"id": "msd-ale", "nombre": "Ministerio de Salud y Deportes — alertas y comunicados", "ambito": "Bolivia", "pagina": "https://www.minsalud.gob.bo/", "feed": "https://www.minsalud.gob.bo/?format=feed&type=rss"},
    {"id": "snis-ve", "nombre": "SNIS-VE — boletines de vigilancia epidemiológica", "ambito": "Bolivia", "t": 45, "paginas": ["https://snis.minsalud.gob.bo/publicaciones/98-vigilancia-epidemiologica", "https://snis.minsalud.gob.bo/publicaciones", "https://snis.minsalud.gob.bo/"]},
    # --- SEDES de los 9 departamentos (direcciones indicadas por el Dr. Quispe, 05/12/2026); «dep» ubica sus documentos en el departamento aunque el texto no lo nombre ---
    {"id": "sedes-lp", "grupo": "sedes", "dep": "La Paz", "nombre": "SEDES La Paz (incluye SERES El Alto)", "ambito": "Bolivia", "paginas": ["https://sedeslapaz.gob.bo/", "https://www.sedeslapaz.gob.bo/"]},
    {"id": "sedes-cbba", "grupo": "sedes", "dep": "Cochabamba", "nombre": "SEDES Cochabamba", "ambito": "Bolivia", "paginas": ["https://www.sedescochabamba.gob.bo/", "https://sedescochabamba.gob.bo/"]},
    {"id": "sedes-scz", "grupo": "sedes", "dep": "Santa Cruz", "nombre": "SEDES Santa Cruz", "ambito": "Bolivia", "paginas": ["https://sedescz.gob.bo/", "https://ciudadano.santacruz.gob.bo/sedes/servicios", "https://ciudadano.santacruz.gob.bo/sedes"]},
    {"id": "sedes-oru", "grupo": "sedes", "dep": "Oruro", "nombre": "SEDES Oruro (Epidemiología e Investigación)", "ambito": "Bolivia", "paginas": ["https://www.sedesoruro.gob.bo/", "https://sedesoruro.gob.bo/"]},
    {"id": "sedes-pot", "grupo": "sedes", "dep": "Potosí", "nombre": "SEDES Potosí", "ambito": "Bolivia", "paginas": ["https://www.sedespotosi.gob.bo/", "https://sedespotosi.gob.bo/"]},
    {"id": "sedes-chu", "grupo": "sedes", "dep": "Chuquisaca", "nombre": "SEDES Chuquisaca (Vigilancia WEB y SDIS-WEB)", "ambito": "Bolivia", "paginas": ["https://sedeschuquisaca.gob.bo/", "https://www.sedeschuquisaca.gob.bo/"]},
    {"id": "sedes-tja", "grupo": "sedes", "dep": "Tarija", "nombre": "SEDES Tarija", "ambito": "Bolivia", "paginas": ["https://www.tarija.gob.bo/gobierno/servicios-departamentales/sedes", "https://tarija.gob.bo/gobierno/servicios-departamentales/sedes"]},
    {"id": "sedes-ben", "grupo": "sedes", "dep": "Beni", "nombre": "SEDES Beni", "ambito": "Bolivia", "paginas": ["https://beni.gob.bo/unidades-desconcentradas", "https://www.beni.gob.bo/unidades-desconcentradas"]},
    {"id": "sedes-pan", "grupo": "sedes", "dep": "Pando", "nombre": "SEDES Pando", "ambito": "Bolivia", "paginas": ["https://pando.gob.bo/sedes/", "https://www.pando.gob.bo/sedes/"]},
    # --- entidades nacionales de vigilancia y gestión de riesgos ---
    {"id": "msd-dge", "grupo": "nacional", "nombre": "Dirección General de Epidemiología — repositorio de boletines", "ambito": "Bolivia", "t": 30, "paginas": ["https://www.minsalud.gob.bo/component/jdownloads/category/57-direccion-de-epidemiologia?Itemid=465"]},
    {"id": "msd-ugred", "grupo": "nacional", "nombre": "UGRED (Min. de Salud) — riesgos, emergencias y desastres", "ambito": "Bolivia", "t": 30, "paginas": ["https://minsalud.gob.bo/component/jdownloads/category/52-unidad-de-gestion-de-riesgos-emergencias-y-desastres?Itemid=465"]},
    {"id": "inlasa", "grupo": "nacional", "nombre": "INLASA — Instituto Nacional de Laboratorios de Salud", "ambito": "Bolivia", "paginas": ["https://www.inlasa.gob.bo/", "https://inlasa.gob.bo/"]},
    {"id": "cenetrop", "grupo": "nacional", "nombre": "CENETROP — Centro Nacional de Enfermedades Tropicales", "ambito": "Bolivia", "paginas": ["https://www.cenetrop.org.bo/", "https://cenetrop.org.bo/"]},
    {"id": "videci", "grupo": "nacional", "nombre": "VIDECI — Defensa Civil", "ambito": "Bolivia", "paginas": ["https://www.defensacivil.gob.bo/", "https://defensacivil.gob.bo/"]},
    {"id": "asuss", "grupo": "nacional", "nombre": "ASUSS — Seguridad Social de Corto Plazo", "ambito": "Bolivia", "paginas": ["https://www.asuss.gob.bo/", "https://asuss.gob.bo/"]},
    # --- organismos internacionales y cooperación ---
    {"id": "onu-bol", "grupo": "internacional", "nombre": "Sistema de las Naciones Unidas en Bolivia", "ambito": "Bolivia", "paginas": ["https://bolivia.un.org/es"]},
    {"id": "grus", "grupo": "internacional", "nombre": "GRUS — gestión del riesgo de desastres", "ambito": "Bolivia", "paginas": ["https://grus.org.bo/gestionderiesgodedesastres", "https://grus.org.bo/"]},
    {"id": "oras", "grupo": "internacional", "nombre": "ORAS-CONHU — Organismo Andino de Salud", "ambito": "Región", "paginas": ["https://www.orasconhu.org/", "https://orasconhu.org/"]},
    # --- ONG y redes humanitarias (solo se retiene lo que sea boletín, alerta o comunicado de salud; el resto de su portal no es vigilancia) ---
    {"id": "cruz-roja", "grupo": "ong", "nombre": "Cruz Roja Boliviana (perfil en la IFRC)", "ambito": "Bolivia", "paginas": ["https://www.ifrc.org/es/national-societies-directory/cruz-roja-boliviana"]},
    {"id": "practical-action", "grupo": "ong", "nombre": "Practical Action", "ambito": "Mundial", "paginas": ["https://practicalaction.org/"]},
    {"id": "senasag", "nombre": "SENASAG — sanidad animal", "ambito": "Bolivia", "pagina": "https://www.senasag.gob.bo/"},
    {"id": "ops-bol", "grupo": "internacional", "nombre": "OPS/OMS — oficina de Bolivia", "ambito": "Bolivia", "pagina": "https://www.paho.org/es/bolivia"},
    {"id": "ops-ale", "nombre": "OPS/OMS — alertas y actualizaciones epidemiológicas", "ambito": "Región", "pagina": "https://www.paho.org/es/alertas-actualizaciones-epidemiologicas"},
    {"id": "oms-don", "nombre": "OMS — Disease Outbreak News", "ambito": "Mundial", "feed": "https://www.who.int/feeds/entity/csr/don/en/rss.xml", "pagina": "https://www.who.int/emergencies/disease-outbreak-news"},
    {"id": "cdc-han", "nombre": "CDC — Health Alert Network", "ambito": "Mundial", "feed": "https://tools.cdc.gov/api/v2/resources/media/404952.rss", "pagina": "https://www.cdc.gov/han/index.html"},
    {"id": "cdc-viaje", "nombre": "CDC — avisos de salud para viajeros", "ambito": "Mundial", "feed": "https://wwwnc.cdc.gov/travel/rss/notices.xml", "pagina": "https://wwwnc.cdc.gov/travel/notices"},
    {"id": "ecdc", "nombre": "ECDC — amenazas de enfermedades transmisibles", "ambito": "Mundial", "feed": "https://www.ecdc.europa.eu/en/taxonomy/term/1310/feed", "pagina": "https://www.ecdc.europa.eu/en/publications-data/monitoring/weekly-threats-reports"},
    {"id": "promed", "nombre": "ProMED (ISID)", "ambito": "Mundial", "feed": "https://promedmail.org/feed/", "pagina": "https://promedmail.org/"},
    {"id": "cidrap", "nombre": "CIDRAP — noticias de enfermedades infecciosas", "ambito": "Mundial", "feed": "https://www.cidrap.umn.edu/news/feed", "pagina": "https://www.cidrap.umn.edu/news"},
    {"id": "arg-ben", "nombre": "Argentina — Boletín Epidemiológico Nacional", "ambito": "Región", "pagina": "https://www.argentina.gob.ar/salud/epidemiologia/boletin-epidemiologico-nacional"},
    {"id": "bra-bol", "nombre": "Brasil — boletins epidemiológicos", "ambito": "Región", "pagina": "https://www.gov.br/saude/pt-br/centrais-de-conteudo/publicacoes/boletins/epidemiologicos"},
    {"id": "per-cdc", "nombre": "Perú — CDC/MINSA alertas epidemiológicas", "ambito": "Región", "pagina": "https://www.dge.gob.pe/portal/"},
    {"id": "pry-dgvs", "nombre": "Paraguay — Vigilancia de la Salud", "ambito": "Región", "pagina": "https://dgvs.mspbs.gov.py/"},
    {"id": "chl-epi", "nombre": "Chile — Departamento de Epidemiología", "ambito": "Región", "pagina": "https://epi.minsal.cl/"},
]


GRUPOS = {"sedes": "SEDES (9 departamentos)", "nacional": "Entidades nacionales", "internacional": "Organismos internacionales y cooperación", "ong": "ONG y redes humanitarias",
          "region": "Países vecinos y región", "mundial": "Alertas mundiales"}


def grupo_de(f):
    """Grupo de una fuente para mostrarla ordenada: el indicado o, si no lo tiene, según su ámbito."""
    return f.get("grupo") or {"Bolivia": "nacional", "Región": "region", "Mundial": "mundial"}.get(f.get("ambito"), "nacional")


def _get(u, t=20, n=8_000_000, binario=False):
    """Un intento con TLS normal y otro limitado a TLS 1.2 (varios sitios del Estado fallan con el primero). Sin reintentos largos."""
    err = ""
    for tls12 in (False, True):
        c = ssl.create_default_context()
        if tls12:
            c.maximum_version = ssl.TLSVersion.TLSv1_2
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Language": "es,en;q=0.8"}), timeout=t, context=c) as r:
                b = r.read(n)
                return b if binario else b.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"HTTP {e.code}")
        except Exception as e:
            err = type(e).__name__ + ": " + str(e)[:60]
    raise RuntimeError(err)


def _limpia(h):
    h = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h or "", flags=re.S | re.I)
    import html as _h
    return _h.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip())


def fecha_de(txt):
    """Fecha ISO a partir de texto: 2026-11-24, 24/11/2026, «24 de noviembre de 2026», «20-octubre-2026», RFC 822. '' si no hay."""
    t = (txt or "").lower()
    m = re.search(r"(20\d\d)-(\d\d)-(\d\d)", t)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"(\d{1,2})[ /\-]+(?:de )?(" + "|".join(MESES) + r")[ /\-]+(?:de )?(20\d\d)", t)
    if m:
        return f"{m.group(3)}-{MESES[m.group(2)]:02d}-{int(m.group(1)):02d}"
    m = re.search(r"(\d{1,2})/(\d{1,2})/(20\d\d)", t)
    if m and 1 <= int(m.group(2)) <= 12:
        return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    m = re.search(r"(\d{1,2}) (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* (20\d\d)", t)
    if m:
        mm = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"].index(m.group(2)) + 1
        return f"{m.group(3)}-{mm:02d}-{int(m.group(1)):02d}"
    return ""


def _tag(e):
    return e.tag.rsplit("}", 1)[-1].lower()


def items_rss(xml):
    """[(titulo, enlace, fecha_iso, resumen)] de un RSS o Atom."""
    raiz = ET.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    out = []
    for it in raiz.iter():
        if _tag(it) not in ("item", "entry"):
            continue
        d = {}
        for ch in it:
            k = _tag(ch)
            if k == "link":
                d.setdefault("link", (ch.get("href") or ch.text or "").strip())
            elif k in ("title", "description", "summary", "pubdate", "published", "updated", "date", "content", "encoded"):
                d.setdefault(k, (ch.text or "").strip())
        f = fecha_de(d.get("pubdate") or d.get("published") or d.get("updated") or d.get("date") or "")
        out.append((_limpia(d.get("title", "")), d.get("link", ""), f, _limpia(d.get("description") or d.get("summary") or d.get("content") or d.get("encoded") or "")[:600]))
    return [x for x in out if x[0] and x[1]]


def items_pagina(html, base):
    """Enlaces de una página que parecen boletines, alertas o informes: [(texto, url, fecha_iso, '')], en el orden de la página (suele ser el más nuevo primero)."""
    out, vistos = [], set()
    for href, inner in re.findall(r'<a\b[^>]*?href="([^"#]+)"[^>]*>(.*?)</a>', html or "", flags=re.S | re.I):
        txt = _limpia(inner)
        h = urllib.parse.urljoin(base, href.replace("&amp;", "&"))
        es_doc = bool(re.search(r"\.pdf($|\?)|jdownloads/send|/download|/documentos/|/documents?/", h, re.I))
        if not txt or h in vistos or not h.startswith("http"):
            continue
        # un boletín o alerta real es un documento descargable, lleva fecha o número, o tiene un título largo; un ítem de menú («Epidemiológica», «Comunicados») no
        concreto = es_doc or bool(fecha_de(txt)) or bool(re.search(r"\d", txt)) or len(txt) >= 45 or bool(RX_ENF.search(txt))
        if not concreto or not (RX_DOC.search(txt) or (es_doc and RX_DOC.search(h))):
            continue
        vistos.add(h)
        out.append((txt[:220], h, fecha_de(txt) or fecha_de(urllib.parse.unquote(h)), ""))
    return out


def _descubrir_feed(html, base):
    m = re.search(r'<link[^>]+type="application/(?:rss|atom)\+xml"[^>]+href="([^"]+)"', html or "", re.I) or re.search(r'<link[^>]+href="([^"]+)"[^>]+type="application/(?:rss|atom)\+xml"', html or "", re.I)
    return urllib.parse.urljoin(base, m.group(1)) if m else ""


def resumir_pdf(b, max_pag=10):
    """Texto de un PDF → enfermedades, departamentos y frases clave (del propio documento). Sin texto (escaneado) → None."""
    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(b))
    txt = re.sub(r"\s+", " ", " ".join((p.extract_text() or "") for p in r.pages[:max_pag]))
    if len(txt) < 200:
        return None
    enf = {}
    for m in RX_ENF.finditer(txt):
        k = m.group(0).lower(); enf[k] = enf.get(k, 0) + 1
    dep = {d: len(re.findall(re.escape(d), txt)) for d in DEPS}
    frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ])", txt) if 40 < len(f) < 320 and RX_CLAVE.search(f) and RX_ENF.search(f)]
    sem = re.search(r"Semana Epidemiol[óo]gica N[º°o.]* ?(\d+)", txt, re.I)
    return {"enfermedades": [k for k, _ in sorted(enf.items(), key=lambda x: -x[1])[:8]], "departamentos": [d for d, n in sorted(dep.items(), key=lambda x: -x[1]) if n >= 2][:9],
            "frases": frases[:4], "semana": int(sem.group(1)) if sem else None, "paginas": len(r.pages), "fecha_texto": fecha_de(txt[:1500])}


def leer_fuente(f, previos):
    """Lee UNA fuente. Devuelve (items, estado). Los PDF nuevos de fuentes de Bolivia y región se descargan y se resumen (máximo 3 por fuente y ejecución)."""
    paginas = ([f["pagina"]] if f.get("pagina") else []) + list(f.get("paginas") or [])
    t0 = time.time(); est = {"nombre": f["nombre"], "ambito": f["ambito"], "grupo": grupo_de(f), "metodo": "", "leidos": 0, "error": "", "responde": False, "ultima": int(t0 * 1000),
                             "url": (paginas or [f.get("feed", "")])[0]}
    if f.get("dep"):
        est["dep"] = f["dep"]
    L, pag_err = [], ""
    if f.get("feed"):
        try:
            L = items_rss(_get(f["feed"], t=20)); est["metodo"] = "rss"; est["responde"] = True
        except Exception as e:
            pag_err = "rss: " + str(e)[:50]
    if not L and paginas:
        ult_err = ""
        for pg in paginas:       # se prueba cada dirección hasta que una entregue boletines: una que responde pero carga con JavaScript no frena a las demás
            try:
                html = _get(pg, t=f.get("t", 20))
            except Exception as e:
                ult_err = str(e)[:60]; continue
            est["responde"] = True
            L2, fd = [], _descubrir_feed(html, pg)
            if fd:
                try:
                    L2 = items_rss(_get(fd, t=20)); est["metodo"] = "rss descubierto"
                except Exception:
                    L2 = []
            if not L2:
                L2 = items_pagina(html, pg)
                if L2:
                    est["metodo"] = "enlaces de la página"
            if L2:
                L = L2; est["url"] = pg
                break
        if not L:
            est["error"] = (pag_err + " · " if pag_err else "") + ("la página responde pero sin boletines legibles (puede cargar con JavaScript)" if est["responde"] else "página: " + ult_err)
    items = []
    for tit, link, fec, res in L[:40]:
        ctx = tit + " " + res
        bol = bool(RX_BOL.search(ctx)) or f["ambito"] == "Bolivia"
        enf = sorted({m.group(0).lower() for m in RX_ENF.finditer(ctx)})
        reg = bool(RX_REGION.search(ctx))
        if f["ambito"] == "Mundial" and not (bol or enf or reg):
            continue                                     # ruido de agencias mundiales: solo lo que toca enfermedades o la región
        if f["ambito"] in ("Bolivia", "Región") and not (enf or RX_DOC.search(tit)):
            continue
        items.append({"id": "epi:" + f["id"] + ":" + re.sub(r"\W+", "-", link.split("?")[0])[-70:], "fuente": f["nombre"], "fuente_id": f["id"], "ambito": f["ambito"], "titulo": tit,
                      "fecha": fec, "url": link, "resumen": res, "menciona_bolivia": bol, "enfermedades": enf,
                      "departamentos": [d for d in DEPS if d == f.get("dep") or re.search(re.escape(d), ctx)] if f["ambito"] == "Bolivia" else []})   # «Santa Cruz» o «La Paz» fuera de Bolivia son otros lugares; el SEDES publica sobre su departamento
    # PDF nuevos (boletines) de fuentes de Bolivia y de la región: se leen para sacar enfermedades, departamentos y frases
    n_pdf = 0
    for it in items:
        if n_pdf >= 3 or f["ambito"] == "Mundial" or it["url"] in previos:
            continue
        if re.search(r"\.pdf($|\?)|jdownloads/send|/download", it["url"], re.I):
            try:
                rs = resumir_pdf(_get(it["url"], t=45, n=12_000_000, binario=True))
                n_pdf += 1
                if rs:
                    it["enfermedades"] = sorted(set(it["enfermedades"]) | set(rs["enfermedades"]))
                    if f["ambito"] == "Bolivia":
                        it["departamentos"] = sorted(set(it["departamentos"]) | set(rs["departamentos"]))
                    it["frases"] = rs["frases"]; it["semana"] = rs["semana"]
                    it["resumen"] = (" ".join(rs["frases"][:3]) or it["resumen"])[:600]
                    it["fecha"] = it["fecha"] or rs["fecha_texto"]
                    it["leido_pdf"] = True
            except Exception as e:
                it["pdf_error"] = type(e).__name__ + " " + str(e)[:50]
    est["leidos"] = len(items); est["segundos"] = round(time.time() - t0, 1)
    est["fallos"] = 0 if items else (previos.get("__fallos__", {}).get(f["id"], 0) + 1)
    return items, est


def recuperar(est, hoy=None, avisar=None, primera=False, fuentes=None, lector=leer_fuente, tope_s=180):
    """Lee todas las fuentes y las funde en est['documentos'] (máx. 160, sin repetir) y est['fuentes'] (estado por fuente). Devuelve un mensaje corto."""
    hoy = hoy or datetime.date.today()
    fuentes = FUENTES if fuentes is None else fuentes
    docs = {d["url"]: d for d in est.get("documentos", [])}
    previos = dict(docs); previos["__fallos__"] = {k: v.get("fallos", 0) for k, v in (est.get("fuentes") or {}).items()}
    leidas_antes = {k for k, v in (est.get("fuentes") or {}).items() if v.get("leidos")}   # una fuente que se lee por primera vez entra como línea base, sin avisar de todo su archivo
    fin = time.time() + tope_s

    def _uno(f):
        if time.time() > fin:
            return f, [], {"nombre": f["nombre"], "ambito": f["ambito"], "error": "omitido: presupuesto de tiempo", "leidos": 0, "fallos": previos["__fallos__"].get(f["id"], 0)}
        try:
            it, e = lector(f, previos)
            return f, it, e
        except Exception as ex:
            return f, [], {"nombre": f["nombre"], "ambito": f["ambito"], "error": type(ex).__name__ + " " + str(ex)[:60], "leidos": 0, "fallos": previos["__fallos__"].get(f["id"], 0) + 1}

    with ThreadPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(_uno, fuentes))
    nuevos = 0
    est["fuentes"] = est.get("fuentes") or {}
    for f, items, e in res:
        est["fuentes"][f["id"]] = e
        for it in items:
            if it["url"] in docs:
                docs[it["url"]] = {**docs[it["url"]], **{k: v for k, v in it.items() if v not in ("", [], None)}}
                continue
            it["detectado"] = hoy.isoformat()
            docs[it["url"]] = it; nuevos += 1
            if avisar and not primera and f["id"] in leidas_antes and (it["menciona_bolivia"] and f["ambito"] != "Mundial" or (f["ambito"] == "Mundial" and RX_BOL.search(it["titulo"] + " " + it.get("resumen", "")))):
                deps = (" · " + ", ".join(it["departamentos"][:4])) if it["departamentos"] else ""
                avisar(f":microscope: *{it['fuente']}*: {it['titulo']}{deps}\n{it['url']}")
    leidas_ok = {f["id"] for f, items, e in res if e.get("leidos")}
    ahora_urls = {it["url"] for _, items, _ in res for it in items}
    for u in [u for u, d in docs.items() if not d.get("fecha") and not d.get("leido_pdf") and d.get("fuente_id") in leidas_ok and u not in ahora_urls]:
        docs.pop(u)                                     # restos de lecturas anteriores sin fecha (ítems de menú) que la fuente ya no devuelve
    cuenta, final = {}, []
    for d in sorted(docs.values(), key=lambda d: (d.get("fecha") or d.get("detectado") or ""), reverse=True):
        k = d.get("fuente_id") or d.get("fuente")
        cuenta[k] = cuenta.get(k, 0) + 1
        if cuenta[k] <= 15:                                   # una fuente muy activa no desplaza a las demás
            final.append(d)
    est["documentos"] = final[:200]
    ok = sum(1 for _, _, e in res if e.get("leidos"))
    return f"{ok}/{len(fuentes)} fuentes epidemiológicas con lectura, {nuevos} documentos nuevos"
