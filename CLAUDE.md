# Radar de Empleo

Panel local en Python que rastrea ofertas IT junior en portales argentinos, las filtra y puntúa contra mi perfil, las analiza con Gemini y me manda un resumen diario. Es una herramienta de uso personal publicada como parte de mi portfolio (repo público), así que prefiero código claro y bien testeado antes que features extra, y nada personal en lo versionado.

## Stack

Python 3.12 o más nuevo · Flask + Jinja2 · SQLite · requests + BeautifulSoup · API REST de Gemini · Gmail SMTP

## Estructura

- `radar/sources/`: una clase por portal; todas heredan de `radar/sources/base.py`. `alertas_mail.py` lee alertas de una etiqueta de Gmail por IMAP, sólo lectura y sólo en la PC (apagada, todavía sin lectores)
- `radar/scoring.py` y `radar/reglas/`: filtro y puntaje por reglas; `scoring.py` orquesta y `reglas/` separa las de desarrollo, funcional y soporte, y las de texto
- `radar/ai.py`: análisis de ofertas, cartas y CV adaptado con Gemini
- `radar/cv_adaptado.py`: formato del CV adaptado, control contra `perfil/cv.md`, cobertura de palabras clave y encabezado (sin IA)
- `radar/ats.py`: programa de selección del aviso (página pública, reglas) y sus pautas con fuente pública
- `radar/preparacion.py`: CV y speech automáticos de las mejores ofertas, con tope diario; lo dispara n8n (`n8n/radar-preparar.json`) por `POST /api/preparar`
- `radar/respuestas.py`: respuestas para las preguntas de pre-filtro de los formularios y el banco de textos propios (sin IA)
- `radar/cv_pdf.py`: qué CV en PDF va a cada oferta según su perfil y qué avisar si no está (sin IA)
- `radar/hoy.py`: la cola de «Hoy» (una oferta por vez), qué hiciste con la última y «Deshacer» (sin IA)
- `radar/estudio.py`: qué estudiar, lo que más piden las ofertas analizadas y no está en el CV (sin IA)
- `radar/notifiers/`: canales de aviso (`email`, `whatsapp`) con interfaz común
- `radar/demo.py`: modo demo con ofertas ficticias (base descartable, sin búsqueda ni IA)
- `scripts/`: lanzador y accesos directos de Windows y gestor de postulaciones
- `radar/acceso.py` y `radar/version.py`: el acceso directo «Postularme» (abre el panel en «Hoy», lo prende o reinicia el que corre código viejo)
- `radar/runner.py`: orquesta la búsqueda en todas las fuentes
- `radar/repetidas.py`: agrupa el mismo aviso guardado más de una vez para mostrar uno solo (sin IA, no borra)
- `radar/web.py`, `radar/templates/`, `radar/static/`: panel Flask en http://127.0.0.1:5050
- `config.json`: palabras clave, filtros, IA y notificaciones
- `perfil/cv.md`: única fuente de verdad sobre mí para la IA; `perfil/candidato.json`: mis datos para el panel (zona, formación, enlaces, textos de la carta y del mensaje); `perfil/respuestas.md`: mis textos para los formularios (opcional). Los tres están ignorados y tienen un ejemplo ficticio (`.example`)

## Comandos

```
python -m radar panel        # abre el panel web
python -m radar panel --demo # panel con ofertas ficticias (puerto 5051, sin datos personales)
python -m radar buscar       # una búsqueda
python -m radar resumen      # busca y manda el resumen (--forzar para reenviar)
python -m radar probar-mail  # mail de prueba
python -m radar probar-whatsapp  # mensaje de prueba por WhatsApp
python -m radar probar-alertas   # cuenta los mails de la etiqueta de alertas (sólo lectura)
python -m radar recalcular   # recalcula puntajes
python -m radar preparar     # CV y speech de las mejores ofertas nuevas (--max N; respeta el tope diario)
python -m radar exportar-demo  # el modo demo como sitio estático (para GitHub Pages)
python -m pytest             # tests
ruff check .                 # lint
iniciar_radar.bat            # doble clic: prepara el entorno y abre el panel (--demo para la demo)
```

## Estado del proyecto

La v2.1.0 está cerrada (ver `CHANGELOG.md`; lo posterior está en «Sin publicar»). La especificación y el progreso están en `docs/specs/radar-v2.md`: leela antes de cualquier tarea y, cuando termines una fase, marcala en el checklist de ese archivo. El repo público es https://github.com/saos1739/radar (historial limpio).

Hasta la Fase 12: la Fase 6 quedó en el modo oscuro, la Fase 7 cerró la documentación técnica (`docs/arquitectura.md`, verificada con Context7), la Fase 10 sumó el perfil «Soporte» (plan B: soporte técnico y técnico de PC, con interruptor en `config.json`), la Fase 11 el CV adaptado a cada aviso (botón en cada oferta, página imprimible) y la Fase 12 el CV para el ATS y la preparación de la entrevista (detección del programa del aviso, pautas, cobertura de palabras clave, foto opcional, historial, speech y preparación automática con n8n). Después:

- Fase 13: empuje a postular (meta diaria, seguimiento a los 7 días, postulaciones manuales, efectividad por portal, respuestas de pre-filtro y la guía de Gemini con Antigravity CLI).
- Fase 14: perfil «Funcional» (Analista Funcional / de Sistemas / Business Analyst Jr), con interruptor en `config.json`, y búsquedas de Salesforce Jr.
- Fase 15: más cobertura (categorías nuevas de Get on Board y nueve empresas más en `empresas`).
- Fase 16: WhatsApp en la corrida diaria de GitHub Actions.
- Fase 17: demo en línea del modo demo en GitHub Pages (`exportar-demo`).
- Fase 18: documentación técnica al día (diagramas en `docs/arquitectura.md`) y `README.en.md`.
- Fase 19: correcciones de la revisión de código de las Fases 14 a 18.
- Fase 20: filtro (Talent.com con el aviso completo, frases excluyentes revisadas, análisis de IA sin CV, Gemini apagado en la nube, reglas con sólo título y zona, aviso completo en todas las fuentes con tope y prioridad) y LinkedIn apagado en la búsqueda local.
- Fase 21: duplicados por republicación, mis datos en `perfil/candidato.json`, estado «Rechazada», registro del CV enviado, lista negra de empresas, base de alertas por mail y `scoring.py` separado por perfil en `radar/reglas/`.
- Fase 22: empresas sin nombre (una sola lista, también en la nube), el embudo descuenta lo que vuelve a «Nueva», «Cargar un aviso» visto en otro lado (con confirmación antes de borrar una postulación y unión con el mismo aviso cuando lo encuentra la búsqueda), InvGate y Analista Funcional en el análisis.
- Fase 23: cola de avisos completos en la nube (recuerda los leídos, tope 40), una descartada por el filtro no tapa a la misma búsqueda en otra ciudad, republicados, seguimiento en dos tiempos («Ya escribí»), qué estudiar y banco de respuestas (`perfil/respuestas.md`).
- Fase 25: «Hoy» de a una oferta con tres pasos («Ya me postulé», «No me interesa», «Más tarde» y «Deshacer»), el resto plegado, y el CV a mano, uno por perfil (`CANDIDATO_CV_PDF` y sus variantes `_DATOS`, `_FUNCIONAL` y `_SOPORTE`).

Queda la Fase 24 (leer Gmail en el panel local), en otra sesión. Lo que tengo que configurar yo está marcado como «pendiente» en el checklist de la spec.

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
