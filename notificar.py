# -*- coding: utf-8 -*-
"""Notificación de hechos nuevos o que suben de gravedad, a partir de docs/hechos.json.
Se avisa (Slack y correo, si están configurados) cuando un hecho OCURRIDO de riesgo:
  · es nuevo y es importante (prioridad alta, o reporte oficial, o confianza Alta con nivel Naranja/Roja), o
  · ya se avisó pero subió de nivel o pasó a confianza Alta.
La primera vez que corre (sin docs/notificados.json) solo registra lo que ya existe, para no inundar de avisos viejos.
Estado: docs/notificados.json {clave: {t, nv, nc}} (se depura a los 30 días). La confianza (Alta/Media/Baja) es la escala única de triangulacion.py."""
import os, json, time, html

UMBRAL = 40
DIA = 86400000
NOM = {"geológica": "Geológica", "meteorológica": "Meteorológica", "hidrológica": "Hidrológica", "climatológica": "Climatológica", "biológica": "Biológica", "tecnológica": "Tecnológica", "antropogénica": "Antropogénica"}
PAG = {"geológica": "geologica", "meteorológica": "meteorologica", "hidrológica": "hidrologica", "climatológica": "climatologica", "biológica": "biologica", "tecnológica": "tecnologica"}


def importante(h):
    return h.get("pr", 0) >= UMBRAL or h.get("of") or (h.get("nc") == "Alta" and (h.get("nv") or 0) >= 2)


def decidir(hechos, previo, ahora, inicial=False):
    """Devuelve (lista a avisar, estado nuevo). inicial=True: solo registra."""
    est = {k: v for k, v in previo.items() if ahora - v.get("t", 0) < 30 * DIA}
    avisar = []
    for h in hechos:
        k = h.get("k")
        if not k or (ahora - h["tu"]) > 2 * DIA:
            continue
        v = est.get(k)
        if v is not None and "nc" not in v:      # estado del formato anterior: se toma el nivel actual como punto de partida para no repetir avisos
            est[k] = v = {"t": v.get("t", ahora), "nv": v.get("nv", 0), "nc": h.get("nc")}
        if v is None:
            est[k] = {"t": ahora, "nv": h.get("nv") or 0, "nc": h.get("nc")}
            if importante(h) and not inicial:
                avisar.append((h, "nuevo"))
        elif importante(h) and ((h.get("nv") or 0) > v.get("nv", 0) or (h.get("nc") == "Alta" and v.get("nc") != "Alta")):
            motivo = "subió de nivel" if (h.get("nv") or 0) > v.get("nv", 0) else "ahora tiene confianza Alta"
            est[k] = {"t": ahora, "nv": h.get("nv") or 0, "nc": h.get("nc")}
            avisar.append((h, motivo))
    return avisar, est


def _impacto(h):
    p = []
    if h.get("fal"): p.append(f'{h["fal"]} fallecido(s)')
    if h.get("her"): p.append(f'{h["her"]} herido(s)')
    if h.get("atr"): p.append(f'{h["atr"]} atrapados')
    if h.get("fam"): p.append(f'{h["fam"]:,} familias'.replace(",", "."))
    if h.get("dec"): p.append("declaratoria de desastre/emergencia")
    return ", ".join(p)


def _linea(h, motivo, base):
    lug = ", ".join(x for x in [", ".join(l.split(",")[0] for l in h["lus"]) if h.get("lus") else h.get("lu"), ", ".join(h.get("d") or [])] if x)
    s = f'*{NOM.get(h["t"], h["t"])}* · {h.get("nt") or "sin nivel"} · confianza {h.get("nc") or "Baja"} ({motivo})\n{h["ti"]}\n{lug}'
    im = _impacto(h)
    if im: s += f"\nImpacto informado: {im}"
    s += f'\n{h["m"]} medio(s), {h.get("fi", h["m"])} fuente(s) independiente(s)' + (f' · corroboran: {", ".join(c["r"] for c in h["co"])}' if h["co"] else "") + (" · reporte oficial" if h.get("of") else "")
    pg = PAG.get(h["t"])
    if pg: s += f"\n{base}{pg}.html"
    return s


def avisar_nuevos(docs, enviar_slack=None, enviar_correo=None, base="", ahora=None, log=print):
    ahora = ahora or int(time.time() * 1000)
    try:
        hechos = json.load(open(os.path.join(docs, "hechos.json"), encoding="utf-8")).get("hechos", [])
    except Exception:
        return "sin hechos.json"
    ruta = os.path.join(docs, "notificados.json")
    inicial = not os.path.exists(ruta)
    try:
        previo = json.load(open(ruta, encoding="utf-8")) if not inicial else {}
    except Exception:
        previo, inicial = {}, True
    av, est = decidir(hechos, previo, ahora, inicial)
    av = sorted(av, key=lambda x: -x[0].get("pr", 0))[:8]
    ok = False
    if av:
        texto = "Hechos de riesgo en Bolivia (información preliminar)\n\n" + "\n\n".join(_linea(h, m, base) for h, m in av)
        if enviar_slack:
            enviar_slack(texto)
        if enviar_correo:
            cuerpo = "".join(f'<p style="margin:0 0 14px">{html.escape(_linea(h, m, base)).replace(chr(10), "<br>").replace("*", "")}</p>' for h, m in av)
            ok = enviar_correo(f"Sala de Situación Bolivia · {len(av)} hecho(s) de riesgo: {av[0][0]['ti'][:70]}", f'<div style="font-family:Arial;max-width:640px">{cuerpo}<p style="font-size:12px;color:#7a8aa3">Información preliminar de prensa y fuentes oficiales; el nivel es estimado por el sistema.</p></div>', texto)
    json.dump(est, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    return ("primera ejecución: se registran %d hechos sin avisar" % len(est)) if inicial else f"{len(av)} aviso(s)"
