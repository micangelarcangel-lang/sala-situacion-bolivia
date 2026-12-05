# -*- coding: utf-8 -*-
"""Diagnóstico manual: ¿responde VIDECI/GeoSINAGER a un navegador real y a una petición con cabeceras de navegador? No modifica datos."""
import re, time, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
CAB = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "es-BO,es;q=0.9", "Upgrade-Insecure-Requests": "1",
       "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Site": "none", "Sec-Fetch-User": "?1"}
URLS = ["https://defensacivil.gob.bo/index.php/comunicados-de-prensa/", "https://www.defensacivil.gob.bo/index.php/comunicados-de-prensa/",
        "https://defensacivil.gob.bo/index.php/boletines-de-alerta/", "https://defensacivil.gob.bo/feed/", "https://defensacivil.gob.bo/wp-json/wp/v2/posts?per_page=3",
        "https://geosinager.defensacivil.gob.bo/api/v2/resources?page_size=3", "https://geosinager.defensacivil.gob.bo/"]
for u in URLS:
    t0 = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=CAB), timeout=25)
        b = r.read(400000).decode("utf-8", "replace")
        print("SONDA urllib %-75s HTTP %s %d bytes %.1fs | %s" % (u, r.status, len(b), time.time() - t0, re.sub(r"\s+", " ", b[:120])))
    except Exception as e:
        print("SONDA urllib %-75s FALLA %s %s %.1fs" % (u, type(e).__name__, str(e)[:60], time.time() - t0))
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    ctx = b.new_context(user_agent=UA, locale="es-BO")
    for u in URLS[:3] + URLS[5:]:
        t0 = time.time()
        try:
            pg = ctx.new_page()
            resp = pg.goto(u, timeout=30000, wait_until="domcontentloaded")
            try:
                pg.wait_for_load_state("networkidle", timeout=10000)
            except Exception:
                pass
            L = pg.eval_on_selector_all("a", "els => els.map(e => [(e.innerText||'').trim().replace(/\\s+/g,' '), e.href])")
            print("SONDA chromium %-72s HTTP %s título=%r enlaces=%d %.1fs" % (u, resp.status if resp else "?", pg.title()[:50], len(L), time.time() - t0))
            for t, h in [x for x in L if len(x[0]) > 25][:12]:
                print("SONDA     ·", t[:90], "->", h[:110])
            if "comunicados" in u:
                print("SONDA HTML", re.sub(r"\s+", " ", pg.content())[3000:5200])
            pg.close()
        except Exception as e:
            print("SONDA chromium %-72s FALLA %s %s %.1fs" % (u, type(e).__name__, str(e)[:80], time.time() - t0))
    b.close()
