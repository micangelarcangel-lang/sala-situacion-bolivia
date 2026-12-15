# -*- coding: utf-8 -*-
"""Diagnóstico manual: ¿por qué focos.py no puede leer el último boletín de SENAMHI (pronóstico de propagación de incendios)?
Muestra qué boletines lista la página, qué devuelve el PDF más reciente y el anterior, y cómo los entiende el lector actual. No modifica datos.
Se lanza con el flujo «Sonda de focos» (GitHub Actions): desde otros entornos el sitio de SENAMHI no es alcanzable."""
import io
import re
import sys

import focos

LIMITE_TEXTO = 9000


def mirar(etiqueta, f, url):
    print("SONDA ── %s: boletín %s · %s" % (etiqueta, f, url))
    try:
        datos = focos._get(url, t=120)
    except Exception as e:
        print("SONDA   descarga FALLA:", type(e).__name__, str(e)[:160])
        return
    print("SONDA   %d bytes · empieza con %r" % (len(datos), datos[:8]))
    try:
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(datos))
        texto = "\n".join((p.extract_text() or "") for p in r.pages)
    except Exception as e:
        print("SONDA   pypdf FALLA:", type(e).__name__, str(e)[:160])
        return
    print("SONDA   %d páginas · %d caracteres de texto" % (len(r.pages), len(texto)))
    claves = [ln.strip() for ln in texto.splitlines() if re.search(r"incendios forestales", ln, re.I)]
    print("SONDA   líneas con «incendios forestales»:", claves[:4] or "ninguna")
    dias = focos.parsear(texto)
    print("SONDA   focos.parsear(): %d días, %d filas" % (len(dias), sum(len(v) for v in dias.values())))
    for dia, filas in sorted(dias.items()):
        print("SONDA   lector → %s: %d filas · %s" % (dia, len(filas), "; ".join("%s/%s=%s" % (x["departamento"], x["region"], x["propension"]) for x in filas)[:700]))
    print("SONDA   texto (sin líneas vacías):")
    for ln in [x for x in texto.splitlines() if x.strip()][:260]:
        print("SONDA     |", ln[:170])


def main():
    h = focos._get(focos.PAGINA).decode("utf-8", "ignore")
    fechas = sorted(set(re.findall(r"Pron_Focos_Bolivia_(\d{8})", h)), reverse=True)
    print("SONDA página: %d bytes · boletines listados: %d · los 6 más recientes: %s" % (len(h), len(fechas), fechas[:6]))
    otros = sorted(set(re.findall(r"""href=["']([^"']+\.pdf)["']""", h, re.I)))
    print("SONDA otros PDF enlazados (sin contar Pron_Focos): %s" % [u for u in otros if "Pron_Focos_Bolivia" not in u][:8])
    if not fechas:
        return 1
    for etiqueta, f in (("más reciente", fechas[0]), ("anterior", fechas[1] if len(fechas) > 1 else None)):
        if f:
            a, m = f[:4], int(f[4:6])
            mirar(etiqueta, f, f"https://senamhi.gob.bo/focoscalor/{a}/FC_{m}_{focos.MESES[m-1]}_{a}/Pron_Focos_Bolivia_{f}.pdf")
    return 0


if __name__ == "__main__":
    sys.exit(main())
