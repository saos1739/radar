# Radar de Empleo v2: especificación

## Progreso

- [x] Fase 0: repo presentable y sin datos personales
- [x] Fase 1: filtros alineados con mi perfil
- [x] Fase 2: avisos por WhatsApp (pendiente: tu prueba real con `python -m radar probar-whatsapp`)
- [x] Fase 3: ejecución diaria en GitHub Actions (pendiente: tus secrets, `modo: ci` y la corrida manual del workflow)
- [x] Fase 4: tests, CI y README (tag v2.0.0)

**Después de la v2** (ver "Fases posteriores" al final):

- [x] Fase 5: fuente `empresas` (Greenhouse, Lever y Ashby)
- [x] Fase 6: modo oscuro del panel (el resto del rediseño se descartó: es de uso personal y alcanza con que sea funcional)
- [x] Fase 7: documentación técnica verificada con Context7 (`docs/arquitectura.md` y docstrings)
- [x] Fase 8: efectividad, más entrevistas (auditoría del filtro, frescura, kit de postulación, vista «Hoy»)
- [x] Fase 9: portfolio público: modo demo, doble clic en Windows y README para repo público (v2.1.0)
- [x] Fase 10: perfil «Soporte» (plan B: soporte técnico, mesa de ayuda y técnico de PC), opcional y con interruptor en `config.json`
- [x] Fase 11: CV adaptado a cada aviso con Gemini (imprimible, con control contra el `cv.md`)
- [x] Fase 12: CV para el ATS y preparación de la entrevista (pendiente: instalar n8n, importar el flujo y encender `ia.preparacion_automatica`)
- [x] Fase 13: más postulaciones (meta diaria, seguimiento listo, postulaciones manuales, efectividad por portal, respuestas de pre-filtro) y guía para usar Gemini junto a Claude Code
- [x] Fase 14: perfil «Funcional» (Analista Funcional / de Sistemas / Business Analyst Jr), opcional y con interruptor en `config.json`, y búsquedas de Salesforce Jr
- [x] Fase 15: más cobertura (categorías de datos, DevOps y soporte en Get on Board; nueve empresas más en `empresas`)
- [x] Fase 16: WhatsApp encendido en la corrida diaria (pendiente: activar CallMeBot, cargar los secrets y correr el workflow a mano)
- [x] Fase 17: demo en línea del modo demo en GitHub Pages (publicada el 22/12/2026 en https://saos1739.github.io/radar/)
- [x] Fase 18: documentación técnica al día (diagramas en `docs/arquitectura.md`, docstrings que faltaban, verificación con Context7 del 20/12/2026) y `README.en.md`
- [x] Fase 19: correcciones de la revisión de código de las Fases 14 a 18 (perfil funcional, Salesforce, cobertura del CV, recálculo automático, demo estática, Gemini y remotos de Get on Board)
- [x] Fase 20: filtro: Talent.com baja el aviso completo, frases excluyentes revisadas, IA sin CV, Gemini apagado en la nube, reglas de solo título, inglés, modalidad, años y excluyente/deseable, y el aviso completo pedido en todas las fuentes con tope y prioridad (22/12/2026)
- [x] Fase 21: mejoras de la noche del 22/12 (duplicados, datos personales, seguimiento, base de alertas por mail y `scoring.py` separado por perfil)
- [x] Fase 22: no perder ofertas y medir bien (empresas sin nombre, embudo al volver a «Nueva», cargar un aviso a mano, InvGate y Analista Funcional en el prompt) (22/12/2026)
- [x] Fase 23: aprovechar mejor cada oferta (cola de avisos completos en la nube, una descartada no tapa a otra que pasa el filtro, republicados, seguimiento en dos tiempos, qué estudiar y banco de respuestas) (22/12/2026); pendiente (opcional): escribir tus textos en `perfil/respuestas.md`
- [x] Tanda 1 de la revisión con la base real: búsquedas de Bumeran, ZonaJobs y Empleos IT, títulos mal descartados, cola de 40 y «Hoy» con soporte al final (22/12/2026)
- [x] Tanda 2 de la revisión con la base real: límite de días en «Hoy», años escritos en letras, avisos cerrados, repetidos una sola vez y modelo de respaldo de Gemini (22/12/2026)
- [ ] Fase 24: leer Gmail en el panel local (alertas de LinkedIn y respuestas de empresas); otra sesión
- [x] Fase 25: «Hoy» de a una oferta, con el CV principal a mano (23/12/2026)
- [x] Publicación: repo público https://github.com/saos1739/radar con el historial limpio (12/12/2026); este repo privado sigue como respaldo

## Objetivo

1. Recibir las ofertas nuevas que encajan con mi perfil por **WhatsApp**, además del mail.
2. Que funcione **aunque mi PC esté apagada**, corriendo una vez por día en GitHub Actions.
3. Filtros alineados con mi perfil actual (ver abajo).
4. Repo listo para mostrar: sin datos personales, con dependencias declaradas, tests y CI.

**Fuera de alcance:** postular automáticamente, iniciar sesión en cualquier portal, sumar fuentes de empleo nuevas, rehacer el panel web.

## Mi perfil (fuente de verdad)

Usá estos datos para actualizar `perfil/cv.md` y las listas de stack del scoring. No agregues nada que no esté acá. Mis datos de contacto los cargo yo en mi copia local.

- **Situación:** egresé de la Tecnicatura en Desarrollo de Software (IFTS N.º 29) en noviembre de 2026 y busco mi primer trabajo en IT.
- **Ubicación:** Buenos Aires, zona sur; viajo sin problema a CABA.
- **Busco:** full time (preferido); presencial o híbrido en CABA / GBA Sur, o remoto.
- **Inglés:** B2 (intermedio-alto).
- **Experiencia laboral formal en IT:** ninguna todavía (primer empleo). Sí tengo un proyecto real en equipo: Innova Lab (Agencia de Habilidades para el Futuro, GCBA; mayo a agosto de 2026; programa de práctica de 13 semanas, no un empleo), donde desarrollé el frontend de una app mobile de aprendizaje de matemáticas con React Native y trabajé a diario con perfiles de UX/UI, Backend, Data Analytics y QA.
- **Puestos objetivo, en orden de prioridad:**
  1. Desarrollador Full Stack / Frontend / Backend Jr o Trainee (JavaScript/TypeScript, React, React Native, Node.js, Python)
  2. Analista de Datos Jr / BI Jr (Python, Pandas, SQL)
  3. Cloud Jr (Google Cloud, AWS)
- **Stack:** JavaScript, TypeScript, React, React Native (Expo), Astro, Node.js, Express, Python, Django, Flask, SQL (MySQL, PostgreSQL, SQLite), Pandas, scikit-learn, Jupyter, Google Cloud, AWS, Git/GitHub, Postman, Figma, n8n, Salesforce, C# (básico).
- **Formación:** Tecnicatura en Desarrollo de Software, IFTS N.º 29 (egreso: noviembre de 2026).
- **Certificaciones y cursos:**
  - Google Cloud Engineering Certificate (noviembre de 2026); Google Cloud Computing Foundations + 4 skill badges (octubre de 2026)
  - AWS Academy Cloud Foundations
  - Data Analytics con Python, Talento Tech (2025); Machine Learning, Talento Tech (agosto de 2026)
  - Business Intelligence, Talento Tech (2025)
  - Desarrollador en Plataforma Salesforce, Talento Tech (2024); rango Mountaineer en Trailhead
  - Full Stack Python y Full Stack JavaScript/Node.js, Codo a Codo (2023)
  - Desarrollo Web, Coderhouse (2022); #SeProgramar, Argentina Programa (2022)
- **Proyectos:**
  - Radar de Empleo (este repo).
  - Rodando X MZA: app móvil para que usuarios de silla de ruedas en Mendoza planifiquen rutas accesibles y reporten obstáculos. Hago el frontend mobile con Expo y React Native (trabajo en equipo, repo privado).
  - Análisis de datos con Python: proyecto final de Data Analytics en Jupyter con Pandas y visualizaciones.
  - Innova Lab (Agencia de Habilidades para el Futuro, GCBA): Frontend Developer en el equipo que desarrolló una app educativa de matemáticas.
  - App web CRUD con Node.js + Express + SQL, y plataforma web con Django.

---

## Fase 0: repo presentable y sin datos personales

- Crear `requirements.txt` con lo que el código realmente importa (revisá los imports) y `requirements-dev.txt` con `pytest` y `ruff`.
- Hoy hay archivos versionados con mi teléfono y mis postulaciones reales: `perfil/cv.md`, `postulaciones/`, `tracking_postulaciones.md`, `plantillas/`, `scripts/gestor_postulaciones.py` y el texto de firma al final de `radar/ai.py`.
  - Pasá esos datos a archivos ignorados por git y dejá versiones de ejemplo con datos ficticios (`perfil/cv.example.md`, `plantillas/*.example.md`, etc.).
  - El contacto que firma las cartas sale de variables de entorno (`CANDIDATO_TELEFONO`, `CANDIDATO_EMAIL`) o del cv local, nunca del código.
  - `config.json` no debe tener mi mail: el destinatario sale de `RADAR_DESTINATARIO` (si no existe, `GMAIL_USER`).
  - Usá `git rm --cached` para dejar de versionarlos sin borrarlos de mi disco. No reescribas el historial: al final decime qué datos siguen en el historial para que yo decida.
- Agregar `.env.example` con todas las variables, sin valores reales.

**Listo cuando:** buscar mi teléfono con `git grep` no devuelve nada en el árbol actual y la app arranca igual usando mis archivos locales.

## Fase 1: filtros alineados con mi perfil

- El scoring debe leer el stack propio y el stack ajeno desde `config.json` (por ejemplo `perfil.stack_core` y `perfil.stack_ajeno`) en lugar de constantes en `scoring.py`, para que actualizar mi perfil no requiera tocar código. Los valores actuales quedan como default.
- Cambios de reglas (cada uno con su test, en esta misma fase):
  1. **React Native:** sacarlo de `TITULO_STACK_AJENO` y sumarlo al stack propio, junto con TypeScript, Expo, Flask, Pandas y scikit-learn.
  2. **Puestos:** sumar palabras clave de búsqueda para Analista de Datos Jr / BI Jr y Cloud Jr (por ejemplo "analista de datos junior", "data analyst junior", "analista bi junior", "cloud junior", "cloud engineer junior", "devops junior"), además de las de Full Stack que ya existen.
  3. **Experiencia:** si el mínimo exigido es 0–1 año, normal; si es 2 años, **no excluir**: marcar como "aplicá igual" con una penalización; si es 3 años o más, excluir.
  4. **Remoto desde el exterior:** hoy se excluye cualquier país extranjero. Nueva regla: si es 100 % remoto y acepta Argentina, LATAM o "anywhere", se mantiene con una penalización leve; si es presencial/híbrido fuera del AMBA o exige residir en otro país, se excluye.
  5. **Inglés:** B2 alcanza para "intermedio", "intermedio-avanzado" y "upper intermediate". Se siguen excluyendo "avanzado", "fluido", "bilingüe", C1 y C2.
  6. **Jornada:** part time o freelance restan puntos pero no excluyen.
  7. **Regla de portfolio:** una oferta tiene que mencionar al menos una tecnología de mi stack core o encajar con uno de los 3 puestos objetivo; si no, se descarta. Verificá si la lógica actual ya lo cubre y completala si falta.
- Cada oferta guarda una etiqueta legible ("encaja" o "aplicá igual") y sus motivos, para mostrarlos en el mail y en WhatsApp.
- Actualizá el prompt de `radar/ai.py` para que evalúe contra los 3 puestos objetivo y respete la regla de "aplicá igual".

**Listo cuando:** hay tests con avisos de ejemplo que cubren las 7 reglas y pasan.

## Fase 2: avisos por WhatsApp

- Refactorizar `radar/notify.py` en un paquete `radar/notifiers/` con una interfaz común (por ejemplo `enviar(ofertas) -> resultado`) y dos implementaciones: `email.py` (lo actual) y `whatsapp.py`.
- WhatsApp vía **CallMeBot** (gratis para uso personal, solo manda a tu propio número, texto plano). Variables: `WHATSAPP_PHONE` y `CALLMEBOT_APIKEY`. Leé la documentación actual de CallMeBot antes de implementar (formato de la URL, límites y largo máximo del mensaje).
- Formato del mensaje: encabezado con fecha y cantidad; las 5 ofertas con mejor puntaje, cada una con puntaje, etiqueta, título, empresa, modalidad y link; cierre "+N más en tu mail". Si supera el largo máximo, partirlo en varios mensajes con una pausa entre envíos.
- Config: `notificaciones.canales: ["email", "whatsapp"]`. Si un canal falla, se loguea y se sigue con el otro. Una oferta queda marcada como avisada si llegó por al menos un canal.
- Comando nuevo: `python -m radar probar-whatsapp`.
- Dejá la interfaz lista para sumar otro proveedor más adelante (Twilio, Meta Cloud API), pero no lo implementes ahora.

**Listo cuando:** los tests con HTTP mockeado pasan y me llega el mensaje de prueba a WhatsApp.

## Fase 3: ejecución diaria en GitHub Actions

- Modo sin panel: `python -m radar resumen --ci` (no abre navegador; los links al panel local no se incluyen en los avisos).
- Workflow `.github/workflows/radar-diario.yml`:
  - Programado todos los días a las 8:17 hora Argentina (hoy 10:17) (`17 11 * * *` en UTC; después se movió a las 10:17: `17 13 * * *`). Evitá el minuto 0: GitHub demora más los jobs programados a la hora en punto. Sumá `workflow_dispatch` para correrlo a mano.
  - Python 3.12 con caché de pip; `concurrency` para que no se pisen dos corridas; `permissions: contents: write` solo para guardar el estado.
  - Secrets: `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `RADAR_DESTINATARIO`, `WHATSAPP_PHONE`, `CALLMEBOT_APIKEY` y `GEMINI_API_KEY` (opcional).
- **Estado entre corridas:** cada corrida de GitHub arranca vacía. Guardá solo hashes de las ofertas ya avisadas (sin títulos ni el estado de mis postulaciones) en `notificados.json`, en una rama huérfana `radar-state`. Borrá entradas de más de 45 días.
- **Fuentes en la nube:** LinkedIn y otros portales pueden bloquear IPs de servidores. Una fuente que falla se loguea y se saltea, nunca corta la corrida, y el resumen dice qué fuentes fallaron. Agregá `busqueda.fuentes_ci`, separada de `fuentes_activas`, con LinkedIn desactivado por defecto.
- La tarea programada de Windows sigue funcionando como alternativa local. Agregá `notificaciones.modo: "local" | "ci"` para no recibir avisos repetidos si se usan las dos.
- Documentá en el README que GitHub desactiva los workflows programados en repos públicos después de 60 días sin actividad, y cómo reactivarlos.

**Listo cuando:** una corrida manual del workflow manda mail y WhatsApp, y una segunda corrida no repite ofertas.

## Fase 4: tests, CI y README

- Completar `tests/` con `pytest`: reglas del scoring, formato de los mensajes, notifiers con SMTP/HTTP mockeados y limpieza del estado. Ningún test hace pedidos reales a internet.
- Workflow `.github/workflows/tests.yml` que corre `ruff` y `pytest` en cada push y PR, con su badge en el README.
- README:
  - Reemplazar la sección "¿Queda bien o mal tener este proyecto en GitHub?" por "Decisiones de diseño y uso responsable": no postula solo, no inicia sesión, respeta pausas entre pedidos, datos personales fuera del repo.
  - Arreglar el árbol de carpetas (dice `LABUBU/`), actualizar el diagrama mermaid con los notifiers y GitHub Actions, y sumar instalación, variables de entorno, uso local, uso en la nube y una sección corta "Stack y lo que aprendí".
  - Cambiar "Desarrollado para" por "Autor: Santiago Rojas", con links a LinkedIn y GitHub.
  - Opcional: un resumen de 3 líneas en inglés al principio.
- Tag `v2.0.0` con un `CHANGELOG.md` breve.

---

## Fases posteriores

La v2 dejaba fuera de alcance sumar fuentes y rehacer el panel; estas fases lo retoman a pedido.

### Fase 5: fuente `empresas` (Greenhouse, Lever y Ashby)

Revisión de los sitios recomendados (10/11/2026): Get on Board, LinkedIn, Computrabajo y Bumeran ya son fuentes. Indeed responde 403 a pedidos automáticos y sus términos prohíben el scraping; la página de empleos de Coderhouse solo tiene vacantes internas (la bolsa para alumnos exige sesión); no se encontró la URL vigente del Portal de Primer Empleo de CESSI; Google Jobs no tiene API pública. Ninguno de esos se suma.

Sí se suman las empresas que publican en Greenhouse, Lever o Ashby, porque los tres tienen una API pública y oficial de avisos (JSON, sin login):

- Greenhouse: `GET https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true`
- Lever: `GET https://api.lever.co/v0/postings/{slug}?mode=json`
- Ashby: `GET https://api.ashbyhq.com/posting-api/job-board/{slug}`

Requisitos:

- Una sola fuente `empresas` que lee la lista de `busqueda.empresas` (`nombre`, `ats`, `slug`), así sumar una empresa no requiere tocar código.
- Solo pasan avisos cuya ubicación menciona Argentina, Buenos Aires/CABA o LATAM/"anywhere". El resto (seniority, experiencia, inglés) lo decide el scoring como con cualquier fuente.
- Pausa entre empresas; una empresa que falla se loguea y se saltea; si fallan todas, la fuente cuenta como fallida.
- Tests con HTTP simulado para los tres formatos.

**Listo cuando:** los tests pasan y una búsqueda real con `fuentes_activas: ["empresas"]` trae avisos de las empresas configuradas.

### Fase 6: modo oscuro (rediseño descartado)

Originalmente era un rediseño visual completo. Se redujo a lo que sirve: modo oscuro con variables CSS (`radar/static/style.css`), automático según el sistema y con botón en la barra (`?tema=dark|light` en la URL). Sin cambiar rutas ni lógica.

### Fase 7: documentación técnica verificada con Context7

Docstrings donde falten y un `docs/arquitectura.md` (flujo de una búsqueda, fuentes, scoring, notificadores, CI), verificando contra la documentación actual (Context7) cada uso de Flask, requests, BeautifulSoup y la API de Gemini.

**Hecho (15/12/2026):** `docs/arquitectura.md` (con diagrama Mermaid y la tabla de verificación) y docstrings de una
línea en las funciones y clases públicas que no tenían. Todos los usos coinciden con la documentación; quedan
anotadas dos observaciones que no son errores (la `secret_key` fija de un panel local y las conexiones de SQLite).

### Fase 8: efectividad (más entrevistas)

Objetivo: que la herramienta aumente las chances de entrevista, no solo que encuentre avisos. Se partió de una auditoría
de las 556 ofertas guardadas en la base local (535 descartadas): el filtro tiraba avisos buenos y dejaba pasar otros malos.

- **Filtro:** nivel no declarado → «revisá el nivel» (−15) si el aviso es claramente de tu stack; títulos con tu stack y uno
  ajeno se conservan con −10; «Engineer I» es nivel de entrada; «intern» solo como palabra entera; un requisito explícito de
  3 años o más pesa más que «valoramos proyectos personales».
- **Frescura:** +8 hoy o ayer, +4 hasta 3 días, −10 desde 30 días (`scoring.dias_desde`).
- **Mail:** antigüedad, qué destacar, requisitos que faltan, mensaje listo para el recruiter y link de búsqueda de recruiters.
- **Panel:** vista `/hoy` (para postular hoy, seguimiento a los 7 días, embudo) y link a recruiters en cada oferta.
- **División Desarrollo / Datos:** el perfil se guarda en `jobs.perfil` (lo calcula `scoring.evaluate`; `db.init_db`
  migra las ofertas viejas) y el panel lo filtra en **Ofertas** y **Hoy** con `?perfil=desarrollo|datos`. Las ofertas de
  Cloud cuentan como Desarrollo. El mail y WhatsApp no se dividen.
- **Perfil de datos:** `scoring.perfil_de_oferta` distingue ofertas de datos / BI de las de desarrollo; la IA y las
  plantillas sin IA (carta y mensaje al recruiter) usan el perfil de Analista de Datos en las primeras. Los textos sin IA
  solo nombran lo que figura en el CV (no Power BI, por ejemplo).

**Listo cuando:** `pytest` y `ruff` pasan, y sobre la base real el filtro pasa de 10 a 31 ofertas visibles con motivos legibles.

### Fase 9: portfolio público (v2.1.0)

Objetivo: poder mostrar el proyecto sin exponer datos personales y que sea fácil de encender.

- **Modo demo:** `python -m radar panel --demo` con ofertas ficticias (`radar/demo.py`), en una base descartable y en el puerto 5051; bloquea búsqueda, IA, cartas y configuración. Capturas en `docs/img/`.
- **Doble clic en Windows:** `iniciar_radar.bat` + `scripts/iniciar_radar.ps1` (entorno en `%LOCALAPPDATA%\RadarEmpleo\venv`) y `scripts/crear_acceso_directo.ps1` para el escritorio. Los `.bat` ya no tienen rutas personales.
- **Datos personales:** el nombre sale de `CANDIDATO_NOMBRE`; `LICENSE` MIT; README para repo público.
- **Publicación:** el historial viejo de `main` tiene el mail, el teléfono, el CV y las postulaciones de los primeros commits (hasta `4adb4ad5`). No se publica ese repo: se sube una copia con el historial limpio (`git filter-repo`) a un repo nuevo y el actual queda privado como respaldo.

**Listo cuando:** `pytest` y `ruff` pasan, el modo demo arranca sin claves y la auditoría del historial de la copia limpia no encuentra datos personales.

### Fase 10: perfil «Soporte» (plan B)

Objetivo: sumar los puestos de soporte técnico, mesa de ayuda y técnico de PC como tercer perfil, para tener más avisos de entrada sin mezclarlos con el desarrollo. Es opcional: `perfil.soporte.habilitado` en `config.json` (sin la sección queda apagado y todo funciona como antes).

- **Reglas propias** (`radar/scoring.py`, constantes `SOPORTE_*`): un aviso es de soporte si el título lo dice (o «soporte» a secas con una descripción de informática) y no nombra también un puesto de desarrollo, datos o cloud. Se descartan los de otro rubro (comercial, administrativo, call center, SAP, electrónica, servidores) y los de nivel 2 o más. El nivel de entrada (`N1`, «nivel 1») cuenta como junior y, sin nivel declarado, se conserva con «revisá el nivel». La zona, el inglés, los años de experiencia y el seniority siguen las mismas reglas que desarrollo.
- **Puntaje:** sólo suman las habilidades que figuran en el CV (`perfil.soporte.habilidades`: formateo de Windows, armado y cambio de componentes, limpieza y mantenimiento), 10 puntos cada una hasta 30. El stack de desarrollo no suma.
- **Panel y avisos:** pestaña «Soporte» (sólo si está habilitado), etiqueta en cada oferta y, en el resumen diario, las de soporte van después de las de desarrollo y datos. Las búsquedas de `perfil.soporte.palabras_clave` se suman a las de siempre.
- **IA:** enfoque propio (`ENFOQUE_SOPORTE`), plantilla de carta y mensaje al recruiter. La experiencia de hardware se cuenta siempre como informal (en casa y con equipos de amigos), nunca como empleo, y no se afirman redes, servidores ni herramientas de tickets si el CV no las menciona.
- **CV local:** `perfil/cv.md` suma el puesto 4 y la experiencia informal; `perfil/cv.example.md` trae el ejemplo.
- **Límite conocido:** Get on Board sólo se consulta en su categoría de programación; los avisos de soporte llegan por las demás fuentes.

**Listo cuando:** `pytest` y `ruff` pasan, con tests de las reglas, el apagado, el panel, la IA y el resumen diario.

### Fase 11: CV adaptado a cada aviso

Objetivo: postular a cada aviso con un CV orientado a ese puesto, armado a partir de `perfil/cv.md`, en lugar de elegir entre los PDF fijos.

- **IA** (`ai.tailor_cv`): Gemini arma el contenido de un CV de una página. Puede elegir qué mostrar, ordenarlo por lo que pide el aviso y reescribir título, resumen y viñetas con el vocabulario del aviso cuando significa lo mismo. No puede agregar tecnologías, empresas, fechas, cifras, logros ni años de experiencia: lo que el aviso pide y el CV no tiene va aparte (`requisitos_faltantes`). Usa el enfoque del perfil del aviso (desarrollo, datos o soporte) y, si el aviso está en inglés, el CV sale en inglés.
- **Control sin IA** (`radar/cv_adaptado.py`): deja la respuesta en un formato fijo con topes para que entre en una página y la compara con el `cv.md`. Avisa si nombra una tecnología (stack del `config.json` y una lista de tecnologías ajenas frecuentes) o años de experiencia que el `cv.md` no respalda. En los grupos del stack cuyos alias son sinónimos («node», «Node.js») cualquiera cuenta; en Datos/BI, SQL y HTML/CSS cada alias va por separado («Pandas» no respalda «Power BI»).
- **Encabezado:** nombre, teléfono, mail, ubicación y links salen del `.env` y del `cv.md`, nunca de la respuesta de la IA.
- **Panel:** tarjeta «CV para este aviso» en cada oferta (generar o regenerar, link y alertas) y página `/oferta/<id>/cv` en A4, editable antes de imprimir y lista para guardar como PDF con Ctrl+P. Lo que falta y los cambios se muestran aparte y no se imprimen. Se guarda en `jobs.cv_adaptado` (JSON, migración automática); se genera solo a pedido, nunca en la búsqueda diaria.
- **Demo:** la generación está bloqueada; la oferta de Río Digital trae un CV ficticio con encabezado inventado (captura en `docs/img/panel-cv.png`).
- **Fuera de alcance:** un CV adaptado sin IA (el `cv.md` es texto libre) y generar el PDF desde Python (sumaría dependencias que fallan en Windows).

**Listo cuando:** `pytest` y `ruff` pasan, con tests del prompt, el formato, el control, el encabezado, la migración, el panel y la demo.

### Fase 12: CV para el ATS y preparación de la entrevista

Objetivo: aplicar el método de un hilo de X que el usuario eligió seguir al pie de la letra. Los pasos son: un CV «madre» con todo (`perfil/cv.md`), detectar con qué programa se publicó cada aviso y adaptar el CV a ese programa, darle a la IA el historial de postulaciones, pedirle el speech de primeras impresiones y automatizarlo con n8n. El límite es el mismo que marca el autor: pasar el filtro no te vuelve competente, así que no se miente. La nota que cita el hilo (CVs con mentiras, entrevistas sin saber de la empresa y sin buenas preguntas) es la razón de la preparación de la entrevista.

- **Programa del aviso** (`radar/ats.py`, sin IA, y `ai.detectar_programa`):
  - Baja la página pública del aviso con `http_get`, sin login. Si el portal la niega (429, 403 o muro de login), sigue con la URL y la descripción guardadas.
  - Las reglas miran, en este orden: `extra["ats"]` de la fuente `empresas`, la URL y las copias del aviso (`alt_urls`), la descripción y el HTML. Reconocen Workday (`myworkdayjobs.com`, `myworkdaysite.com`), SAP SuccessFactors (`successfactors`, `sapsf`, `jobs.sap.com`), HiringRoom (`hiringroom.com`), Greenhouse, Lever y Ashby.
  - Si no hay marca, Gemini lee un extracto del HTML y su respuesta se valida contra la lista de programas conocidos.
  - Si tampoco aparece un ATS conocido, el programa es el portal. Se guarda en el CV (`cv_adaptado.programa`) y se muestra en el panel.
- **Pautas por programa** (en el prompt de `ai.tailor_cv`), según la documentación pública revisada el 12/12/2026:
  - **Workday:** «Skills Match» compara las habilidades de la postulación con las del requisito (pesan más las obligatorias y no mide años), HiredScore pone nota de A a D por calificaciones básicas y preferidas, y la carga del CV lee pdf, doc, docx, htm y txt pero no imágenes.
  - **SAP SuccessFactors:** lee el CV con Textkernel, tiene una limitación conocida con las fechas, su IA compara habilidades y acepta pdf, doc, docx, txt y rtf.
  - **HiringRoom:** lee solo PDF con texto seleccionable; su recomendador con IA cruza experiencia, educación y ubicación con el título y la descripción; sus preguntas de pre-filtro rechazan automáticamente; y la tarjeta del candidato muestra la foto.
  - **Computrabajo:** su guía pide un título de cargo específico y palabras clave del sector sin repetirlas de más.
  - **Sin pautas específicas para candidatos** (se usan solo las generales: términos exactos del aviso, sigla y nombre completo, títulos estándar, fechas en un solo formato, una columna y texto seleccionable): Greenhouse, Lever, Ashby, LinkedIn, Bumeran, ZonaJobs, Get on Board, Empleos IT y Talent. Ningún programa publica un «formato propio» de CV ni una regla sobre la foto.
- **Foto:** la IA decide si conviene según el aviso y el programa, y explica el motivo. El CV la muestra solo si existe `perfil/foto.(jpg|jpeg|png|webp)`, ignorada por git y servida por `/cv/foto`, con el interruptor «Con foto». La demo usa una silueta dibujada.
- **Palabras clave** (`cv_adaptado.cobertura`, sin IA): las del aviso que ya están en el CV, las que están en el `cv.md` pero quedaron afuera y las que no tenés, que no se ponen. Se muestran en `cv.html` (no se imprime) y en la tarjeta del CV.
- **Historial** (`db.historial_postulaciones`):
  - Lleva las ofertas en «Postulé» (con los días sin respuesta) y en «Entrevista», con el perfil, el portal y el programa, más los totales por perfil. Las descartadas no entran porque la base no sabe si fueron antes o después de postular.
  - No manda la empresa ni las notas. Va como contexto al CV y a la carta, nunca como fuente de hechos.
- **Speech y entrevista:** `ai.write_letter` suma el discurso de 45 a 60 segundos, qué averiguar de la empresa y 3 preguntas para el entrevistador. Se guarda en `jobs.entrevista` (JSON, con migración automática) y se muestra en la tarjeta «Preparación de la entrevista». La plantilla sin IA lo deja vacío.
- **Automatización con n8n** (la opción que eligió el usuario):
  - `radar/preparacion.py` prepara el CV y la carta con speech de las mejores ofertas recientes sin CV.
  - El tope diario es `ia.preparacion_automatica.max_por_dia`, con un contador en la base. Está apagada por defecto.
  - n8n la dispara con `n8n/radar-preparar.json`, todos los días a las 10:30 hora argentina, mediante un nodo HTTP Request a `POST /api/preparar`. Ese pedido exige la cabecera `X-Radar-Cliente`. No usa «Execute Command», que n8n 2.x trae bloqueado.
  - Si la PC se prende después de esa hora, el programador del panel hace la preparación del día al arrancar, cuando termina la primera búsqueda (`preparacion.toca_hoy`, `ia.preparacion_automatica.hora`, «10:30» por defecto). Corre una sola vez por día entre n8n y el panel; el comando a mano no cuenta.
  - `python -m radar preparar` hace lo mismo a mano.
- **Sin cambios:** la regla de no inventar de `tailor_cv` y el control `cv_adaptado.verificar` siguen igual. La herramienta no postula sola ni inicia sesión en ningún portal. No se tocan los permisos de Claude Code: el «acceso full machine» del hilo no es parte del radar.

**Listo cuando:** `pytest` y `ruff` pasan, con tests de la detección (reglas, página negada, Gemini y portal), las pautas en el prompt, la foto, la cobertura, el historial, la migración, el speech, la preparación automática, la API, el flujo de n8n y la demo.
### Fase 13: más postulaciones

Objetivo: que el radar empuje a postular, no solo a encontrar. Se partió de la base local del 14/12/2026: 528 ofertas
guardadas, 50 visibles y **ninguna marcada como «Postulé»**. Con cero postulaciones registradas, lo que más mueve las
entrevistas es la cantidad y la velocidad de las postulaciones y el seguimiento, no un filtro más fino. Se decidió de
noche, sin consulta previa, a pedido del usuario («las decisiones tomalas vos»); queda en la rama `fase-13-postulaciones`
para que la revise antes de pasarla a `main`.

- **Fecha de postulación** (`jobs.postulada_at`, con migración automática): se guarda la primera vez que una oferta pasa a
  «Postulé» o a «Entrevista» y no se pisa después. Las ofertas que ya estaban en esos estados toman su `status_at`.
- **Meta diaria** (`objetivo.postulaciones_por_dia` en `config.json`, 5 por defecto; 0 la apaga): la vista «Hoy» muestra
  cuántas postulaciones van hoy y en los últimos 7 días contra la meta, y la racha de días seguidos que se cumplió.
- **Seguimiento listo para copiar:** cada postulación sin novedades hace 7 días o más trae un mensaje corto para el
  recruiter (sin IA, sólo con el puesto, la empresa y el contacto del `.env`/`cv.md`), en «Hoy» y en la oferta.
- **Postulaciones hechas fuera del radar** (LinkedIn Easy Apply, referidos, la web de una empresa): formulario
  «Registrar postulación» en «Hoy» con puesto, empresa, link, portal y descripción opcional. Se guarda con el portal
  elegido como fuente (`extra.manual`), en «Postulé» y siempre visible (aunque el filtro la hubiera descartado), así
  cuenta para la meta, el embudo y el seguimiento. Si el link ya es de una oferta guardada, se marca esa.
- **Efectividad por portal y por perfil:** el embudo de «Hoy» suma una tabla de postulaciones, entrevistas y tasa por
  portal y por perfil, para saber dónde conviene insistir.
- **Respuestas para el pre-filtro:** HiringRoom y otros formularios descartan solos según las preguntas de pre-filtro.
  La página `/respuestas` arma respuestas cortas y honestas a las preguntas frecuentes (experiencia, zona, modalidad,
  disponibilidad, inglés, jornada, formación) a partir de `candidato.*` en `config.json`, con botón para copiar. La
  pretensión salarial sale de `CANDIDATO_PRETENSION` en el `.env` (el `config.json` se versiona y el repo es público);
  sin valor, la respuesta propone consultar la banda. La demo nunca la muestra.
- **Gemini junto a Claude Code** (`docs/gemini-con-claude.md` y la skill `.claude/skills/consultar-gemini/`): cómo usar
  la suscripción de Google AI Pro desde Claude Code con Antigravity CLI (`agy -p`), que reemplazó a Gemini CLI para esas
  cuentas desde el 18/06/2026, y en qué se diferencia de la clave de la API que usa el radar.
- **Demo:** las ofertas ficticias traen fechas de postulación y una postulación manual, para que la meta y la tabla se
  vean con datos. El mensaje de seguimiento de la demo firma la candidata ficticia, nunca el nombre del `.env`.
- **Efectividad:** el embudo y la tabla cuentan como postulación toda oferta con `postulada_at`, también las que después
  pasaron a «Descartada». Límite conocido: una entrevista que después se descarta deja de contar como entrevista.
- **Sin cambios:** la herramienta no postula sola, no inicia sesión ni escribe a nadie: los mensajes se copian y se
  mandan a mano.

**Listo cuando:** `pytest` y `ruff` pasan, con tests de la migración, la meta y la racha, el mensaje de seguimiento, el
registro manual (incluida la URL repetida), la tabla por portal, las respuestas, el panel y la demo.

### Fase 14: perfil «Funcional»

Objetivo: sumar Analista Funcional Jr / Trainee, Analista de Sistemas Jr y Business Analyst Jr como perfil propio, con el
mismo patrón que «Soporte». Es opcional: `perfil.funcional.habilitado` en `config.json` (sin la sección queda apagado y
esos avisos siguen el camino de desarrollo de siempre).

- **Reglas propias** (`radar/scoring.py`, constantes `FUNCIONAL_*`): un aviso es funcional si el título lo dice
  (`perfil.funcional.titulos` o el default) y no nombra también un puesto de desarrollo, datos o cloud. Un título
  funcional manda sobre uno de soporte, salvo que nombre un puesto de soporte técnico (Fase 19). Se descartan los
  funcionales de ERP (SAP, Dynamics, Oracle EBS, JD Edwards, Tango y otros, en el título o como módulos en la
  descripción), los analistas de otros rubros (comercial, pricing, créditos, contable) y los títulos con tecnología
  ajena. La zona, el inglés, los años de experiencia y el seniority siguen las reglas de desarrollo; sin nivel
  declarado se conserva con «revisá el nivel».
- **Puntaje:** sólo suman las habilidades del CV que sirven en el puesto (`perfil.funcional.habilidades`: SQL y modelado
  de datos, prototipos en Figma, Scrum/Kanban, APIs REST y Postman, Salesforce), 10 puntos cada una hasta 30. El stack
  del equipo de desarrollo no suma ni resta; un ERP en la descripción resta.
- **Panel y avisos:** pestaña «Funcional» (sólo si está habilitado), etiqueta y, en el resumen diario, después de
  desarrollo y datos y antes de soporte. Las búsquedas de `perfil.funcional.palabras_clave` se suman a las de siempre.
- **IA:** enfoque propio (`ENFOQUE_FUNCIONAL`) y plantillas de carta y mensaje. El candidato no tiene experiencia formal
  como funcional: no se afirma relevamiento, casos de uso, UML/BPMN ni Jira si el CV no lo dice.
- **Salesforce Jr:** búsquedas de desarrollador y admin en `busqueda.palabras_clave`, y «salesforce» en
  `filtros.palabras_tecnicas` para que «Salesforce Admin Jr» no se descarte como «no es IT».
- **Demo:** tres avisos ficticios (uno que encaja, uno sin nivel declarado y uno descartado por SAP).

**Listo cuando:** `pytest` y `ruff` pasan, con tests de las reglas, el apagado, las búsquedas, el panel, la IA, la
cobertura del CV, el resumen diario y la demo.

### Fase 15: más cobertura

- **Get on Board:** la API pública lista sus categorías en `GET /api/v0/categories`. A `programming` se suman
  `data-science-analytics`, `sysadmin-devops-qa` (no hay una de cloud) y `technical-support`, en
  `busqueda.getonbrd_categorias`. Esto reemplaza el «límite conocido» de la Fase 10.
- **Empresas:** se verificó cada slug con un pedido real a su API pública (20/12/2026, con pausas) y se sumaron sólo las
  que respondían y tenían avisos en Argentina o LATAM: redbee, Emi Labs, Mutt Data, RYZ Labs y Fintual (Lever),
  Sezzle, Nimble Gravity y Greenhouse (Greenhouse) y Silver.dev (Ashby).
- **API distinta a lo esperado (resuelto en la Fase 19):** Get on Board devuelve los remotos con
  `countries: ["Remote"]` y la región en `location_regions` / `location_tenants` (ids), así que el filtro «Argentina
  en `countries`» dejaba pasar casi nada.

**Listo cuando:** `pytest` y `ruff` pasan, con tests de HTTP simulado de las categorías, y una búsqueda real con
`getonbrd` y `empresas` recorre todo sin fallas.

### Fase 16: WhatsApp en la corrida diaria

El workflow `radar-diario.yml` ya pasaba `WHATSAPP_PHONE` y `CALLMEBOT_APIKEY` al paso «Buscar y avisar»; faltaba
encender el canal: `notificaciones.canales` pasa a `["email", "whatsapp"]`. Un test vigila el workflow y la config.
Si los secrets no están, WhatsApp falla, se loguea y el mail sale igual (regla de la Fase 2).

**Listo cuando:** una corrida manual del workflow manda el mail y el WhatsApp (lo hace el usuario: ver REVISAR.md).

### Fase 17: demo en línea

Objetivo: que un recruiter vea el panel desde un link, sin instalar nada. Opción elegida: **sitio estático en GitHub
Pages publicado con un workflow** (gratis, sin servidor que mantener, sin claves y en el mismo repo).

- **Exportación** (`radar/demo_estatica.py`, `python -m radar exportar-demo [carpeta]`): arma la base de demo, recorre
  el panel con el cliente de pruebas de Flask y guarda cada página con links relativos en `_site/` (ignorada por git).
  Sin dependencias nuevas (BeautifulSoup ya estaba).
- **Lo que en estático no anda:** `?perfil=` y `?estado=` son páginas pregeneradas (`ofertas/<estado>-<perfil>.html`,
  `hoy/<perfil>.html`) y un script redirige si llegan como parámetros; `?tema=` ya lo resolvía el JavaScript del panel;
  formularios y botones de estado quedan deshabilitados con «Demo de solo lectura» (los textos se pueden leer y copiar).
- **Sólo datos de la demo:** la página «Respuestas» del modo demo pasa a usar una candidata ficticia
  (`demo.CANDIDATO_DEMO`). `tests/test_demo_estatica.py` exporta con una base, un CV, un `.env` y un `candidato.*`
  centinela y falla si alguno aparece en el sitio.
- **Workflow** `demo-pages.yml`: con cada push a `main` que toque `radar/` o `config.json`, una vez por semana y a mano; permisos
  `contents: read`, `pages: write`, `id-token: write`; `configure-pages@v5`, `upload-pages-artifact@v4` y
  `deploy-pages@v4` según la documentación de GitHub Pages (Context7, 20/12/2026).
- **URL:** https://saos1739.github.io/radar/ (banner y link arriba del README).

**Listo cuando:** `pytest` y `ruff` pasan y, después de activar Pages, el workflow publica la demo.

### Fase 18: documentación técnica al día y README en inglés

Retoma la Fase 7 con lo que se sumó después:

- **Docstrings** en español en los métodos y funciones públicas que no tenían (`search` y `fetch_detail` de cada
  fuente, los notifiers, `ai.py`, `scoring.add` y el gestor de postulaciones).
- **`docs/arquitectura.md`** con diagramas mermaid: recorrido de una búsqueda, cómo se suma una fuente, el scoring y
  sus perfiles (con «funcional»), los notifiers (canal y proveedor), la corrida en GitHub Actions con la rama
  `radar-state` y la demo en línea.
- **Verificación con Context7** (20/12/2026) de Flask, requests, BeautifulSoup y la API de Gemini, sumando los usos
  de la demo estática. Todo coincide; quedan anotadas dos observaciones sin cambiar comportamiento: `models.list` se
  lee sólo en su primera página y `_generate` no mira `finishReason`.
- **`README.en.md`**: traducción completa, con link cruzado desde cada idioma y un test que vigila que los dos
  traigan los mismos comandos, las mismas capturas y links que existen.

**Listo cuando:** `pytest` y `ruff` pasan.

### Fase 19: correcciones de la revisión de código

Revisión a fondo de la rama `mejoras-diciembre` (Fases 14 a 18), con cada hallazgo confirmado por un caso concreto
antes de corregirlo:

- **Perfil funcional** (`radar/scoring.py`): «Analista de Sistemas» es funcional sólo si la descripción no pide stack
  de desarrollo (propio o ajeno) ni infraestructura; con stack sigue el camino de desarrollo con todas sus reglas (un
  aviso con React vuelve a 100, uno con .NET o GeneXus se descarta). Un título que nombra soporte técnico va a soporte.
  Al funcional se le suman las exclusiones por descripción de desarrollo (DNI de CABA, mesa de ayuda). Los rubros
  (seguros, créditos, contable, compras, finanzas) descartan sólo si el título no dice que es de sistemas;
  administrativo, atención al cliente, customer service y sistemas de gestión descartan siempre. Se suman S4HANA,
  JDE, D365, «Consultor/a Funcional», callcenter y RR.HH.
- **Salesforce:** sigue como palabra técnica del título, pero no en el respaldo «título junior + palabra técnica en
  la descripción» (un «Customer Success Jr» que carga clientes en Salesforce no es IT).
- **Cobertura del CV** (`radar/cv_adaptado.py`): las habilidades del perfil que comparten un alias con el vocabulario
  le suman sus alias nuevos a esa entrada; ya no quedan como «No las tenés» ni se cuentan dos veces.
- **Recálculo automático:** la firma de las reglas (`scoring.VERSION_REGLAS`, `filtros` y `perfil`) queda en `meta`;
  si cambia, el panel y la búsqueda recalculan las ofertas guardadas, y las de más de una semana que pasan a visibles
  quedan como avisadas.
- **Demo estática:** `exportar-demo` sólo reemplaza una carpeta vacía o una exportación anterior (`.nojekyll`), usa
  una base temporal propia y restaura `RADAR_DB`; la redirección por parámetros va sólo en los listados y valida el
  perfil; el workflow publica también cuando cambia `config.json`.
- **Gemini:** `_pick_model` recorre todas las páginas (`pageSize=1000`, `nextPageToken`); `_generate` nombra
  `blockReason` y `finishReason` en el aviso y un JSON roto es siempre `AIError`.
- **Get on Board:** se expanden `location_regions`, `location_tenants` y `location_cities`; entran los remotos con
  Argentina entre los países, con la región Sudamérica o sin restricción de país, con ubicación legible («Remoto:
  Argentina, Chile»). Una categoría que no responde 200 queda en el registro.
- **Fuera de alcance:** las búsquedas del perfil funcional no llegan a Bumeran, ZonaJobs ni Get on Board (usan
  consultas cortas propias; habría que probarlas contra el portal real) y WhatsApp sigue sin la marca de perfil.

**Listo cuando:** `pytest` y `ruff` pasan, con tests de cada caso confirmado en la revisión.

### Fase 20: filtro (cerrada el 22/12/2026)

Revisión del filtro con una muestra de la base real (etapa 1) y sus correcciones (etapa 2):

- **Talent.com:** la tarjeta del listado trae solo un fragmento y se guardaba como descripción, así que el aviso nunca
  se pedía. Ahora la oferta queda con la marca `descripcion_parcial` y el filtro decide con el título y la zona; si
  pasan, se baja el aviso. Si no se consigue, la marca pasa a `descripcion_incompleta` y no se descarta por lo que
  falta. Cada búsqueda completa hasta 20 ofertas ya guardadas con el fragmento (también descartadas) cuyo título y
  zona pasen. Migración para las ya guardadas. La modalidad no confunde «soporte remoto» con trabajo remoto.
- **Frases excluyentes:** medidas una por una contra la base; se sacan «dirección CABA en el DNI» e «ingeniería
  electrónica». «cobranza» queda por ahora.
- **IA:** sin `perfil/cv.md` el análisis no reemplaza el puntaje de las reglas (`con_cv`).
- **Nube:** Gemini apagado en la corrida diaria (sin `GEMINI_API_KEY`; el CV no se carga como secret).
- **Solo título y zona:** sin el aviso (sin descripción o con el fragmento) descartan sólo las exclusiones explícitas
  (seniority, puesto no IT, tecnología ajena en el título, zona). Si falta el nivel no se descarta, pero resta 15
  para no mostrar avisos a ciegas.
- **Excluyente o deseable:** por la oración (manda la marca más cercana que lo califica) y por el título de la
  sección; si nada aclara, es requisito.
- **Años:** en un rango vale el mínimo; «5+ years» y «al menos 2 años» cuentan; 2 = «aplicá igual»; 3 o más
  descartan salvo que sean deseables (restan). Los años de la empresa («en el mercado») no cuentan.
- **Inglés:** avanzado, fluido, C1 o bilingüe como requisito descarta; en pasantías y trainee resta 20; deseable
  resta 5; aviso en inglés que acepta Argentina resta 10.
- **Modalidad:** se lee el aviso completo; «100% remoto» gana a la ciudad; «no es remoto», «un día remoto», «2 veces
  por semana» y «soporte remoto» no son remoto total; «trabajo remoto» lo es sólo si no se nombra otra modalidad.
- **Portfolio:** una búsqueda de entrada de IT sin stack (junior, trainee, base de talentos) no se descarta; un
  título con más tecnologías ajenas que propias sí; «experiencia comprobable» sin señal de entrada también.
- **Runner:** una sola cola de avisos por pedir (ofertas nuevas y guardadas de las fuentes con `needs_detail`), hasta
  20 por búsqueda, primero las más recientes y, el mismo día, las de tus puestos objetivo; una oferta repetida se
  pide una vez y un bloqueo del portal (429) no la marca incompleta.
- **Medición:** con la copia de la base, las 30 ofertas marcadas, los 40 títulos y los 3 casos de la revisión pasan de
  9 errores a 0; una muestra ciega de 60 ofertas coincide en 58 (ninguna buena perdida).

**Listo cuando:** `pytest` y `ruff` pasan y las reglas están decididas. Hecho.

### Fase 21: mejoras de la noche del 22/12 (cerrada)

- **Duplicados:** la huella (`util.fingerprint`) trata igual «Jr» y «Junior», ignora la forma societaria, «.com» y
  «Argentina» en la empresa, y usa el «Ref. 12345» de una consultora en lugar del resto del título. Una republicación
  en el mismo portal y la misma ciudad suma su link a la oferta guardada (antes sólo se unían portales distintos); un
  mismo título en otra ciudad del mismo portal, o de una empresa sin nombre («Confidencial», «Importante empresa del
  sector»), queda aparte. Migración `huella_v2` para las huellas guardadas (no une ni borra ofertas viejas). La nube
  sigue reconociendo lo que ya avisó con la huella anterior. En la copia de la base: 196 ofertas en 88 grupos.
- **Datos personales:** `candidato` sale de `config.json` y, con los textos personales que estaban en el código
  (reglas y enfoques de la IA, carta y mensaje sin IA, gestor de postulaciones), pasa a `perfil/candidato.json`
  (ignorado), con `perfil/candidato.example.json` ficticio. Sin el archivo todo funciona con textos genéricos; la nube
  puede recibirlo por `RADAR_CANDIDATO_JSON`. `perfil/cv.example.md` pasa a ser ficticio. `tests/test_candidato.py`
  vigila que el archivo esté ignorado y que sus datos (y su lista `vigilar`) no aparezcan en archivos versionados; los
  tests ya no leen tu `cv.md` ni tu `candidato.json`.
- **Seguimiento:** estado «Rechazada» en `db.ESTADOS` (no fecha una postulación: si nunca estuvo en «Postulé», no
  cuenta para la meta ni la efectividad; si estuvo, suma en `efectividad` y en `historial_postulaciones`). Columna
  `cv_enviado` (JSON: `tipo` adaptado/base/otro, `detalle`, `huella` sha1 de 10 caracteres, `registrado`) que
  `set_status` completa la primera vez que la oferta pasa a postulada y que se corrige con `set_cv_enviado`. Lista negra
  en `filtros.empresas_excluidas`: `scoring.empresa_excluida` compara con `util.empresa_normalizada` (la misma
  normalización de la huella) y descarta antes que las demás reglas, salvo el seniority del título; entra en la firma de
  las reglas, así que cambiarla recalcula la base. Rutas `POST /oferta/<id>/cv-enviado` y
  `POST /oferta/<id>/excluir-empresa` (bloqueada en la demo). Columna `entrevista_at` (migración: `status_at` de las
  que están en «Entrevista»): el embudo, la efectividad y el historial cuentan las entrevistas por esa fecha, así que
  pasar de «Entrevista» a «Rechazada» no las borra. `db.update_rule_score` nunca oculta una oferta con `postulada_at`
  o registrada a mano: si el filtro la descartaría, queda visible con ese motivo. Corregir el CV enviado con el mismo
  tipo no pisa la huella; con otro tipo queda sin huella. La demo calcula la huella con su CV ficticio.
- **Alertas por mail (base):** fuente `alertas_mail` en `radar/sources/alertas_mail.py`, fuera de `fuentes_activas`
  y `fuentes_ci`. `leer_mensajes` abre la etiqueta con `select(buzon, readonly=True)`, busca con `UID SEARCH SINCE`
  (fecha con el mes en inglés, sin depender del idioma de la PC) y baja con `UID FETCH ... (BODY.PEEK[])`; la etiqueta
  pasa a UTF-7 modificado y entre comillas. Errores de IMAP como mensajes propios; el log sólo cuenta. En GitHub
  Actions no corre (`ci.SOLO_EN_TU_PC` y `GITHUB_ACTIONS`). `LECTORES` (por dominio del remitente) está vacío hasta
  tener ejemplos reales: la lista de lo que hace falta está en `docs/alertas-mail.md`.
- **`scoring.py` por perfil:** `radar/reglas/texto.py` (términos, años, inglés, modalidad, fechas), `desarrollo.py`,
  `funcional.py` y `soporte.py`, separados con un script sobre el AST (cada sentencia se movió tal cual). Los tres
  perfiles exponen las mismas piezas y `evaluate` elige el módulo una vez. `scoring.py` conserva `evaluate`, las reglas
  comunes, `perfil_de_oferta` y la firma, y reexporta todo (`__all__`). Comparado sobre las 1.264 ofertas de la base,
  con funcional y soporte encendidos y apagados y la fecha fija: mismo resultado byte a byte (puntaje, motivos,
  descarte, etiqueta y perfil), así que `VERSION_REGLAS` no cambia. `tests/test_reglas_por_perfil.py` fija el contrato.

**Listo cuando:** `pytest` y `ruff` pasan y cada mejora tiene sus tests.

### Fase 22: no perder ofertas y medir bien (cerrada el 22/12/2026)

Origen: una comparación con herramientas open source parecidas (career-ops, JobOps, ai-job-search y JobSync) hecha
sobre el repo público del 12/12/2026. Este repo siguió avanzando (Fases 13 a 21), así que antes de programar se
verificó cada punto contra el código del 22/12/2026 y sólo se hace lo que seguía faltando. El pedido las numeraba 11, 12
y 13, números que ya estaban usados: quedan como Fases 22, 23 y 24.

- **Get on Board y los remotos:** ya resuelto en la Fase 19. Se probaron `fully_remote` sin restricción de país,
  `remote_local` con y sin Argentina, e híbrido en Argentina y en Chile: entran los que se pueden tomar desde Argentina
  y ninguno cae por «Remoto desde el exterior». Se mantiene una diferencia con el pedido: un `fully_remote` limitado a
  otros países (`location_tenants` sin Argentina) queda afuera.
- **Empresas sin nombre:** la huella ya dejaba vacía la empresa anónima (Fase 21), así que dos «Desarrollador Junior»
  de «Confidencial» no se unían. Faltaba:
  - **Una sola lista** (`util.empresa_sin_nombre`) para la huella y para los avisos (`notifiers/formato.py`), que
    tenían dos distintas: «Empresa líder del sector» se unía con cualquier otra «Empresa líder…». Migración
    `huella_v3` para las huellas guardadas (como la `huella_v2`, no une ni borra ofertas viejas).
  - **La nube y la huella anterior:** para no reenviar lo avisado antes del 22/12, `estado_ci` también busca el hash
    con la huella anterior, que incluía «confidencial». Así, un aviso confidencial nuevo con el mismo título que uno
    avisado antes se tomaba como avisado. Con empresas sin nombre ya no se busca: las confidenciales ya avisadas pueden
    llegar una vez más.
- **Embudo:** «Rechazada» y el conteo por fechas (`postulada_at`, `entrevista_at`) ya estaban (Fases 13 y 21): 10
  postulaciones con 1 entrevista y 9 descartadas dan 10 postulaciones, 1 entrevista y 10 %. Faltaba que volver una
  oferta a «Nueva» o «Me interesa» la descuente: `db.set_status` borra esas dos fechas y el CV enviado, así deja de
  contar en el embudo, la meta, la efectividad y el historial. No hace falta una tabla de historial: las dos fechas ya
  dicen por dónde pasó la oferta. Las descartadas viejas con carta o notas se iban a listar para que el usuario
  decida cuáles fueron rechazos (no se adivina): en la base del 22/12/2026 no había ninguna.
- **Cargar un aviso a mano:** el formulario «Registrar postulación» de la Fase 13 pasa a «Cargar un aviso» (vista
  «Hoy»):
  - Link, puesto, empresa, ubicación, modalidad, dónde lo viste y texto del aviso. Se guarda en «Me interesa» o, con
    el otro botón, directamente en «Postulé».
  - Pasa por el mismo puntaje que los demás. Si el filtro lo descartaría, se ve igual, con el motivo como advertencia.
  - Al guardar abre la oferta y, si la IA está configurada, la analiza en el momento; la carta y el CV quedan con sus
    botones, como en cualquier oferta.
  - Usa sólo lo que se pega: no descarga la página del aviso, tampoco al detectar el programa del aviso
    (`radar/ats.py`) cuando se genera el CV.
  - Si ya estaba guardado (el mismo link, un link de otro portal de la misma oferta, o el mismo puesto en una empresa
    con nombre), lleva a esa oferta en lugar de duplicarla.
- **Detalles:** `scripts/gestor_postulaciones.py` ya no tenía los textos de estudiante (salen de
  `perfil/candidato.json` desde la Fase 21). Se suma InvGate a `busqueda.empresas` (Greenhouse, `invgate`; verificado
  con un pedido real el 22/12/2026: 8 avisos, varios en Argentina y LATAM). Analista Funcional ya es el perfil
  «Funcional» (Fase 14); sumarlo a `puestos_objetivo` lo rompería (un título de puesto objetivo deja de ser
  funcional), así que sólo se suma al prompt de `ai.analyze` como cuarto puesto cuando el perfil está encendido.

**Listo cuando:** `pytest` y `ruff` pasan, con tests de cada punto: dos confidenciales con el mismo título se guardan y
se avisan por separado (también contra un estado anterior al 22/12) y las empresas con nombre se siguen uniendo entre
portales; el caso del embudo da 10 / 1 / 10 % y volver a «Nueva» lo descuenta; un test por cada regla de la carga a
mano; InvGate en la config y el cuarto puesto en el prompt.

### Fase 23: aprovechar mejor cada oferta (cerrada el 22/12/2026)

Se sumó al principio la cola de avisos completos en la nube. Qué quedó en cada punto (el pedido original sigue abajo):

- **Cola en la nube:** confirmado, cada corrida arrancaba sin memoria y volvía a pedir los mismos 20 (en la simulación,
  20 de 20 repetidos). `notificados.json` guarda también el hash de cada aviso leído y la corrida siguiente sigue con
  los que faltan: primero el mejor puntaje por título y zona y, a igual puntaje, los más nuevos. Entran unos 14 por día,
  con picos de 39, así que el tope en la nube pasa a 40 (en la PC, 20): los 108 se leen en unas 4 corridas.
  Si una oferta llega al mail sólo por su título, dice «sin leer completo». El log no muestra links ni títulos de avisos,
  tampoco cuando algo falla.
- **Descartada que tapaba a otra:** confirmado. `db.find_duplicate(..., pasa_el_filtro=True)` ignora las que descartó el
  filtro; lo que descartaste vos sigue tapando sus repeticiones.
- **Republicados:** marca `extra.republicada` con la primera y la última fecha; la frescura cuenta desde la primera. En
  otra ciudad sigue siendo otra oferta. Las guardadas se marcan con una migración.
- **Seguimiento:** columnas `seguimientos` y `seguimiento_at`; el segundo mensaje se cuenta desde que escribiste el
  primero, no desde la postulación, y es distinto. Cambiar el estado reinicia la cuenta.
- **Qué estudiar:** `radar/estudio.py`, con un vocabulario de temas y variantes. Aparece desde 2 ofertas y respeta el
  perfil elegido.
- **Banco de respuestas:** `respuestas.banco` lee `perfil/respuestas.md`; la demo usa la plantilla ficticia y un test
  controla que tus textos no aparezcan en ningún archivo versionado.

Pedido original:

- **Una oferta descartada no puede tapar a una que pasa el filtro.** Caso: misma empresa y mismo título, presencial
  en Córdoba por Computrabajo y después en CABA por Bumeran. La de CABA tiene que verse. Confirmarlo primero en el
  código actual y cubrirlo con un test. Pista de una lectura del 22/12/2026: `db.find_duplicate` une avisos de
  portales distintos sin mirar la ciudad, y el runner suma el link (`add_alt_url`) a la oferta guardada aunque esté
  descartada.
- **Republicados:** misma huella y misma fuente, con otro id y otra fecha de publicación, dentro de los 90 días.
  Mostrar «republicado» y no sumar los puntos por aviso fresco (hoy uno de 35 días pasa de 62 a 80 al republicarse).
  Ya existe: desde la Fase 21 una republicación en el mismo portal y la misma ciudad suma su link a la oferta guardada
  (`db.find_duplicate`); hay que revisar qué pasa con la fecha y el puntaje en ese camino y en las otras ciudades.
- **Seguimiento en dos tiempos:** a los 7 días de postularte, y otra vez 7 días después, un mensaje de seguimiento para
  copiar y un botón «Ya escribí». Después del segundo, la oferta sale de la lista. Ya existe el mensaje a los 7 días
  (Fase 13, `db.sin_novedades`).
- **Qué estudiar:** en «Hoy», los requisitos que más se repiten en `requisitos_faltantes` (por ejemplo, «Docker: falta
  en 9 de 20 ofertas»). Sin IA, contando una vez por oferta, agrupando variantes y sin lo que ya está en el CV.
- **Banco de respuestas:** textos propios para preguntas de formulario (remuneración pretendida, disponibilidad,
  inglés, «contanos de vos») en `perfil/respuestas.md`. Se agrega a `.gitignore` antes de crearlo y se versiona sólo
  `perfil/respuestas.example.md`, con datos ficticios. Mostrar también qué avisos traen preguntas:
  `extra.tiene_preguntas` (Bumeran y ZonaJobs) se guarda y no se usa. Ya existe `/respuestas`, que arma respuestas
  cortas desde `perfil/candidato.json` (Fase 13, `radar/respuestas.py`): el banco se suma a esa página.

### Tanda 1: ofertas buenas que se perdían (cerrada el 22/12/2026)

Salió de revisar las ofertas reales de la base. Cada arreglo se comparó antes y después: si sumaba más ruido que ofertas
buenas, no quedaba. Una búsqueda completa sobre una copia de la base pasó de 73 a 102 ofertas visibles: 31 más (15 buenas,
8 dudosas y 8 de ruido) y 2 menos, que al leer el aviso completo pedían más experiencia.

- **Bumeran y ZonaJobs** (`NAVENT_QUERIES`): se suman «datos», «qa», «salesforce», «analista funcional», «analista de
  sistemas», «soporte tecnico» y «soporte it»; salen «pasante sistemas», «node» y «javascript», que devuelven 0.
  «cloud», «mesa de ayuda» y «help desk» no sumaban nada. La primera página alcanza.
- **Empleos IT** (`EMPLEOSIT_QUERIES`): 17 palabras sueltas en lugar de 32 frases.
- **Títulos:** «Técnico soporte», «Junior / Semi Senior» o «Jr/SSR» y «Globex selecciona…» ya no se descartan.
- **Cola:** 40 avisos completos por búsqueda también en la PC; en la nube las ya avisadas no ocupan lugar.
- **«Hoy»:** soporte va después de los otros perfiles (`db.para_postular`), sin tocar los puntajes.
- **Probado y descartado:** sumar «Analista Técnico Funcional» (los avisos eran de Tango, Softland u Oracle, o pedían
  años excluyentes) y leer las seis páginas de programación de Get on Board (de la 4 en adelante son avisos de más de
  dos meses y ninguno pasa el filtro).
- **Gemini:** los cortes del 22/12 fueron por saturación de `gemini-3.8-flash` (503 o sin respuesta), no por la clave ni
  por el límite. Los modelos «lite» respondían en segundos; el modelo de respaldo se sumó en la Tanda 2.
- **Visto de paso, para la Tanda 2:** avisos abiertos desde hace años con buen puntaje (uno de 2024) y «tres (3) años de
  experiencia», que no se lee como 3 años. Las dos cosas quedaron resueltas ahí.

### Tanda 2: a qué me postulo primero (cerrada el 22/12/2026)

Sólo lo que cambia qué oferta aparece primero. No toca los puntajes ni borra ofertas.

- **Límite de días en «Para postular hoy»** (`objetivo.dias_maximos`, 21): antes eran 3 días y quedaban 3 ofertas. En la
  base, la mitad de las ofertas de 60 puntos o más llega al radar con 13 días o más de publicada.
- **Años en letras:** «tres (3) años», «tres años» y variantes cuentan como 3. En la misma oración vale el total y no el
  mínimo de una parte («tres años… con al menos un año en…»).
- **Avisos cerrados** (`Source.cerrado`, `runner._revisar_cierres`): la búsqueda de la PC pregunta por las que no volvieron
  a aparecer. Las cerradas llevan la marca y salen de «Hoy», del mail y de la preparación. LinkedIn no se consulta.
- **Repetidos** (`radar/repetidas.py`): se ve una publicación de cada aviso y su página enlaza las otras.
- **Gemini** (`ia.modelo_respaldo`): sólo si el principal está saturado o no responde. El panel dice qué modelo se usó y el
  CV pasa por el mismo control contra `perfil/cv.md`.

### Fase 25: «Hoy» de a una oferta (cerrada el 23/12/2026)

«Hoy» mostraba diez ofertas con cuatro botones cada una, la primera empezaba a media pantalla y para descartar una había
que ir a otra página. Ahora pregunta una sola cosa por vez.

- **Una oferta por vez** (`radar/hoy.py`, sin IA): la primera de `db.para_postular`, ya sin el tope de diez, con por qué
  sirve, qué mirar antes y tres pasos: leer el aviso, postularte con tu CV y decir qué hiciste. Al decirlo aparece la
  siguiente.
- **Tres respuestas:** «Ya me postulé», «No me interesa» (la pasa a «Descartada») y «Más tarde», que la manda al final
  de la cola de ese día. «Deshacer» devuelve la última a donde estaba, salvo que después la hayas cambiado de estado.
- **CV principal** (`CANDIDATO_CV_PDF` en el `.env`): el panel lo abre y copia su ubicación, para pegarla cuando el portal
  pide el archivo. Al postularte desde «Hoy» queda anotado ese CV con la versión del PDF. En la página de una oferta
  con CV adaptado se sigue anotando el adaptado.
- **Un CV por perfil** (`radar/cv_pdf.py`, ajuste del 23/12/2026): el principal va a desarrollo y cloud (que en el panel
  es parte de desarrollo); datos, funcional y soporte usan el suyo (`CANDIDATO_CV_PDF_DATOS`, `_FUNCIONAL` y `_SOPORTE`).
  Si falta, va el principal y el paso lo avisa. Queda anotado el que se mandó, también desde la página de la oferta y al
  cargar un aviso. Si un PDF se movió o cambió de nombre, el panel dice cuál y qué línea del `.env` corregir; esas líneas
  se leen en el momento, así que alcanza con recargar la página.
- **Lo demás, plegado:** cargar un aviso, los números, qué estudiar y ver un solo perfil. No se saca nada: la carta, el
  CV para el aviso y la entrevista siguen en la página de cada oferta.
- **El panel se abre en «Hoy»**, y el nombre «Radar de Empleo» de la barra también lleva ahí.
- **La demo** usa un CV, una ubicación y un mensaje ficticios; nunca lee los tuyos.
- **Arreglos:** la barra de arriba tapaba el lugar al que lleva un link (el botón de la carta quedaba debajo), en
  ventanas angostas ocupaba demasiado al quedar fija y las tablas de efectividad se encimaban.

**Fuera de alcance:** cambiar los colores o las otras pantallas, leer Gmail (Fase 24) y completar formularios de los
portales.

### Fase 24: leer Gmail (pendiente, otra sesión)

- **Alertas de LinkedIn, sólo en el panel local** (decidido el 22/12/2026): se mantiene lo de la Fase 21, la corrida
  de GitHub Actions no lee el correo (`ci.SOLO_EN_TU_PC`). LinkedIn se recupera en las búsquedas de la PC (el panel,
  su programador o `python -m radar buscar`), no en la de la nube. Falta el lector de LinkedIn: toma el id del link
  (`/jobs/view/{id}` o `/comm/jobs/view/{id}`), usa el mismo uid que la fuente LinkedIn (así una oferta vista por las
  dos vías no se duplica) y saca puesto, empresa y ubicación de la alerta.
- **Lo que ya cubre `radar/sources/alertas_mail.py`** (Fase 21), sin lectores todavía:
  - IMAP por SSL a Gmail con `GMAIL_USER` y `GMAIL_APP_PASSWORD`, los mismos del resumen.
  - Solo lectura: abre la etiqueta con EXAMINE (`select(..., readonly=True)`) y baja los mails con `BODY.PEEK[]`, que
    no los marca como leídos. Nunca mueve, borra, etiqueta ni envía nada.
  - Una sola etiqueta (`alertas_mail.etiqueta`, «Radar/Alertas» por defecto, con su nombre en UTF-7 modificado), los
    últimos `dias` (3) y hasta `max_mensajes` (50), los más nuevos.
  - `decodificar`: remitente, asunto, fecha, texto (o el HTML pasado a texto) y los enlaces http(s) del mail.
  - Lectores por dominio del remitente (`LECTORES` y `lector_para`, que también cubre los subdominios): el diccionario
    está vacío.
  - La fuente `AlertasMail`, apagada (se prende sumando `alertas_mail` a `busqueda.fuentes_activas`), que descarta los
    links que no son http(s), loguea sólo cantidades y no corre en la nube aunque se la active ahí.
  - `python -m radar probar-alertas`: cuántos mails hay en la etiqueta y de qué dominios, sin asuntos ni textos.
  - `docs/alertas-mail.md` (cómo armar la etiqueta y qué ejemplos hacen falta) y `tests/test_alertas_mail.py`, con un
    servidor IMAP de mentira.
- **Respuestas de empresas:** sólo en el panel local, porque las postulaciones viven en la PC. Busca mails de empresas
  a las que te postulaste y propone «Entrevista» o «Rechazada», mostrando la frase en la que se basa. No cambia ningún
  estado sin confirmación.
- Nada de esto corre en GitHub Actions. Igual, los logs registran sólo cantidades, nunca remitentes, asuntos ni
  contenido.
- Antes de programar, pedir un mail real de cada tipo para ver el formato (`docs/alertas-mail.md` lista lo que hace
  falta). No queda en el repo: los tests usan versiones anonimizadas.

**Fuera de alcance de las Fases 22 a 24:** postular solo, iniciar sesión en portales o escribirle a alguien en nombre
del usuario; adaptar el CV a cada oferta (para eso se usa Resume-Matcher; no se saca lo que ya hacen las Fases 11 y
12); fuentes con avisos en inglés, como Himalayas (el filtro los descarta); rediseñar el panel.

**Referencias:**

- career-ops (MIT), https://github.com/santifer/career-ops: `providers/getonbrd.mjs`, `detect-reposts.mjs`,
  `followup-cadence.mjs`, `upskill.mjs` y `lib/linkedin-import.mjs`.
- ai-job-search (MIT), https://github.com/MadsLorentzen/ai-job-search: `.claude/commands/gmail-sync.md` y
  `.claude/skills/job-application-assistant/08-application-forms.md`.
- JobOps, https://github.com/DaKheera47/job-ops: sólo la idea del historial y de las respuestas por Gmail. No se copia
  su código: su licencia (AGPL con Commons Clause) le sumaría restricciones a este repo, que es MIT.
- Si se copia código de un proyecto MIT, se citan autor y licencia en el archivo.
