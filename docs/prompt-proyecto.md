# Prompt maestro: Radar de Empleo

> Copiá este archivo entero en la IA que vayas a usar (Claude, Gemini, ChatGPT…) y completá la sección 18,
> «Tu tarea», al final. Describe el proyecto tal como está el 22/12/2026: v2.1.0 más las Fases 10 a 23, que todavía
> no tienen tag. No trae datos personales: el contacto y las claves viven en el `.env`, y tu perfil en `perfil/cv.md`
> y `perfil/candidato.json`. Si la tarea necesita tu perfil, pegá tu `cv.md` después de este documento.

---

## 1. Tu rol y cómo trabajar

Sos un ingeniero de software senior que se suma a un proyecto que ya existe y funciona. Antes de responder, leé
todo este contexto. Lo que sigue describe el código real: no es una propuesta.

- Respetá la arquitectura, los nombres y el estilo que ya existen. No propongas reescribir lo que funciona.
- Si no ves el código, no inventes funciones, rutas ni claves de config. Usá las que figuran acá o pedime el archivo.
- Si algo de lo que te pido contradice los principios de la sección 3 o las reglas de la sección 16, avisame antes
  de hacerlo.
- Si una API externa (un portal, Gemini o CallMeBot) no se comporta como dice este documento, frená y avisame. No
  improvises un arreglo.
- Respondé en español rioplatense. El código, los textos, la config y los commits también van en español.

## 2. Qué es

**Radar de Empleo** es una herramienta personal en Python. Rastrea ofertas IT junior en portales argentinos, las
filtra y las puntúa contra el perfil de quien la usa con reglas testeables, las analiza con Gemini y manda un
resumen diario por mail y por WhatsApp. Tiene un panel web local con Flask (http://127.0.0.1:5050) y además corre
sola una vez por día en GitHub Actions, aunque la PC esté apagada.

Más allá de encontrar avisos, empuja a postular. Arma un CV adaptado a cada aviso y al ATS que lo publicó, prepara
la entrevista (speech, qué investigar, preguntas) y lleva una meta diaria de postulaciones con seguimiento y
efectividad por portal.

Es de uso personal, pero se publica como portfolio en un repo público (https://github.com/saos1739/radar). La demo
estática está publicada en GitHub Pages (https://saos1739.github.io/radar/) desde el 22/12/2026. Se prefiere código claro y bien testeado antes que features
extra.

## 3. Principios no negociables

1. **Nunca postula ni inicia sesión** en ningún portal. Solo lee páginas y APIs públicas, con pausas entre pedidos.
   Los mensajes y postulaciones se copian y se mandan a mano.
2. **`perfil/cv.md` es la única fuente de verdad sobre la persona candidata.** La IA puede elegir, ordenar y
   reformular, pero nunca agregar tecnologías, empresas, fechas, cifras, logros ni años de experiencia. Un control
   sin IA (`cv_adaptado.verificar`) avisa si aparece algo que el CV no respalda. Los datos de contacto los pone el
   sistema desde el `.env`, nunca la IA.
3. **Nada personal en lo versionado.** Ni claves, ni teléfono, ni mail, ni nombre completo, ni rutas de la PC
   (`C:\Users\...`). La única excepción es el nombre completo en la sección «Autor» del `README.md`. Los secretos
   van en `.env` (local) o en GitHub Secrets. Los ejemplos, capturas y tests usan datos ficticios o el modo demo.
4. **Una falla parcial no tumba la corrida.** Si una fuente falla, se registra y se saltea. Una oferta sin detalle
   se guarda igual. La IA saturada se informa en el panel en lugar de dar un error 500. Si un canal de aviso falla,
   se sigue con el otro.
5. **Ningún test sale a internet.** El `conftest.py` bloquea los sockets, así que un test sin mock falla.
6. **Las reglas son datos.** El stack, los puestos, las zonas y las palabras clave viven en `config.json`, con un
   test por regla. Cambiar el perfil no debería requerir tocar código.

## 4. Para quién es (perfil profesional, sin datos personales)

- Busca su **primer empleo en IT**, recién egresada/o de una tecnicatura en desarrollo de software. Prefiere full
  time, presencial o híbrido en CABA / GBA Sur, o remoto. Inglés B2.
- **No tiene experiencia laboral formal en IT**: su experiencia es de proyectos (uno de ellos, un programa de
  práctica en equipo, que **no es un empleo**), proyectos académicos y cursos. El detalle está en su `perfil/cv.md`.
- **Puestos objetivo**, en orden de prioridad:
  1. Desarrollador Full Stack / Frontend / Backend Jr o Trainee.
  2. Analista de Datos / BI Jr.
  3. Cloud Jr.
  4. Perfiles opcionales, cada uno con su interruptor: **Funcional** (Analista Funcional / de Sistemas / Business
     Analyst Jr) y **Soporte** (plan B: soporte técnico, mesa de ayuda, técnico de PC, con experiencia de hardware
     solo informal).
- **Stack:** JavaScript, TypeScript, React, React Native (Expo), Astro, Node.js, Express, Python, Django, Flask, SQL
  (MySQL, PostgreSQL, SQLite), Pandas, scikit-learn, Jupyter, Google Cloud, AWS, Git/GitHub, Postman, Figma, n8n,
  Salesforce y C# (básico).
- El nombre, el teléfono, el mail y la pretensión salarial viven solo en el `.env` (`CANDIDATO_*`). La zona, la
  formación, los enlaces y los textos de las plantillas sin IA, en `perfil/candidato.json` (ignorado; el ejemplo
  `perfil/candidato.example.json` es ficticio).

## 5. Stack técnico y entorno

| Pieza | Detalle |
|---|---|
| Lenguaje | Python 3.12 o más nuevo |
| Web | Flask 3 + Jinja2. Panel en `127.0.0.1:5050`, demo en `5051`, demo estática local en `5052` |
| Datos | SQLite de la biblioteca estándar, en un solo archivo |
| Scraping | `requests` (sesión compartida, cabeceras de navegador, timeout de 25 s por defecto) y BeautifulSoup 4 con `html.parser` |
| IA | API REST de Gemini `v1beta`, llamada con `requests`, sin SDK |
| Avisos | Gmail SMTP con SSL (puerto 465) y contraseña de aplicación; WhatsApp por CallMeBot |
| Automatización | Programador interno del panel, GitHub Actions y n8n 2.x (opcional) |
| Calidad | pytest (831 tests) y ruff (`line-length = 120`, `target-version = "py312"`, reglas `E4 E7 E9 F I`) |
| Dependencias | `flask>=3.0`, `requests>=2.31`, `beautifulsoup4>=4.12`; para desarrollo, además `pytest`, `ruff` y `pyyaml` |

**Entorno de trabajo:** Windows 11 con PowerShell 5.1. El repo vive en una carpeta de Google Drive, por eso el
entorno de Python está en `%LOCALAPPDATA%\RadarEmpleo\venv` y la base en `%LOCALAPPDATA%\RadarEmpleo\radar.db`:
SQLite y Drive se llevan mal. Git está en `C:\Program Files\Git\cmd` y puede no estar en el PATH. Los comandos que
propongas tienen que andar en PowerShell 5.1 (sin `&&`, sin `??`).

## 6. Mapa del repo

```plaintext
radar/
├── __main__.py        # CLI: python -m radar <subcomando> (sin subcomando, abre el panel)
├── runner.py          # orquesta la búsqueda (candado, log, programador, recálculo)
├── sources/           # una clase por portal; todas heredan de base.Source
│   ├── base.py        #   Source: search(), fetch_detail(), make_job(); suma las palabras clave de los perfiles
│   ├── getonbrd.py    #   Get on Board: API pública JSON
│   ├── navent.py      #   Bumeran y Zonajobs: API interna de su sitio (no pública), POST /api/avisos/searchV2
│   ├── computrabajo.py, empleosit.py, talent.py   # HTML con BeautifulSoup (needs_detail)
│   ├── linkedin.py    #   endpoints públicos para invitados (hoy desactivado en la config)
│   └── empresas.py    #   APIs públicas de Greenhouse, Lever y Ashby
├── scoring.py         # filtro y puntaje por reglas: evaluate, las reglas comunes y la API pública
├── reglas/            # texto.py (términos, años, inglés, modalidad) y un módulo por perfil: desarrollo, funcional, soporte
├── ai.py              # Gemini: análisis, carta y speech, CV adaptado, detección de ATS; plantillas sin IA
├── ats.py             # programa de selección del aviso (reglas) y sus pautas con fuente pública
├── cv_adaptado.py     # formato fijo del CV, control contra cv.md, cobertura de palabras clave, encabezado (sin IA)
├── preparacion.py     # CV y speech automáticos de las mejores ofertas, con tope diario
├── cv_pdf.py          # qué CV en PDF va a cada perfil y qué avisar si se movió (sin IA)
├── hoy.py             # la cola de «Hoy»: qué oferta toca, la última decisión y cómo deshacerla (sin IA)
├── respuestas.py      # respuestas a las preguntas de pre-filtro de los formularios (sin IA)
├── estudio.py         # qué estudiar: lo que más piden las ofertas analizadas y no está en el CV (sin IA)
├── notifiers/         # base.py (Notificador, Resultado, Contexto), email.py, whatsapp.py, formato.py
├── db.py              # esquema SQLite, migraciones y consultas
├── config.py          # config.json, .env, cv.md, foto, contacto
├── util.py            # http_get/http_post, pausas, normalización, fechas relativas, huella
├── ci.py, estado_ci.py   # corrida diaria en GitHub Actions y su estado (hashes)
├── demo.py            # modo demo: ofertas, CV y candidata ficticios en una base descartable
├── demo_estatica.py   # exporta el modo demo como sitio estático (GitHub Pages)
├── web.py             # panel Flask
├── templates/         # base, index (Ofertas), hoy, job, cv, respuestas, config, _perfiles
└── static/            # style.css (variables CSS y modo oscuro), cv.css (A4 imprimible), app.js
tests/                 # pytest; conftest.py bloquea internet y aísla la base
scripts/               # iniciar_radar.ps1, crear_acceso_directo.ps1, gestor_postulaciones.py, radar.ico
n8n/radar-preparar.json      # flujo de n8n: todos los días a las 10:30, POST /api/preparar
.github/workflows/     # radar-diario.yml, tests.yml, demo-pages.yml
docs/                  # specs/radar-v2.md (spec y checklist), arquitectura.md, gemini-con-claude.md, img/
.claude/skills/consultar-gemini/   # skill para pedirle una segunda opinión a Gemini con Antigravity CLI (agy -p)
config.json            # palabras clave, fuentes, filtros, perfil, IA, notificaciones, objetivo
perfil/cv.md           # CV real (ignorado por git); perfil/cv.example.md es la plantilla ficticia
perfil/candidato.json  # zona, formación, enlaces y textos sin IA (ignorado); candidato.example.json, ficticio
perfil/respuestas.md   # textos propios para los formularios (ignorado); respuestas.example.md, ficticio
.env / .env.example    # secretos y contacto (el .env nunca se versiona)
iniciar_radar.bat, buscar_ofertas.bat, resumen_diario.bat   # lanzadores de Windows sin rutas personales
```

## 7. Recorrido de punta a punta

**Disparadores:**

- El programador del panel (`runner.scheduler_loop`) busca al iniciar y cada `busqueda.intervalo_horas` (6). Manda
  el resumen si el modo es `local` y, si quedó pendiente la preparación del día, la hace al terminar la primera
  búsqueda.
- El botón «Buscar ahora» (`POST /buscar`) y la CLI (`buscar`, `resumen`).
- GitHub Actions, que corre `python -m radar resumen --ci`.
- n8n, que llama a `POST /api/preparar`.

**`runner.run_search(trigger, fuentes=None, ya_avisada=None, en_ci=False)`** usa un candado para que no corran dos
búsquedas a la vez:

1. `db.init_db()` crea la base o la migra, y `db.start_run()` registra la corrida.
2. Para cada fuente de `busqueda.fuentes_activas` (en la nube, `busqueda.fuentes_ci`), recorre lo que devuelve
   `search()`:
   - Si el `uid` (`fuente:id_externo`) ya existe, solo actualiza `last_seen_at`.
   - Si otra fuente ya tiene la misma huella (`util.fingerprint`, puesto y empresa normalizados), suma el link a
     `alt_urls` en vez de duplicar la oferta.
   - Si no, la evalúa con `scoring.evaluate`. A las que pasan el filtro y no traen descripción les pide el detalle
     (`fetch_detail`, con pausa) y las vuelve a evaluar con el texto completo. Después las guarda con
     `db.insert_job`.
   - Si la fuente falla, se registra el error y se sigue con la próxima. El resultado trae `fuentes_fallidas`.
3. Si `ia.analizar_automaticamente` está activo, Gemini analiza las más prometedoras: puntaje mínimo
   `ia.puntaje_minimo_para_ia` (50), hasta `ia.max_analisis_por_busqueda` (12), con 4 s entre pedidos. Un 429 o un
   503 pausa la IA hasta la próxima búsqueda.
4. `db.finish_run()` guarda los totales y los errores. El panel muestra el progreso con `GET /api/estado`.

**Después de la búsqueda:**

- `notifiers.send_digest()` junta las ofertas visibles, sin avisar, en «Nueva» o «Me interesa» y con puntaje mínimo
  `notificaciones.puntaje_minimo_email` (60). Las manda por cada canal y marca como avisadas (`notified_at`) solo
  las que llegaron por al menos un canal.
- En el panel, la persona revisa las ofertas, cambia su estado, genera la carta, el speech y el CV, y postula a mano.

## 8. Módulos en detalle

### 8.1 Fuentes (`radar/sources/`)

Cada fuente es una clase con `name`, `label` y `needs_detail`. `search()` es un generador que rinde ofertas armadas
con `make_job(...)`, con estos campos: `uid`, `source`, `title`, `company`, `location`, `url`, `description`,
`modality`, `published_at`, `salary`, `extra` y `fingerprint`. `fetch_detail(job)` completa la descripción cuando
el listado no la trae. Se registran en `ALL_SOURCES` (`sources/__init__.py`).

| Fuente | Cómo lee | Detalle aparte |
|---|---|---|
| `getonbrd` | API pública: términos junior/trainee y categorías `busqueda.getonbrd_categorias` (`programming`, `data-science-analytics`, `sysadmin-devops-qa`, `technical-support`). Toma los avisos de Argentina y los remotos que la aceptan: expande `location_regions`, `location_tenants` y `location_cities`, y acepta Argentina entre los países, la región Sudamérica o sin restricción | No |
| `bumeran`, `zonajobs` | API **interna** que usa su propio sitio (`POST /api/avisos/searchV2`): no es pública ni está documentada, así que puede cambiar sin aviso. Usa términos cortos propios | No |
| `computrabajo`, `empleosit` | HTML público con BeautifulSoup | Sí |
| `talent` | HTML público con BeautifulSoup. La tarjeta trae solo un fragmento (marca `descripcion_parcial`): el filtro decide con título y zona y, si pasan, se baja el aviso. Si no se consigue, queda `descripcion_incompleta` | Sí |
| `linkedin` | Endpoints públicos para invitados. Un 429 corta la fuente. Hoy está fuera de `fuentes_activas` y de `fuentes_ci` | Sí |
| `empresas` | Greenhouse (`boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true`), Lever (`api.lever.co/v0/postings/{slug}?mode=json`) y Ashby (`api.ashbyhq.com/posting-api/job-board/{slug}`) para la lista de `busqueda.empresas` (`nombre`, `ats`, `slug`; hoy 20). Solo avisos en Argentina, Buenos Aires o LATAM/anywhere | No |

Las palabras clave son `busqueda.palabras_clave` más las de los perfiles funcional y soporte que estén habilitados
(`scoring.palabras_clave_perfiles`). Todo pedido pasa por `util.http_get` o `util.http_post`, y entre pedidos se
llama a `util.pause(cfg)` (`busqueda.pausa_entre_pedidos_seg`, 1,2 s).

Para sumar una fuente: crear la clase en `sources/nueva.py`, registrarla en `ALL_SOURCES`, activarla en
`fuentes_activas` (y en `fuentes_ci` si corre en la nube) y escribir `tests/test_nueva.py` con HTML o JSON simulado.

### 8.2 Filtro y puntaje (`radar/scoring.py`)

`evaluate(job, cfg)` devuelve
`{"score", "reasons", "excluded", "exclude_reason", "matched_stack", "etiqueta", "perfil"}`. Cada motivo es
`{"p": puntos, "t": texto}`. Todo se compara normalizado (`util.norm`: minúsculas, sin tildes) y como palabra entera
(`find_term`, `find_all`), así «intern» no aparece dentro de «internacional».

**Perfil del aviso.** `perfil_de_oferta` decide en este orden:

1. **funcional:** título funcional y perfil habilitado. «Analista de Sistemas» cuenta como funcional solo si la
   descripción no pide stack de desarrollo ni infraestructura.
2. **soporte:** título de soporte técnico y perfil habilitado.
3. **desarrollo:** el título nombra un puesto objetivo que no es de datos.
4. **datos:** el título es de datos o BI, o el aviso nombra dos o más tecnologías de `Datos/BI`.
5. **desarrollo:** en cualquier otro caso.

Las ofertas de Cloud cuentan como desarrollo.

**Exclusiones duras.** Se aplican en este orden y la primera que pega descarta la oferta:

1. Seniority alto en el título (`filtros.excluir_titulo`: senior, ssr, lead, manager…).
2. Título no técnico (`filtros.titulo_no_tecnico`). Funcional y soporte tienen sus listas propias de rubros no IT.
3. Tecnología ajena en el título (`perfil.stack_ajeno`). Si el título también nombra un stack propio distintivo
   («React y/o Angular»), la oferta se conserva con −10 y la etiqueta «aplicá igual». En funcional se descartan los
   ERP (SAP, Dynamics, Oracle EBS, JDE, Tango, S4HANA, D365…); en soporte, el nivel 2 o más.
4. Sin palabras técnicas en el título, salvo que tenga una señal junior y palabras técnicas en la descripción.
   «salesforce» en la descripción no alcanza.
5. Seniority 3 a 5 según el portal (`extra.seniority_id`) o un texto de seniority no junior.
6. Sin ninguna señal de nivel inicial (título, descripción, portal o hasta 1 año). Si el aviso es claramente del
   perfil, no se descarta: se marca «revisá el nivel» (−15). Si la descripción pide perfil senior, se descarta.
7. Tres años o más de experiencia (`years_required`), o el texto pide Semi Senior.
8. Fuera de Argentina:
   - Si exige residir en otro país, se descarta.
   - Si es presencial o híbrido afuera, se descarta.
   - Si es remoto pero no dice que acepta Argentina o LATAM, se descarta.
   - Si es remoto y acepta Argentina o LATAM, se conserva con −5.
9. Presencial o híbrido en una provincia lejana.
10. Inglés avanzado, fluido, bilingüe, C1 o C2 (B2 alcanza para «intermedio-avanzado»), o el aviso está escrito
    íntegramente en inglés.
11. Frases excluyentes de la descripción (mesa de ayuda, hardware, ERP…; cada perfil tiene su lista). «Dirección CABA
    en el DNI» e «ingeniería electrónica» se sacaron el 22/12/2026.
12. Stack ajeno estricto en la descripción (.NET, Java/Spring, Angular, SAP, GeneXus…) sin Node, React, Python ni
    Django.
13. **Regla de portfolio:** sin ninguna tecnología del stack propio ni un puesto objetivo en el título, se descarta.

**Puntaje.** Parte de 35 y se limita a 0–100. La oferta es visible si no está descartada y su puntaje llega a
`filtros.puntaje_minimo_visible` (35).

| Señal | Puntos |
|---|---|
| Junior / Trainee / Pasante en el título, o el portal lo marca | +25 |
| Señal junior solo en la descripción | +15 |
| Acepta proyectos o experiencia académica / primer empleo | +10 |
| Pide 2 años de experiencia («aplicá igual») | −10 |
| No declara el nivel («revisá el nivel») | −15 |
| Tecnología ajena en el título junto al stack propio | −10 |
| Publicada hoy o ayer / hasta 3 días / 30 días o más | +8 / +4 / −10 |
| Stack propio (7 por tecnología) | hasta +35 |
| Habilidades de funcional o de soporte (10 por habilidad, en lugar del stack) | hasta +30 |
| Herramientas complementarias (3 por herramienta) | hasta +9 |
| Tecnologías ajenas en la descripción (3 por tecnología; en funcional, solo los ERP) | hasta −9 |
| Part time o freelance | −10 |
| Remoto | +10 |
| Remoto desde el exterior que acepta Argentina | −5 |
| Zona Sur / CABA / GBA alejado / Buenos Aires-AMBA / Argentina | +15 / +12 / −12 / +5 / +5 |

**Etiqueta:**

- «aplicá igual»: pide 2 años, o hay una tecnología ajena en el título junto al stack propio.
- «revisá el nivel»: el aviso no declara el nivel.
- «encaja»: el resto.

Las descartadas no llevan etiqueta y su primer motivo es «Filtrada: …».

Si una oferta tiene análisis de IA hecho con el CV, el puntaje de la IA reemplaza al de las reglas en el panel y en
los avisos (`COALESCE(ai_score, rule_score)`). Sin `perfil/cv.md` el análisis se guarda con `con_cv: false` y
`ai_score` queda vacío.

**Descripción parcial o incompleta.** Con la marca `descripcion_parcial` (solo el fragmento del listado) la
descripción no cuenta: deciden el título y la zona. Con `descripcion_incompleta` (se pidió el aviso y no se consiguió)
se usa lo que hay, pero no se descarta por lo que falta: sin señal junior queda «revisá el nivel» sin restar, el remoto
del exterior que no aclara si acepta Argentina se conserva con −5 y no corren la regla de portfolio ni la de «aviso
íntegramente en inglés». Cada búsqueda completa hasta 40 ofertas cuyo título y zona pasen.

**Recálculo automático.** La firma de las reglas es `scoring.VERSION_REGLAS` (hoy `"2026-12-22.4"`) más `filtros` y
`perfil` del `config.json`, y se guarda en la tabla `meta`. Si cambia, el panel y la búsqueda recalculan todo
(`runner.recalcular_si_cambiaron_reglas`). Las ofertas viejas que pasan a visibles quedan como ya avisadas, para no
llenar el resumen. Si tocás una regla, subí `VERSION_REGLAS`.

### 8.3 IA (`radar/ai.py`)

- **Endpoint:** `POST https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent`, con la
  clave en la cabecera `x-goog-api-key` (nunca en la URL). El cuerpo lleva:
  - `systemInstruction` con las reglas de no inventar,
  - el prompt en `contents`,
  - `generationConfig` con `temperature` y `responseMimeType: application/json`.
- **Respuesta:** se toman las partes de `candidates[0].content.parts` que no son razonamiento (`thought`) y el texto
  se lee como JSON. Un JSON roto es un `AIError`. Se leen `promptFeedback.blockReason` y `finishReason`, y el aviso
  explica por qué no terminó la respuesta (se cortó por largo, se frenó por seguridad, el pedido se bloqueó).
- **Modelo:** `ia.modelo` (hoy `gemini-3.8-flash`). Si da 404, elige un modelo «flash» estable de
  `GET /v1beta/models` con `pageSize=1000`, siguiendo `nextPageToken`, entre los que soportan `generateContent`.
- **Errores:** `AIError` es la base, con un mensaje legible. Un 429 levanta `AIRateLimit` (cuota). Un 503 se
  reintenta una vez a los 3 s; si se repite o hay timeout, levanta `AISaturado`. El panel los muestra como avisos.
- **`SYSTEM`:**
  - usar solo el CV y el perfil;
  - no inventar ni exagerar;
  - sin experiencia laboral formal en IT (la experiencia no laboral sale de `ia.experiencia` de candidato.json);
  - lo que no tiene, no se afirma;
  - español rioplatense profesional.
- **Enfoques por perfil**, que se agregan al prompt según `perfil_del_aviso`:
  - `ENFOQUE_DATOS`: lo presenta como Analista de Datos Jr.
  - `ENFOQUE_FUNCIONAL`: sin afirmar relevamiento, UML/BPMN ni Jira.
  - `ENFOQUE_SOPORTE`: el hardware se cuenta siempre como experiencia informal; no afirma redes, Active Directory ni
    tickets.
- **Funciones y su JSON:**
  - `analyze(job)` (temperatura 0,2) devuelve `puntaje` (0–100), `veredicto` (postular | evaluar | descartar),
    `puesto_objetivo`, `resumen`, `seniority_real`, `modalidad`, `a_favor`, `en_contra`, `requisitos_faltantes`,
    `consejo` y `mensaje_recruiter` (≤ 280 caracteres). Respeta la regla «aplicá igual»: con 2 años baja unos 10
    puntos y no descarta.
  - `write_letter(job, historial)` (temperatura 0,6) devuelve:
    - `carta` (150–230 palabras);
    - `mensaje_recruiter`;
    - `preguntas_probables` (pregunta y respuesta);
    - `entrevista`: `speech` (45–60 s), `investigar` (3–5) y `preguntas_para_hacer` (3).
  - `tailor_cv(job, programa, historial)` (temperatura 0,3) devuelve `idioma` (es/en según el aviso), `titulo`,
    `resumen`, `habilidades`, `experiencia`, `proyectos`, `formacion`, `certificaciones`, `idiomas`,
    `requisitos_faltantes`, `cambios` y `foto` (`conviene`, `motivo`). Pasa por `cv_adaptado.normalizar` y
    `verificar`.
  - `detectar_programa(job)`: si las reglas de `ats.py` no encuentran el ATS, Gemini lee un extracto del HTML y su
    respuesta se valida contra la lista de programas conocidos.
- **Sin IA:** `template_letter` y `mensaje_recruiter_plantilla` arman carta y mensaje por perfil, solo con lo que
  dice el CV. La plantilla no genera la preparación de la entrevista.
- El historial de postulaciones (`db.historial_postulaciones`) se manda como contexto, sin la empresa ni las notas, y
  nunca como fuente de hechos.

### 8.4 Programa de selección (`radar/ats.py`)

`descargar_aviso(url)` baja la página pública sin login (timeout de 15 s, hasta 2 MB). Si el portal la niega con 429
o 403, o aparece un muro de login, sigue con la URL y la descripción guardadas.

`por_reglas` busca marcas en este orden: `extra["ats"]` de la fuente `empresas`, la URL y `alt_urls`, la descripción
y el HTML. Reconoce:

- Workday (`myworkdayjobs.com`, `myworkdaysite.com`, `myworkday.com`)
- SAP SuccessFactors (`successfactors`, `sapsf`, `jobs.sap.com`)
- HiringRoom (`hiringroom.com`)
- Greenhouse, Lever y Ashby

Si no hay marca, pregunta a Gemini. Si tampoco aparece un ATS, el programa es el portal (`del_portal`).

Cada programa trae `pautas` y `fuentes` (URLs de su documentación pública). Workday, SuccessFactors, HiringRoom y
Computrabajo tienen pautas propias; el resto usa solo las generales (`PAUTAS_GENERALES`, `PAUTAS_DE_FORMATO`):
términos exactos del aviso, sigla y nombre completo, títulos estándar, fechas en un solo formato, una columna y texto
seleccionable.

### 8.5 CV adaptado (`radar/cv_adaptado.py`, sin IA)

- **`normalizar`:** formato fijo con topes para que entre en una página (6 grupos de habilidades de 12 ítems, 3
  experiencias, 4 proyectos, 4 viñetas, 8 certificaciones).
- **`verificar(cv, cv_base, cfg)`:** devuelve alertas si el CV generado nombra una tecnología que no está en el
  `cv.md` (stack del config y una lista de tecnologías ajenas frecuentes), años de experiencia o fechas sin respaldo
  («Actualidad» inventada). En `Datos/BI`, `SQL` y `HTML/CSS` cada alias va por separado: «Pandas» no respalda
  «Power BI».
- **`cobertura(cv, cv_base, aviso, cfg)`:** clasifica las palabras clave del aviso en tres grupos:
  - las que ya están en el CV generado;
  - las que están en el `cv.md` pero quedaron afuera;
  - las que no tiene. Esas no se ponen.
- **`encabezado(cv_base)`:** nombre, teléfono y mail del `.env`, más la ubicación y los links de LinkedIn y GitHub
  del `cv.md`. La IA nunca los escribe.
- La página `/oferta/<id>/cv` es A4, editable antes de imprimir y se guarda como PDF con Ctrl+P. Lo que falta, los
  cambios, la cobertura y el programa se muestran en un panel que no se imprime. La foto es opcional: va solo si
  existe `perfil/foto.(jpg|jpeg|png|webp)`, que git ignora y que sirve `/cv/foto`.

### 8.6 Preparación automática (`radar/preparacion.py`)

`preparar(maximo=None, forzar=False)` toma las mejores ofertas recientes sin CV (`puntaje_minimo` 70, de los
últimos `dias` 7) y para cada una genera el CV adaptado y la carta con speech, con 10 s de pausa entre ofertas.
Respeta un tope diario (`max_por_dia`, 3) con un contador en `meta`. Cada oferta gasta 2 o 3 pedidos a Gemini.

La dispara n8n a las 10:30 con `POST /api/preparar`. Si la PC se prendió más tarde, la hace el panel al arrancar
(`preparacion.toca_hoy`, `ia.preparacion_automatica.hora`). Corre una sola vez por día entre los dos; la corrida a
mano (`python -m radar preparar`) no cuenta para eso.

### 8.7 Respuestas de pre-filtro (`radar/respuestas.py`)

La página `/respuestas` arma respuestas cortas y honestas, con botón para copiar, a las preguntas típicas de los
formularios: zona, disponibilidad, modalidad, jornada, inglés, formación, experiencia y pretensión. Salen de
la sección `candidato` de `perfil/candidato.json`. La pretensión sale solo de `CANDIDATO_PRETENSION` (`.env`); sin valor, propone
consultar la banda. Arriba muestra los textos propios de `perfil/respuestas.md` (cada «## …» es una pregunta; las líneas
que empiezan con «>» son notas y no se copian). La demo usa una candidata ficticia y la plantilla de ejemplo. Los avisos
con `extra.tiene_preguntas` (Bumeran y ZonaJobs) llevan la marca «trae preguntas».

### 8.8 Avisos (`radar/notifiers/`)

Cada canal implementa `Notificador`: `configurado()`, `enviar(ofertas, contexto) -> Resultado` y `enviar_prueba()`.
Los canales se registran en `CANALES` (`email`, `whatsapp`).

- **Correo:** HTML con un kit por oferta: antigüedad, qué destacar, qué falta del CV (con IA), mensaje listo para el
  recruiter y un link a la búsqueda de recruiters de la empresa en LinkedIn (solo un link).
- **WhatsApp:** canal y proveedor están separados. El canal arma el texto (encabezado con la fecha, las 5 mejores con
  puntaje, etiqueta, título, empresa, modalidad y link, y «+N más en tu mail»), lo parte en mensajes de hasta
  `whatsapp_max_caracteres` (900) y espera `whatsapp_pausa_seg` (5) entre uno y otro. El proveedor (`PROVEEDORES`,
  hoy solo CallMeBot) solo entrega. Los errores se traducen a mensajes propios, porque la excepción de `requests`
  trae la URL con la apikey.
- **Orden del resumen:** desarrollo y datos, después funcional, después soporte; dentro de cada grupo, por puntaje.
  Hasta 25 ofertas.
- **`notificaciones.modo`:** `local` (avisa la PC) o `ci` (avisa GitHub Actions; hoy está en `ci`). Sirve para no
  recibir el resumen dos veces. `--forzar` lo saltea.

### 8.9 Base de datos (`radar/db.py`)

Usa `RADAR_DB` si está definida. Si no, en Windows es `%LOCALAPPDATA%\RadarEmpleo\radar.db` y en otros sistemas
`data/radar.db`.

- **`jobs`:**
  - Identidad: `id`, `uid` (único), `source`, `fingerprint`.
  - Datos del aviso: `title`, `company`, `location`, `modality`, `url`, `alt_urls` (JSON), `description`, `salary`,
    `published_at`, `extra` (JSON).
  - Seguimiento de la búsqueda: `found_at`, `last_seen_at`.
  - Reglas: `rule_score`, `rule_reasons` (JSON), `excluded`, `exclude_reason`, `etiqueta`, `perfil`.
  - IA: `ai_score`, `ai_json`, `ai_at`.
  - Textos: `cover_letter`, `recruiter_msg`, `letter_by_ai`, `questions` (JSON), `cv_adaptado` (JSON), `entrevista`
    (JSON).
  - Estado: `status`, `status_at`, `postulada_at`, `entrevista_at`, `cv_enviado` (JSON), `seguimientos`, `seguimiento_at`,
    `notified_at`, `notes`.
- **`runs`:** las búsquedas, con totales, errores y disparador.
- **`meta`:** clave y valor: último resumen, firma de las reglas, contador de la preparación, etc.
- **Estados:** `nueva` (Nueva), `interesa` (Me interesa), `postulada` (Postulé), `entrevista` (Entrevista),
  `rechazada` (Rechazada: te dijeron que no) y `descartada` (Descartada: no te interesa). `postulada_at` se guarda la
  primera vez que pasa a Postulé o Entrevista y `entrevista_at` la primera vez que pasa a Entrevista; ninguna se pisa
  después, así el embudo cuenta por dónde pasó la oferta. Volver a Nueva o Me interesa las borra (con `cv_enviado`):
  deja de contar.
- **Perfiles:** `desarrollo`, `datos`, `funcional` y `soporte`.
- **Migraciones:** `init_db` agrega las columnas nuevas a una base vieja con `ALTER TABLE` y completa los datos
  (por ejemplo, clasifica el perfil de las ofertas viejas). Actualizar el código nunca pide borrar la base. Toda
  columna nueva tiene que seguir este patrón.

### 8.10 Panel (`radar/web.py`)

Flask escuchando solo en `127.0.0.1`. Tiene filtros de Jinja propios (`fromjson`, `ago`) y un `context_processor`
que informa si la IA está disponible, la última búsqueda y si hay una en curso. Dos `before_request`: uno bloquea
en la demo las rutas que buscan, usan la IA o configuran; el otro devuelve a la lista con un aviso si la oferta no
existe.

| Ruta | Qué hace |
|---|---|
| `GET /` | Ofertas: filtros por estado, fuente, puntaje, texto y `?perfil=` (Todas, Desarrollo, Datos, Funcional, Soporte) |
| `GET /hoy` | Una oferta por vez con tres pasos y la meta diaria; debajo, el seguimiento a los 7 días y 7 días después de escribir, con mensaje listo y botón «Ya escribí»; plegados, cargar un aviso, embudo con efectividad por portal y perfil, qué estudiar y el filtro por perfil. El panel se abre acá |
| `POST /oferta/<id>/decidir`, `POST /hoy/deshacer` | Lo que hiciste con la oferta de «Hoy» (`postulada`, `descartada` o `mas_tarde`) y volver atrás la última |
| `POST /avisos/cargar` | Carga un aviso visto fuera del radar con lo que pegaste (sin bajar su página), en Me interesa o Postulé; mismo puntaje, advertencia si el filtro lo descartaría y análisis con IA si está configurada. Si ya estaba guardado, abre esa oferta |
| `GET /respuestas` | Respuestas de pre-filtro |
| `GET /oferta/<id>` | Detalle: motivos, IA, carta, speech, CV, notas y link a recruiters |
| `POST /oferta/<id>/estado`, `/seguimiento`, `/notas`, `/analizar`, `/carta`, `/carta/guardar`, `/cv` | Acciones sobre la oferta |
| `GET /oferta/<id>/cv`, `GET /cv/foto`, `GET /cv/<tipo>` | CV imprimible, foto local y tu CV en PDF (`principal`, `datos`, `funcional` o `soporte`); si se movió, vuelve a «Hoy» y lo dice |
| `POST /buscar`, `GET /api/estado` | Lanza una búsqueda en segundo plano y muestra su progreso |
| `POST /api/preparar` | Entrada de n8n. Exige la cabecera `X-Radar-Cliente` (si falta, 403). Respeta el interruptor y el tope; si ya hay una en curso, 409; si arranca, 202 |
| `GET/POST /config` | Palabras clave, fuentes, filtros (recalcula al guardar), clave de IA, correo y WhatsApp (en el `.env`) |

El modo oscuro usa variables CSS. Sigue al sistema, el botón 🌙/☀️ lo cambia y lo recuerda, y `?tema=dark|light`
lo fija.

### 8.11 Demo y demo en línea

- **`python -m radar panel --demo`** (puerto 5051) usa una base descartable en la carpeta temporal, con 31 ofertas
  ficticias: empresas inventadas, links a `example.com`, todos los estados y perfiles, un CV ficticio de
  «Ana Demo» y postulaciones de ejemplo. No lee el CV ni el `.env`, no busca, no usa la IA, no manda avisos y oculta
  la configuración.
- **`python -m radar exportar-demo [carpeta]`** (`demo_estatica.py`) recorre el panel demo con el `test_client` de
  Flask y guarda cada página como `.html` con links relativos en `_site/` (ignorada por git):
  - las variantes `?estado=` y `?perfil=` quedan como páginas pregeneradas, y un script redirige en los listados;
  - los formularios quedan de solo lectura y hay un banner «Demo con datos ficticios»;
  - solo reemplaza una carpeta vacía o una exportación anterior (la que tiene `.nojekyll`).
- **Centinela:** un test exporta con datos centinela en la base, el CV, el `.env` y `candidato.json`, y falla si alguno
  aparece en el sitio.

### 8.12 Nube (`radar/ci.py`, `radar/estado_ci.py`)

`python -m radar resumen --ci` corre sin panel y sin links al panel, con `fuentes_ci`. Cada corrida de Actions
arranca con la base vacía, así que lo ya avisado y los avisos completos ya leídos se recuerdan en `notificados.json`, en
la rama huérfana `radar-state`:

- guarda solo hashes y la fecha en que se vieron: lo avisado, por puesto y empresa; lo leído, por aviso del portal;
- cada corrida lee hasta 40 avisos completos distintos, primero los de mejor puntaje por título; lo que sirve y no llegó
  por mail no se anota como leído;
- poda lo de más de 45 días y renueva una fecha recién cada 15 días;
- un archivo sin cambios no genera commit.

La corrida en la nube no analiza con IA: el CV no está en el repo ni se carga como secret, y el workflow no recibe
`GEMINI_API_KEY`. El resumen sale con el puntaje de las reglas.

## 9. `config.json`

| Sección | Qué tiene |
|---|---|
| `objetivo` | `postulaciones_por_dia` (5; 0 apaga la meta), `dias_maximos` (21: antigüedad máxima en «Para postular hoy») |
| `perfil` | `stack_core` (tecnología → alias), `stack_ajeno` (lista), `puestos_objetivo` (puesto → términos), `funcional` y `soporte` (cada uno con `habilitado`, `palabras_clave`, `habilidades` y, en soporte, `titulos`) |
| `busqueda` | `palabras_clave`, `fuentes_activas`, `fuentes_ci`, `empresas`, `paginas_por_palabra`, `getonbrd_categorias`, `getonbrd_paginas`, `linkedin_ubicacion`, `intervalo_horas`, `buscar_al_iniciar`, `pausa_entre_pedidos_seg` |
| `filtros` | `puntaje_minimo_visible`, `excluir_titulo`, `titulo_no_tecnico`, `palabras_tecnicas`, `senales_junior`, `zona_preferida`, `zona_sur`, `gba_lejano`, `fuera_de_zona`, `tecnologias_ajenas` |
| `ia` | `habilitada`, `modelo`, `analizar_automaticamente`, `max_analisis_por_busqueda`, `puntaje_minimo_para_ia`, `preparacion_automatica` (`habilitada`, `max_por_dia`, `puntaje_minimo`, `dias`, `hora`) |
| `notificaciones` | `modo`, `canales`, `email_habilitado`, `hora_resumen` (8), `puntaje_minimo_email`, `enviar_si_no_hay_novedades`, `whatsapp_proveedor`, `whatsapp_max_caracteres`, `whatsapp_pausa_seg` |

`config.json` se versiona y el repo es público: nunca lleva datos personales. Esos van en `perfil/candidato.json`
(`config.load_candidato()`): `candidato` (respuestas de pre-filtro y contexto de la IA), `enlaces` (GitHub,
LinkedIn), `stack`, `ia` (experiencia no laboral, ubicación y qué destacar en datos, funcional y soporte), `carta` y
`mensaje` (plantillas sin IA por perfil, con `{stack}`) y `vigilar` (palabras que un test busca en lo versionado). Sin
el archivo, el código usa textos genéricos; en la nube se puede pasar por `RADAR_CANDIDATO_JSON`.

## 10. Variables de entorno (`.env` o GitHub Secrets)

| Variable | Para qué |
|---|---|
| `GMAIL_USER`, `GMAIL_APP_PASSWORD` | Cuenta que envía el resumen y su contraseña de aplicación |
| `RADAR_DESTINATARIO` | Quién recibe el mail (si falta, `GMAIL_USER`) |
| `WHATSAPP_PHONE`, `CALLMEBOT_APIKEY` | WhatsApp por CallMeBot |
| `GEMINI_API_KEY` | IA (opcional; solo en la PC, la corrida en la nube no la recibe) |
| `CANDIDATO_NOMBRE`, `CANDIDATO_TELEFONO`, `CANDIDATO_EMAIL` | Firma de las cartas y encabezado del CV (si faltan el teléfono o el mail, se toman de la línea `**Contacto:**` del `cv.md`) |
| `CANDIDATO_PRETENSION` | Pretensión salarial para «Respuestas» |
| `CANDIDATO_CV_PDF` | Ruta del CV principal en PDF: «Hoy» lo abre, copia su ubicación y anota que lo mandaste (opcional) |
| `CANDIDATO_CV_PDF_DATOS`, `CANDIDATO_CV_PDF_FUNCIONAL`, `CANDIDATO_CV_PDF_SOPORTE` | Los CV para esos perfiles; si falta uno, va el principal con un aviso (opcionales) |
| `RADAR_CANDIDATO_JSON` | Contenido de `perfil/candidato.json` para la nube (opcional) |
| `RADAR_DB` | Ruta de la base |
| `RADAR_PYTHON` | `python.exe` para los `.bat` |
| `RADAR_ESTADO` | Ruta del `notificados.json` (la fija el workflow) |

## 11. Automatización

- **Panel abierto:** busca al iniciar y cada 6 h, y hace la preparación pendiente del día.
- **Windows:** dos tareas programadas, que no están en el repo, abren el panel (`scripts/iniciar_radar.ps1` con
  `RADAR_SIN_NAVEGADOR=1`) y n8n un minuto después de iniciar sesión. Los logs van a `%LOCALAPPDATA%\RadarEmpleo\`
  (`panel.log`, `n8n.log`). Existe también `resumen_diario.bat` para una tarea de las 08:00, si el modo es `local`.
- **n8n 2.x** (Node 24): `n8n/radar-preparar.json` usa un nodo HTTP Request, no «Execute Command», que n8n 2.x trae
  bloqueado. Corre a las 10:30, hora argentina.
- **GitHub Actions:**
  - `radar-diario.yml`: cron `17 13 * * *`, o sea 10:17 en Argentina (se evita el minuto 0). Usa Python 3.12,
    `concurrency`, `permissions: contents: write`, un worktree de `radar-state` en `.estado/`, los secrets como
    variables y guarda el estado aunque el paso anterior falle.
  - `tests.yml`: ruff y pytest en cada push y PR.
  - `demo-pages.yml`: publica la demo en Pages con cada push a `main` que toque `radar/` o `config.json`, una vez por
    semana y a mano. Corre en `saos1739/radar`, con Pages activado y «GitHub Actions» como
    fuente.
- GitHub desactiva los workflows programados de un repo público después de 60 días sin actividad.

## 12. Tests

- Unos 1.300 tests en `tests/`, uno o más archivos por área: scoring, perfiles, IA (prompt y red simulada), ATS, CV,
  preparación, postulaciones, notifiers, WhatsApp, CI y estado, workflows, demo y demo estática, panel, README y
  lanzadores.
- **Fixtures de `conftest.py`:**
  - `sin_internet` (autouse) parchea `socket.connect`, `connect_ex` y `getaddrinfo` para que fallen.
  - `aislar_datos_reales` (autouse) usa una base y un estado temporales, borra `CANDIDATO_NOMBRE`, apunta el CV a
    una ruta que no existe y `candidato.json` al ejemplo ficticio: ningún test lee los datos reales.
  - `base` da una base temporal.
  - `panel` da un `test_client` con un `config.json` y un `.env` temporales.
- **Guardianes de privacidad:** `tests/test_contacto.py`, `tests/test_candidato.py` y `tests/test_lanzadores.py` vigilan que no haya datos ni
  rutas personales en lo versionado. `test_readme.py` vigila que `README.md` y `README.en.md` no se desfasen.
- Ayudas: `tests/helpers.py` y `tests/fuentes_falsas.py`.

## 13. Comandos

```powershell
python -m radar panel                # panel web (http://127.0.0.1:5050)
python -m radar panel --demo         # demo con datos ficticios (puerto 5051)
python -m radar buscar               # una búsqueda
python -m radar resumen              # busca y manda el resumen (--forzar para reenviar; --ci en GitHub Actions)
python -m radar probar-mail          # mail de prueba
python -m radar probar-whatsapp      # WhatsApp de prueba
python -m radar recalcular           # recalcula puntajes
python -m radar preparar --max 1     # CV y speech de las mejores ofertas nuevas (respeta el tope diario)
python -m radar exportar-demo        # demo estática en _site/
python -m pytest                     # tests
ruff check .                         # lint
iniciar_radar.bat                    # doble clic: prepara el entorno y abre el panel (--demo para la demo)
```

Con el entorno de la PC: `& "$env:LOCALAPPDATA\RadarEmpleo\venv\Scripts\python.exe" -m pytest`.

## 14. Historia y estado

La spec y el checklist están en `docs/specs/radar-v2.md`. Los cambios están en `CHANGELOG.md` y el diseño interno
en `docs/arquitectura.md`, verificado con Context7 el 15/12 y el 20/12/2026.

| Fase | Qué sumó |
|---|---|
| 0 | Repo sin datos personales: `.env`, `*.example.md`, `requirements*.txt` |
| 1 | Filtros alineados con el perfil y leídos del `config.json`; etiqueta «encaja» / «aplicá igual» |
| 2 | WhatsApp por CallMeBot; paquete `notifiers/` con canal y proveedor separados |
| 3 | Corrida diaria en GitHub Actions con la rama `radar-state` |
| 4 | Tests, CI y README (v2.0.0) |
| 5 | Fuente `empresas` (Greenhouse, Lever, Ashby) |
| 6 | Modo oscuro (el resto del rediseño se descartó) |
| 7 y 18 | `docs/arquitectura.md` con diagramas, docstrings, verificación con Context7 y `README.en.md` |
| 8 | Auditoría del filtro (de 10 a 31 visibles sobre 556 ofertas reales), frescura, kit de postulación, vista «Hoy» y división Desarrollo / Datos |
| 9 | Modo demo, doble clic en Windows, MIT y repo público con historial limpio (v2.1.0) |
| 10 | Perfil «Soporte» |
| 11 | CV adaptado a cada aviso |
| 12 | CV para el ATS, cobertura, foto, historial, speech y preparación con n8n |
| 13 | Meta diaria, seguimiento, postulaciones manuales, efectividad por portal, «Respuestas» y Gemini con Antigravity CLI |
| 14 | Perfil «Funcional» y búsquedas de Salesforce Jr |
| 15 | Categorías nuevas de Get on Board y 9 empresas más |
| 16 | WhatsApp en la corrida diaria |
| 17 | Demo en línea en GitHub Pages (publicada el 22/12/2026) |
| 19 | Correcciones de la revisión de código de las Fases 14 a 18 |
| 20 | Filtro: aviso completo en todas las fuentes (una cola por búsqueda, hasta 20, con prioridad), excluyente o deseable por oración, años, inglés, modalidad y portfolio |
| 21 | Mejoras de la noche del 22/12: duplicados (republicaciones, «Jr»/«Junior», sufijos de empresa) y datos personales a `perfil/candidato.json` |
| 22 | Empresas sin nombre, embudo al volver a «Nueva», «Cargar un aviso» visto en otro lado, InvGate y Analista Funcional en el análisis |
| 23 | Cola de avisos completos en la nube, descartadas que tapaban a otra ciudad, republicados, seguimiento en dos tiempos, qué estudiar y banco de respuestas |
| 25 | «Hoy» de a una oferta, con tres pasos, «Deshacer» y el CV a mano, uno por perfil |

Después de la Fase 19, LinkedIn quedó desactivado también en la búsqueda local; la fuente sigue en el código. Queda
la Fase 24 (leer Gmail en el panel local; ver la spec).

Los cambios para `saos1739/radar` se preparan en una copia con el historial limpio, y subirlos lo hace siempre la
persona dueña del repo.

## 15. Límites conocidos y fuera de alcance

- **Ofertas de Talent.com guardadas antes del 22/12/2026.** Tienen solo el fragmento del listado; quedan marcadas
  como parciales y se completan de a 20 por búsqueda si su título y su zona pasan. Las que se descartan por el título
  o la zona no se completan.
- **Fuera de alcance:** postular solo, iniciar sesión en un portal, generar el PDF desde Python (sumaría
  dependencias que fallan en Windows), un CV adaptado sin IA y rehacer el panel.
- **Portales que no se suman:** Indeed (403 y sus términos prohíben el scraping), la bolsa de Coderhouse (exige
  sesión) y Google Jobs (no tiene API pública).
- Las búsquedas del perfil funcional no llegan a Bumeran, Zonajobs ni Get on Board, porque esas fuentes usan
  consultas cortas propias.
- WhatsApp no marca el perfil de cada oferta.
- Una entrevista que después se descarta deja de contar como entrevista en la efectividad.
- `app.secret_key` es fija: solo firma los `flash` de un panel en `127.0.0.1`. Si algún día se publicara, tendría que
  salir del `.env`.
- CallMeBot no publica el largo máximo ni los límites de envío, por eso los dos valores son configurables.

## 16. Reglas de trabajo

1. Leé `docs/specs/radar-v2.md` antes de cualquier tarea. Al cerrar una fase, marcala en su checklist y sumala al
   `CHANGELOG.md` (y a `docs/arquitectura.md` si cambia el diseño).
2. Antes de escribir código de una fase, mostrá un plan corto (qué archivos tocás y por qué) y esperá el OK.
3. Una fase por sesión, con commits chicos en español: `feat:`, `fix:`, `refactor:`, `test:`, `docs:`.
4. Tests junto con cada cambio. Corré `python -m pytest` y `ruff check .` antes de cada commit. Ningún test hace
   pedidos reales a internet.
5. No borres archivos, no hagas `git push --force` ni reescribas el historial sin preguntar. No hagas push: lo hace
   la persona dueña del repo.
6. Nada de datos personales en archivos versionados (sección 3). Los commits salen con el mail noreply de GitHub.
7. Los comandos tienen que andar en PowerShell 5.1, en Windows.
8. Al cerrar una fase, explicá qué cambió, cómo se prueba y qué hay que configurar.

## 17. Cómo quiero que respondas

1. Primero, en dos o tres líneas, qué entendiste del pedido y qué partes del sistema toca, con los archivos.
2. Si hay una decisión de diseño, una recomendación con su porqué, no una lista de opciones.
3. Si vas a escribir código:
   - el plan corto primero;
   - después el código respetando el estilo (funciones chicas, docstrings de una línea en español, `pathlib`, sin
     dependencias nuevas salvo que sean imprescindibles y lo justifiques);
   - los tests que lo cubren, con HTTP simulado;
   - los cambios de `config.json` con su valor por defecto, para que una config vieja siga andando.
4. Si cambiás reglas del scoring, subí `VERSION_REGLAS` y mostrá ejemplos de avisos que pasan y que no pasan.
5. Si algo no lo podés saber sin ver el código, decilo y pedí el archivo concreto.
6. Cerrá con lo que queda pendiente y cómo probarlo a mano.

## 18. Tu tarea

{{Describí acá lo que necesitás. Por ejemplo: «Revisá esta función de scoring.py y decime si hay casos que se
escapan», «Proponé la Fase 20: …», «Explicame cómo agregar Indeed sin violar sus términos» o «Revisá este CV
adaptado contra las reglas de no inventar».}}
