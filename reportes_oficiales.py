# -*- coding: utf-8 -*-
"""Registro de reportes oficiales (p. ej. «Reporte Rápido UGRED» del CICOM, Ministerio de Salud y Deportes).

Por qué un CSV y no los PDF: el repositorio y el sitio son públicos y esos reportes son documentos internos.
Aquí solo se publican los campos que se decide registrar (número, fecha, lugar, título, cifras y el medio que el reporte cita), nunca el documento ni su texto.

Uso:
  python3 reportes_oficiales.py ruta/al/reporte.pdf      → imprime la fila lista para pegar en reportes_oficiales.csv
Cada fila del CSV se convierte en un evento oficial (origen «reporte») de la base unificada, con nivel según víctimas,
familias afectadas y declaratoria de desastre.
"""
import os, re, sys, csv, json, time, subprocess, datetime as dt

CSV = "reportes_oficiales.csv"
CAMPOS = ["fecha_hora_La_Paz", "institucion", "numero", "titulo", "departamento", "lugar", "categoria", "familias", "fallecidos", "heridos", "declaratoria", "fuente_citada"]
TZ = dt.timezone(dt.timedelta(hours=-4))
MESES = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
MESES["setiembre"] = 9


def _texto_pdf(ruta):
    try:
        return subprocess.run(["pdftotext", "-layout", ruta, "-"], capture_output=True, text=True, timeout=60).stdout
    except Exception:
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(ruta).pages)


def fila_desde_pdf(ruta):
    """Extrae del PDF los campos que se registran. Devuelve un dict con CAMPOS; lo que no encuentra queda vacío (se revisa a mano)."""
    import informe_hecho as ih, busqueda
    t = _texto_pdf(ruta)
    plano = re.sub(r"[ \t]+", " ", t)
    o = {c: "" for c in CAMPOS}
    m = re.search(r"REPORTE\s+R[AÁ]PIDO\s+(\w+)\s+N[°ºo.]*\s*(\d+)\s*/\s*(\d{4})", plano, re.I)
    if m:
        o["institucion"] = "Ministerio de Salud y Deportes — " + m.group(1).upper(); o["numero"] = f"{int(m.group(2))}/{m.group(3)}"
    m = re.search(r"(\d{1,2})\s+de\s+([a-záéíóú]+)\s+del?\s+(\d{4})\s*;?\s*Hrs?\.?\s*(\d{1,2}):(\d{2})\s*([ap])\.?\s*m", plano, re.I)
    if m and m.group(2).lower() in MESES:
        h = int(m.group(4)) % 12 + (12 if m.group(6).lower() == "p" else 0)
        o["fecha_hora_La_Paz"] = f"{m.group(3)}-{MESES[m.group(2).lower()]:02d}-{int(m.group(1)):02d} {h:02d}:{m.group(5)}"
    m = re.search(r"^\s*(?:CICOM\s+)?([A-ZÁÉÍÓÚÑ][\wáéíóúñ ]+?),\s*([\wáéíóúñ .]+?),\s*\d{1,2}\s+de\s+[a-záéíóú]+\s+del?\s+\d{4}", plano, re.M)
    if m:
        o["departamento"], o["lugar"] = m.group(1).strip(), m.group(2).strip()
    lineas = [l.strip() for l in plano.splitlines()]
    for i, l in enumerate(lineas):
        if re.search(r"REPORTE\s+R[AÁ]PIDO", l, re.I):
            tit = []
            for x in lineas[i + 1:i + 6]:   # el título puede ocupar varias líneas
                if not x or re.match(r"(?i)antecedentes", x):
                    if tit:
                        break
                    continue
                tit.append(x)
            o["titulo"] = " ".join(tit)
            break
    cuerpo = plano
    k = re.search(r"(?i)antecedentes\.?", cuerpo)
    if k:
        cuerpo = cuerpo[k.end():]
    cuerpo = re.split(r"(?i)reporte fotogr[aá]fico|FUENTE:", cuerpo)[0]
    cuerpo = re.sub(r"\s+", " ", cuerpo).strip()
    m = re.search(r"FUENTE:\s*([^\n]+)", plano)
    if m:
        o["fuente_citada"] = m.group(1).strip()
    fam, decl = ih.afectacion(o["titulo"] + ". " + cuerpo)
    f, h = ih.cifras(cuerpo)
    o["familias"], o["declaratoria"], o["fallecidos"], o["heridos"] = fam or "", "sí" if decl else "", f or "", h or ""
    o["categoria"] = busqueda.tipo_por_texto(o["titulo"] + " " + cuerpo)
    return o


def _ts(s):
    try:
        return int(dt.datetime.strptime(s.strip(), "%Y-%m-%d %H:%M").replace(tzinfo=TZ).timestamp() * 1000)
    except Exception:
        return None


def _num(x):
    try:
        return int(float(str(x).replace(".", "").replace(",", ".")))
    except Exception:
        return 0


def eventos(ruta, geo=None, ubicar=None):
    """Eventos oficiales (formato de la base unificada) a partir del CSV. Una fila inválida se omite sin detener al sistema."""
    import informe_hecho as ih, busqueda
    if not os.path.exists(ruta):
        return []
    out, NOM = [], ["Verde", "Amarilla", "Naranja", "Roja"]
    lineas = [l for l in open(ruta, encoding="utf-8-sig", newline="").read().splitlines() if l.strip()]   # tolera líneas en blanco
    for fila in csv.DictReader(lineas):
        ts = _ts(fila.get("fecha_hora_La_Paz") or "")
        if ts is None or not (fila.get("titulo") or "").strip():
            continue
        fam, fa, he = _num(fila.get("familias")), _num(fila.get("fallecidos")), _num(fila.get("heridos"))
        decl = (fila.get("declaratoria") or "").strip().lower() in ("sí", "si", "1", "true", "x")
        n0 = 3 if (fa >= 10 or he >= 30) else 2 if (fa >= 3 or he >= 10) else 1
        n, mot = ih.nivel_afectacion(fam, decl, n0)
        lat = lon = None
        lugar = ", ".join(x for x in ((fila.get("lugar") or "").strip(), (fila.get("departamento") or "").strip()) if x)
        deps = [fila["departamento"].strip()] if (fila.get("departamento") or "").strip() else []
        metodo = "sin ubicar"
        if geo:
            la, lo, lug, met = busqueda.ubicar_por_nombre(geo, (fila.get("lugar") or "") + " " + (fila.get("titulo") or ""))
            if la is not None:
                lat, lon, metodo = la, lo, met
        num = (fila.get("numero") or "").strip()
        inst = (fila.get("institucion") or "Reporte oficial").strip()
        txt = NOM[n] + " (oficial" + (": " + mot if mot else "") + ")"
        out.append({"id": "reporte:" + re.sub(r"[^a-z0-9]+", "-", (inst + "-" + num).lower()).strip("-"), "origen": "reporte", "categoria": (fila.get("categoria") or "otra").strip() or "otra",
                    "titulo": fila["titulo"].strip() + (f" ({inst}, N° {num})" if num else f" ({inst})"), "ts": ts, "nivel": n, "nivel_txt": txt, "oficial": True, "lugar": lugar, "departamentos": deps,
                    "lat": lat, "lon": lon, "detalle": "", "fuente": inst, "url": "", "ts_ult": ts, "medios": [],
                    "cifras": {"fallecidos": fa, "heridos": he, "familias": fam, "declaratoria": decl, "notas": 1}, "metodo": metodo,
                    "fuente_citada": (fila.get("fuente_citada") or "").strip()})
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    f = fila_desde_pdf(sys.argv[1])
    print(json.dumps(f, ensure_ascii=False, indent=1))
    w = csv.writer(sys.stdout); print(); w.writerow(CAMPOS); w.writerow([f[c] for c in CAMPOS])
