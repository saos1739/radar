# Arquitectura de Radar de Empleo

Cómo está armado el radar por dentro: qué dispara una búsqueda, qué hace cada módulo y cómo se usan Flask, requests,
BeautifulSoup y la API de Gemini. Al final está la verificación de esos usos contra la documentación actual.

## Panorama

```mermaid
flowchart LR
    subgraph Disparadores
        PR["Programador del panel<br/>(cada intervalo_horas)"]
        BT["Botón «Buscar ahora»"]
        GA["GitHub Actions<br/>radar-diario.yml"]
    end
    PR --> RS["runner.run_search"]
    BT --> RS
    GA --> CI["ci.resumen_ci"] --> RS
    RS --> SRC["sources/*<br/>(una clase por portal)"]
    SRC -->|ofertas| SC["scoring.evaluate"]
    SC --> DB[("SQLite<br/>radar.db")]
    RS -->|las prometedoras| AI["ai.analyze<br/>(Gemini)"] --> DB
    DB --> NT["notifiers<br/>(correo, WhatsApp)"]
    DB --> WEB["Panel Flask<br/>127.0.0.1:5050"]
    N8N["n8n, 10:30"] -->|"POST /api/preparar"| WEB
    WEB --> PREP["preparacion.preparar<br/>(CV y speech)"] --> DB
```

Tres principios atraviesan todo el código:

- **Nunca postula ni inicia sesión** en ningún portal. Solo lee páginas y APIs públicas; los mensajes se copian y se
  mandan a mano.
- **`perfil/cv.md` es la única fuente de verdad sobre la candidata.** La IA puede reordenar y reformular, pero
  `cv_adaptado.verificar` avisa si aparece una tecnología o años de experiencia que el CV no respalda, y los datos de
  contacto los pone el panel desde el `.env`, nunca la IA.
- **Una falla parcial no tumba la corrida.** Una fuente que falla se registra y se saltea; una oferta sin detalle se
  guarda igual; la IA saturada se informa en el panel en lugar de dar un error 500.

## Recorrido de una búsqueda

`runner.run_search` (con un candado para que no corran dos a la vez):

1. Crea o migra la base (`db.init_db`) y registra la corrida (`db.start_run`).
2. Para cada fuente de `busqueda.fuentes_activas` (en la nube, `busqueda.fuentes_ci`, sin LinkedIn), recorre las
   ofertas que devuelve `search()`:
   - Si el `uid` (`fuente:id_externo`) ya está guardado, solo actualiza `last_seen_at`.
   - Si otra fuente ya tiene la misma huella (puesto + empresa normalizados, `util.fingerprint`), suma el link como
     `alt_urls` de esa oferta en lugar de duplicarla.
   - Si no, la evalúa con `scoring.evaluate`. Solo a las que pasan el filtro y no traen descripción les pide el detalle
     (`fetch_detail`), con una pausa entre pedidos, y las vuelve a evaluar con el texto completo.
3. Analiza con Gemini las más prometedoras (`ia.puntaje_minimo_para_ia`, hasta `ia.max_analisis_por_busqueda`), con
   4 segundos entre pedidos. Un 429 o un 503 pausa la IA hasta la próxima búsqueda.
4. Cierra la corrida con sus totales y errores (`db.finish_run`). El panel muestra el progreso con `GET /api/estado`.

## Fuentes (`radar/sources/`)

Todas heredan de `Source` (`base.py`): `search()` es un generador de ofertas en el formato común de `make_job`, y
`fetch_detail()` completa la descripción cuando `needs_detail` es verdadero. Las palabras clave son las de
`busqueda.palabras_clave` más las del perfil «soporte» si está habilitado.

| Fuente | Cómo lee | Detalle aparte |
|---|---|---|
| Get on Board | API pública oficial (JSON): búsqueda y categoría de programación | No |
| Bumeran y Zonajobs | API interna que usa su propio sitio (`POST /api/avisos/searchV2`) | No |
| Computrabajo | Listado HTML público con BeautifulSoup | Sí |
| Empleos IT | Buscador HTML con BeautifulSoup | Sí |
| Talent.com | Listado HTML con BeautifulSoup | Sí |
| LinkedIn | Endpoints públicos para invitados; un 429 corta la fuente hasta la próxima búsqueda | Sí |
| Empresas | APIs públicas de Greenhouse, Lever y Ashby para las empresas de `busqueda.empresas` | No |

Todos los pedidos pasan por `util.http_get` y `util.http_post`: una sesión de requests compartida, con cabeceras de
navegador y 25 segundos de timeout por defecto.

## Filtro y puntaje (`radar/scoring.py`)

`evaluate(job, cfg)` devuelve el puntaje, los motivos legibles (`{"p": puntos, "t": texto}`), si se descarta y por
qué, la etiqueta («encaja», «aplicá igual», «revisá el nivel») y el perfil (`desarrollo`, `datos` o `soporte`).
Mira el título, la descripción, la zona y la modalidad: nivel junior o trainee, años de experiencia pedidos, inglés,
stack del `config.json`, frescura del aviso y, para el perfil «soporte», reglas propias (`SOPORTE_*`). Los términos se
buscan como palabras enteras (`find_term`, `find_all`) para que «intern» no aparezca dentro de «internacional».

Cuando una oferta tiene análisis de IA, su puntaje reemplaza al de las reglas en el panel y en los avisos
(`formato.puntaje`). `python -m radar recalcular` vuelve a evaluar todo después de cambiar los filtros.

## IA (`radar/ai.py`)

El radar llama a la API REST de Gemini directamente con requests, sin SDK:

- `POST https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent`, con la clave en la cabecera
  `x-goog-api-key` (nunca en la URL).
- El cuerpo lleva `systemInstruction` con las reglas de no inventar, el prompt en `contents` y
  `generationConfig` con `temperature` y `responseMimeType: application/json`.
- De la respuesta se toman las partes de `candidates[0].content.parts` que no son razonamiento (`thought`), y el
  texto se lee como JSON.
- Si el modelo configurado (`ia.modelo`) no existe (404), elige un modelo «flash» estable de `GET /v1beta/models`
  entre los que soportan `generateContent`. Un 503 se reintenta una vez; un 429 o un 503 repetido levantan
  `AIRateLimit` o `AISaturado`, que el panel muestra como aviso.

Usos: `analyze` (puntaje, veredicto, pros y contras, faltantes y consejo), `write_letter` (carta, mensaje al recruiter,
speech y preguntas para la entrevista), `tailor_cv` (CV adaptado, con las pautas del programa del aviso de `ats.py`) y
`detectar_programa` (el ATS del aviso cuando las reglas no lo encuentran). Sin clave, o si se elige en el panel, la carta sale de una plantilla
sin IA (`template_letter`).

## Avisos (`radar/notifiers/`)

Cada canal implementa `Notificador` (`base.py`): `configurado()`, `enviar(ofertas, contexto)` y `enviar_prueba()`.
`send_digest` junta las ofertas sin avisar que superan el puntaje mínimo, las manda por cada canal de
`notificaciones.canales` y marca como avisadas solo las que de verdad llegaron.

- **Correo:** Gmail SMTP con SSL (puerto 465) y una contraseña de aplicación.
- **WhatsApp:** CallMeBot, con el resumen partido en mensajes que respetan el tope de caracteres.

`notificaciones.modo` decide quién avisa: `local` (el programador del panel, a la hora configurada) o `ci`
(GitHub Actions), para no recibir el resumen dos veces.

## Panel (`radar/web.py`)

Una app Flask que solo escucha en `127.0.0.1`:

- Dos `before_request`: en la demo, las rutas que buscan, usan la IA o muestran la configuración vuelven al inicio; y
  toda ruta `/oferta/<id>` de una oferta que no existe vuelve a la lista con un aviso.
- Un `context_processor` pasa a todas las plantillas si la IA está disponible, la última búsqueda y si hay una en curso.
- Filtros de Jinja propios: `fromjson` (columnas JSON de la base) y `ago` («hace 3 días»).
- `POST /api/preparar` es la entrada de n8n: exige la cabecera `X-Radar-Cliente`, respeta el interruptor y el tope
  diario de `ia.preparacion_automatica` y responde 202 mientras prepara en segundo plano.
- `python -m radar panel --demo` usa una base descartable con ofertas ficticias en el puerto 5051.

## Automatización

- **Panel abierto:** `runner.scheduler_loop` busca al iniciar y cada `busqueda.intervalo_horas`, y manda el resumen
  diario si el modo es `local`.
- **n8n:** `n8n/radar-preparar.json` pide todos los días a las 10:30 (hora argentina) la preparación automática. Si
  la PC se prendió más tarde, el programador del panel la hace al arrancar (`runner.preparacion_pendiente`, con
  `preparacion.toca_hoy`): una sola vez por día entre los dos, desde `ia.preparacion_automatica.hora`.
- **GitHub Actions:** `radar-diario.yml` corre `python -m radar resumen --ci` una vez por día aunque la PC esté
  apagada. Cada corrida arranca con una base vacía, así que lo ya avisado se recuerda en un archivo de hashes
  (`estado_ci.py`) guardado en la rama huérfana `radar-state`. `tests.yml` corre ruff y pytest en cada push y PR.

## Datos (`radar/db.py`)

SQLite en un solo archivo: `RADAR_DB` si está definida; si no, en Windows `%LOCALAPPDATA%\RadarEmpleo\radar.db`
(fuera de la carpeta sincronizada, porque Google Drive y SQLite se llevan mal) y en otros sistemas `data/radar.db`.
Tiene tres tablas: `jobs` (las ofertas, su puntaje, estado, IA,
carta, CV adaptado y preparación de la entrevista), `runs` (las búsquedas) y `meta` (valores sueltos, como la fecha
del último resumen o el contador de la preparación diaria). `init_db` agrega las columnas nuevas a una base vieja,
así que actualizar el código nunca pide borrar la base.

## Verificación contra la documentación

Revisado con Context7 el 15/12/2026, contra la documentación actual de cada biblioteca:

| Biblioteca | Uso en el radar | Resultado |
|---|---|---|
| Flask 3 | `@app.get` y `@app.post`, `before_request` que devuelve una respuesta, `context_processor`, `template_filter`, `flash` con `secret_key`, `send_file(..., max_age=0)`, `app.run` | Coincide. `app.run` es el servidor de desarrollo: sirve para un panel personal en `127.0.0.1`, no para publicarlo. |
| requests | `Session` con `headers.update`, `timeout` en todos los pedidos, `Timeout` y `RequestException` | Coincide. Ningún pedido queda sin timeout (requests no tiene uno por defecto). |
| BeautifulSoup 4 | `BeautifulSoup(html, "html.parser")`, `select` y `select_one` con selectores de atributo (`[class*=...]`), `get_text(sep, strip=True)` | Coincide. |
| API de Gemini | `generateContent` en `v1beta`, cabecera `x-goog-api-key`, `systemInstruction`, `responseMimeType: application/json`, `Part.thought`, `models.list` con `supportedGenerationMethods` | Coincide. La documentación muestra también un endpoint más nuevo (`interactions`); `generateContent` sigue documentado y es el que usa el radar. |

Observaciones que no son errores:

- `app.secret_key` es fija: solo firma los avisos (`flash`) de un panel que escucha en `127.0.0.1`, sin sesiones de
  usuario. Si algún día el panel se publicara, tendría que salir del `.env`.
- `with db.connect() as conn` confirma o deshace la transacción, pero no cierra la conexión (comportamiento de
  `sqlite3` en la biblioteca estándar, que no se revisó con Context7): la cierra el recolector de basura de Python. Con
  el volumen del radar no trae problemas.
