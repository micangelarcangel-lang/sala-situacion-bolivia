# -*- coding: utf-8 -*-
"""Vigilancia de frescura: avisa cuando un flujo que corre aparte del ciclo principal deja de renovar sus datos.

Por qué existe: el aprendizaje del clasificador falló 12 días seguidos (3 al 15/12/2026) y nadie lo vio. Su flujo de GitHub Actions corre por su
cuenta, el ciclo principal no lo mira y la sala seguía mostrando lo último que se había publicado. La vigilancia de fuentes (vigilancia_fuentes.py)
solo ve lo que registra el ciclo principal (ejecutar.reg); esto cubre lo que se publica fuera de él.

Cómo funciona: cada flujo deja en docs/ un archivo con la fecha de su última corrida («actualizado» o «generado»). En cada ciclo se mide la edad de
esa fecha y se compara con tres números por flujo (FLUJOS):
  cada_h     cada cuánto está programado; es informativo, se muestra en el tablero
  retraso_h  desde aquí el tablero lo marca «Con retraso» (sin aviso)
  limite_h   desde aquí está «Sin actualizar»: cuenta como falla desde su último dato y avisa por Slack con el calendario de vigilancia_fuentes
             (en el límite, a las 24 h, a las 72 h y luego cada semana), en el mismo mensaje que las fuentes caídas
El resultado va en docs/estado_fuentes.json, clave «flujos», y se ve en la página Fuentes.

Calibración: GitHub retrasa o salta las corridas programadas de estos flujos. Entre el 18/11 y el 16/12/2026 el aire (cada 30 min) y los derrumbes (cada 3 h)
esperaron hasta 26 h entre una corrida y otra (su mediana fue de ~12 h), el riesgo diario (cada 24 h) hasta 33 h y el aprendizaje ~31 h; los lagos sí cumplían.
Por eso «retraso_h» no es la cadencia programada sino lo que se tolera antes de intervenir: pasado ese punto el tablero lo marca «Con retraso» y el ciclo principal,
que corre cada ~15 min, lo relanza por su cuenta (autorreparacion.py, con esperas crecientes entre intentos). «limite_h» deja a ese relanzamiento al menos tres
intentos antes de avisar por Slack (lo vigila test_autorreparacion): sin actualizar y con relanzamientos que no sirvieron ya no es demora de GitHub, es una falla.
Los flujos anuales corren cada 2 o 3 de enero: si GitHub deja pasar esa fecha, se relanzan a los 368 días del último dato y se avisa a los 379.

Límites: mide cuándo corrió el flujo, no si sus fuentes respondieron (eso lo dice cada archivo). Un flujo anual que no corre se nota a los ~3 días de pasada su
fecha (se relanza) y se avisa a las 2 semanas. Lo que escribe el ciclo principal (incluidos los avisos de SENAMHI) lo cubre la vigilancia de fuentes. Si el propio ciclo se detiene, esto tampoco corre."""
import datetime
import json
import math
import os
from collections import namedtuple

HORA_MS = 3600 * 1000
FUTURO_H = 2   # una fecha adelantada más de 2 h no es de fiar (p. ej. hora local escrita como UTC): se marca como problema

Flujo = namedtuple("Flujo", "nombre flujo archivo campo cada_h retraso_h limite_h auto", defaults=(True,))   # auto: el ciclo principal lo relanza si se atrasa

FLUJOS = (
    Flujo("Calidad del aire (sensores y estaciones)", "aire.yml", "aire_estaciones.json", "actualizado", 0.5, 3, 12),
    Flujo("Derrumbes sobre las vías", "derrumbes.yml", "derrumbes_via.json", "actualizado", 3, 4, 12),
    Flujo("Índice de riesgo diario", "riesgo.yml", "riesgo_diario.json", "generado", 24, 26, 36),
    Flujo("Lagos (nivel y extensión)", "lagos.yml", "lagos_serie.json", "generado", 168, 192, 240),
    Flujo("Aprendizaje del clasificador", "aprender.yml", "ml_estado.json", "generado", 24, 30, 48),
    Flujo("Red hidrológica (ríos, lagos y cuencas)", "hidro_red.yml", "hidro_rios.json", "meta.generado", 8760, 8832, 9096),   # 368 y 379 días
    Flujo("Población: malla de ~1 km", "poblacion.yml", "poblacion_malla_meta.json", "generado", 8760, 8832, 9096),
)


def a_ms(v):
    """Una fecha de archivo en milisegundos desde 1970 (UTC), o None si no es legible. Acepta ISO 8601 (con o sin «Z») y números en ms o en s."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        if not math.isfinite(v) or v <= 0:
            return None
        return int(v if v > 1e11 else v * 1000)
    if isinstance(v, str):
        t = v.strip()
        if t[-1:] in ("Z", "z"):
            t = t[:-1] + "+00:00"
        try:
            d = datetime.datetime.fromisoformat(t)
        except ValueError:
            return None
        if d.tzinfo is None:
            d = d.replace(tzinfo=datetime.timezone.utc)
        return int(d.timestamp() * 1000)
    return None


def _campo(d, ruta):
    for k in ruta.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def leer_fecha(docs, archivo, campo):
    """(milisegundos, None) o (None, motivo por el que no se pudo leer la fecha)."""
    try:
        with open(os.path.join(docs, archivo), encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        return None, "El archivo %s no existe" % archivo
    except (OSError, ValueError) as ex:
        return None, "No se pudo leer %s (%s)" % (archivo, type(ex).__name__)
    ms = a_ms(_campo(d, campo))
    if ms is None:
        return None, "%s no trae una fecha legible en «%s»" % (archivo, campo)
    return ms, None


def texto_cada(h):
    if h < 1:
        return "%d min" % round(h * 60)
    if h < 48:
        return "%d h" % round(h)
    d = h / 24
    a = round(d / 365)
    if a >= 1 and abs(d - a * 365) <= 1:
        return "%d año%s" % (a, "" if a == 1 else "s")
    return "%d días" % round(d)


def _entrada(f, docs, ahora_ms, repo):
    e = {"nombre": f.nombre, "institucion": "Flujo aparte (%s)" % f.flujo, "flujo": f.flujo, "archivo": f.archivo, "cada": texto_cada(f.cada_h),
         "retraso_h": f.retraso_h, "limite_h": f.limite_h, "limite": texto_cada(f.limite_h), "auto": bool(f.auto), "ts": ahora_ms, "segundos": 0}
    if repo:
        e["url_flujo"] = "https://github.com/%s/actions/workflows/%s" % (repo, f.flujo)
    dato_ms, problema = leer_fecha(docs, f.archivo, f.campo)
    if dato_ms is not None and (ahora_ms - dato_ms) / HORA_MS < -FUTURO_H:
        problema = "La fecha de %s está adelantada respecto de la hora actual: revisar la zona horaria con que se escribe" % f.archivo
    if problema:
        e.update(estado="error", detalle=problema)   # sin fecha confiable no se sabe desde cuándo: se cuenta desde que se vio
        return e
    edad_h = max(0.0, (ahora_ms - dato_ms) / HORA_MS)
    e["dato_ms"] = dato_ms
    if f.auto:
        e["detalle"] = "Se espera cada %s; el ciclo principal lo relanza solo desde %s y se avisa si pasa de %s sin actualizarse." % (e["cada"], texto_cada(f.retraso_h), e["limite"])
    else:
        e["detalle"] = "Se espera cada %s; se marca «Con retraso» desde %s y se avisa si pasa de %s sin actualizarse." % (e["cada"], texto_cada(f.retraso_h), e["limite"])
    if edad_h >= f.limite_h:
        e.update(estado="error", falla_desde=dato_ms, umbral_h=f.limite_h)   # falla desde su último dato; avisa al llegar al límite
    else:
        e.update(estado="ok", retraso=edad_h >= f.retraso_h)
    return e


def revisar(docs, ahora_ms, repo="", flujos=FLUJOS):
    """Una entrada por flujo, en el formato de estado_fuentes.json: estado «ok» (con «retraso» si pasó de lo esperable) o «error» (sin actualizar)."""
    return [_entrada(f, docs, ahora_ms, repo) for f in flujos]


def resumen(entradas):
    n = len(entradas)
    sin = sum(1 for e in entradas if e["estado"] == "error")
    ret = sum(1 for e in entradas if e["estado"] == "ok" and e.get("retraso"))
    return "%d flujos: %d al día, %d con retraso, %d sin actualizar" % (n, n - sin - ret, ret, sin)
