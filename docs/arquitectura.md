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
- **El código no tiene datos de nadie.** Las respuestas de pre-filtro, lo que la IA tiene que destacar en cada perfil
  y los textos de las plantillas sin IA salen de `perfil/candidato.json` (ignorado; `config.load_candidato`). Sin ese
  archivo (la nube, un clon nuevo) se usan textos genéricos; en la nube se puede pasar por `RADAR_CANDIDATO_JSON`.
- **Una falla parcial no tumba la corrida.** Una fuente que falla se registra y se saltea; una oferta sin detalle se
  guarda igual; la IA saturada se informa en el panel en lugar de dar un error 500.

## Recorrido de una búsqueda

`runner.run_search` (con un candado para que no corran dos a la vez):

1. Crea o migra la base (`db.init_db`) y registra la corrida (`db.start_run`).
2. Para cada fuente de `busqueda.fuentes_activas` (en la nube, `busqueda.fuentes_ci`, sin LinkedIn), recorre las
   ofertas que devuelve `search()`:
   - Si el `uid` (`fuente:id_externo`) ya está guardado, actualiza `last_seen_at`. Si además la oferta guardada no
     tiene el aviso (sin descripción o con la marca `descripcion_parcial`), su fuente tiene `needs_detail` y su título y
     zona pasan el filtro, aunque hoy esté descartada, la suma a la cola de avisos por pedir.
   - Si ya hay otra oferta con la misma huella (puesto + empresa normalizados, `util.fingerprint`) en otra fuente, o
     en la misma fuente y la misma ciudad (una republicación), suma el link como `alt_urls` de esa oferta en lugar de
     duplicarla. La huella trata igual «Jr» y «Junior», ignora la forma societaria y «.com» de la empresa, usa el
     «Ref. 12345» de una consultora en lugar del resto del título y no sirve si la empresa no tiene nombre
     («Confidencial», «Importante empresa del sector», «Empresa líder…»: `util.empresa_sin_nombre`, la misma lista que
     usan los avisos y las cartas). Un mismo título en otra ciudad del mismo portal es otro puesto.
     Una oferta que el filtro descartó no tapa a una nueva que pasa (presencial en Córdoba por un portal, en CABA por
     otro): la nueva se guarda aparte. La que descartaste vos sí la tapa.
   - Si el mismo portal publicó el aviso con otro id y otra fecha, a no más de 90 días (`db.republicaciones`, en la
     misma ciudad o en otra), la publicación más nueva queda marcada en `extra.republicada` con la primera y la última
     fecha. Se muestra «republicado» en el panel y en el mail, y `scoring.evaluate` cuenta la frescura desde la primera
     vez. En la nube sólo se nota si las dos están en el mismo listado: la base arranca vacía.
   - Si no, la evalúa con `scoring.evaluate` y la guarda. Si pasa el filtro y no trae el aviso, la suma a la cola.
3. Pide los avisos de la cola (`fetch_detail`, con una pausa entre pedidos) hasta `runner.MAX_COMPLETAR` (40) por
   búsqueda, o `MAX_COMPLETAR_CI` (también 40) en la nube, donde las ya avisadas no ocupan lugar: primero las de mejor puntaje por título y zona; a igual puntaje, las
   más nuevas; y el mismo día, las de tus puestos objetivo (`scoring.es_puesto_objetivo`). Guarda el
   aviso y la recalcula. Si no se consigue o vuelve vacío, queda `descripcion_incompleta` y no se vuelve a pedir; si el
   portal frenó los pedidos (403 o 429: `Source.frenada` marca `blocked`), no se le pide más en esa búsqueda y queda
   para la siguiente. Las que no entran en el tope se piden en la próxima.
4. En la PC, pregunta si siguen abiertas las ofertas visibles que no aparecieron en esta búsqueda (`_revisar_cierres`,
   hasta `MAX_CIERRES`, una vez por día cada una). `Source.cerrado(url)` responde sí, no o «no se sabe» con la señal de
   cada portal: 404 (Talent.com), redirección al listado (Computrabajo), «ya no se encuentra activo» (Empleos IT) o el
   estado de la ficha (Bumeran y Zonajobs). A LinkedIn no se le pregunta. Las cerradas llevan `cerrada_at`.
5. Agrupa las repetidas (`repetidas.marcar`, también en la nube y al recalcular): el mismo puesto en la misma empresa, o
   el mismo texto con otro título o sin nombre de empresa. En el mismo portal tiene que ser además la misma ciudad. Se ve
   una (la que ya marcaste, si no una abierta y la más nueva) y las demás llevan `repetida_de`; ninguna se borra.
6. Analiza con Gemini las más prometedoras (`ia.puntaje_minimo_para_ia`, hasta `ia.max_analisis_por_busqueda`), con
   4 segundos entre pedidos. Un 429 o un 503 pausa la IA hasta la próxima búsqueda. En la nube (`en_ci`) este paso
   no corre.
7. Cierra la corrida con sus totales y errores (`db.finish_run`). El panel muestra el progreso con `GET /api/estado`.

```mermaid
flowchart TD
    A["run_search(origen)"] --> B["db.init_db + db.start_run"]
    B --> C{"¿Quedan fuentes?"}
    C -->|sí| D["fuente.search()<br/>(generador de ofertas)"]
    D --> E{"¿uid ya guardado?"}
    E -->|sí| F["Actualiza last_seen_at<br/>(y la encola si le falta el aviso)"]
    E -->|no| G{"¿Misma huella en otra fuente<br/>o en la misma ciudad?"}
    G -->|sí| H["Suma el link a alt_urls"]
    G -->|no| I["scoring.evaluate"]
    I --> L["db.insert_job"]
    L --> J{"¿Pasa el filtro y<br/>le falta el aviso?"}
    J -->|sí| Q["Cola de avisos"]
    J -->|no| D
    F --> D
    H --> D
    Q --> D
    D -->|"se agotó o falló<br/>(se registra y sigue)"| C
    C -->|no| K["fetch_detail de hasta 40 de la cola<br/>(mejor puntaje primero)<br/>y vuelve a evaluar"]
    K --> M["Gemini analiza las más prometedoras<br/>(4 s entre pedidos; 429/503 pausa la IA; no en la nube)"]
    M --> N["db.finish_run<br/>(totales y errores)"]
```

## Fuentes (`radar/sources/`)

Todas heredan de `Source` (`base.py`): `search()` es un generador de ofertas en el formato común de `make_job`, y
`fetch_detail()` completa la descripción cuando `needs_detail` es verdadero. Las palabras clave son las de
`busqueda.palabras_clave` más las de los perfiles «funcional» y «soporte» que estén habilitados
(`scoring.palabras_clave_perfiles`); las usan Computrabajo, Talent.com y LinkedIn. Get on Board, Empleos IT y
Bumeran/Zonajobs buscan con términos cortos propios, porque las frases largas no devuelven resultados.

| Fuente | Cómo lee | Detalle aparte |
|---|---|---|
| Get on Board | API pública oficial (JSON): búsqueda por términos junior/trainee y las categorías de `busqueda.getonbrd_categorias` (programación, datos, DevOps/QA, soporte). Toma los avisos de Argentina y los remotos que la aceptan (países y región en `location_tenants` / `location_regions`) | No |
| Bumeran y Zonajobs | API interna que usa su propio sitio (`POST /api/avisos/searchV2`) | No |
| Computrabajo | Listado HTML público con BeautifulSoup | Sí |
| Empleos IT | Buscador HTML con BeautifulSoup | Sí |
| Talent.com | Listado HTML con BeautifulSoup; la tarjeta trae solo un fragmento del aviso (marca `descripcion_parcial`) | Sí |
| LinkedIn | Endpoints públicos para invitados; un 429 corta la fuente hasta la próxima búsqueda | Sí |
| Empresas | APIs públicas de Greenhouse, Lever y Ashby para las empresas de `busqueda.empresas` | No |
| Alertas por mail | IMAP en solo lectura de una etiqueta de Gmail (`alertas_mail.etiqueta`); un lector por portal en `LECTORES`, todavía vacío. Apagada por defecto y nunca en la nube (ver `docs/alertas-mail.md`) | No |

Si `fetch_detail` de Talent.com no consigue el aviso (vencido, error o página sin descripción), deja el fragmento con
la marca `descripcion_incompleta`. La modalidad sale de los primeros 300 caracteres del aviso, sin contar «soporte
remoto», «acceso remoto» y parecidas, que hablan de la tarea.

Todos los pedidos pasan por `util.http_get` y `util.http_post`: una sesión de requests compartida, con cabeceras de
navegador y 25 segundos de timeout por defecto.

### Cómo se suma una fuente

```mermaid
flowchart LR
    A["radar/sources/nueva.py<br/>class Nueva(Source)"] --> B["name, label y needs_detail"]
    B --> C["search(): recorre self.keywords y self.pages,<br/>pide con util.http_get y rinde make_job(...)"]
    C --> D{"¿El listado trae<br/>la descripción?"}
    D -->|no| E["needs_detail = True<br/>y fetch_detail(job)"]
    D -->|sí| F["Listo"]
    E --> F
    F --> G["Registrarla en ALL_SOURCES<br/>(sources/__init__.py)"]
    G --> H["Activarla en config.json:<br/>busqueda.fuentes_activas<br/>(y fuentes_ci si corre en la nube)"]
    H --> I["tests/test_nueva.py con HTML o JSON<br/>simulado: ningún test sale a internet"]
```

Una fuente nunca inicia sesión ni postula: lee páginas o APIs públicas, con pausas entre pedidos. Si falla, levanta
la excepción y el runner la registra como error de esa fuente sin cortar las demás.

## Filtro y puntaje (`radar/scoring.py`)

`evaluate(job, cfg)` devuelve el puntaje, los motivos legibles (`{"p": puntos, "t": texto}`), si se descarta y por
qué, la etiqueta («encaja», «aplicá igual», «revisá el nivel») y el perfil (`desarrollo`, `datos`, `funcional` o
`soporte`). Mira el título, la descripción, la zona y la modalidad: nivel junior o trainee, años de experiencia
pedidos, inglés, stack del `config.json`, frescura del aviso y, para los perfiles opcionales, reglas propias
(`FUNCIONAL_*` y `SOPORTE_*`). Los términos se buscan como palabras enteras (`find_term`, `find_all`) para que
«intern» no aparezca dentro de «internacional».

Las reglas están separadas por perfil en `radar/reglas/`: `texto.py` (búsqueda de términos, años, inglés, modalidad y
fechas, que comparten todos) y `desarrollo.py`, `funcional.py` y `soporte.py`. Cada perfil expone las mismas piezas
(`habilidades`, `excluye_titulo`, `excluye_titulo_ajeno`, `nivel_de_entrada`, `puntos_por_habilidades`,
`ajenos_en_desc`, `COMPLEMENTARIAS` y `EXCLUYENTES_DESC`); `evaluate` elige el módulo una vez, según el aviso, y el
resto de los pasos es común. `scoring.py` reexporta todo, así que el resto del código sigue importando de ahí.
Las empresas de tu lista negra (`filtros.empresas_excluidas`) se descartan con la misma normalización de nombre que usa
la huella de duplicados, así que «Globex» también descarta «Globex S.A.».

```mermaid
flowchart TD
    A["Oferta: título, descripción,<br/>zona y modalidad"] --> P{"¿Qué perfil?<br/>(perfil_de_oferta)"}
    P -->|"título de Analista Funcional / Business Analyst<br/>(«Analista de Sistemas» sin stack de desarrollo)<br/>y perfil habilitado"| FU["funcional"]
    P -->|"título de soporte técnico<br/>y perfil habilitado"| SO["soporte"]
    P -->|"título de datos o 2+ tecnologías<br/>de datos / BI en el aviso"| DA["datos"]
    P -->|"cualquier otro caso"| DE["desarrollo"]
    FU --> RF["Reglas propias: descarta analistas de otro rubro<br/>y funcionales de ERP; suma por las habilidades<br/>del CV para el puesto (tope 30)"]
    SO --> RS["Reglas propias de soporte<br/>(SOPORTE_*)"]
    DA --> RC["Reglas comunes: stack del config.json,<br/>regla de portfolio"]
    DE --> RC
    RF --> X["Reglas de todos: nivel, años pedidos, inglés,<br/>frescura, zona y modalidad"]
    RS --> X
    RC --> X
    X --> R{"¿Algún motivo<br/>excluyente?"}
    R -->|sí| FI["Filtrada (con el motivo)"]
    R -->|no| ET["Puntaje 0 a 100 y etiqueta:<br/>«aplicá igual», «revisá el nivel» o «encaja»"]
```

Sin el aviso (sin descripción o con la marca `descripcion_parcial`, el fragmento del listado) deciden el título y la
zona, y descartan sólo las exclusiones explícitas (seniority, puesto no IT, tecnología ajena en el título, zona); si no
se sabe el nivel resta 15, para no mostrar avisos a ciegas. Las marcas de `extra`: con `descripcion_parcial` la
descripción no cuenta; con `descripcion_incompleta` (se pidió el aviso y no se consiguió)
se usa lo que hay, pero no se descarta por lo que falta: sin señal junior queda «revisá el nivel» (sin restar), un
remoto del exterior que no aclara si acepta Argentina se conserva con −5, y no corren la regla de portfolio ni la de
«aviso íntegramente en inglés». Las dos dejan un motivo de 0 puntos que lo explica.

Los perfiles opcionales se prenden y apagan en `config.json` (`perfil.funcional.habilitado`,
`perfil.soporte.habilitado`); apagados, sus ofertas se evalúan como desarrollo y sus búsquedas dejan de sumarse.

Cuando una oferta tiene análisis de IA hecho con el CV, su puntaje reemplaza al de las reglas en el panel y en los
avisos (`formato.puntaje`). Sin `perfil/cv.md` el análisis se guarda con `con_cv: false` y `ai_score` queda vacío:
sigue mandando el de las reglas. Las ofertas guardadas se recalculan solas cuando cambian las reglas: la firma
(`scoring.VERSION_REGLAS` más `filtros` y `perfil` del `config.json`) queda en la tabla `meta`, y si no coincide el
panel y la búsqueda recalculan todo (`runner.recalcular_si_cambiaron_reglas`); las viejas que pasan a visibles quedan
como avisadas. `python -m radar recalcular` lo hace a mano.

## IA (`radar/ai.py`)

El radar llama a la API REST de Gemini directamente con requests, sin SDK:

- `POST https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent`, con la clave en la cabecera
  `x-goog-api-key` (nunca en la URL).
- El cuerpo lleva `systemInstruction` con las reglas de no inventar, el prompt en `contents` y
  `generationConfig` con `temperature` y `responseMimeType: application/json`.
- De la respuesta se toman las partes de `candidates[0].content.parts` que no son razonamiento (`thought`), y el
  texto se lee como JSON.
- Si el modelo configurado (`ia.modelo`) no existe (404), elige un modelo «flash» estable de `GET /v1beta/models`
  entre los que soportan `generateContent`. Un 503 se reintenta una vez. Si sigue saturado o no contesta en 90
  segundos, responde el modelo de respaldo (`ia.modelo_respaldo`) y el principal descansa 10 minutos antes de volver a
  probarlo; por el límite de uso (429), la clave o la conexión no se cambia de modelo. `ai.modelo_usado()` dice cuál
  contestó: queda en el análisis, la carta y el CV, y el panel lo muestra. Un 429, o que tampoco responda el respaldo,
  levanta `AIRateLimit` o `AISaturado`, que el panel muestra como aviso.

Usos: `analyze` (puntaje, veredicto, pros y contras, faltantes y consejo), `write_letter` (carta, mensaje al recruiter,
speech y preguntas para la entrevista), `tailor_cv` (CV adaptado, con las pautas del programa del aviso de `ats.py`) y
`detectar_programa` (el ATS del aviso cuando las reglas no lo encuentran). Sin clave, o si se elige en el panel, la carta sale de una plantilla
sin IA (`template_letter`).

## Avisos (`radar/notifiers/`)

Cada canal implementa `Notificador` (`base.py`): `configurado()`, `enviar(ofertas, contexto)` y `enviar_prueba()`.
`send_digest` junta las ofertas sin avisar que superan el puntaje mínimo, las manda por cada canal de
`notificaciones.canales` y marca como avisadas solo las que de verdad llegaron.

- **Correo:** Gmail SMTP con SSL (puerto 465) y una contraseña de aplicación.
- **WhatsApp:** el canal arma el texto, lo parte en mensajes que respetan el tope de caracteres y espera entre uno y
  otro; el proveedor solo entrega cada mensaje. Hoy hay uno, CallMeBot (`WHATSAPP_PHONE` y `CALLMEBOT_APIKEY` en el
  `.env` o en los secrets).

```mermaid
classDiagram
    class Notificador {
        <<abstract>>
        configurado() bool
        enviar(ofertas, contexto)
        enviar_prueba()
    }
    class EmailNotificador {
        Gmail SMTP con SSL
    }
    class WhatsAppNotificador {
        formato, partición y pausas
    }
    class ProveedorWhatsApp {
        <<abstract>>
        configurado() bool
        enviar_texto(texto)
    }
    class CallMeBot
    Notificador <|-- EmailNotificador
    Notificador <|-- WhatsAppNotificador
    WhatsAppNotificador o-- ProveedorWhatsApp : notificaciones.whatsapp_proveedor
    ProveedorWhatsApp <|-- CallMeBot
```

Sumar un canal es una clase nueva que implementa `Notificador` y una entrada en `CANALES`
(`notifiers/__init__.py`); sumar un proveedor de WhatsApp es una clase que implementa `ProveedorWhatsApp` y una
entrada en `PROVEEDORES` (`notifiers/whatsapp.py`), sin tocar el formato del mensaje.

`notificaciones.modo` decide quién avisa: `local` (el programador del panel, a la hora configurada) o `ci`
(GitHub Actions), para no recibir el resumen dos veces.

## Panel (`radar/web.py`)

Una app Flask que solo escucha en `127.0.0.1`:

- Dos `before_request`: en la demo, las rutas que buscan, usan la IA o muestran la configuración vuelven al inicio; y
  toda ruta `/oferta/<id>` de una oferta que no existe vuelve a la lista con un aviso.
- Un `context_processor` pasa a todas las plantillas si la IA está disponible, la última búsqueda y si hay una en curso.
- Filtros de Jinja propios: `fromjson` (columnas JSON de la base) y `ago` («hace 3 días»).
- «Hoy» muestra la primera oferta de `hoy.cola()`: las de `db.para_postular` y, al final, las que dejaste para más tarde.
  `hoy.decidir` cambia el estado (o la manda al final) y guarda en `meta` cómo estaba, para que `hoy.deshacer` la devuelva;
  un doble clic no cuenta dos veces y si después le cambiaste el estado desde su página ya no se deshace. Lo del día se
  olvida al día siguiente.
- `cv_pdf.para(perfil)` elige el CV en PDF de cada oferta: el de su perfil (`CANDIDATO_CV_PDF_DATOS`, `_FUNCIONAL` o
  `_SOPORTE`) o, si no está, el principal (`CANDIDATO_CV_PDF`) con un aviso. Las rutas se leen del `.env` en el momento:
  corregir una vale sin reiniciar. `GET /cv/<tipo>` lo abre y, si el archivo se movió, vuelve a «Hoy» y lo dice. «Hoy»
  copia la ruta porque el navegador no deja que una página adjunte un archivo en otro sitio.
- `POST /api/preparar` es la entrada de n8n: exige la cabecera `X-Radar-Cliente`, respeta el interruptor y el tope
  diario de `ia.preparacion_automatica` y responde 202 mientras prepara en segundo plano.
- `python -m radar panel --demo` usa una base descartable con ofertas ficticias en el puerto 5051.

### Demo en línea (`radar/demo_estatica.py`)

GitHub Pages solo sirve archivos, así que la demo publicada es una foto del panel demo: `exportar` arma la base
ficticia de `radar/demo.py` en una carpeta temporal propia (no pisa la de un `panel --demo` abierto), recorre el panel con el `test_client` de Flask desde las páginas iniciales y guarda cada
respuesta como un `.html`, con los links reescritos a rutas relativas. Las variantes por consulta (`?estado=`,
`?perfil=`) se exportan como páginas propias (`ofertas/nueva-funcional.html`, `hoy/soporte.html`) y un script
pequeño, sólo en los listados, redirige a la que corresponde, conservando `?tema=`. La carpeta de salida se
reemplaza sólo si está vacía o es una exportación anterior (tiene `.nojekyll`). Los formularios quedan de solo lectura, con un aviso, y
cada página lleva el cartel «Demo con datos ficticios». Un test exporta con un centinela en la base, el CV, el
`config.json` y el `.env` reales, y comprueba que no aparece en ningún archivo.

## Automatización

- **Panel abierto:** `runner.scheduler_loop` busca al iniciar y cada `busqueda.intervalo_horas`, y manda el resumen
  diario si el modo es `local`.
- **n8n:** `n8n/radar-preparar.json` pide todos los días a las 10:30 (hora argentina) la preparación automática. Si
  la PC se prendió más tarde, el programador del panel la hace al arrancar (`runner.preparacion_pendiente`, con
  `preparacion.toca_hoy`): una sola vez por día entre los dos, desde `ia.preparacion_automatica.hora`.
- **GitHub Actions:** `radar-diario.yml` corre `python -m radar resumen --ci` una vez por día aunque la PC esté
  apagada. Cada corrida arranca con una base vacía, así que lo ya avisado se recuerda en un archivo de hashes
  (`estado_ci.py`) guardado en la rama huérfana `radar-state`: la huella si la empresa tiene nombre y, si no, el
  identificador del portal (dos confidenciales con el mismo título se avisan por separado). El mismo archivo recuerda,
  por identificador del portal, los avisos completos que ya se leyeron y no servían: así cada corrida lee avisos
  distintos y uno descartado no llega al otro día sólo por su título. `tests.yml` corre ruff y
  pytest en cada push y PR.
- **Demo en línea:** `demo-pages.yml` exporta el modo demo como sitio estático (`python -m radar exportar-demo`) y lo
  publica en GitHub Pages (ver más abajo).

### La corrida en GitHub Actions y la rama `radar-state`

```mermaid
sequenceDiagram
    participant GA as radar-diario.yml (todos los días)
    participant RS as rama radar-state
    participant CI as ci.resumen_ci
    participant P as Portales (fuentes_ci)
    participant N as Correo y WhatsApp
    GA->>RS: git worktree en .estado/ (la crea huérfana si no existe)
    GA->>CI: python -m radar resumen --ci<br/>(base vacía en runner.temp, secrets como variables, sin Gemini)
    CI->>RS: lee notificados.json (hashes de lo avisado y lo leído)
    CI->>P: run_search("ci") sin LinkedIn
    P-->>CI: ofertas
    Note over CI: Lo ya avisado no se repite y lo ya leído no se vuelve a pedir
    CI->>N: send_digest (solo si notificaciones.modo es "ci")
    CI->>CI: registra lo avisado y lo leído y poda lo de más de 45 días
    GA->>RS: commit «estado: fecha» y push (aunque el paso anterior falle)
```

La corrida en la nube no analiza con IA: el CV no está en el repo ni se carga como secret, y el workflow no recibe
`GEMINI_API_KEY`. El resumen sale con el puntaje de las reglas.

El estado guarda solo hashes de las ofertas ya avisadas y de los avisos ya leídos, con la fecha en que se vieron, nada
personal. Un aviso que sirve pero no llegó (falló el mail) no se anota como leído: se reintenta. Un archivo sin cambios no genera commit, y una fecha se renueva recién cada 15 días para no escribir todos los días.

## Datos (`radar/db.py`)

SQLite en un solo archivo: `RADAR_DB` si está definida; si no, en Windows `%LOCALAPPDATA%\RadarEmpleo\radar.db`
(fuera de la carpeta sincronizada, porque Google Drive y SQLite se llevan mal) y en otros sistemas `data/radar.db`.
Tiene tres tablas: `jobs` (las ofertas, su puntaje, estado, IA,
carta, CV adaptado, qué CV mandaste y preparación de la entrevista), `runs` (las búsquedas) y `meta` (valores sueltos, como la fecha
del último resumen, el contador de la preparación diaria o lo que decidiste hoy en «Hoy»). `init_db` agrega las columnas nuevas a una base vieja,
así que actualizar el código nunca pide borrar la base. También marca una sola vez, como `descripcion_parcial`, las
ofertas de Talent.com guardadas antes del 22/12/2026 con solo el fragmento del listado (clave
`migracion_talent_parcial` en `meta`).

## Verificación contra la documentación

Revisado con Context7 el 15/12/2026, contra la documentación actual de cada biblioteca:

| Biblioteca | Uso en el radar | Resultado |
|---|---|---|
| Flask 3 | `@app.get` y `@app.post`, `before_request` que devuelve una respuesta, `context_processor`, `template_filter`, `flash` con `secret_key`, `send_file(..., max_age=0)`, `app.run` | Coincide. `app.run` es el servidor de desarrollo: sirve para un panel personal en `127.0.0.1`, no para publicarlo. |
| requests | `Session` con `headers.update`, `timeout` en todos los pedidos, `Timeout` y `RequestException` | Coincide. Ningún pedido queda sin timeout (requests no tiene uno por defecto). |
| BeautifulSoup 4 | `BeautifulSoup(html, "html.parser")`, `select` y `select_one` con selectores de atributo (`[class*=...]`), `get_text(sep, strip=True)` | Coincide. |
| API de Gemini | `generateContent` en `v1beta`, cabecera `x-goog-api-key`, `systemInstruction`, `responseMimeType: application/json`, `Part.thought`, `models.list` con `supportedGenerationMethods` | Coincide. La documentación muestra también un endpoint más nuevo (`interactions`); `generateContent` sigue documentado y es el que usa el radar. |

Vuelto a revisar con Context7 el 20/12/2026 (`/pallets/flask`, `/psf/requests`,
`/websites/crummy_software_beautifulsoup_bs4_doc`, `/websites/ai_google_dev_api`), sumando los usos nuevos de la demo
estática:

| Biblioteca | Uso nuevo o revisado | Resultado |
|---|---|---|
| Flask 3 | `app.test_client()` fuera de pytest, `client.get(url)`, `status_code`, `get_data(as_text=True)`, `app.config.update(TESTING=True)` | Coincide: el cliente de prueba hace pedidos sin servidor y `get_data(as_text=True)` es la forma documentada de leer el texto. |
| requests | Lo mismo que el 15/12 | Coincide. Sigue sin haber pedidos sin timeout. |
| BeautifulSoup 4 | `new_tag(..., attrs=...)`, `insert(0, ...)`, `append`, `find_all(etiqueta, attrs={atributo: True})`, `tag[...] = ...`, `del tag["id"]`, `get("class")` (lista) | Coincide. `del` en un atributo que falta da `KeyError`: el código lo hace solo después de encontrar el elemento por ese mismo `id`. |
| API de Gemini | `generateContent`, `systemInstruction`, `responseMimeType`, `Part.thought`, `GET /v1beta/models` | Coincide, con dos detalles que se anotan abajo. |

Observaciones que no son errores:

- `GET /v1beta/models` devuelve 50 modelos por página por defecto, con `nextPageToken` si hay más. Corregido el
  21/12/2026: `ai._pick_model` pide `pageSize=1000` (el máximo documentado) y sigue `nextPageToken`.
- `ai._generate` no miraba `candidates[0].finishReason`. Corregido el 21/12/2026: lee `promptFeedback.blockReason` y
  `finishReason`/`finishMessage` y los nombra en el aviso («la respuesta se cortó por largo», «Gemini la marcó por
  seguridad»), y un JSON roto dentro del texto es un `AIError`.
- `app.secret_key` es fija: solo firma los avisos (`flash`) de un panel que escucha en `127.0.0.1`, sin sesiones de
  usuario. Si algún día el panel se publicara, tendría que salir del `.env`.
- `with db.connect() as conn` confirma o deshace la transacción, pero no cierra la conexión (comportamiento de
  `sqlite3` en la biblioteca estándar, que no se revisó con Context7): la cierra el recolector de basura de Python. Con
  el volumen del radar no trae problemas.
