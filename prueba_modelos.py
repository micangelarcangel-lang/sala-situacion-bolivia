# -*- coding: utf-8 -*-
"""Diagnóstico (solo manual): ¿responden los proveedores de IA desde Actions? Imprime el resultado; no modifica datos."""
import os, json, time, urllib.request
import agente_ia as A

NOTAS = [{"id": "a", "medio": "Unitel", "titulo": "Pobladores de Coroico claman por ayuda ante las riadas que dejaron familias aisladas", "detalle": ""},
         {"id": "b", "medio": "Deportes", "titulo": "Bolívar vence a The Strongest en el clásico paceño", "detalle": ""},
         {"id": "c", "medio": "La Razón", "titulo": "Mazamorra en el D-8 deja familias sin vivienda en Santa Cruz", "detalle": ""}]
tok = A._token_github()
print("token GitHub:", bool(tok))
for u, cab in (("https://models.github.ai/catalog/models", {"Accept": "application/vnd.github+json", "User-Agent": "sala-bot"}), ("https://models.github.ai/inference/chat/completions", {"Accept": "application/json", "User-Agent": "sala-bot"}),
               ("https://models.inference.ai.azure.com/chat/completions", {"User-Agent": "sala-bot"})):
    try:
        rq = urllib.request.Request(u, data=(json.dumps({"model": ("gpt-4.1-mini" if "azure" in u else "openai/gpt-4.1-mini"), "messages": [{"role": "user", "content": "Responde solo: ok"}], "max_tokens": 5}).encode() if ("inference" in u or "completions" in u) else None),
                                    headers=dict({"Authorization": "Bearer " + tok, "Content-Type": "application/json", "X-GitHub-Api-Version": "2022-11-28"}, **cab))
        rr = urllib.request.urlopen(rq, timeout=30)
        cuerpo = rr.read()
        print("SONDA", u.split("/")[-1], "HTTP", rr.status, "tipo", rr.headers.get("Content-Type"), "url final", rr.geturl(), "bytes", len(cuerpo), cuerpo[:300])
    except Exception as e:
        cu = getattr(e, "read", lambda: b"")()
        print("SONDA", u.split("/")[-1], "error", type(e).__name__, str(e)[:120], cu[:300])
try:
    r = json.loads(urllib.request.urlopen(urllib.request.Request("https://models.github.ai/catalog/models", headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}), timeout=30).read().decode())
    ids = [m.get("id") for m in r][:80]
    print("catálogo GitHub Models:", len(r), [i for i in ids if i and any(k in i for k in ("gpt-4", "llama", "mistral", "deepseek", "phi"))][:25])
except Exception as e:
    print("catálogo: error", type(e).__name__, str(e)[:200])
for nombre, f in (("GitHub Models", lambda p: A._llamar_github(tok, p, t=40)), ("Gemini", lambda p: A._llamar(os.environ.get("GEMINI_API_KEY", ""), p, t=20, fin=time.time() + 60))):
    t0 = time.time()
    try:
        prompt = "Notas:\n" + "\n".join(json.dumps(n, ensure_ascii=False) for n in NOTAS)
        txt, m, err = f(prompt)
        print(nombre, "→ modelo:", m, "| error:", err, "| %.1f s" % (time.time() - t0))
        print("   juicios:", json.dumps(A.limpiar(txt, {"a", "b", "c"}), ensure_ascii=False)[:700] if txt else "(sin respuesta)")
    except Exception as e:
        print(nombre, "excepción", type(e).__name__, str(e)[:200])

# latencia por modelo de Gemini (para elegir el más rápido que dé juicios correctos)
clave = os.environ.get("GEMINI_API_KEY", "")
lista = (A.descubrir_modelos(clave) or [])
print("MODELOS descubiertos:", lista)
prompt = "Notas:\n" + "\n".join(json.dumps(n, ensure_ascii=False) for n in NOTAS)
for m in list(dict.fromkeys(lista[:8] + ["gemini-flash-lite-latest", "gemini-flash-latest"])):
    t0 = time.time()
    try:
        txt, mm, err = A._llamar(clave, prompt, modelos=[m], t=30, fin=time.time() + 40)
        j = A.limpiar(txt, {"a", "b", "c"}) if txt else {}
        ok = (j.get("a", {}).get("tipo") == "hidrológica", j.get("b", {}).get("tipo") == "ninguno", j.get("c", {}).get("tipo") == "geológica")
        print("MODELO %-34s %5.1f s  correctos=%s  %s" % (m, time.time() - t0, ok, err[:100]))
    except Exception as e:
        print("MODELO", m, "excepción", type(e).__name__)
