# -*- coding: utf-8 -*-
"""Diagnóstico manual: ¿se pueden leer portales bloqueados (Cloudflare/IP) a través de lectores intermediarios? No modifica datos."""
import re, time, urllib.request, urllib.parse
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
OBJ = ["https://defensacivil.gob.bo/index.php/comunicados-de-prensa/", "https://abi.bo/feed/", "https://gobernaciondecochabamba.bo/web/inicio", "https://geosinager.defensacivil.gob.bo/api/v2/resources?page_size=3&format=json"]
PROX = [("jina", "https://r.jina.ai/%s"), ("allorigins", "https://api.allorigins.win/raw?url=%s"), ("corsproxy", "https://corsproxy.io/?url=%s"),
        ("wayback", "https://web.archive.org/web/2026id_/%s"), ("codetabs", "https://api.codetabs.com/v1/proxy/?quest=%s")]
for u in OBJ:
    for n, f in PROX:
        t0 = time.time(); q = f % (u if n in ("jina", "wayback") else urllib.parse.quote(u, safe=""))
        try:
            r = urllib.request.urlopen(urllib.request.Request(q, headers={"User-Agent": UA, "Accept": "text/plain,text/html,application/json,*/*"}), timeout=30)
            b = r.read(600000).decode("utf-8", "replace")
            print("SONDA %-10s %-62s HTTP %s %6d bytes %4.1fs enlaces=%d | %s" % (n, u[:62], r.status, len(b), time.time() - t0, len(re.findall(r"https?://", b)), re.sub(r"\s+", " ", b[:160])))
        except Exception as e:
            print("SONDA %-10s %-62s FALLA %s %s %.1fs" % (n, u[:62], type(e).__name__, str(e)[:50], time.time() - t0))
