# -*- coding: utf-8 -*-
"""Actualización rápida SOLO de los avisos oficiales del SENAMHI (hidrológicos y meteorológicos) -> docs/senamhi_alertas.json.
La ejecución completa (sala.yml) tarda 12–37 min y GitHub la lanza cada 6–9 h en la práctica; esta es liviana (≈1 min) para que un aviso nuevo aparezca antes.
No envía avisos a Slack: eso lo hace sala.yml (estado_senamhi.json) para no duplicar. Si el SENAMHI no responde, conserva lo guardado y sale sin error."""
import sys
import senamhi
from reporte_pdf import cargar_geo

if __name__ == "__main__":
    docs = sys.argv[1] if len(sys.argv) > 1 else "docs"
    try:
        print(senamhi.actualizar(docs, geo=cargar_geo("geo.json")))
    except Exception as e:      # nunca rompe el flujo: se conserva el archivo anterior
        print("No se pudo actualizar (se conserva lo anterior): %s: %s" % (type(e).__name__, str(e)[:160]))
