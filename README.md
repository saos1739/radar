# Radar de Empleo 🎯

[![Tests](https://github.com/saos1739/radar/actions/workflows/tests.yml/badge.svg)](https://github.com/saos1739/radar/actions/workflows/tests.yml)

> 🇬🇧 **[Read in English](README.en.md)** · Traducción completa de este README al inglés.

> 🌐 **[Ver la demo en línea](https://saos1739.github.io/radar/)** · Demo con datos ficticios: empresas, avisos y personas inventados, de solo lectura y sin instalar nada.

> 🧪 Proyecto personal que uso todos los días para buscar mi primer trabajo en IT, publicado como parte de mi portfolio. Podés probarlo **sin cuentas ni claves** con el modo demo (`python -m radar panel --demo`): usa ofertas ficticias y no hace ningún pedido a internet.

> **In short:** a Python/Flask tool that tracks junior IT job postings from Argentine job boards, filters and scores them against my profile with testable rules, and sends me a daily summary by email (WhatsApp is an optional extra channel).
> It can run locally (web dashboard) or in the cloud on a daily GitHub Actions schedule, even when my PC is off.
> It never applies on its own and never logs in to any portal; it is a decision-support tool, not a spam bot.

**Radar de Empleo** rastrea ofertas IT junior en portales argentinos, las filtra y puntúa contra mi perfil, las analiza con IA (Gemini) y me manda un resumen diario por **mail**; WhatsApp es un canal opcional. Funciona como panel web local y, además, corre solo todos los días en **GitHub Actions** aunque mi PC esté apagada.

**Busco:** primer trabajo en IT como Desarrollador Full Stack / Frontend / Backend Jr o Trainee, Analista de Datos / BI Jr o Cloud Jr; también Analista Funcional Jr / Trainee y, como plan B, Soporte Técnico Jr / técnico de PC · CABA / GBA Sur (presencial o híbrido) o remoto.

## 🖼️ Así se ve

*Capturas del modo demo: todas las empresas, avisos y personas son ficticios.*

| Ofertas, con división Desarrollo / Datos / Funcional / Soporte | Hoy: una oferta por vez |
|---|---|
| ![Lista de ofertas con puntaje, etiqueta y motivos](docs/img/panel-ofertas.png) | ![Vista Hoy: una oferta por vez, con los tres pasos para postularte y el seguimiento](docs/img/panel-hoy.png) |

| Análisis de una oferta | Postulación preparada |
|---|---|
| ![Análisis con IA y puntaje por reglas](docs/img/panel-analisis.png) | ![Carta, mensaje al recruiter y preguntas de entrevista](docs/img/panel-postulacion.png) |

**CV para cada aviso:** la IA arma un CV de una página orientado al puesto, solo con lo que dice tu `perfil/cv.md`, listo para guardar como PDF. Antes detecta con qué programa de selección se publicó el aviso (Workday, SAP SuccessFactors, HiringRoom…) y aplica sus pautas; al lado muestra qué palabras clave del aviso cubre el CV y si conviene foto. Lo que el aviso pide y no tenés queda aparte y no se imprime.

![CV adaptado a una oferta, listo para imprimir](docs/img/panel-cv.png)

**Modo oscuro:** sigue la configuración del sistema y se cambia con el botón 🌙 / ☀️ de la barra (se recuerda la elección).

![Panel en modo oscuro](docs/img/panel-oscuro.png)

---

## ⚡ Inicio rápido

Requiere Python 3.12 o más nuevo.

```powershell
git clone https://github.com/saos1739/radar.git
cd radar
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python -m radar panel --demo                 # ofertas ficticias, sin claves ni cuentas (http://127.0.0.1:5051)
```

Para usarlo con tus datos:

```powershell
copy .env.example .env                       # tus claves y contacto (nunca se versiona)
copy perfil\cv.example.md perfil\cv.md       # tu CV: la única fuente de verdad de la IA
copy perfil\candidato.example.json perfil\candidato.json  # zona, formación y textos de las plantillas sin IA
copy perfil\respuestas.example.md perfil\respuestas.md  # opcional: tus textos para las preguntas de los formularios

python -m radar panel
```

El panel se abre en 👉 **http://127.0.0.1:5050**. Desde **Configuración** cargás el CV, la clave de Gemini, el mail y, si querés, WhatsApp.

### 🖱️ Encenderlo con un doble clic (Windows)

`iniciar_radar.bat` hace todo solo: la primera vez crea el entorno (fuera de la carpeta del proyecto, en `%LOCALAPPDATA%\RadarEmpleo\venv`) e instala las dependencias; después solo abre el panel. Si ya estaba abierto, solo abre el navegador. Cerrar la ventana negra lo apaga.

Para tenerlo en el escritorio:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\crear_acceso_directo.ps1          # acceso «Radar de Empleo»
powershell -ExecutionPolicy Bypass -File scripts\crear_acceso_directo.ps1 --demo   # acceso al modo demo
powershell -ExecutionPolicy Bypass -File scripts\crear_acceso_directo.ps1 --postularme  # acceso «Postularme»
```

**«Postularme»** abre el panel en la vista «Hoy», sin consola: si está apagado lo prende y espera a que responda, si está abierto usa ese y, si arrancó con una versión anterior del código, reinicia sólo ese proceso. Si algo no anda (Google Drive sin montar, el puerto 5050 ocupado por otro programa), lo dice en un mensaje. El panel sigue abierto en segundo plano.

Con clic derecho sobre el acceso podés anclarlo a la barra de tareas o a Inicio. Si no encuentra Python 3.12 o más nuevo, te dice cómo instalarlo (`winget install Python.Python.3.12`).

---

## 🧭 ¿Qué hace?

```mermaid
flowchart LR
    S["Portales de empleo<br>Get on Board · Bumeran · Zonajobs<br>Computrabajo · Empleos IT · Talent<br>Empresas (Greenhouse · Lever · Ashby)<br>LinkedIn (desactivado)"] --> R["Runner<br>pausas entre pedidos<br>una fuente caída no corta la corrida"]
    R --> F["Filtros y puntaje por reglas<br>(config.json, con tests)"]
    F --> DB[("SQLite")]
    DB --> P["Panel web local<br>estados, IA, cartas y CV"]
    P --> AI["Gemini<br>solo con datos de tu CV"]
    P -. "página pública del aviso<br>(sin login)" .-> ATS["Detección del ATS<br>Workday · SuccessFactors · HiringRoom…"]
    N8["n8n (opcional)<br>todos los días 10:30"] --> P
    DB --> N["Notifiers<br>email · WhatsApp (opcional)"]
    N --> M["Mail"]
    N --> W["WhatsApp, opcional<br>(CallMeBot)"]
    GH["GitHub Actions<br>todos los días 10:17"] --> R
    GH <--> ST["Rama radar-state<br>solo hashes de lo avisado y lo leído"]
```

1. **Rastreo multi-portal.** Recorre las fuentes una por una, con pausa entre pedidos (ver [Fuentes y límites](#fuentes-y-límites)). LinkedIn está desactivado.
2. **Filtro y puntaje por reglas** (`radar/scoring.py`): descarta Senior/Lead, roles no técnicos, inglés avanzado exigido, 3+ años de experiencia y ofertas fuera de zona; suma por stack propio, junior/trainee y cercanía. Cada oferta queda con una etiqueta (**encaja** / **aplicá igual** / **revisá el nivel**) y sus motivos, y suma si se publicó hace poco.
3. **Control con intervención humana.** Estados: Nueva, Me interesa, Postulé, Entrevista, Rechazada (te dijeron que no), Descartada (lo decidiste vos). Al postular queda anotado qué CV mandaste (el principal, el adaptado o el base, con su versión), y podés sumar una empresa a tu lista negra con un botón.
4. **IA (Gemini, opcional).** Analiza las ofertas (solas, hasta 12 por búsqueda con 50 puntos o más, o las que le pidas) contra los puestos objetivo (desarrollo, datos y cloud, más analista funcional y soporte técnico), redacta propuestas y arma un **CV orientado a cada aviso** usando **únicamente** lo que está en `perfil/cv.md`. Un control sin IA avisa si el CV generado nombra algo que tu CV no respalda.
5. **CV para el ATS y preparación de la entrevista.** Detecta el programa de selección del aviso y adapta el CV a sus pautas públicas, cuenta qué palabras clave del aviso cubre y prepara el speech de 45 a 60 segundos, qué averiguar de la empresa y preguntas para el entrevistador, con tu historial de postulaciones como contexto.
6. **Avisos** por mail y, si lo configurás, también por WhatsApp (canal opcional), locales o desde la nube, y (opcional) **n8n** prepara solo el CV y el speech de las mejores ofertas nuevas, con un tope diario.
7. **Empuje a postular.** La vista «Hoy» muestra **una oferta por vez**, con por qué sirve, qué mirar antes y tres pasos: leer el aviso, postularte con tu CV (el panel abre el PDF que va a ese perfil y copia su ubicación para adjuntarlo) y decir qué hiciste. Con «Ya me postulé», «No me interesa» o «Más tarde» aparece la siguiente, y «Deshacer» devuelve la última. También lleva una **meta diaria** de postulaciones con su racha, un **mensaje de seguimiento** listo para copiar en las postulaciones sin novedades (a la semana y otra vez 7 días después, con el botón «Ya escribí»), un formulario para **cargar avisos que viste en otro lado** (LinkedIn, referidos, la web de una empresa), que pasan por el mismo puntaje y se guardan en «Me interesa» o directamente en «Postulé», la **efectividad por portal y por perfil** y **qué estudiar**: los temas que más piden las ofertas analizadas y no están en mi CV. La página «Respuestas» arma respuestas honestas para las preguntas de pre-filtro de los formularios y suma mis propios textos («contanos de vos», remuneración pretendida); los avisos que hacen esas preguntas llevan la marca «trae preguntas».

### Reglas de filtrado

El stack propio, el ajeno y los puestos objetivo salen de `config.json` (`perfil.stack_core`, `perfil.stack_ajeno`, `perfil.puestos_objetivo`), así que actualizar el perfil no requiere tocar código.

**Perfil «Funcional» (opcional).** Con `perfil.funcional.habilitado` en `true`, los avisos de Analista Funcional Jr / Trainee, Analista de Sistemas Jr y Business Analyst Jr se evalúan con reglas propias: puntúan sólo por lo que el CV aporta al puesto (`perfil.funcional.habilidades`: SQL, prototipos en Figma, Scrum/Kanban, APIs REST y Postman, Salesforce); se descartan los funcionales de ERP (SAP, Dynamics, Oracle EBS y otros) y los analistas de otros rubros (comercial, pricing, créditos); la zona, el inglés, la experiencia y el seniority siguen las reglas de desarrollo. Tienen su pestaña, su etiqueta y su lugar en el resumen diario (después de desarrollo y datos, antes de soporte). La IA y las plantillas sin IA no inventan experiencia como funcional.

**Perfil «Soporte» (plan B, opcional).** Con `perfil.soporte.habilitado` en `true`, los avisos de soporte técnico, mesa de ayuda y técnico de PC se evalúan con reglas propias en vez de descartarse: puntúan por lo que sé de hardware y Windows (`perfil.soporte.habilidades`); se descartan los que no son de IT (comercial, administrativo, call center), los de otro rubro (SAP, electrónica) y los de nivel 2 o más; y aparecen en su propia pestaña. Las búsquedas extra (`perfil.soporte.palabras_clave`) se suman solas, el resumen diario los pone al final y la IA los presenta siempre con experiencia **informal**, sin inventar nada. Con `habilitado: false` (o sin la sección) todo vuelve a funcionar como antes.

| Situación | Resultado |
|---|---|
| 0–1 año de experiencia | normal |
| 2 años | se mantiene como **aplicá igual**, con penalización |
| 3 años o más | se excluye |
| Remoto desde el exterior que acepta Argentina / LATAM / "anywhere" | se mantiene, penalización leve |
| Presencial o híbrido fuera de Argentina, o exige residir en otro país | se excluye |
| Inglés intermedio / intermedio-avanzado / upper intermediate (B2) | alcanza |
| Inglés avanzado, fluido, bilingüe, C1 o C2 exigido | se excluye; en pasantías y trainee resta puntos |
| Inglés avanzado deseable, o aviso en inglés que acepta Argentina | resta puntos |
| Aviso entero en inglés sin aclarar que acepta Argentina | se excluye |
| Part time o freelance | resta puntos, no excluye |
| Sin tecnología de mi stack ni puesto objetivo | se descarta, salvo una búsqueda de entrada de IT (junior, trainee, base de talentos) que no pida stack ajeno |
| Solo título y zona (todavía sin el aviso completo) | descartan sólo las exclusiones explícitas; si no dice el nivel, resta puntos y se pide el aviso |
| Empresa de tu lista negra (`filtros.empresas_excluidas`; «Globex» también cubre «Globex S.A.») | se excluye |

### Avisos directos de empresas

La fuente `empresas` lee los avisos que cada empresa publica en **Greenhouse, Lever o Ashby** a través de sus APIs públicas oficiales (JSON, sin login). La lista vive en `busqueda.empresas` de `config.json`; para sumar una empresa alcanza con agregar su `nombre`, su `ats` (`greenhouse`, `lever` o `ashby`) y su `slug`, que es la última parte de la URL de su página de empleos (por ejemplo `jobs.lever.co/despegar` → `despegar`). Solo se guardan los avisos ubicados en Argentina, Buenos Aires o LATAM, o remotos sin país («anywhere», «worldwide»); el resto de las reglas las aplica el scoring como con cualquier portal.

### Fuentes y límites

| Fuente | Cómo se lee | En la nube |
|---|---|---|
| Get on Board | API pública oficial (JSON) | sí |
| Bumeran y Zonajobs | **API interna** que usa el propio sitio (`POST /api/avisos/searchV2`): no es pública ni está documentada, así que puede cambiar o cortarse sin aviso | sí |
| Computrabajo, Empleos IT, Talent.com | páginas HTML públicas (BeautifulSoup) | sí |
| Empresas | APIs públicas de Greenhouse, Lever y Ashby (21 empresas en `busqueda.empresas`) | sí |
| Alertas por mail | IMAP en **solo lectura** de una única etiqueta de Gmail; base sin lectores todavía ([`docs/alertas-mail.md`](docs/alertas-mail.md)) | **apagada** y nunca en la nube |
| LinkedIn | endpoints públicos para invitados | **desactivado**: la fuente sigue en el código, pero fuera de `fuentes_activas` y `fuentes_ci` |

**Frecuencia.** En la nube, una corrida por día a las 10:17 (GitHub puede demorarla unos minutos). Con el panel abierto, busca al iniciarlo (si la última búsqueda tiene 2 horas o más) y después cada 6 horas (`busqueda.intervalo_horas`). Con `notificaciones.modo` en `"local"`, `python -m radar resumen` (el que corre `resumen_diario.bat`) busca antes de mandar el resumen. n8n (10:30, opcional) no busca: prepara el CV y el speech de las mejores ofertas ya guardadas.

**Límites.** 1,2 s de pausa entre pedidos (`busqueda.pausa_entre_pedidos_seg`); una página por palabra clave (`paginas_por_palabra`) en Computrabajo y Talent.com; Get on Board busca cuatro términos fijos (hasta dos páginas cada uno) y tres páginas de cada una de sus cuatro categorías; Bumeran y Zonajobs buscan con catorce términos cortos fijos (desarrollo, datos, funcional y soporte) y Empleos IT con diecisiete palabras sueltas, porque las frases largas devuelven 0. El aviso completo se pide sólo para las ofertas que pasan el primer filtro, hasta 40 por búsqueda (primero las más recientes y los puestos objetivo; el resto, en la siguiente). Si un pedido falla, la fuente pasa al término siguiente (Computrabajo, en cambio, se corta hasta la próxima búsqueda, y LinkedIn al primer 429). Sólo ve lo que cada portal publica sin iniciar sesión. La IA corre sólo en tu PC, nunca en la nube: después de cada búsqueda local analiza hasta 12 ofertas de 50 puntos o más (`ia.analizar_automaticamente`), además de lo que le pidas en el panel y de la preparación diaria con tope.

---

## 💼 Decisiones de diseño y uso responsable

- **No postula solo.** Ninguna función envía una postulación. La herramienta ordena, puntúa y redacta borradores; la decisión y el envío son siempre humanos.
- **No inicia sesión en ningún portal.** Usa solo páginas y endpoints públicos; no usa ni arriesga cuentas personales. Para detectar el programa de selección baja la página pública del aviso; si el portal la niega o pide login, sigue sin ella.
- **Respeta pausas entre pedidos** (`busqueda.pausa_entre_pedidos_seg`, 1,2 s por defecto), y pide el detalle de una oferta solo si pasó el primer filtro. En la nube no vuelve a procesar lo que ya avisó.
- **Datos personales fuera del repo.** El CV, el teléfono, el mail, la formación, las postulaciones y las claves viven en archivos ignorados por git (`.env`, `perfil/cv.md`, `perfil/candidato.json`, …) o en GitHub Secrets; el código no tiene textos de nadie y `tests/test_candidato.py` lo vigila. El repo solo trae versiones de ejemplo (`*.example.md`) con datos ficticios, y el estado de la nube guarda únicamente hashes.
- **La IA no inventa.** El prompt le exige usar solo el CV; si algo no está ahí, no lo afirma. Adaptar el CV a un ATS sirve para pasar el primer filtro, no para aparentar: las palabras clave que no tenés quedan afuera, y el speech y las preguntas son para llegar a la entrevista sabiendo de qué se trata la empresa.
- **Respeta a los portales.** Solo lee páginas y APIs públicas, con pausas, para uso personal y a baja frecuencia (una corrida por día en la nube; con el panel abierto, una cada 6 horas). Cada portal tiene sus propios términos de uso: si lo usás, revisalos y ajustá las fuentes activas (`busqueda.fuentes_activas`) a lo que te permitan. LinkedIn queda fuera de la corrida en la nube.
- **Claves sin filtrarse.** Los errores de WhatsApp se traducen a mensajes propios porque la excepción de `requests` incluye la URL con la apikey, y en los logs de Actions quedaría expuesta para cualquiera que acceda al repo.

---

## 🖥️ Uso local

| Comando | Qué hace |
|---|---|
| `python -m radar panel` | abre el panel web |
| `python -m radar panel --demo` | abre el panel con ofertas ficticias (puerto 5051; sin búsqueda, IA, avisos ni configuración) |
| `python -m radar buscar` | una búsqueda |
| `python -m radar resumen` | busca y manda el resumen (`--forzar` para reenviar) |
| `python -m radar probar-mail` | mail de prueba |
| `python -m radar probar-whatsapp` | mensaje de prueba por WhatsApp |
| `python -m radar probar-alertas` | lee en solo lectura la etiqueta de alertas por mail y cuenta los mensajes por dominio |
| `python -m radar recalcular` | recalcula puntajes tras cambiar filtros |
| `python -m radar preparar` | CV adaptado y speech de las mejores ofertas nuevas (`--max N`; respeta el tope diario) |
| `python -m radar exportar-demo` | exporta el modo demo como sitio estático en `_site/` |
| `python -m pytest` · `ruff check .` | tests y lint |

**Resumen diario en Windows (modo local).** Con `notificaciones.modo` en `"local"`, podés crear una tarea del Programador de tareas que ejecute `resumen_diario.bat` todos los días a las 08:00 (con «Ejecutar la tarea lo antes posible si se perdió un inicio programado», corre cuando prendés la PC); el repo no la crea. Si el panel está abierto a esa hora, también lo envía él. Cada oferta se avisa una sola vez. Log: `%LOCALAPPDATA%\RadarEmpleo\resumen.log`.

### Avisos por mail

Panel → **Configuración → Correo**: Gmail con una [contraseña de aplicación](https://myaccount.google.com/apppasswords) (no tu contraseña normal), guardada solo en `.env`.

### Avisos por WhatsApp (opcional)

El resumen llega por mail; WhatsApp es un canal extra. Sin sus dos datos cargados se omite y el mail sale igual.

Usa [CallMeBot](https://www.callmebot.com/blog/free-api-whatsapp-messages/): gratis, uso personal, solo te manda mensajes a vos.

1. Activá CallMeBot desde tu WhatsApp siguiendo su guía; te devuelve una **apikey**.
2. Cargá `WHATSAPP_PHONE` (con código de país) y `CALLMEBOT_APIKEY` en `.env`, o desde **Configuración → WhatsApp**.
3. Probalo con `python -m radar probar-whatsapp`.

El mensaje trae la fecha, las 5 ofertas de mejor puntaje (puntaje, etiqueta, título, empresa, modalidad y link) y "+N más en tu mail". Si supera el largo máximo se parte en varios mensajes con una pausa entre envíos. Los canales se eligen en `notificaciones.canales`; si uno falla se registra y se sigue con el otro, y una oferta queda avisada si llegó por al menos uno.

> CallMeBot no publica el largo máximo ni los límites de envío, por eso `whatsapp_max_caracteres` (900) y `whatsapp_pausa_seg` (5) son configurables.

### Activar la IA (opcional)

1. Sacá una clave gratuita en [Google AI Studio](https://aistudio.google.com/apikey).
2. Pegala en **Configuración → Inteligencia artificial** (se guarda en tu `.env`).

### CV para el ATS y preparación de la entrevista

En cada oferta, **✨ Generar CV con IA** hace esto:

1. **Programa de selección.** Baja la página pública del aviso (sin iniciar sesión) y busca las marcas de Workday (`myworkdayjobs.com`), SAP SuccessFactors (`successfactors`, `jobs.sap.com`), HiringRoom (`hiringroom.com`), Greenhouse, Lever o Ashby en la URL, la descripción y el HTML. Si no hay ninguna marca, Gemini lee un extracto de la página. Si tampoco aparece un ATS conocido, el «programa» es el portal (Bumeran, Computrabajo, LinkedIn…). Si el portal no deja leer la página (LinkedIn suele responder 429 o pedir login), sigue con lo que ya estaba guardado.
2. **Pautas.** Al prompt le suma las pautas de ese programa, sacadas de su documentación pública (`radar/ats.py`, con las fuentes), más las generales de ATS: los términos exactos del aviso, sigla y nombre completo, títulos estándar, fechas en un solo formato, una columna y texto seleccionable. Workday, SAP SuccessFactors, HiringRoom y Computrabajo publican algo para candidatos. Para el resto no encontré nada específico y se usan solo las generales.
3. **Historial.** Le pasa a la IA tus postulaciones anteriores y cómo resultaron (postuladas sin respuesta y entrevistas, de tu base local; sin la empresa ni tus notas), solo para decidir qué destacar.
4. **Sin mentir.** La regla de no inventar y el control contra tu `cv.md` siguen igual: nada nuevo puede meter en el CV algo que tu CV no respalde.

En la página del CV, un panel que no se imprime muestra el programa y sus pautas. También muestra las **palabras clave del aviso**: las que ya están en el CV, las que tenés en tu `cv.md` pero quedaron afuera (podés sumarlas ahí mismo) y las que no tenés (esas no se ponen). Por último, dice si **conviene foto** y por qué. Para sumarla, guardá tu foto como `perfil/foto.jpg` (o `.png`), que git ignora: aparece un interruptor «Con foto».

**Preparación de la entrevista.** La carta con IA ahora también trae tu **speech de primeras impresiones** (45 a 60 segundos), **qué averiguar de la empresa** antes de ir y **3 preguntas para hacerle al entrevistador**. Se ven en la tarjeta «Preparación de la entrevista» de cada oferta. La plantilla sin IA no las genera.

### Automatizarlo con n8n (opcional)

El radar ya busca, filtra, puntúa y avisa solo. [n8n](https://n8n.io) suma el último paso: todos los días le pide al panel que prepare el CV y el speech de las mejores ofertas nuevas.

1. Encendelo en `config.json`: `ia.preparacion_automatica.habilitada: true`. `max_por_dia` (3 por defecto) es el tope diario: cada oferta gasta 2 o 3 pedidos a Gemini. Solo entran ofertas sin CV, con `puntaje_minimo` (70) o más, de los últimos `dias` (7).
2. Instalá [Node.js](https://nodejs.org) **24**: n8n 2.x pide Node 24, y su documentación da soporte hasta la 24.x, así que una versión más nueva puede no andar. Después corré `npm install -g n8n`. El npm de Node 24 avisa que no corrió los scripts de instalación de varios paquetes: es normal, n8n arranca igual porque trae armados los binarios que usa. Arrancalo con `n8n start` (en PowerShell con los scripts deshabilitados, que es lo normal en Windows, `n8n.cmd start`) y abrí http://localhost:5678.
3. Importá [`n8n/radar-preparar.json`](n8n/radar-preparar.json) (*Import from File*) y publicá el flujo. También se hace desde la terminal, sin abrir n8n: `n8n import:workflow --input=n8n/radar-preparar.json`, `n8n list:workflow` para ver su id y `n8n publish:workflow --id=<id>`. Corre todos los días a las 10:30, hora argentina.
4. Dejá el panel abierto (`iniciar_radar.bat`): el flujo llama a `POST http://127.0.0.1:5050/api/preparar`, que prepara en segundo plano.

Si la PC se prende después de las 10:30, n8n no recupera la corrida perdida: la hace el panel al arrancar, cuando termina la primera búsqueda. Corre una sola vez por día, la dispare quien la dispare. La hora se cambia con `ia.preparacion_automatica.hora` (`"10:30"` por defecto, la misma del flujo).

El flujo usa un nodo HTTP Request, no «Execute Command» (n8n 2.x lo trae bloqueado por seguridad y no hace falta habilitarlo). La API exige la cabecera `X-Radar-Cliente`, así ninguna página web que visites puede dispararla. Para probarlo sin n8n: `python -m radar preparar --max 1`.

Desde la v3, n8n da por deprecado su paquete de npm: la línea 2.x que instala `npm install -g n8n` solo recibe parches de seguridad, y n8n recomienda instalarlo con Docker. Para este flujo (un horario y un pedido HTTP) la 2.x alcanza.

---

## ☁️ Uso en la nube (GitHub Actions)

Para recibir los avisos **aunque tu PC esté apagada**, el workflow [`radar-diario.yml`](.github/workflows/radar-diario.yml) corre todos los días a las **10:17 (hora Argentina)** y también a mano desde *Actions → Radar diario → Run workflow*.

**Cómo activarlo**

1. En el repo: *Settings → Secrets and variables → Actions* y cargá `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `RADAR_DESTINATARIO`, `WHATSAPP_PHONE` y `CALLMEBOT_APIKEY` (WhatsApp es opcional). Si querés que el mensaje al recruiter del resumen lleve tu presentación, cargá también `RADAR_CANDIDATO_JSON` con el contenido de tu `perfil/candidato.json` en una sola línea, así GitHub lo tapa entero en los logs (sin él, el mensaje es genérico). La corrida en la nube no usa Gemini: el CV no está en el repo y sin él el análisis no tiene contra qué comparar, así que el resumen sale con el puntaje de las reglas.
2. En `config.json`, `notificaciones.modo` tiene que ser `"ci"`: así viene en el repo. Si lo pasaste a `"local"` para recibir los avisos desde tu PC, volvelo a `"ci"` y subí el cambio (sin la clave, el valor es `"local"`).
3. Corré el workflow a mano. Una segunda corrida no repite ofertas.

**`notificaciones.modo`** evita recibir avisos repetidos si usás las dos opciones: solo el entorno que coincide con el modo manda avisos. Con `"ci"`, la tarea de Windows y el panel no mandan el resumen (se puede forzar con `python -m radar resumen --forzar`); con `"local"`, GitHub Actions no manda nada.

**Cómo funciona**

- `python -m radar resumen --ci` corre sin panel ni navegador, y los avisos no incluyen links al panel local.
- Cada corrida de GitHub arranca vacía, así que las ofertas ya avisadas y los avisos completos ya leídos se recuerdan en `notificados.json`, en la rama huérfana `radar-state`. Guarda **solo hashes** (ni títulos, ni empresas, ni el estado de mis postulaciones) y olvida los de más de 45 días sin aparecer.
- Busca en `busqueda.fuentes_ci`, separada de `fuentes_activas`. **LinkedIn está desactivado ahí** porque suele bloquear IPs de servidores. Una fuente que falla se registra y se saltea, nunca corta la corrida, y el resumen dice cuáles fallaron. Si un canal de aviso falla, el workflow termina en rojo (GitHub suele avisarlo por mail, según tus notificaciones).

> ℹ️ **Repo público:** GitHub desactiva los workflows programados cuando el repo pasa 60 días sin actividad. Si pasa: *Actions → Radar diario* y botón **Enable workflow** (o un commit y una corrida manual con *Run workflow*). Las corridas en repos públicos no gastan los minutos del plan. GitHub puede demorar unos minutos los jobs programados.
>
> 🔐 **Los logs de Actions de un repo público los puede leer cualquiera.** Por eso las claves, el teléfono y los mails van solo en *Secrets*: GitHub reemplaza esos valores por `***` en los logs. Los errores de WhatsApp además se traducen a mensajes propios, porque la URL con la apikey codificada no coincidiría con el secreto y quedaría a la vista. Un fork no recibe tus secrets.

### Demo en línea (GitHub Pages)

El workflow [`demo-pages.yml`](.github/workflows/demo-pages.yml) exporta el modo demo como sitio estático (`python -m radar exportar-demo _site`) y lo publica en https://saos1739.github.io/radar/ con cada cambio en `radar/` y una vez por semana (para que las fechas relativas sigan frescas). No usa secrets ni la base real: sólo las ofertas ficticias de `radar/demo.py`, y un test falla si el sitio trae otra cosa.

- Los filtros `?perfil=` y `?estado=` son páginas pregeneradas (un script redirige si llegan como parámetros); `?tema=dark|light` lo resuelve el navegador como en el panel.
- Los formularios y los cambios de estado quedan deshabilitados con el aviso «demo de solo lectura»; los botones «Copiar» siguen andando.
- Para activarlo: *Settings → Pages → Source: GitHub Actions*. Para verla en tu PC: `python -m radar exportar-demo` y abrí `_site/index.html`.

### Gemini también desde Claude Code

Si tenés Google AI Pro, podés usarlo como segunda opinión mientras trabajás con Claude Code: [`docs/gemini-con-claude.md`](docs/gemini-con-claude.md) explica cómo (Antigravity CLI, `agy -p`) y en qué se diferencia de la clave de la API que usa el radar.

---

## 🔐 Variables de entorno

Se leen del entorno o de `.env` (copiá `.env.example`). En la nube, de GitHub Secrets.

| Variable | Para qué | Obligatoria |
|---|---|---|
| `GMAIL_USER` | cuenta Gmail que envía el resumen | para el mail |
| `GMAIL_APP_PASSWORD` | contraseña de aplicación de Google | para el mail |
| `RADAR_DESTINATARIO` | quién recibe el mail (si falta, `GMAIL_USER`) | no |
| `WHATSAPP_PHONE` | tu teléfono con código de país | opcional, para WhatsApp |
| `CALLMEBOT_APIKEY` | apikey de CallMeBot | opcional, para WhatsApp |
| `GEMINI_API_KEY` | análisis, cartas y CV adaptado con IA | no |
| `CANDIDATO_NOMBRE` | nombre que firma las cartas y encabeza el CV adaptado | no |
| `CANDIDATO_TELEFONO`, `CANDIDATO_EMAIL` | contacto de las cartas y del CV adaptado (si faltan, se toma de `perfil/cv.md`) | no |
| `CANDIDATO_PRETENSION` | pretensión salarial para la página «Respuestas» (si falta, propone consultar la banda) | no |
| `CANDIDATO_CV_PDF` | ruta de tu CV principal en PDF, para abrirlo y adjuntarlo desde «Hoy» | no |
| `CANDIDATO_CV_PDF_DATOS`, `CANDIDATO_CV_PDF_FUNCIONAL`, `CANDIDATO_CV_PDF_SOPORTE` | tus otros CV, uno por perfil (si falta, «Hoy» usa el principal y avisa) | no |
| `RADAR_CANDIDATO_JSON` | contenido de `perfil/candidato.json` para la nube, donde ese archivo no existe | no |
| `RADAR_PYTHON` | ruta de un `python.exe` para `buscar_ofertas.bat` y `resumen_diario.bat` (si falta, usan el entorno del lanzador o `python`) | no |
| `RADAR_DB` | ruta de la base SQLite (por defecto `%LOCALAPPDATA%\RadarEmpleo\radar.db`) | no |
| `RADAR_ESTADO` | ruta del `notificados.json` en la nube (la fija el workflow) | solo en CI |

---

## 🛠️ Estructura del código

```plaintext
radar/
├── .github/workflows/
│   ├── radar-diario.yml            # búsqueda y avisos diarios en la nube
│   ├── demo-pages.yml              # publica la demo estática en GitHub Pages
│   └── tests.yml                   # ruff + pytest en cada push y PR
├── radar/
│   ├── sources/                    # una clase por portal (heredan de base.py)
│   ├── notifiers/                  # canales de aviso con interfaz común
│   │   ├── base.py                 #   interfaz Notificador y Resultado
│   │   ├── email.py                #   Gmail SMTP
│   │   ├── whatsapp.py             #   canal + proveedor (CallMeBot)
│   │   └── formato.py              #   datos de cada oferta para los avisos
│   ├── scoring.py                  # filtro y puntaje por reglas (evaluate y las reglas comunes)
│   ├── reglas/                     # reglas de cada perfil (desarrollo, funcional, soporte) y de texto
│   ├── runner.py                   # orquesta las fuentes
│   ├── ai.py                       # análisis, cartas y CV adaptado con Gemini
│   ├── cv_adaptado.py              # formato del CV adaptado, control contra el cv.md, cobertura y encabezado
│   ├── ats.py                      # programa de selección del aviso (Workday, SuccessFactors, HiringRoom…) y sus pautas
│   ├── preparacion.py              # CV y speech automáticos de las mejores ofertas, con tope diario (n8n)
│   ├── cv_pdf.py                   # qué CV en PDF va a cada perfil y qué avisar si se movió (sin IA)
│   ├── hoy.py                      # la cola de «Hoy»: qué oferta toca, qué hiciste con la última y «Deshacer» (sin IA)
│   ├── respuestas.py               # respuestas para las preguntas de pre-filtro de los formularios
│   ├── estudio.py                  # qué estudiar: lo que más piden las ofertas y no está en el CV (sin IA)
│   ├── ci.py, estado_ci.py         # corrida diaria en la nube y su estado
│   ├── db.py, config.py, util.py   # SQLite, configuración, utilidades
│   ├── demo.py                     # modo demo: ofertas ficticias en una base aparte
│   ├── demo_estatica.py            # exporta el modo demo como sitio estático (demo en línea)
│   ├── web.py, templates/, static/ # panel Flask
├── scripts/
│   ├── gestor_postulaciones.py     # registro de postulaciones en Markdown
│   ├── iniciar_radar.ps1           # lo que hace el doble clic: prepara el entorno y abre el panel
│   └── crear_acceso_directo.ps1    # crea el acceso del escritorio (con radar.ico)
├── n8n/radar-preparar.json         # flujo de n8n para importar (preparación diaria)
├── docs/img/                       # capturas del modo demo
├── tests/                          # pytest, sin pedidos reales a internet
├── docs/specs/radar-v2.md          # especificación de la v2
├── docs/arquitectura.md            # cómo está armado por dentro
├── perfil/cv.example.md            # plantilla del CV (el real es perfil/cv.md, ignorado)
├── perfil/candidato.example.json   # plantilla de tus datos para respuestas e IA (el real, candidato.json, ignorado)
├── perfil/respuestas.example.md    # plantilla de tus textos para formularios (el real, respuestas.md, ignorado)
├── config.json                     # palabras clave, filtros, perfil, IA y notificaciones
├── .env.example                    # variables de entorno, sin valores
├── requirements.txt, requirements-dev.txt, ruff.toml
└── *.bat                           # accesos directos para Windows
```

El recorrido de una búsqueda, las fuentes, el puntaje, la IA, los avisos y la automatización están explicados en
[docs/arquitectura.md](docs/arquitectura.md), junto con la verificación de cada uso de Flask, requests,
BeautifulSoup y la API de Gemini contra su documentación actual.

---

## ✅ Tests y calidad

```powershell
pip install -r requirements-dev.txt
ruff check .
python -m pytest
```

Los tests cubren las reglas del scoring (con avisos de ejemplo), el formato y la partición de los mensajes, los notifiers con SMTP y HTTP simulados, el estado entre corridas y los workflows. **Ningún test hace pedidos a internet**: la suite bloquea los sockets, así que un test que olvide el mock falla en lugar de pegarle a un portal. `tests.yml` corre `ruff` y `pytest` en cada push y pull request.

---

## 🧩 Stack y lo que aprendí

**Stack:** Python 3.12 · Flask + Jinja2 · SQLite · requests + BeautifulSoup · API REST de Gemini · Gmail SMTP · CallMeBot · GitHub Actions · pytest + ruff.

- **Reglas como datos, con tests.** Mover el stack y los puestos a `config.json` y escribir un test por regla hizo que ajustar los filtros sea seguro y que un cambio de perfil no toque código.
- **Separar canal de proveedor.** El formato y la partición de mensajes no dependen de CallMeBot, así que cambiarlo por Twilio o la Meta Cloud API es sumar una clase.
- **Procesos sin memoria.** Una corrida de Actions arranca vacía, así que el estado "qué ya avisé y qué ya leí" viaja en una rama aparte, solo con hashes, con vencimiento y sin repetir avisos.
- **Los errores también filtran secretos.** La URL con la apikey aparece en las excepciones de `requests`; la solución fue traducirlas y cubrirlo con un test.
- **Tolerar fallos parciales.** Una fuente o un canal caído no cortan la corrida: se informa y se sigue, y solo se marca como avisado lo que de verdad llegó.

---

## 👤 Autor

**Santiago Rojas** · [LinkedIn](https://www.linkedin.com/in/rojasantiagoa) · [GitHub](https://github.com/saos1739)

## 📄 Licencia

[MIT](LICENSE): podés usarlo, copiarlo y modificarlo. Las empresas y avisos del modo demo son ficticios; cualquier parecido con una empresa real es casualidad.
