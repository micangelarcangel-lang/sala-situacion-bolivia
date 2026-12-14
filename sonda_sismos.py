# -*- coding: utf-8 -*-
"""Diagnóstico manual: ¿qué devuelve hoy la página de sismos del Observatorio San Calixto y por qué sismos.py no lee ninguno?
No modifica datos. Se lanza con el flujo «Sonda de sismos» (GitHub Actions), porque desde otros entornos esa página no es alcanzable."""
import re, ssl, sys, urllib.request

import sismos

URL = sismos.URL
UA = sismos.UA
FECHA = re.compile(r"\d{2}/\d{2}/\d{4}")


def bajar(url):
    pet = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*"})
    with urllib.request.urlopen(pet, timeout=60, context=ssl.create_default_context()) as r:
        cab = {k.lower(): v for k, v in r.headers.items()}
        return r.status, r.geturl(), cab, r.read().decode("utf-8", "ignore")


def texto(html):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))


def main():
    try:
        estado, final, cab, html = bajar(URL)
    except Exception as e:
        print("SONDA FALLA la descarga:", type(e).__name__, str(e)[:200])
        return 1
    t = texto(html)
    print("SONDA HTTP %s · url final %s · %d bytes de HTML · %d caracteres de texto" % (estado, final, len(html), len(t)))
    print("SONDA cabeceras:", {k: cab[k][:60] for k in ("server", "content-type", "content-encoding", "cf-ray", "cf-mitigated", "x-powered-by", "last-modified") if k in cab})
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    print("SONDA título:", re.sub(r"\s+", " ", m.group(1)).strip()[:160] if m else "(sin título)")
    print("SONDA inicio del texto visible:", t[:300])
    print("SONDA etiquetas: table=%d tr=%d td=%d iframe=%d script=%d" % tuple(len(re.findall(r"<%s[\s>]" % x, html, re.I)) for x in ("table", "tr", "td", "iframe", "script")))
    leidos = sismos.leer(html)
    print("SONDA sismos.leer() hoy:", len(leidos), "sismos", ("· más reciente " + max(e["fecha_local"] for e in leidos)) if leidos else "")
    fechas = FECHA.findall(t)
    print("SONDA fechas dd/mm/aaaa en el texto: %d (primeras: %s)" % (len(fechas), fechas[:5]))
    print("SONDA apariciones de «Prov.»: %d" % len(re.findall(r"Prov\.", t)))
    for i, m in enumerate(FECHA.finditer(t)):
        if i >= 3:
            break
        print("SONDA fragmento %d: …%s…" % (i + 1, t[max(0, m.start() - 60):m.end() + 200]))
    for i, m in enumerate(re.finditer(r"<tr[\s>].*?</tr>", html, re.S | re.I)):
        if i >= 4:
            break
        print("SONDA fila html %d: %s" % (i + 1, re.sub(r"\s+", " ", m.group(0))[:420]))
    enlaces = sorted(set(re.findall(r"""(?:href|src)=["']([^"']+\.(?:csv|json|xml|kml|txt|xlsx?)(?:\?[^"']*)?)["']""", html, re.I)))
    print("SONDA archivos de datos enlazados:", enlaces[:12] or "ninguno")
    return 0


if __name__ == "__main__":
    sys.exit(main())
