# -*- coding: utf-8 -*-
"""Diagnóstico manual: en qué etapa falla la conexión a portales que no responden desde Actions (DNS, conexión, TLS o lectura). No modifica datos."""
import socket, ssl, time, urllib.request, urllib.parse
SITIOS = ["https://abi.bo/feed/", "https://abi.bo/", "https://gigavision.tv/", "https://tarija.gob.bo/", "https://gobernaciondecochabamba.bo/web/inicio", "https://cadenaa.tv/",
          "https://sedeschuquisaca.gob.bo/", "https://www.sngr.gob.bo/", "https://defensacivil.gob.bo/", "https://www.agetic.gob.bo/", "https://eldeber.com.bo/"]
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
for u in SITIOS:
    p = urllib.parse.urlparse(u); t0 = time.time(); etapa = "dns"
    try:
        ip = socket.getaddrinfo(p.hostname, 443)[0][4][0]; etapa = "conexión"
        s = socket.create_connection((ip, 443), timeout=15); etapa = "tls"
        ctx = ssl.create_default_context(); ss = ctx.wrap_socket(s, server_hostname=p.hostname); ss.close(); etapa = "http"
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Language": "es"}), timeout=25)
        b = r.read(3000)
        print("SONDA %-48s OK  ip=%s HTTP %s %.1fs bytes>=%d" % (u, ip, r.status, time.time() - t0, len(b)))
    except Exception as e:
        print("SONDA %-48s FALLA en %-9s %s %s %.1fs" % (u, etapa, type(e).__name__, str(e)[:70], time.time() - t0))
