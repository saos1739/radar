# Changelog

## Sin publicar

### Agregado
- **«Hoy» muestra una oferta por vez** (Fase 25): por qué te sirve, qué mirar antes y tres pasos (leer el aviso, postularte
  con tu CV, decir qué hiciste). Con «Ya me postulé», «No me interesa» o «Más tarde» aparece la siguiente, y «Deshacer»
  devuelve la última. Ya no hay un tope de diez. Cargar un aviso, los números, qué estudiar y el filtro por perfil quedan
  plegados abajo, y la carta, el CV para el aviso y la entrevista siguen en la página de cada oferta. El panel se abre ahí.
- **Tu CV a mano, uno por perfil** (Fase 25): el panel abre el PDF que va a cada oferta y copia su ubicación, para pegarla
  cuando el portal pide el archivo. El principal (`CANDIDATO_CV_PDF`) va a desarrollo y cloud; para datos, funcional y
  soporte puede haber otro (`CANDIDATO_CV_PDF_DATOS`, `_FUNCIONAL` y `_SOPORTE`) y, si falta, va el principal y avisa. Al
  postularte queda anotado cuál mandaste, con la versión del PDF. Si moviste o renombraste un archivo, lo dice y nombra la
  línea del `.env` para corregir, que vale sin reiniciar el panel.
- **Avisos cerrados**: al final de cada búsqueda en la PC, el radar le pregunta al portal por las ofertas que no volvieron
  a aparecer (hasta 30, una vez por día cada una). Las que cerraron llevan la marca «cerrada» y salen de «Hoy», de la
  preparación automática y del mail; no se borran y, si reaparecen, la marca se saca sola. También cuentan las que dicen
  «posición cubierta» en el título. A LinkedIn no se le pregunta, y si un portal frena los pedidos no se marca nada.
- **Modelo de respaldo de Gemini** (`ia.modelo_respaldo`): si el principal está saturado o no responde, contesta uno más
  liviano. El análisis, la carta y el CV dicen con qué modelo se hicieron, y el CV pasa por el mismo control contra tu
  `cv.md`. Por el límite de uso o la clave no se cambia de modelo.
- **Acceso directo «Postularme»** (Windows): `crear_acceso_directo.ps1 --postularme` lo crea en el escritorio. Abre el
  panel en «Hoy» sin consola; lo prende si está apagado y, si corre código viejo, reinicia sólo ese proceso (el panel dice
  en `/api/version` con qué código arrancó). Explica en un mensaje qué pasó si falta la carpeta o el puerto está ocupado.
  Un segundo panel en el mismo puerto ahora se cierra solo: en Windows podían quedar dos a la vez.
- **«Sin leer completo» en el mail** (Fase 23): la marca aparece en las ofertas que quedaron fuera del tope de avisos
  completos de esa búsqueda. Su puntaje sale sólo del título y la zona, así que conviene leerlas antes de postularse.
- **Banco de respuestas** (Fase 23): la página «Respuestas» suma tus propios textos («contanos de vos», remuneración
  pretendida, inglés), que escribís en `perfil/respuestas.md`. Ese archivo no se versiona; `perfil/respuestas.example.md`
  es una plantilla ficticia, y un test controla que tus textos no aparezcan en ningún archivo versionado. Los avisos de
  Bumeran y ZonaJobs cuyo formulario hace preguntas llevan la marca «trae preguntas».
- **Qué estudiar** (Fase 23): la vista «Hoy» muestra los temas que más piden las ofertas analizadas y no están en tu CV
  («Docker: falta en 9 de 20 ofertas»). Sin IA: cuenta una vez por oferta, agrupa las variantes («Office 365» y
  «Microsoft 365») y respeta el perfil elegido. No cuenta las filtradas ni las que descartaste, y lo que pide una sola
  oferta no aparece.
- **Seguimiento en dos tiempos** (Fase 23): a los 7 días de postularte y 7 días después de haber escrito, la vista «Hoy»
  y la oferta muestran un mensaje para copiar y el botón «Ya escribí», que la saca de la lista. El segundo mensaje
  recuerda el primero en lugar de repetirlo y, después de ese, la postulación no se recuerda más. Cambiar el estado
  reinicia la cuenta.
- **Republicados** (Fase 23): si el mismo portal publica un aviso de nuevo dentro de los 90 días, con otro id y otra
  fecha, la oferta muestra «republicado» en el panel y en el mail (al pasar el mouse, las dos fechas) y la frescura se
  cuenta desde la primera publicación: uno de 35 días ya no sube como si fuera nuevo. En otra ciudad sigue siendo otra
  oferta. Las guardadas se marcan solas la primera vez que se abre el panel o corre una búsqueda.
- **Cargar un aviso a mano** (Fase 22): el formulario «Registrar postulación» de la vista Hoy pasa a «Cargar un aviso»,
  para lo que viste en LinkedIn, un referido o la web de una empresa: link, puesto, empresa, ubicación, modalidad,
  dónde lo viste y el texto del aviso. Se guarda en «Me interesa» o directamente en «Postulé», pasa por el mismo
  puntaje que los demás y, si el filtro lo descartaría, se ve igual con el motivo arriba de la oferta. Con la IA
  configurada se analiza al guardar. Usa sólo lo que pegás: no baja la página del aviso, tampoco al armar el CV. Si
  ya estaba guardado (el mismo link, el link de otro portal o el mismo puesto en la misma empresa y ciudad), te
  lleva a esa oferta.
- **InvGate** entre las empresas (Greenhouse) (Fase 22).
- **Seguimiento de postulaciones** (Fase 21):
  - Estado **«Rechazada»** (te respondieron que no; «Descartada» sigue siendo tu decisión), con su pestaña. Cuenta en la
    efectividad por portal y perfil (columna «Rechazos» en la vista Hoy) y en el historial que usa la IA, y deja de
    pedir seguimiento. Llegar a entrevista queda registrado aunque después te rechacen.
  - **Qué CV mandaste:** al marcar «Postulé» se anota si fue el CV adaptado a ese aviso o tu `cv.md` base, con una
    huella corta de la versión (cambia si regenerás el adaptado o editás el CV). Se corrige en la tarjeta «CV que
    mandaste», también con «Otro» y su nombre (por ejemplo, un PDF).
  - **Lista negra de empresas** (`filtros.empresas_excluidas`): sus ofertas se descartan con el motivo a la vista.
    «Globex» también descarta «Globex S.A.»; una empresa sin nombre («Confidencial») nunca coincide. Se carga con el
    botón «No quiero esta empresa» de cada oferta o en Configuración. Lo que ya postulaste (o registraste a mano) nunca
    lo oculta el filtro: queda a la vista con el motivo. `config.json` se versiona: en un repo público, la lista se ve.
- **Alertas por mail, solo la base** (Fase 21): la fuente `alertas_mail` lee por IMAP, en solo lectura (EXAMINE y
  `BODY.PEEK[]`), una única etiqueta de Gmail (`alertas_mail.etiqueta`, por defecto `Radar/Alertas`), con la misma
  cuenta del resumen. Apagada por defecto, nunca corre en la nube y el registro sólo guarda cantidades. Todavía no hay
  lectores por portal: el formato se escribe con ejemplos reales (`docs/alertas-mail.md` dice cuáles hacen falta).
  `python -m radar probar-alertas` cuenta los mails de la etiqueta por dominio, sin asuntos ni textos.

### Cambiado
- **«Para postular hoy» muestra avisos de hasta 21 días** (`objetivo.dias_maximos`). Antes el límite era de 3 y dejaba
  afuera casi todo: en la base real, la mitad de las ofertas buenas llega con 13 días o más de publicada. Las más viejas
  no van en «Hoy» aunque tengan buen puntaje; siguen en «Ofertas».
- **«Hoy» muestra primero desarrollo, datos y funcional** y después soporte, que es el plan B, aunque tenga mejor puntaje.
  Los puntajes no cambian.
- **La cola de avisos completos avanza en la nube** (Fase 23): cada corrida arrancaba sin memoria y volvía a pedir los
  mismos avisos (20 de 108 el 22/12). Ahora `notificados.json` recuerda también el hash de cada aviso leído, sin títulos
  ni links, y la corrida siguiente pide los que faltan. El tope en la nube pasa de 20 a 40 (entran unos 14 por día, con
  picos de 39). Primero van los de mejor puntaje por título y zona y, a igual puntaje, los más
  nuevos. Un aviso leído y descartado no llega al otro día sólo por su título; si sirve y falla el mail, se reintenta.
  Si Computrabajo, Talent.com o Empleos IT responden 403 o 429, no se les pide más en esa búsqueda.
- **Análisis con IA** (Fase 22): con el perfil funcional encendido, Analista Funcional Jr se evalúa como cuarto puesto
  objetivo (el prompt seguía diciendo «3 puestos»).
- **`scoring.py` separado por perfil** (Fase 21): las reglas de desarrollo, funcional y soporte, y las de texto que
  comparten, pasan a `radar/reglas/`; `evaluate` elige el perfil una vez y llama a las mismas piezas de cada uno. Sin
  cambios de comportamiento: las 1.264 ofertas de la base dan el mismo resultado con los perfiles opcionales
  encendidos y apagados, así que `VERSION_REGLAS` no cambia y nada se recalcula.
- **Datos personales fuera del código** (Fase 21): tu zona, formación, enlaces y los textos de la carta y el mensaje
  sin IA (y lo que la IA destaca en cada perfil) pasan de `config.json` y del código a `perfil/candidato.json`, que no
  se versiona; `perfil/candidato.example.json` y `perfil/cv.example.md` son ficticios. Sin el archivo el radar funciona
  con textos genéricos; en la nube, el secret opcional `RADAR_CANDIDATO_JSON` lo reemplaza. Un test vigila que esos
  datos no vuelvan a un archivo versionado, y los tests ya no leen tu `cv.md`.

### Corregido
- **La barra de arriba tapaba lo que se abría con un link**: el botón de la carta quedaba debajo. En ventanas angostas,
  además, ya no queda fija, y las tablas de efectividad no se pisan (Fase 25).
- **Un aviso repetido se ve una sola vez** en «Hoy», en «Ofertas» y en el mail, aunque se haya guardado antes de que
  existiera el control o cambie un poco el título o el nombre de la empresa. Queda a la vista la que ya marcaste o, si no,
  la abierta más nueva; su página enlaza las otras. No se borra ninguna, y el mismo puesto en otra ciudad sigue aparte.
- **Los años de experiencia en letras se leen como cifras**: «tres (3) años», «3 (tres) años», «cinco años» o «five
  years» cuentan igual que «3 años». Si una oración da el total y una parte («3 años en soporte, con al menos 1 en nivel
  3»), vale el total.
- **Bumeran y ZonaJobs traen los cuatro perfiles:** sólo se buscaban términos de desarrollo, así que casi no llegaban
  avisos de datos, funcional, QA, Salesforce ni soporte. Se suman siete consultas y salen tres que el portal responde
  vacías («pasante sistemas», «node» y «javascript»).
- **Empleos IT encuentra avisos:** buscaba con frases («analista de datos junior») y su buscador casi no devolvía nada.
  Ahora busca 17 palabras sueltas en lugar de 32 frases: trae más avisos con la mitad de los pedidos.
- **Títulos buenos que se descartaban:** «Técnico soporte» (sin «de») ya cuenta como soporte técnico; un título que acepta
  los dos niveles («Junior / Semi Senior», «Jr/SSR») se conserva, aunque el aviso lo repita; y «Globex selecciona
  Desarrollador» ya no se toma por un puesto de selección de personal. Las ofertas guardadas se recalculan solas.
- **Cola de avisos completos:** el tope en la PC pasa de 20 a 40 por búsqueda, porque la cola crecía más rápido de lo que
  se leía. En la nube, una oferta ya avisada que salía en dos búsquedas gastaba un lugar del tope: ya no.
- **Log sin links ni títulos** (Fase 23): cuando fallaba un aviso, el registro (que en la nube queda en GitHub) podía
  mostrar su link o su título. Ahora queda sólo el motivo del error.
- **Seguimiento en «Hoy»** (Fase 23): si te dijeron que no, el texto manda a «Rechazada» y ya no a «Descartada», que es
  tu decisión y no cuenta en la efectividad.
- **Una oferta descartada ya no tapa a una que pasa el filtro** (Fase 23): el mismo puesto en la misma empresa,
  presencial en Córdoba por un portal y en CABA por otro, se guardaba sólo como un link de la descartada. Ahora la de
  CABA se guarda aparte y se ve; las que habían quedado tapadas aparecen solas si siguen publicadas. Lo que descartaste
  vos sigue tapando sus repeticiones.
- **Avisos confidenciales en la nube** (Fase 22): un aviso nuevo de «Confidencial» con el mismo título que uno
  avisado antes del 22/12 se tomaba como ya avisado y no llegaba. Ahora se reconoce por el identificador del portal;
  alguna confidencial ya avisada puede llegar una vez más. «Empresa líder del sector» y parecidas tampoco unen dos
  avisos distintos: la huella, los avisos y las cartas sin IA usan una sola lista de empresas sin nombre.
- **Embudo** (Fase 22): una oferta que volvés a «Nueva» o «Me interesa» deja de contar como postulación (y como
  entrevista) en el embudo, la meta, la efectividad y el historial. «Rechazada» y «Descartada» siguen contando.
- **Volver a «Nueva» por error** (revisión de la Fase 22): en una oferta en la que te postulaste, «Nueva» y «Me
  interesa» (también el botón rápido del listado) ahora dicen qué se borra (la fecha de postulación, la de entrevista y
  el registro del CV enviado) y piden confirmarlo.
- **Un aviso cargado a mano se duplicaba** (revisión de la Fase 22): si la búsqueda encontraba después el mismo aviso
  en un portal, entraba como oferta nueva. Ahora se suma como link de la que ya tenías, con las mismas reglas que entre
  portales (en el mismo portal, sólo en la misma ciudad). Las ya cargadas se reconocen desde que abrís el panel.
- **Duplicados** (Fase 21): una búsqueda republicada en el mismo portal y la misma ciudad ya no entra como oferta
  nueva: suma su link a la guardada. «Jr» y «Junior», «Globex S.A.» y «Globex», o «Viajes.com» y «Viajes» cuentan como
  lo mismo, y el «Ref.» de una consultora identifica la búsqueda aunque el título cambie. Un mismo título en otra
  ciudad, o de una empresa sin nombre, queda aparte. Lo que la nube ya avisó con la huella anterior no se reenvía.
- **Filtro y Talent.com** (Fase 20):
  - **Talent.com baja el aviso completo.** Antes guardaba el fragmento de la tarjeta (unos 212 caracteres que terminan
    en «Mostrar más») y nunca pedía el aviso. Ahora el fragmento no cuenta para el filtro: deciden el título y la zona y,
    si pasan, se baja el aviso. Si no se consigue (vencido, error), la oferta queda «descripción incompleta» y no se
    descarta por lo que falta. Cada búsqueda completa hasta 20 ofertas ya guardadas con el fragmento, también
    descartadas, si su título y su zona pasan. «Soporte remoto» ya no se toma por trabajo remoto.
  - **Frases excluyentes:** se sacan «dirección CABA en el DNI» e «ingeniería electrónica» (falso positivo).
  - **IA sin CV:** un análisis hecho sin `perfil/cv.md` se guarda, pero su puntaje no reemplaza al de las reglas.
  - **Gemini apagado en la nube:** la corrida diaria de Actions ya no analiza con IA ni recibe `GEMINI_API_KEY` (el CV
    no se carga como secret).
  - **Solo título y zona:** sin el aviso descartan sólo las exclusiones explícitas (seniority, puesto no IT, tecnología
    ajena en el título, zona); si falta el nivel resta 15 en vez de descartar, y se pide el aviso.
  - **Excluyente o deseable** según la oración y el título de la sección (sin aclaración, requisito); **años** con el
    mínimo de un rango, «5+ years» y «al menos 2»; **inglés** exigido descarta salvo en pasantías y trainee (resta),
    deseable o aviso en inglés que acepta Argentina resta; **modalidad** leída del aviso completo («100% remoto» gana a
    la ciudad; «no es remoto», «un día remoto» o «2 veces por semana» no).
  - **Portfolio:** una búsqueda de entrada de IT sin stack (junior, trainee, base de talentos) ya no se descarta; un
    título con más tecnologías ajenas que propias y la «experiencia comprobable» sin señal de entrada sí. «AI
    Engineer», «Analista de Calidad» y «Soporte de aplicaciones» cuentan como IT; ServiceNow, D365, MuleSoft,
    OutSystems, Pega y Appian como stack ajeno.
  - **El aviso completo se pide en todas las fuentes que lo necesitan:** una sola cola por búsqueda (nuevas y
    guardadas), hasta 20 avisos, primero los más recientes y los de tus puestos objetivo; una oferta repetida se pide
    una vez y un bloqueo del portal no la marca incompleta.
  - `VERSION_REGLAS` pasa a 2026-12-22.3: la base se recalcula sola al abrir el panel o al buscar.
- **Revisión de código de las Fases 14 a 18** (Fase 19):
  - **Perfil funcional:** «Analista de Sistemas» con React, .NET o servidores en la descripción vuelve al camino de desarrollo (antes quedaba como funcional, sin stack y sin sus exclusiones); un título que nombra soporte técnico va a soporte en vez de descartarse; los funcionales respetan las exclusiones por descripción (DNI de CABA, mesa de ayuda); los rubros (seguros, créditos, compras) descartan sólo si el título no dice que es de sistemas, y administrativo, atención al cliente y customer service descartan siempre; se reconocen S4HANA, JDE, D365, «Consultor/a Funcional», callcenter y RR.HH.
  - **Salesforce:** un puesto comercial Jr que usa Salesforce como CRM ya no entra como desarrollo.
  - **Cobertura del CV:** lo que ya tenés con otras palabras («bases de datos», «metodologías ágiles») no aparece como faltante y SQL no se cuenta dos veces.
  - **Recálculo automático:** si cambian las reglas o el `config.json`, las ofertas guardadas se recalculan solas al abrir el panel o al buscar, sin llenar el resumen con ofertas viejas.
  - **Demo estática:** `exportar-demo` ya no borra una carpeta que no sea una exportación anterior (con `docs` o `.` se niega), no reinicia la base de un `panel --demo` abierto y la redirección por parámetros sólo actúa en los listados.
  - **Gemini:** el aviso dice por qué no terminó la respuesta (cortada por largo, frenada por seguridad, pedido bloqueado) y el modelo se elige entre todos los de la clave, no sólo los primeros 50.
  - **Get on Board:** entran los remotos que aceptan Argentina (por país, por la región Sudamérica o sin restricción), que antes quedaban todos afuera; una categoría que no responde queda en el registro.

### Agregado
- **README en inglés y documentación técnica al día** (Fase 18): `README.en.md` traduce el README completo (con link cruzado desde cada idioma y un test que vigila que no se desfasen); `docs/arquitectura.md` suma diagramas del recorrido de una búsqueda, cómo se suma una fuente, el scoring y sus perfiles, los notifiers (canal y proveedor), la corrida en la nube con la rama `radar-state` y la demo en línea, y una nueva verificación con Context7 (20/12/2026); los métodos públicos que no tenían docstring ahora lo tienen.
- **Perfil «Funcional»** (Fase 14, opcional con `perfil.funcional.habilitado`): Analista Funcional Jr / Trainee, Analista de Sistemas Jr y Business Analyst Jr se evalúan con reglas propias. Suman sólo las habilidades del CV que sirven en el puesto (SQL, prototipos en Figma, Scrum/Kanban, APIs REST y Postman, Salesforce); se descartan los funcionales de ERP y los analistas de otros rubros; la zona, el inglés, la experiencia y el seniority siguen las reglas de desarrollo. Tienen pestaña, etiqueta y lugar en el resumen diario (después de desarrollo y datos, antes de soporte), enfoque propio en la IA y en las plantillas sin IA (sin inventar experiencia como funcional) y ejemplos en la demo. Apagado, todo funciona como antes.
- **Demo en línea** (Fase 17): `python -m radar exportar-demo` exporta el modo demo como sitio estático y el workflow `demo-pages.yml` lo publica en GitHub Pages (https://saos1739.github.io/radar/). Filtros por perfil y estado como páginas pregeneradas, formularios de solo lectura, banner «Demo con datos ficticios» y un test con datos centinela que falla si el sitio trae algo que no sale de `radar/demo.py`. La página «Respuestas» de la demo usa una candidata ficticia en vez de `candidato.*` del `config.json`.
- **WhatsApp desde la nube** (Fase 16): `notificaciones.canales` pasa a `["email", "whatsapp"]`; el workflow diario ya le pasaba `WHATSAPP_PHONE` y `CALLMEBOT_APIKEY` al job y un test vigila las dos cosas. Si faltan los secrets, el canal se loguea como fallido y el mail sale igual.
- **Más cobertura** (Fase 15): Get on Board consulta también las categorías Data Science / Analytics, SysAdmin / DevOps / QA y Technical Support (`busqueda.getonbrd_categorias`), y la fuente `empresas` suma nueve empresas verificadas con su API pública el 20/12/2026 (redbee, Emi Labs, Mutt Data, RYZ Labs, Fintual, Sezzle, Nimble Gravity, Greenhouse y Silver.dev).
- **Búsquedas de Salesforce Jr** (desarrollador y admin) en `busqueda.palabras_clave`; «salesforce» cuenta como palabra técnica en el título.
- **La preparación automática se pone al día:** si la PC se prendió después de las 10:30, n8n no recupera la corrida perdida; ahora la hace el panel al arrancar, cuando termina la primera búsqueda. Corre una sola vez por día entre los dos y la hora se cambia con `ia.preparacion_automatica.hora`.
- **Documentación técnica** (Fase 7): `docs/arquitectura.md` explica cómo está armado el radar (disparadores, recorrido de una búsqueda, fuentes, puntaje, IA, avisos, panel, automatización y datos) y registra la verificación con Context7 de cada uso de Flask, requests, BeautifulSoup y la API de Gemini: todo coincide con la documentación actual. Las funciones y clases públicas que no tenían docstring ahora lo tienen.
- **Más postulaciones** (Fase 13), en la vista «Hoy»:
  - **Meta diaria** de postulaciones (`objetivo.postulaciones_por_dia` en `config.json`, 5 por defecto; 0 la apaga) con lo hecho hoy, en los últimos 7 días y la racha de días seguidos. Cada oferta guarda la fecha de su primera postulación (`jobs.postulada_at`, con migración automática).
  - **Mensaje de seguimiento** listo para copiar en las postulaciones sin novedades hace 7 días o más, también en la página de la oferta. Sin IA: sólo el puesto, la empresa y tu nombre.
  - **Registrar postulaciones hechas fuera del radar** (LinkedIn Easy Apply, un referido, la web de una empresa): cuentan para la meta, el embudo y el seguimiento. Si el link ya estaba guardado, se marca esa oferta.
  - **Efectividad por portal y por perfil:** postulaciones, entrevistas y tasa. El embudo cuenta como postulación toda oferta con fecha de postulación, también si después quedó descartada.
- **Página «Respuestas»** para las preguntas de pre-filtro de los formularios (zona, disponibilidad, modalidad, jornada, inglés, formación, experiencia y pretensión), armadas con `candidato.*` del `config.json`. La pretensión sale de `CANDIDATO_PRETENSION` (`.env`), nunca del repo.
- **Gemini junto a Claude Code:** `docs/gemini-con-claude.md` y la skill `.claude/skills/consultar-gemini/` (Antigravity CLI, que reemplazó a Gemini CLI para las cuentas de Google AI Pro).
- **CV para el ATS y preparación de la entrevista** (Fase 12): al generar el CV, el radar detecta con qué programa se publicó el aviso. Para eso baja la página pública sin login y busca las marcas de Workday, SAP SuccessFactors, HiringRoom, Greenhouse, Lever y Ashby; si no las encuentra, le pregunta a Gemini, y si tampoco aparece un ATS, el programa es el portal. Al prompt le suma las pautas de ese programa, sacadas de su documentación pública, y las generales de ATS.
  - La página del CV muestra el programa y sus fuentes, qué palabras clave del aviso cubre el CV (las que quedaron afuera y las que no tenés, que no se ponen) y si conviene foto, con un interruptor si guardás `perfil/foto.jpg` (ignorada por git).
  - La IA recibe tu historial de postulaciones como contexto (sin la empresa ni tus notas).
  - La carta con IA trae además el speech de 45 a 60 segundos, qué averiguar de la empresa y 3 preguntas para el entrevistador (columna `jobs.entrevista`).
  - Las reglas de no inventar y el control contra tu `cv.md` siguen igual.
- **Preparación automática con n8n:** `n8n/radar-preparar.json` le pide al panel todos los días, con un nodo HTTP Request a `POST /api/preparar` que exige la cabecera `X-Radar-Cliente`, que prepare el CV y el speech de las mejores ofertas nuevas. Tiene tope diario y está apagada por defecto (`ia.preparacion_automatica` en `config.json`). A mano: `python -m radar preparar [--max N]`.
- **CV adaptado a cada aviso** (Fase 11, con IA): en cada oferta, «✨ Generar CV con IA» arma con Gemini un CV de una página orientado al puesto a partir de `perfil/cv.md`. Elige y ordena lo que mostrar y reescribe título, resumen y viñetas con el vocabulario del aviso, sin agregar nada que el CV no diga. Sale en inglés si el aviso lo está. La página es editable y se guarda como PDF con Ctrl+P. Un control sin IA avisa si aparece una tecnología o años de experiencia que tu `cv.md` no respalda, y tus datos de contacto los pone el panel, nunca la IA. Lo que el aviso pide y no tenés se muestra aparte y no se imprime. La demo trae un CV de ejemplo.
- **Perfil «Soporte»** (plan B al desarrollo, opcional con `perfil.soporte.habilitado`): soporte técnico, mesa de ayuda y técnico de PC se evalúan con reglas propias en vez de descartarse. Puntúan por hardware y Windows, se descartan los que no son de IT, de otro rubro o de nivel 2 o más, y tienen su pestaña, su etiqueta y su lugar (al final) en el resumen diario. Las búsquedas extra se suman solas, la IA los presenta con experiencia informal y la demo trae ejemplos. Apagado, todo funciona como antes.
- **Modo oscuro** (parte de la Fase 6; el resto del rediseño se descartó: el panel es de uso personal y alcanza con que sea funcional). Sigue la configuración del sistema y el botón 🌙 / ☀️ de la barra lo cambia y recuerda la elección; `?tema=dark` o `?tema=light` en la URL lo fija. Todos los colores del panel pasaron a variables CSS y un test vigila que el tema oscuro las redefina.

## v2.1.0 (2026-12-12)

### Agregado
- **Modo demo:** `python -m radar panel --demo` abre el panel con 23 ofertas ficticias (empresas inventadas, links a `example.com`, todos los estados, etiquetas y perfiles) en una base descartable y en el puerto 5051. No lee el CV ni el `.env`, no busca, no usa la IA, no manda avisos y oculta la configuración. Sirve para probar el proyecto sin cuentas y para sacar capturas (`docs/img/`).
- **Encender con doble clic en Windows:** `iniciar_radar.bat` crea el entorno la primera vez (en `%LOCALAPPDATA%\RadarEmpleo\venv`, fuera de la carpeta sincronizada), reinstala las dependencias si cambia `requirements.txt` y, si el panel ya estaba abierto, solo abre el navegador. `scripts/crear_acceso_directo.ps1` crea el acceso «Radar de Empleo» en el escritorio (con ícono propio); `--demo` crea el del modo demo.
- `LICENSE` (MIT).
- **División Desarrollo / Datos en el panel:** cada oferta se guarda con su perfil (columna `jobs.perfil`; las ofertas ya guardadas se clasifican solas la primera vez que arranca la nueva versión). **Ofertas** y **Hoy** tienen un selector `Todas | Desarrollo | Datos` con la cantidad de cada una; se conserva al cambiar de pestaña o de filtro (`?perfil=`). En la vista «Todas» cada oferta lleva su etiqueta. El mail y WhatsApp siguen con la lista única.
- **Perfil de datos:** `scoring.perfil_de_oferta` decide si un aviso es de Analista de Datos / BI (manda el título; sin pistas, el stack del aviso). En esas ofertas la IA recibe un enfoque de Analista de Datos Jr (Pandas, BI, proyecto de Fórmula 1, TPI de calidad de datos, Innova Lab) y la carta y el mensaje al recruiter sin IA cuentan esos proyectos, sin nombrar herramientas que el CV no tiene. El mensaje corto ya no corta el link de GitHub cuando el título o la empresa son largos.
- **Fase 8, efectividad (más entrevistas):**
  - **Vista «Hoy»** en el panel: ofertas frescas con buen puntaje para postular hoy, postulaciones sin novedades hace 7 días o más (para hacer seguimiento) y el embudo (postulaciones, entrevistas, tasa).
  - **Kit de postulación en el mail:** cada oferta trae antigüedad («publicada hoy»), qué destacar, qué te falta en el CV (con IA), un mensaje listo para el recruiter y un link a la búsqueda de recruiters de la empresa en LinkedIn (solo un link: la herramienta no inicia sesión ni escribe a nadie). El análisis con IA ahora también redacta ese mensaje.
  - **Frescura en el puntaje:** +8 si se publicó hoy o ayer, +4 hasta 3 días, −10 desde los 30 días.
  - **Etiqueta «revisá el nivel»** para avisos de tu stack que no dicen el nivel (antes se descartaban todos), con −15.
- **Fuente `empresas`:** avisos publicados directamente por empresas en Greenhouse, Lever y Ashby (APIs públicas oficiales). La lista de empresas se configura en `busqueda.empresas`; arranca con 11 empresas con avisos en Argentina o LATAM.

### Corregido
- **Textos sin IA desactualizados:** la carta y el mensaje al recruiter decían «estudiante avanzado» y «estoy cursando» Google Cloud; ahora dicen «Egresé…», suman Innova Lab y el Google Cloud Engineering Certificate completo. La regla de la IA aclara que Innova Lab es un programa de práctica, no un empleo.
- **El filtro descartaba avisos buenos** (auditado contra 556 ofertas reales: de 10 a 31 visibles): un título con tu stack y otro ajeno («React y/o Angular», «Java / React») ya no se excluye, se conserva con penalización; «Engineer I» cuenta como nivel de entrada; «1 año de experiencia» (en singular) ahora se detecta.
- **El filtro dejaba pasar avisos que no eran del perfil:** «intern» coincidía con «internos», «internacional» o «internet» y contaba como señal de junior; «inicial» en una descripción («capacitación inicial») también. «Management trainee», «business development» y «franquicias» se tratan como no técnicos.
- Una frase de bienvenida («valoramos proyectos personales») ya no tapa un requisito explícito de 3 años o más.
- Un aviso abierto en varios países que incluye Argentina ("Argentina / Perú") ya no se excluye como "fuera de Argentina".

### Cambiado
- `buscar_ofertas.bat` y `resumen_diario.bat` ya no traen una ruta de Python escrita a mano: usan `RADAR_PYTHON` (opcional), el entorno que arma `iniciar_radar.bat` o `python`. Si la tarea programada de Windows usaba un Python con las dependencias instaladas, corré `iniciar_radar.bat` una vez o definí `RADAR_PYTHON`.
- El nombre que firma las cartas sale de `CANDIDATO_NOMBRE` (`.env`) en vez de `candidato.nombre` del `config.json`.

### Seguridad y privacidad
- El repo se prepara para ser público: el nombre completo, la ruta de usuario de Windows y el mail dejan de estar en archivos versionados, y un test vigila que los `.bat` y `.ps1` no traigan rutas ni datos personales.

## v2.0.0

### Agregado
- **Avisos por WhatsApp** vía CallMeBot, junto al mail: las 5 ofertas de mejor puntaje, partidas en varios mensajes con pausa si es largo. Comando `python -m radar probar-whatsapp` y configuración desde el panel.
- **Paquete `radar/notifiers/`** con una interfaz común (`Notificador.enviar(ofertas) -> Resultado`), los canales `email` y `whatsapp`, y el proveedor de WhatsApp separado del canal para sumar otro más adelante. Si un canal falla se sigue con el otro; una oferta queda avisada si llegó por al menos uno.
- **Ejecución diaria en GitHub Actions** (`radar-diario.yml`, 10:17 hora Argentina): `python -m radar resumen --ci`, sin panel, con el estado de las ofertas ya avisadas (solo hashes, 45 días) en la rama huérfana `radar-state`.
- `busqueda.fuentes_ci` (LinkedIn desactivado), `notificaciones.modo` (`local` | `ci`) para no recibir avisos repetidos, y el resumen menciona las fuentes que fallaron.
- **Etiqueta** «encaja» / «aplicá igual» y sus motivos en cada oferta, visibles en el mail y en WhatsApp.
- **Tests y CI:** suite de pytest (reglas del scoring, mensajes, notifiers con SMTP/HTTP simulados, estado, workflows) que bloquea el acceso a internet, y `tests.yml` con `ruff` y `pytest` en cada push y PR.

### Cambiado
- **Filtros alineados con el perfil:** React Native, TypeScript, Expo, Flask y scikit-learn pasan al stack propio; nuevos puestos objetivo (Analista de Datos / BI Jr, Cloud Jr); 2 años de experiencia es «aplicá igual» y 3 o más se excluye; el remoto desde el exterior que acepta Argentina/LATAM se mantiene; B2 alcanza para inglés «intermedio-avanzado»; part time y freelance restan sin excluir; la regla de portfolio considera los puestos objetivo.
- El stack propio, el ajeno y los puestos objetivo se leen de `config.json` (`perfil.*`).
- El prompt de IA evalúa contra los 3 puestos y respeta «aplicá igual».
- README reescrito (instalación, variables de entorno, uso local y en la nube, decisiones de diseño y uso responsable).

### Seguridad y privacidad
- Teléfono, mail, CV y postulaciones salen del repo (archivos ignorados + versiones `*.example.md`); el contacto sale de variables de entorno o del CV local.
- Los errores de WhatsApp no filtran la apikey ni el teléfono.

### Quitado
- Se sacó una excepción de la regla de portfolio que dejaba pasar «pasante/trainee» sin ninguna tecnología ni puesto objetivo.
