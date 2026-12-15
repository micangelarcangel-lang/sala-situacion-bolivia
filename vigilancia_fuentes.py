# -*- coding: utf-8 -*-
"""Vigilancia de fuentes: avisa a Slack cuando una fuente lleva horas sin poder leerse.

Por qué existe: en diciembre de 2026 los sismos oficiales estuvieron 4 días congelados (la página del Observatorio cambió de formato) y el
pronóstico de incendios de SENAMHI llevaba semanas sin renovarse. La sala conserva lo último que leyó de cada fuente y el error quedaba solo
en una fila del tablero, así que nadie lo notó.

Cómo funciona: en cada ciclo, `seguir` compara el estado de cada fuente con el del ciclo anterior (docs/estado_fuentes.json) y anota
  desde      cuándo falla sin interrupción (ms); `desde_aprox` si es una cota inferior porque el seguimiento empezó con la fuente ya caída
  ult_ok     la última lectura correcta que se conoce (ms)
  avisos     cuántos avisos se enviaron en esta caída, y `avisada` cuándo fue el último (ms)
y devuelve un solo mensaje para Slack con las fuentes a las que toca avisar y las que se recuperaron.

Calendario de avisos (para no insistir a diario con una fuente de temporada): el primero a las 12 h seguidas con error; después a las 24 h del
anterior, luego a las 72 h y de ahí en adelante cada 7 días. Una lectura correcta reinicia la cuenta: una fuente que falla a ratos no avisa.
«Sin acceso automático» no se avisa: ya está declarado como límite en el tablero.
Límite: vigila las fuentes que registra el ciclo principal (ejecutar.reg); una fuente que se congela sin dar error, o los flujos que corren
aparte (aire, derrumbes, lagos…), no entran aquí."""
import datetime

UMBRAL_H = 12
ESPERAS_H = (24, 72)   # espera tras el 1.º y el 2.º aviso
REPETIR_H = 168        # después, cada 7 días
HORA_MS = 3600 * 1000
LA_PAZ = datetime.timezone(datetime.timedelta(hours=-4))


def _dur(ms):
    h = ms / HORA_MS
    if h < 1:
        return "menos de 1 h"
    return "%d h" % round(h) if h < 48 else "%d días" % round(h / 24)


def _hora(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, LA_PAZ).strftime("%d/%m %H:%M")


def _slack(t):
    """Slack interpreta &, < y > (enlaces y menciones): se escapan los que vengan en el texto de un error."""
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _toca(f, ahora_ms):
    if f.get("estado") != "error" or ahora_ms - f["desde"] < UMBRAL_H * HORA_MS:
        return False
    n = f.get("avisos", 0)
    if n == 0:
        return True
    espera = ESPERAS_H[n - 1] if n <= len(ESPERAS_H) else REPETIR_H
    return ahora_ms - f["avisada"] >= espera * HORA_MS


def seguir(fuentes, previas, ahora_ms, puede_avisar=True, url=""):
    """Anota en cada fuente desde cuándo falla. Devuelve (fuentes, mensaje o None). Si no se puede avisar (sin canal), no se marca nada como avisado."""
    prev = {p.get("nombre"): dict(p) for p in (previas or [])}   # copia: las fuentes pueden ser los mismos objetos que las previas
    fallando, recuperadas = [], []
    for f in fuentes:
        p = prev.get(f.get("nombre")) or {}
        estado = f.get("estado")
        if estado == "ok":
            if p.get("avisada") and p.get("desde"):
                recuperadas.append((f["nombre"], ahora_ms - p["desde"]))
            for k in ("desde", "desde_aprox", "avisos", "avisada"):
                f.pop(k, None)
            f["ult_ok"] = f.get("ts") or ahora_ms
        elif estado == "error":
            if p.get("desde") and p.get("estado") == "error":
                f["desde"] = p["desde"]
                if p.get("desde_aprox"):
                    f["desde_aprox"] = True
                else:
                    f.pop("desde_aprox", None)
                for k in ("avisos", "avisada"):
                    if k in p:
                        f[k] = p[k]
            else:   # primera vez que se ve caída
                previa_caida = p.get("estado") == "error" and p.get("ts")   # sin seguimiento anterior: se sabe que ya fallaba en la lectura previa
                f["desde"] = previa_caida or f.get("ts") or ahora_ms
                if previa_caida:
                    f["desde_aprox"] = True
                else:
                    f.pop("desde_aprox", None)
                for k in ("avisos", "avisada"):
                    f.pop(k, None)
            ok_previo = p.get("ult_ok") or (p.get("ts") if p.get("estado") == "ok" else None)
            if ok_previo:
                f["ult_ok"] = ok_previo
            if puede_avisar and _toca(f, ahora_ms):
                f["avisos"] = f.get("avisos", 0) + 1
                f["avisada"] = ahora_ms
                fallando.append(f)
    return fuentes, mensaje(fallando, recuperadas, ahora_ms, url) if puede_avisar else None


def mensaje(fallando, recuperadas, ahora_ms, url=""):
    partes = []
    if fallando:
        lin = [":warning: *Fuentes sin poder leerse* — la sala conserva lo último que leyó de cada una, pero esos datos ya no se renuevan."]
        for f in fallando:
            lin.append("• *%s* (%s): falla desde hace %s%s (%s, hora de La Paz) · %s · %s" % (
                _slack(f["nombre"]), _slack(f.get("institucion", "")), "al menos " if f.get("desde_aprox") else "", _dur(ahora_ms - f["desde"]), _hora(f["desde"]),
                ("última lectura correcta: " + _hora(f["ult_ok"])) if f.get("ult_ok") else "sin lectura correcta registrada", _slack(f.get("detalle", ""))))
        if url:
            lin.append("Estado de cada fuente: " + url + "fuentes.html")
        partes.append("\n".join(lin))
    if recuperadas:
        partes.append(":white_check_mark: *Fuente recuperada*: " + "; ".join("%s volvió a leerse tras %s con error" % (_slack(n), _dur(d)) for n, d in recuperadas))
    return "\n\n".join(partes) or None
