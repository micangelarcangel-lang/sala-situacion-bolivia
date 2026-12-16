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
Límite: vigila las fuentes que registra el ciclo principal (ejecutar.reg); una fuente que se congela sin dar error no entra aquí. Los flujos que
corren aparte (aire, derrumbes, lagos…) los vigila frescura.py con este mismo calendario: `seguir_flujos` cuenta la falla desde su último dato
(`falla_desde`) y avisa al llegar a su propio límite (`umbral_h`) en vez de a las 12 h."""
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
    if f.get("estado") != "error" or ahora_ms - f["desde"] < f.get("umbral_h", UMBRAL_H) * HORA_MS:
        return False
    n = f.get("avisos", 0)
    if n == 0:
        return True
    espera = ESPERAS_H[n - 1] if n <= len(ESPERAS_H) else REPETIR_H
    return ahora_ms - f["avisada"] >= espera * HORA_MS


def _seguir(fuentes, previas, ahora_ms, puede_avisar):
    """Anota en cada fuente desde cuándo falla. Devuelve (fuentes, las que toca avisar, las que se recuperaron tras un aviso)."""
    prev = {p.get("nombre"): dict(p) for p in (previas or [])}   # copia: las fuentes pueden ser los mismos objetos que las previas
    fallando, recuperadas = [], []
    for f in fuentes:
        p = prev.get(f.get("nombre")) or {}
        estado = f.get("estado")
        if estado == "ok":
            if p.get("avisada") and p.get("desde"):
                recuperadas.append((f["nombre"], ahora_ms - p["desde"]))
            for k in ("desde", "desde_aprox", "avisos", "avisada", "falla_desde", "umbral_h"):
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
            if f.get("falla_desde"):   # quien sabe desde cuándo falla (un flujo, con la fecha de su último dato) lo dice: vale más que «desde que lo vimos»
                f["desde"] = f.pop("falla_desde")
                f.pop("desde_aprox", None)
            ok_previo = p.get("ult_ok") or (p.get("ts") if p.get("estado") == "ok" else None)
            if ok_previo:
                f["ult_ok"] = ok_previo
            if puede_avisar and _toca(f, ahora_ms):
                f["avisos"] = f.get("avisos", 0) + 1
                f["avisada"] = ahora_ms
                fallando.append(f)
    return fuentes, fallando, recuperadas


def seguir(fuentes, previas, ahora_ms, puede_avisar=True, url=""):
    """Anota en cada fuente desde cuándo falla. Devuelve (fuentes, mensaje o None). Si no se puede avisar (sin canal), no se marca nada como avisado."""
    fuentes, fallando, recuperadas = _seguir(fuentes, previas, ahora_ms, puede_avisar)
    return fuentes, mensaje(fallando, recuperadas, ahora_ms, url) if puede_avisar else None


def seguir_flujos(flujos, previas, ahora_ms, puede_avisar=True, url=""):
    """Lo mismo para los flujos que corren aparte (frescura.revisar): la falla cuenta desde su último dato y el mensaje habla de datos sin actualizar."""
    flujos, fallando, recuperadas = _seguir(flujos, previas, ahora_ms, puede_avisar)
    return flujos, mensaje_flujos(fallando, recuperadas, ahora_ms, url) if puede_avisar else None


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


def _url_slack(u):
    return str(u).replace(" ", "%20").replace("<", "%3C").replace(">", "%3E").replace("|", "%7C")


def _relanzado(f, ahora_ms):
    """Lo que hizo con este flujo la autorreparación (autorreparacion.aplicar), para que el aviso distinga «GitHub no lo corrió» de «corre y falla»."""
    r = f.get("relanzado") or {}
    partes = []
    n = r.get("intentos", 0)
    if n:
        partes.append("se intentó relanzar solo %s sin que el dato avanzara (el último intento, hace %s)" % (
            "1 vez" if n == 1 else "%d veces" % n, _dur(ahora_ms - r.get("ultimo_ms", ahora_ms))))
    if r.get("estado") == "error" and r.get("motivo"):
        m = _slack(r["motivo"])
        partes.append(m[:1].lower() + m[1:])
    res = (r.get("ejecucion") or {}).get("resultado")
    if res and res != "success":
        partes.append("su última ejecución terminó en «%s»" % _slack(res))
    return (" · " + "; ".join(partes)) if partes else ""


def mensaje_flujos(fallando, recuperadas, ahora_ms, url=""):
    partes = []
    if fallando:
        lin = [":hourglass_flowing_sand: *Datos sin actualizar* — el flujo que los publica corre aparte del ciclo principal y dejó de renovarlos; la sala sigue mostrando lo último que publicó."]
        for f in fallando:
            ver = (" · <%s|ver ejecuciones>" % _url_slack(f["url_flujo"])) if f.get("url_flujo") else ""
            lin.append("• *%s* (%s): sin actualizarse desde hace %s (%s, hora de La Paz) · %s%s%s" % (
                _slack(f["nombre"]), _slack(f.get("flujo", "")), _dur(ahora_ms - f["desde"]), _hora(f["desde"]), _slack(f.get("detalle", "")), _relanzado(f, ahora_ms), ver))
        if url:
            lin.append("Estado de cada flujo: " + url + "fuentes.html")
        partes.append("\n".join(lin))
    if recuperadas:
        partes.append(":white_check_mark: *Datos al día de nuevo*: " + "; ".join("%s volvió a actualizarse tras %s sin renovarse" % (_slack(n), _dur(d)) for n, d in recuperadas))
    return "\n\n".join(partes) or None
