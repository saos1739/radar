# Radar de Empleo

Panel local en Python que rastrea ofertas IT junior en portales argentinos, las filtra y puntúa contra mi perfil, las analiza con Gemini y me manda un resumen diario. Es una herramienta de uso personal publicada como parte de mi portfolio (repo público), así que prefiero código claro y bien testeado antes que features extra, y nada personal en lo versionado.

## Stack

Python 3.12 o más nuevo · Flask + Jinja2 · SQLite · requests + BeautifulSoup · API REST de Gemini · Gmail SMTP

## Estructura

- `radar/sources/`: una clase por portal; todas heredan de `radar/sources/base.py`
- `radar/scoring.py`: filtro y puntaje por reglas (con rama propia para el perfil «soporte»)
- `radar/ai.py`: análisis de ofertas, cartas y CV adaptado con Gemini
- `radar/cv_adaptado.py`: formato del CV adaptado, control contra `perfil/cv.md`, cobertura de palabras clave y encabezado (sin IA)
- `radar/ats.py`: programa de selección del aviso (página pública, reglas) y sus pautas con fuente pública
- `radar/preparacion.py`: CV y speech automáticos de las mejores ofertas, con tope diario; lo dispara n8n (`n8n/radar-preparar.json`) por `POST /api/preparar`
- `radar/respuestas.py`: respuestas para las preguntas de pre-filtro de los formularios (sin IA)
- `radar/notifiers/`: canales de aviso (`email`, `whatsapp`) con interfaz común
- `radar/demo.py`: modo demo con ofertas ficticias (base descartable, sin búsqueda ni IA)
- `scripts/`: lanzador y acceso directo de Windows y gestor de postulaciones
- `radar/runner.py`: orquesta la búsqueda en todas las fuentes
- `radar/web.py`, `radar/templates/`, `radar/static/`: panel Flask en http://127.0.0.1:5050
- `config.json`: palabras clave, filtros, IA y notificaciones
- `perfil/cv.md`: única fuente de verdad sobre mí para la IA

## Comandos

```
python -m radar panel        # abre el panel web
python -m radar panel --demo # panel con ofertas ficticias (puerto 5051, sin datos personales)
python -m radar buscar       # una búsqueda
python -m radar resumen      # busca y manda el resumen (--forzar para reenviar)
python -m radar probar-mail  # mail de prueba
python -m radar probar-whatsapp  # mensaje de prueba por WhatsApp
python -m radar recalcular   # recalcula puntajes
python -m radar preparar     # CV y speech de las mejores ofertas nuevas (--max N; respeta el tope diario)
python -m pytest             # tests
ruff check .                 # lint
iniciar_radar.bat            # doble clic: prepara el entorno y abre el panel (--demo para la demo)
```

## Estado del proyecto

La v2.1.0 está cerrada (ver `CHANGELOG.md`). La especificación y el progreso están en `docs/specs/radar-v2.md`: leela antes de cualquier tarea y, cuando termines una fase, marcala en el checklist de ese archivo. No quedan fases pendientes: la Fase 7 (documentación técnica en `docs/arquitectura.md`, verificada con Context7) se cerró el 15/12/2026. La Fase 6 quedó en el modo oscuro (ya hecho), la Fase 10 sumó el perfil «Soporte» (plan B: soporte técnico y técnico de PC, con interruptor en `config.json`), la Fase 11 el CV adaptado a cada aviso (botón en cada oferta, página imprimible), la Fase 12 el CV para el ATS y la preparación de la entrevista (detección del programa del aviso, pautas, cobertura de palabras clave, foto opcional, historial, speech y preparación automática con n8n) la Fase 13 el empuje a postular (meta diaria, seguimiento, postulaciones manuales, efectividad por portal, respuestas de pre-filtro y la guía de Gemini con Antigravity CLI; en la rama `fase-13-postulaciones` hasta que la revise) y el repo público es https://github.com/saos1739/radar (historial limpio).

## Reglas

- Código, textos, config y commits en español. Respetá la arquitectura y el estilo existentes.
- Antes de escribir código de una fase, mostrame un plan corto (archivos que tocás y por qué) y esperá mi OK.
- Una fase por sesión, con commits chicos: `feat:`, `fix:`, `refactor:`, `test:`, `docs:`.
- Tests junto con cada cambio; corré pytest antes de cada commit. Ningún test hace pedidos reales a internet.
- Nunca escribas claves, mi teléfono, mi mail ni mi nombre completo en archivos versionados, ni rutas de mi PC (`C:\Users\...`). Única excepción: mi nombre completo va en la sección «Autor» del `README.md` (decidido el 22/12/2026). Los secretos y el contacto van solo en `.env` (local) o en GitHub Secrets; `tests/test_contacto.py` y `tests/test_lanzadores.py` vigilan parte de esto.
- El repo es público: los commits salen con el mail noreply de GitHub, y todo lo que se muestre (capturas, ejemplos, tests) usa datos ficticios o el modo demo, nunca mi base real.
- Los cambios para este repo se preparan en una copia con el historial limpio (ver `docs/specs/radar-v2.md`, Fase 9); subirlos lo hace el dueño.
- No borres archivos, no hagas `git push --force` ni reescribas el historial sin preguntarme.
- La herramienta no postula sola ni inicia sesión en ningún portal.
- Si una API externa (CallMeBot, Gemini, un portal) no se comporta como dice la spec, frená y avisame en lugar de improvisar.
- Al cerrar una fase, decime qué cambió, cómo lo pruebo yo y qué tengo que configurar.
- Trabajo en Windows: usá comandos compatibles con PowerShell. El entorno de Python vive en `%LOCALAPPDATA%\RadarEmpleo\venv` (fuera de Google Drive); Git está en `C:\Program Files\Git\cmd` y puede no estar en el PATH.
