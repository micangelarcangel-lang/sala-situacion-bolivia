# Sala de Situación Bolivia

Vigilancia de eventos que afectan la salud pública en Bolivia, con fuentes abiertas y costo cero (GitHub Pages + GitHub Actions).
Sitio: https://micangelarcangel-lang.github.io/sala-situacion-bolivia/

> Información preliminar de fuentes abiertas. No reemplaza los comunicados oficiales del Ministerio de Salud y Deportes ni de las instituciones técnicas.

## Principios
- **Nunca se inventa un dato.** Lo que falta se muestra como "sin dato" o "sin fuente conectada".
- **Triangulación (una sola escala, automática):** la confianza depende de cuántas fuentes *independientes* coinciden: cada medio de prensa distinto (un medio con dos nombres cuenta uno; los que repiten el mismo titular de agencia cuentan uno) y cada familia no periodística (oficial nacional, satélite, internacional, modelo) cuenta una. **Alta** = 3 o más, **Media** = 2, **Baja** = 1 (no es falso: aún no lo respalda otra fuente). La regla vive solo en `triangulacion.py` y una prueba comprueba que `docs/lib.js` (`SALA.TRI`) dice lo mismo. «Confirmado», «probable» y «sin corroborar» quedan reservados para las definiciones de caso epidemiológico.
- **Aprendizaje permanente (`aprendizaje.py`):** cada hecho que se cierra (7 días sin actividad) se suma una sola vez al historial de cada medio que lo publicó. De ahí salen, en cada ciclo y sin intervención: el **respaldo** de cada medio (qué parte de sus hechos recogió después otra fuente independiente, con encogimiento hacia el promedio e intervalo de Wilson), su **etapa** (en prueba, en consolidación, consolidada) y el **factor 0,75–1,25** que ajusta su peso en el puntaje de credibilidad; las **variables críticas** (información mutua con el respaldo; solo se llama crítica a la que supera al azar en una prueba G con corrección de Bonferroni); y la **calibración** del criterio «n medios independientes» (sensibilidad, especificidad, VPP y J de Youden). Además reordena la lectura de portales según lo que aportan (ninguno queda más de 12 h sin leerse) y propone medios nuevos que aparecen en las notas: se suman solo si su sitio se puede leer y sus notas hablan de Bolivia. Todo queda en `docs/aprendizaje.json` y se ve en la portada («Aprender y consolidar») y en `fuentes.html`. **Límites declarados:** son etiquetas débiles (respaldo posterior, no veracidad), no hay verdad de referencia validada por el CCES, y los umbrales de la escala (3 y 2) no se cambian solos: el sistema mide y sugiere.
- **Índice de riesgo relativo** (tipo INFORM) entre municipios; no es una probabilidad. Pesos y cortes por validar con el CCES.

## Estructura
| Carpeta / archivo | Qué hace |
|---|---|
| `docs/` | Sitio estático (HTML + JS, sin servidor). Los datos son archivos `docs/*.json` que escribe el motor. |
| `docs/lib.js`, `s2.js`, `territorio.js`, `evidencia.js` | Utilidades compartidas, cabecera y estilos, capa territorial (339 municipios) y panel de evidencia por familia de fuente. |
| `docs/triangulacion.html` | Triangulación: dónde coinciden hoy las fuentes independientes y qué verificar primero (antes «Centro de mando»; `centro.html` redirige). |
| `docs/mapa-vivo.html` | Mapa en vivo: dónde ocurre algo ahora (ventana de 6 h a 7 días, capas, lista de lo último con ubicación). Usa `app.js` en modo `data-vista="map"`; `index.html#map` redirige. |
| `docs/modulo.html`, `geologica.html`, `meteorologica.html`, `hidrologica.html` | Un diseño por tipo de evento. |
| `ejecutar.py` y módulos `*.py` | Motor: recolecta (SENAMHI, sismos, NASA FIRMS, caudales, prensa, OPS/OMS…), depura (`depurar.py`), unifica hechos (`unificar.py`) y genera informes PDF. |
| `triangulacion.py` | Definición única de la escala Alta / Media / Baja, de las familias de fuentes y de la identidad de los medios (qué cuenta como fuente independiente). |
| `aprendizaje.py` | Aprendizaje permanente: respaldo y etapa de cada medio, variables críticas, calibración del nivel de confianza, lectura adaptativa de portales y candidatos a medios nuevos (`docs/aprendizaje.json`). |
| `vigilancia_fuentes.py` | Vigilancia de fuentes: anota desde cuándo falla cada una (`docs/estado_fuentes.json`) y avisa por Slack cuando lleva 12 h seguidas con error (recordatorios a las 24 h, 72 h y cada semana). Límite: solo vigila las fuentes que registra el ciclo principal; no cubre las fallas parciales dentro de una fuente. |
| `frescura.py` | Vigilancia de los flujos que corren aparte del ciclo principal (aire, derrumbes, riesgo, lagos, aprendizaje, red hidrológica, población): mide la edad del último dato de cada uno (`docs/estado_fuentes.json`, clave `flujos`), lo marca «Con retraso» o «Sin actualizar» y avisa por Slack al llegar al límite de cada flujo, con el mismo calendario de recordatorios. Los números son de este registro y salen de lo que GitHub realmente ejecuta (corre menos veces que lo programado: hasta 33 h entre dos corridas diarias): cada flujo se relanza solo desde su «retraso» (aire 3 h, derrumbes 4 h, riesgo 26 h, aprendizaje 30 h, lagos 8 días, anuales 368 días) y avisa por Slack desde su límite (12 h, 12 h, 36 h, 48 h, 10 días y 379 días). Límite: mide cuándo corrió el flujo, no si sus fuentes respondieron; si el propio ciclo principal se detiene, tampoco corre. |
| `autorreparacion.py` | Autorreparación: GitHub retrasa o salta las corridas programadas (aire y derrumbes corrían 1 o 2 veces al día). El ciclo principal, que corre 3 o 4 veces por hora, relanza por la API de GitHub (`workflow_dispatch`) los flujos de `frescura.py` que pasan de su «retraso»: no duplica si ya hay una ejecución en cola o en curso, duplica la espera con cada intento sin éxito (1, 2, 4, 8, 16 h y luego 1 día) y anota lo hecho en `docs/estado_fuentes.json` (clave `relanzado`); el aviso de Slack y la página Fuentes lo cuentan. Límite: solo actúa si el ciclo principal corre y no arregla un flujo que falla por dentro; necesita el permiso `actions: write` de `sala.yml`. |
| `sonda_sismos.py`, `sonda_portales.py` | Diagnósticos manuales (se lanzan desde Actions): muestran qué devuelve hoy una fuente cuando deja de leerse. No modifican datos. |
| `riesgo_diario.js` | Calcula el índice de riesgo diario ejecutando **el mismo código del sitio** (`docs/territorio.js`) sobre `docs/`. |

## Flujos automáticos (`.github/workflows/`)
- `sala.yml` — cada 30 min: recolecta, unifica, genera informes y guarda en `docs/`. Archiva PDFs de más de 90 días en GitHub Releases.
- `riesgo.yml` — diario 07:40 (hora de Bolivia): escribe `docs/riesgo_diario.json` y agrega una columna a `docs/riesgo_historial.json` (máx. 400 días).

## Probar en local
```bash
cd docs && python3 -m http.server 8766        # sitio en http://localhost:8766
npm install --no-save jsdom@24.1.3 && node riesgo_diario.js docs   # índice de riesgo del día
```

## Ramas
`main` = producción · `v3-prueba-de-valor` = espejo de desarrollo.
