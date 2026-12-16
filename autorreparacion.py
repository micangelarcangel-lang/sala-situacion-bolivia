# -*- coding: utf-8 -*-
"""Autorreparación: el ciclo principal relanza solo, por la API de GitHub, los flujos que corren aparte cuando se atrasan.

Por qué existe: GitHub retrasa o salta las corridas programadas (cron). El 15/12/2026 el aire (cada 30 min) y los derrumbes (cada 3 h) corrían una o
dos veces al día. El ciclo principal, en cambio, se relanza a sí mismo y corre 3 o 4 veces por hora, así que él es quien puede darles el empujón.
frescura.py mide la edad del último dato de cada flujo; esto actúa sobre los que ya pasaron de su «retraso_h».

Cómo funciona (aplicar): para cada flujo atrasado (o ya «sin actualizar»)
  1. si el dato avanzó desde el primer relanzamiento de la serie, lo relanzado funcionó: se reinicia la cuenta de intentos;
  2. si hubo un relanzamiento hace menos que la espera, no se hace nada: la espera se duplica en cada intento sin éxito (1, 2, 4, 8, 16 h y luego
     1 día), así un flujo que falla de verdad no se relanza cada 15 min ni llena de ejecuciones fallidas la lista de Actions;
  3. se consultan sus últimas ejecuciones: si hay una en cola o en curso no se duplica; se anota cómo terminó la última;
  4. si no hay ninguna en marcha, se lanza (workflow_dispatch con sus entradas por defecto).
Lo anotado va en la clave «relanzado» de cada flujo en docs/estado_fuentes.json (intentos, total, último, estado, última ejecución): lo muestra la
página Fuentes y lo cita el aviso de Slack cuando el flujo llega a «sin actualizar», para distinguir «GitHub no lo corrió» de «corre y falla».

Límites: solo actúa si el ciclo principal corre (si él se detiene, lo vigila vigilante.py). No arregla un flujo que falla por dentro: lo relanza con
espera creciente y deja el rastro para el aviso. Necesita el permiso `actions: write` del flujo sala.yml y que el flujo admita lanzamiento manual.
Sin GITHUB_TOKEN no hace nada (pruebas locales)."""
import json
import urllib.error
import urllib.request

from frescura import HORA_MS, a_ms

API = "https://api.github.com"
BASE_H = 1       # espera tras el primer relanzamiento sin éxito; se duplica en cada intento
TOPE_H = 24      # y no pasa de un día
TIMEOUT_S = 20


def espera_h(intentos):
    """Horas que hay que dejar pasar tras el relanzamiento número `intentos` (sin éxito) antes de volver a relanzar."""
    return 0 if intentos <= 0 else min(BASE_H * 2 ** (intentos - 1), TOPE_H)


def http_api(metodo, url, token, cuerpo=None, timeout=TIMEOUT_S):
    """Una llamada a la API de GitHub: (código HTTP, JSON o None). Un error HTTP devuelve su código; una falla de red lanza la excepción."""
    datos = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    cab = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "sala-situacion-bolivia"}
    if datos is not None:
        cab["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=datos, method=metodo, headers=cab)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            crudo = r.read()
            return r.status, (json.loads(crudo) if crudo else None)
    except urllib.error.HTTPError as ex:
        return ex.code, None


def motivo_http(codigo):
    return {401: "el permiso del ciclo no alcanza (HTTP 401)", 403: "el permiso del ciclo no alcanza (HTTP 403)", 404: "GitHub no encuentra el flujo (HTTP 404)",
            422: "el flujo no admite lanzamiento manual o pide datos (HTTP 422)"}.get(codigo, "GitHub respondió HTTP %s" % codigo)


def ejecuciones(repo, flujo, token, http=http_api):
    """(hay una ejecución en cola o en curso, la última terminada como {resultado, ms, url} o None). Lanza OSError/ValueError si no se pudo consultar."""
    codigo, js = http("GET", "%s/repos/%s/actions/workflows/%s/runs?per_page=10" % (API, repo, flujo), token)
    if codigo != 200 or not isinstance(js, dict):
        raise OSError(motivo_http(codigo))
    corridas = [c for c in (js.get("workflow_runs") or []) if isinstance(c, dict)]
    en_marcha = any(c.get("status") != "completed" for c in corridas)
    ultima = next((c for c in corridas if c.get("status") == "completed"), None)
    if ultima is not None:
        ultima = {"resultado": ultima.get("conclusion") or "desconocido", "ms": a_ms(ultima.get("updated_at")), "url": ultima.get("html_url") or ""}
    return en_marcha, ultima


def lanzar(repo, flujo, ref, token, http=http_api):
    """Lanza el flujo (workflow_dispatch). (True, "") o (False, motivo)."""
    codigo, _ = http("POST", "%s/repos/%s/actions/workflows/%s/dispatches" % (API, repo, flujo), token, {"ref": ref})
    return (True, "") if codigo == 204 else (False, motivo_http(codigo))


def _atrasado(e):
    """Solo se relanza lo que tiene una fecha confiable y ya pasó de su «retraso_h» (o de su límite): un archivo ausente o ilegible no es un atraso."""
    return bool(e.get("dato_ms")) and (e.get("estado") == "error" or bool(e.get("retraso")))


def _reiniciar_si_avanzo(r, e):
    if r.get("intentos") and e.get("dato_ms") and e["dato_ms"] > r.get("base_ms", 0):
        r["intentos"] = 0   # el dato avanzó: lo relanzado funcionó
        for k in ("base_ms", "estado", "motivo", "ejecucion"):
            r.pop(k, None)


def aplicar(entradas, previas, ahora_ms, repo, token, ref="main", http=http_api, log=lambda t: None):
    """Relanza los flujos atrasados y anota el resultado en e["relanzado"]. Devuelve las mismas entradas. Nunca lanza: una falla de red queda anotada."""
    prev = {p.get("nombre"): p for p in (previas or [])}
    for e in entradas:
        if not e.get("auto"):
            continue
        r = dict((prev.get(e.get("nombre")) or {}).get("relanzado") or {})
        _reiniciar_si_avanzo(r, e)
        if _atrasado(e):
            n = r.get("intentos", 0)
            if n and ahora_ms - r.get("ultimo_ms", 0) < espera_h(n) * HORA_MS:
                r["estado"], r["motivo"] = "espera", "Se espera %s h antes de volver a relanzar" % espera_h(n)
            else:
                _relanzar(e, r, n, ahora_ms, repo, token, ref, http, log)
        else:
            for k in ("estado", "motivo", "ejecucion"):   # ya no está atrasado: se conserva el historial (último, total) pero no lo pasajero
                r.pop(k, None)
        if r:
            e["relanzado"] = r
    return entradas


def _relanzar(e, r, n, ahora_ms, repo, token, ref, http, log):
    try:
        en_marcha, ultima = ejecuciones(repo, e["flujo"], token, http)
        if ultima:
            r["ejecucion"] = ultima
        if en_marcha:
            r["estado"], r["motivo"] = "en_curso", "Hay una ejecución en cola o en curso"
            return
        ok, motivo = lanzar(repo, e["flujo"], ref, token, http)
    except (OSError, ValueError) as ex:   # sin red o sin poder leer la respuesta: no se lanza a ciegas (podría duplicarse); se reintenta en el próximo ciclo
        r["estado"], r["motivo"] = "error", "No se pudo consultar GitHub: %s" % (str(ex) or type(ex).__name__)[:100]
        log("Autorreparación · %s: %s" % (e["flujo"], r["motivo"]))
        return
    r["intentos"], r["ultimo_ms"] = n + 1, ahora_ms   # un lanzamiento rechazado también cuenta como intento: así no se insiste en cada ciclo
    if n == 0:
        r["base_ms"] = e["dato_ms"]
    if ok:
        r["total"] = r.get("total", 0) + 1   # «total» cuenta solo los que GitHub aceptó
        r["estado"], r["motivo"] = "lanzado", "Relanzado automáticamente"
    else:
        r["estado"], r["motivo"] = "error", "No se pudo relanzar: %s" % motivo
    log("Autorreparación · %s: %s" % (e["flujo"], r["motivo"]))
