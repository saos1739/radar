"""Filtro y puntaje por reglas (rápido, sin IA). La IA afina después sobre las mejores."""

import hashlib
import json
import re
from datetime import date, datetime
from functools import lru_cache

from .util import empresa_normalizada, norm

# Versión de las reglas de este archivo: subila cuando cambie cómo se filtra o se puntúa. Junto con los filtros y el
# perfil de config.json arma la «firma» de las reglas; si la firma cambia, las ofertas guardadas se recalculan solas.
VERSION_REGLAS = "2026-12-22.3"

# Qué tan completa es la descripción de una oferta (marcas en `extra`). Las ponen las fuentes cuyo listado trae solo un
# fragmento del aviso, como Talent.com; una oferta sin ninguna de las dos tiene el aviso completo (o ninguno).
# - DESC_PARCIAL: solo el fragmento del listado, todavía sin pedir el aviso. El filtro decide con el título y la zona.
# - DESC_INCOMPLETA: se pidió el aviso completo y no se consiguió. El filtro usa lo que hay, pero no descarta por lo que
#   falta (el nivel, que acepte Argentina, el stack, el idioma de todo el aviso).
DESC_PARCIAL = "descripcion_parcial"
DESC_INCOMPLETA = "descripcion_incompleta"

# Valores por defecto del perfil. Se pueden pisar desde config.json (`perfil.stack_core` y
# `perfil.stack_ajeno`) para actualizar el perfil sin tocar código.
#
# Tecnologías principales del CV del candidato (las que definen si una oferta técnica le sirve).
STACK_CORE = {
    "JavaScript": ["javascript", "js", "es6"],
    "TypeScript": ["typescript", "ts"],
    "Node.js": ["node", "nodejs", "node.js"],
    "Express": ["express", "expressjs", "express.js"],
    "React": ["react", "reactjs", "react.js"],
    "React Native": ["react native", "react-native", "reactnative"],
    "Expo": ["expo"],
    "Python": ["python"],
    "Django": ["django"],
    "Flask": ["flask"],
    "SQL": ["sql", "mysql", "postgres", "postgresql", "sqlite"],
    "HTML/CSS": ["html", "html5", "css", "css3", "bootstrap"],
    "APIs REST": ["api rest", "apis rest", "restful", "rest api"],
    "AWS": ["aws", "amazon web services"],
    "Google Cloud": ["gcp", "google cloud"],
    "Salesforce": ["salesforce", "trailhead"],
    "Datos/BI": ["power bi", "business intelligence", "pandas", "data analytics", "analisis de datos", "etl", "tableau", "looker"],
    "scikit-learn": ["scikit-learn", "scikit learn", "sklearn"],
    "C# (básico)": ["c#"],
}

# Herramientas complementarias que suman puntos pero por sí solas no definen el puesto.
STACK_COMPLEMENTARIO = {
    "Git": ["git", "github", "gitlab"],
    "Scrum/Ágil": ["scrum", "kanban", "agil", "agile"],
    "Postman": ["postman"],
}

# Los 3 puestos objetivo (en orden de prioridad): términos que, en el título, indican que la oferta encaja.
PUESTOS_OBJETIVO = {
    "Desarrollo Full Stack / Frontend / Backend": [
        "desarrollador", "developer", "programador", "desarrollo de software", "full stack", "fullstack",
        "full-stack", "frontend", "front end", "front-end", "backend", "back end", "back-end",
        "ingeniero de software", "software engineer",
    ],
    "Datos / BI": [
        "analista de datos", "data analyst", "analista bi", "analista de bi", "bi analyst",
        "business intelligence", "analytics", "analista de inteligencia",
    ],
    "Cloud": ["cloud", "devops"],
}

# Entradas del stack core que por sí solas no alcanzan para decir que la oferta es de desarrollo/datos/cloud.
STACK_CORE_NO_PRIMARIO = ("APIs REST", "C# (básico)")

# Entradas demasiado genéricas para probar que un puesto es de tu palo: figuran en casi cualquier aviso técnico
# (o en tecnologías ajenas, como «PL/SQL»). No sirven para admitir ofertas sin nivel declarado.
STACK_CORE_NO_DISTINTIVO = ("SQL", "HTML/CSS", "APIs REST", "C# (básico)")

# Tecnologías ajenas que, si son el eje del título, descartan la oferta, salvo que el mismo título pida también
# una tecnología de tu stack (ej. «Frontend (React y/o Angular)»): ahí se conserva con una penalización.
TITULO_AJENO_DURO = (
    ".net", "vb.net", "asp.net", "java", "angular", "vue", "php", "laravel", "cobol", "golang",
    "ruby", "flutter", "android", "ios", "kotlin", "swift", "sap", "abap", "genexus", "delphi",
    "cnc", "plc", "electronico", "electronica", "electromecanico", "mecanic", "incendios", "cctv",
    "mesa de ayuda", "help desk", "helpdesk", "soporte tecnico",
)

# «Engineer I», «Desarrollador 1»: el nivel de entrada de las grillas corporativas (no «II», «III» ni «I+D»).
NIVEL_INICIAL_EN_TITULO = re.compile(
    r"(?<![a-z0-9])(?:engineer|developer|desarrollador|desarrolladora|programador|programadora)\s+(?:i|1)(?![a-z0-9+/&])"
)

# Frases de la descripción que delatan un perfil senior aunque el título no lo diga.
SENIOR_EN_DESCRIPCION = [
    "perfil senior", "nivel senior", "senior developer", "senior engineer", "desarrollador senior",
    "developer senior", "seniority: senior", "seniority senior", "ssr/sr", "sr/ssr",
]

# Palabras técnicas que cuentan sólo en el título: «Salesforce Admin Jr» es IT, pero un «Customer Success Jr» que
# carga clientes «en Salesforce» no.
PALABRAS_TECNICAS_SOLO_TITULO = ("salesforce",)

# Puestos de IT que no nombran ninguna de `filtros.palabras_tecnicas`: los de IA o machine learning son de desarrollo.
# «AI» suelto no alcanza («GEO & AI Visibility Analyst» es de marketing). Valen sólo en el título.
PUESTOS_IT_EXTRA = (
    "ai engineer", "ia engineer", "ingeniero de ia", "ingeniera de ia", "ingeniero ia", "ingeniera ia",
    "ai developer", "desarrollador ia", "desarrollador de ia", "machine learning", "ml engineer",
    "inteligencia artificial",
)
# «Analista de Calidad» suele ser QA, pero también hay calidad de planta o de alimentos: sin el aviso cuenta como IT
# (se pide el aviso); con el aviso, sólo si el aviso nombra alguna palabra técnica («testing», «SQL»...).
PUESTOS_CALIDAD = ("calidad",)

# Búsquedas de entrada sin stack: una base de talentos o un programa de jóvenes profesionales de IT no se descarta
# por no nombrar tecnologías.
BUSQUEDA_INICIAL = (
    "base de talentos", "banco de talentos", "talent pool", "semillero", "jovenes profesionales", "graduate program",
    "programa de graduados", "early career", "early careers",
)

# Exigencia de experiencia previa sin años: sin ninguna señal de puesto de entrada, no es un primer empleo.
EXPERIENCIA_COMPROBABLE = (
    "experiencia comprobable", "experiencia demostrable", "experiencia laboral comprobable", "experiencia excluyente",
    "experiencia previa excluyente", "proven experience", "demonstrated experience",
)

# Pasantías y trainee: ahí una exigencia de inglés avanzado no descarta, resta fuerte.
ES_PASANTIA = (
    "trainee", "pasante", "pasantes", "pasantia", "pasantias", "intern", "interns", "internship", "practicante",
    "becario", "becaria",
)

# Marcas de «deseable» en la oración o en el título de la sección: lo que acompañan no es un requisito.
DESEABLE = (
    "deseable", "deseables", "valorable", "valorables", "se valora", "se valorara", "valoramos", "sera valorado",
    "plus", "un plus", "suma", "sumara", "nice to have", "a plus", "is a plus", "preferred", "preferably",
    "preferable", "preferentemente", "preferiblemente", "bonus", "no excluyente", "no excluyentes",
    "no es excluyente", "no requerido", "not required", "opcional",
)

# Marcas de requisito: en la oración, o como título de una sección («Requisitos:», «Requirements»).
REQUISITO = (
    "excluyente", "excluyentes", "requisito", "requisitos", "requerimientos", "requerido", "requerida", "required",
    "requirements", "must", "must have", "indispensable", "imprescindible", "obligatorio", "que buscamos",
    "perfil buscado", "what you need", "what we need", "responsabilidades", "responsibilities", "tareas",
)

# Distancia máxima (en caracteres) entre una marca de «deseable» o de requisito y lo que califica, en la misma oración.
DISTANCIA_MARCA = 80

# Términos que se buscan como palabra entera aunque sean largos: «intern» no es «internacional», «internet» ni
# «sistemas internos».
PALABRAS_EXACTAS = {"intern"}

# «Inicial» en una descripción casi nunca habla del nivel del puesto («capacitación inicial», «inversión inicial»):
# sólo vale en el título o dicho como «nivel inicial» / «perfil inicial».
SENALES_JUNIOR_SOLO_TITULO = ("inicial",)
SENALES_JUNIOR_EN_DESCRIPCION = ("nivel inicial", "perfil inicial", "posicion inicial")

# Cuánto pesa la antigüedad de la publicación: postular en los primeros días rinde más, y un aviso viejo
# suele estar cubierto o abierto «para siempre».
DIAS_MUY_FRESCA = 1
DIAS_FRESCA = 3
DIAS_VIEJA = 30

# Jornada parcial o por proyecto: resta puntos pero no excluye (se prefiere full time).
JORNADA_PARCIAL = [
    "part time", "part-time", "parttime", "medio tiempo", "jornada parcial", "jornada reducida",
    "freelance", "freelancer",
]

REMOTO = ["remoto", "remote", "home office", "teletrabajo", "100% remoto", "fully remote"]

# Tecnologías o rubros en el TÍTULO que descartan la oferta porque no son el perfil del candidato
TITULO_STACK_AJENO = [
    ".net", "vb.net", "asp.net", "java", "spring", "angular", "vue", "php", "laravel", "symfony",
    "cobol", "golang", "ruby", "rails", "flutter", "android", "ios", "kotlin", "swift",
    "sap", "abap", "hana", "genexus", "delphi", "wordpress", "drupal", "magento", "shopify", "odoo",
    "c++", "rust", "scala", "elixir", "mainframe", "as400", "rpg", "pl/sql", "oracle forms",
    "power platform", "power apps", "powerapps", "sharepoint", "dynamics", "microstrategy", "qlik",
    "cnc", "plc", "scada", "electronico", "electronica", "electromecanico", "mecanic", "electricista",
    "incendios", "cctv", "redes", "telecomunicaciones", "hardware", "reparacion", "microinformatic",
    "mesa de ayuda", "help desk", "helpdesk", "soporte tecnico", "technical support",
    "bejerman", "tango", "calipso", "finnegans", "servicenow", "d365", "mulesoft", "outsystems", "pega", "appian",
]

# Exigencias excluyentes en la descripción que no aplican al perfil del candidato
DESC_EXCLUYENTES_NO_DEV = [
    "no son puestos para perfiles de desarrollo",
    "mesa de ayuda",
    "help desk",
    "reparacion de pc",
    "armado y reparacion",
    "cableado estructurado",
    "programacion de plc",
    "torno cnc",
    "centro de mecanizado",
    "deteccion de incendios",
    "labview",
    "simulink",
]

# Stacks principales ajenos en la descripción (excluyen si la oferta NO menciona Node/React/Python/Django)
DESC_STACK_AJENO_ESTRICTO = [
    ".net core", "asp.net", "vb.net", "entity framework", "winforms",
    "spring boot", "jakarta ee", "hibernate", "jsf", "maven",
    "php", "laravel", "symfony", "codeigniter", "wordpress",
    "angular", "vuejs", "vue.js",
    "sap business one", "sap b1", "sap fi", "sap mm", "sap sd", "abap",
    "genexus", "delphi", "cobol", "rpg", "as400",
    "flutter", "kotlin", "swift", "objective-c",
    "microstrategy", "odoo", "dynamics 365",
]

# Exigencia de inglés avanzado / bilingüe. El candidato tiene B2: «intermedio», «intermedio-avanzado» y
# «upper intermediate» alcanzan, así que no figuran acá.
INGLES_AVANZADO = [
    "ingles avanzado", "ingles bilingue", "ingles fluido", "ingles nativo", "ingles c1", "ingles c2",
    "advanced english", "fluent english", "proficient english", "english proficient", "bilingual english",
    "nivel de ingles avanzado", "ingles oral avanzado", "ingles nivel avanzado", "excelente nivel de ingles",
    "english c1", "english c2", "c1 english", "c2 english", "bilingue", "bilingual", "english advanced",
    "english level advanced", "english fluent", "advanced level of english", "excellent english",
    "excellent command of english", "fluent in english", "fluency in english", "proficient in english",
    "proficiency in english", "excellent written and verbal communication skills in english",
    "excellent verbal and written communication skills in english",
]

# Rangos que arrancan en B2 («intermedio-avanzado», «upper intermediate to advanced»): se ignoran al buscar
# exigencias de inglés avanzado, porque el piso del rango ya lo cubre B2.
RANGO_B2_A_AVANZADO = re.compile(
    r"(?:upper[- ]intermediate|intermediate|intermedio)\s*(?:-|/|to|a|o)\s*(?:advanced|avanzado)"
)

# Frases que indican que el aviso acepta explícitamente candidatos sin experiencia laboral formal
ACEPTA_SIN_EXPERIENCIA = [
    "sin experiencia laboral", "sin experiencia previa", "experiencia academica", "proyectos personales",
    "proyectos academicos", "primer empleo", "primer trabajo", "formacion en bootcamps",
    "aprendizaje autodidacta", "pasantia", "programa de pasantias", "jovenes profesionales",
]


# Un remoto desde el exterior sólo sirve si el aviso dice que acepta Argentina / LATAM / cualquier lugar.
ACEPTA_ARGENTINA = [
    "argentina", "latam", "latinoamerica", "latin america", "anywhere", "worldwide",
    "cualquier parte del mundo", "cualquier lugar del mundo",
]

# Exigencias de residencia o permiso de trabajo en otro país: excluyen aunque el puesto sea remoto.
EXIGE_RESIDENCIA = [
    "must reside", "must be located in", "residir en", "residentes en", "residencia en", "us citizen",
    "us only", "u.s. citizen", "work authorization", "authorized to work in", "legally authorized",
    "right to work in",
]

HIBRIDO = ["hibrido", "hybrid"]
PRESENCIAL = ["presencial", "on-site", "onsite", "on site"]

# Modalidad leída del aviso completo. «Remoto» que habla de la tarea («soporte remoto a usuarios») no es la modalidad.
REMOTO_TAREA = re.compile(
    r"(?<![a-z])(?:soporte|asistencia|acceso|atencion|conexion|conexiones|escritorio|monitoreo)"
    r"(?:\s+tecnic[oa]s?)?\s+(?:remot[oa]s?|a\s+distancia)(?![a-z])"
    r"|(?<![a-z])remote\s+(?:support|assistance|access|desktop|troubleshooting)(?![a-z])"
)
# «No es remoto», «no es 100% remoto»: el aviso aclara que no lo es.
NO_REMOTO = re.compile(
    r"(?<![a-z])no\s+(?:es\s+)?(?:un\s+puesto\s+|una\s+posicion\s+|un\s+trabajo\s+|una\s+busqueda\s+)?"
    r"(?:100\s?%\s*)?(?:remot[oa]|home\s*office|teletrabajo|full\s+remote)(?![a-z])"
    r"|(?<![a-z])not\s+(?:a\s+)?(?:fully\s+|100\s?%\s*)?remote(?![a-z])"
    r"|(?<![a-z])(?:no\s+(?:se\s+)?(?:ofrece|ofrecemos|hay|admite|acepta|contempla)|sin(?:\s+posibilidad\s+de)?)\s+"
    r"(?:trabajo\s+|modalidad\s+)?(?:remot[oa]|home\s*office|teletrabajo)(?![a-z])"
)
# «Un día remoto», «2 días de home office», «2 veces por semana trabajo remoto»: es híbrido aunque diga «remoto».
DIAS_REMOTOS = re.compile(
    r"(?<![a-z0-9])(?:un|uno|una|dos|tres|cuatro|[1-4])\s+(?:dias?|veces)\s+"
    r"(?:a\s+la\s+semana\s+|por\s+semana\s+|semanales?\s+)?"
    r"(?:de\s+)?(?:remoto|home\s*office|teletrabajo|trabajo\s+remoto)(?![a-z])"
    r"|(?<![a-z])(?:remoto|home\s*office|teletrabajo)\s+(?:los\s+|por\s+)?(?:un|uno|una|dos|tres|cuatro|[1-4])\s+"
    r"(?:dias?|veces)(?![a-z])"
)
# Remoto total dicho en el aviso: vale más que la ciudad y que la modalidad que carga el portal.
REMOTO_TOTAL = re.compile(
    r"(?<![a-z0-9])(?:100\s?%\s*(?:remot[oa]|remote|home\s*office|teletrabajo)"
    r"|(?:remot[oa]|remote|home\s*office)\s*100\s?%"
    r"|full(?:y|-)?\s*remote|totalmente\s+remot[oa]|completamente\s+remot[oa]|modalidad\s*:?\s*remot[oa]"
    r"|remote[- ]first)(?![a-z])"
)
# «Trabajo remoto», «work from home»: remoto total sólo si el aviso no nombra otra modalidad («híbrido, 2 veces por
# semana trabajo remoto», «3 días presenciales y 2 de work from home»).
REMOTO_GENERICO = re.compile(r"(?<![a-z0-9])(?:trabajo\s+remoto|work\s+from\s+home|desde\s+(?:tu|su)\s+casa)(?![a-z])")
OTRA_MODALIDAD = re.compile(r"(?<![a-z])(?:hibrid[oa]s?|hybrid|presencial(?:es|idad)?|on-?site|on\s+site)(?![a-z])")

# Países y regiones fuera de Argentina a excluir estrictamente (incluso si dicen 'remoto')
PAISES_EXTRANJEROS = [
    "estados unidos", "united states", "eeuu", "ee.uu.", "usa", "u.s.a.", "u.s.", "us only", "us citizen",
    "california", "florida", "texas", "new york", "miami", "san francisco", "austin", "seattle", "chicago",
    "chile", "santiago de chile", "colombia", "bogota", "medellin", "cali",
    "mexico", "méxico", "cdmx", "guadalajara", "monterrey",
    "peru", "perú", "lima",
    "uruguay", "montevideo",
    "espana", "españa", "madrid", "barcelona", "valencia",
    "ecuador", "quito", "guayaquil",
    "brasil", "brazil", "sao paulo",
    "venezuela", "caracas",
    "costa rica", "san jose",
    "panama", "panamá",
    "canada", "canadá", "toronto", "vancouver",
    "reino unido", "uk", "london", "alemania", "germany", "berlin",
]

# Menciones de Argentina en la ubicación: si aparecen, el aviso no cuenta como "fuera de Argentina"
EN_ARGENTINA = ["argentina", "buenos aires", "caba"]

# Provincias argentinas alejadas de Buenos Aires (solo excluyen si es presencial o híbrido)
PROVINCIAS_LEJANAS = [
    "cordoba", "rosario", "santa fe", "mendoza", "tucuman", "neuquen", "salta", "jujuy", "chubut",
    "mar del plata", "bahia blanca", "tandil", "san juan", "san luis", "misiones", "corrientes",
    "entre rios", "parana", "rio negro", "bariloche", "la pampa", "santiago del estero", "catamarca",
    "la rioja", "formosa", "chaco", "santa cruz", "tierra del fuego",
]


# ---------- perfil «soporte»: soporte técnico, mesa de ayuda y técnico de PC (plan B al desarrollo) ----------
# Se enciende con `perfil.soporte.habilitado` en config.json; sin esa sección (o en false) los avisos de soporte se
# descartan como siempre. Los avisos de soporte se evalúan con reglas propias: no tienen stack de desarrollo, así que
# suman por lo que el candidato sabe de soporte y hardware y se descartan por lo que no es IT o no es de entrada.
#
# Títulos que, solos, definen un puesto de soporte (config.json los puede pisar con `perfil.soporte.titulos`).
SOPORTE_TITULOS = [
    "soporte tecnico", "soporte it", "soporte informatico", "it support", "technical support", "tecnico de soporte",
    "tecnico en soporte", "analista de soporte", "mesa de ayuda", "service desk", "help desk", "helpdesk",
    "tecnico informatico", "tecnico en informatica", "tecnico de pc", "tecnico en computacion",
    "tecnico de hardware", "tecnico en hardware", "reparacion de pc", "armado y reparacion", "microinformatica",
    "soporte de aplicaciones", "soporte aplicativo", "application support", "soporte de sistemas",
]

# «Soporte Jr» o «Analista de Soporte» a secas sirven sólo si el aviso habla de informática; «Soporte Comercial» no.
SOPORTE_SENALES_IT = [
    "pc", "pcs", "notebook", "notebooks", "hardware", "windows", "tickets", "incidentes", "mesa de ayuda",
    "help desk", "helpdesk", "informatic", "impresoras", "active directory", "office 365", "usuarios finales",
    "equipos informaticos",
]

# Lo que sabe el candidato (ver perfil/cv.md): sólo esto suma puntos. Se puede pisar con `perfil.soporte.habilidades`.
SOPORTE_HABILIDADES = {
    "Instalación y formateo de Windows": [
        "formateo", "formatear", "instalacion de windows", "instalacion de sistemas operativos",
        "sistemas operativos", "windows",
    ],
    "Armado y cambio de componentes": [
        "armado de pc", "armado de equipos", "armado y reparacion", "cambio de componentes", "componentes",
        "hardware", "reparacion de pc", "reparacion de equipos", "notebooks",
    ],
    "Limpieza y mantenimiento de equipos": [
        "limpieza de equipos", "mantenimiento preventivo", "mantenimiento correctivo", "mantenimiento de pc",
        "mantenimiento de equipos",
    ],
}

# Títulos de «soporte» que no son de informática (soporte comercial, al cliente, administrativo, de otros rubros).
SOPORTE_TITULO_NO_IT = (
    "comercial", "ventas", "vendedor", "administrativ", "call center", "callcenter", "telefonico", "customer",
    "atencion al cliente", "contable", "facturacion", "recursos humanos", "rrhh", "legal", "celular", "telefonia",
    "aire acondicionado", "refrigeracion", "electrodomestic", "automotor", "alarma", "camara",
)

# Soporte que es otra cosa o ya no es de entrada: SAP, bases de datos, administración de servidores, electrónica.
SOPORTE_TITULO_AJENO = (
    "sap", "abap", "oracle", "dba", "genexus", "cnc", "plc", "scada", "electronico", "electronica", "electromecanico",
    "electricista", "mecanic", "incendios", "telecomunicaciones", "sysadmin", "administrador", "servidores",
    "mainframe", "as400",
)

SOPORTE_NIVEL_1 = ("nivel 1", "primer nivel", "l1", "n1", "tier 1", "level 1")
SOPORTE_NIVEL_2 = ("nivel 2", "nivel 3", "segundo nivel", "tercer nivel", "l2", "l3", "n2", "n3", "tier 2", "tier 3",
                   "level 2", "level 3")

# En la descripción: más telemarketing y cobranzas que informática.
SOPORTE_DESC_EXCLUYENTES = (
    "call center", "callcenter", "venta telefonica", "ventas telefonicas", "telemarketing", "cobranza",
)

# Puntos por habilidad de soporte que coincide, con tope (el desarrollo suma 7 por tecnología, hasta 35).
SOPORTE_PUNTOS_POR_HABILIDAD = 10
SOPORTE_TOPE_HABILIDADES = 30


# ---------- perfil «funcional»: Analista Funcional Jr / Trainee y Business Analyst Jr ----------
# Se enciende con `perfil.funcional.habilitado` en config.json; sin esa sección (o en false) estos avisos siguen el
# camino de desarrollo como siempre. El candidato no tiene experiencia formal como funcional: suman sólo las
# habilidades de su CV que sirven en el puesto, y se descartan los funcionales de ERP y los «analistas» de otros rubros.
#
# Títulos que, solos, definen un puesto funcional (config.json los puede pisar con `perfil.funcional.titulos`).
FUNCIONAL_TITULOS = [
    "analista funcional", "functional analyst", "analista de sistemas", "systems analyst", "business analyst",
    "analista de requerimientos", "requirements analyst", "consultor funcional", "consultora funcional",
    "consultor/a funcional", "consultor(a) funcional", "functional consultant",
]

# Títulos que en Argentina se usan tanto para funcionales como para desarrolladores o técnicos («Analista de Sistemas
# Jr» con React, .NET o servidores): son funcionales sólo si la descripción no pide stack de desarrollo ni
# infraestructura. Con stack siguen el camino de desarrollo, con todas sus reglas.
FUNCIONAL_TITULOS_AMBIGUOS = ("analista de sistemas", "systems analyst")

# En la descripción de un título ambiguo: infraestructura y redes, que no son un puesto funcional.
FUNCIONAL_DESC_INFRA = (
    "servidores", "redes", "infraestructura", "sysadmin", "networking", "linux", "cableado", "virtualizacion",
)

# Lo que dice el CV y sirve en un puesto funcional: sólo esto suma. Se puede pisar con `perfil.funcional.habilidades`.
FUNCIONAL_HABILIDADES = {
    "SQL y modelado de datos": ["sql", "consultas sql", "modelado de datos", "modelo de datos", "base de datos",
                                "bases de datos"],
    "Prototipos en Figma": ["figma", "prototipo", "prototipos", "prototipado", "wireframe", "wireframes", "mockup",
                            "mockups"],
    "Scrum / Kanban": ["scrum", "kanban", "agil", "agile", "metodologias agiles"],
    "APIs REST y Postman": ["postman", "api rest", "apis rest", "restful", "rest api"],
    "Salesforce": ["salesforce", "trailhead"],
}

# ERP y sus módulos: un funcional de SAP, Oracle EBS o Dynamics es otra carrera (y pide experiencia en el producto).
FUNCIONAL_ERP = (
    "sap", "abap", "s/4hana", "s4hana", "s/4 hana", "s4 hana", "hana", "oracle ebs", "e-business suite", "jd edwards",
    "jde", "peoplesoft", "dynamics", "d365", "netsuite", "odoo", "protheus", "totvs", "tango", "bejerman", "calipso",
    "finnegans", "erp", "erps",
)

# Puestos que comparten palabras con los títulos funcionales pero nunca son de sistemas («Business Analyst - Pricing»,
# «Analista Funcional Administrativo»): se descartan siempre.
FUNCIONAL_TITULO_NO_IT = (
    "comercial", "ventas", "vendedor", "cobranza", "marketing", "pricing", "recursos humanos", "rrhh", "rr.hh",
    "rr hh", "call center", "callcenter", "administrativ", "atencion al cliente", "customer service",
    "customer success", "sistemas de gestion", "gestion de calidad",
)

# Rubros que pueden ser el área de negocio de un funcional de sistemas («Analista de Sistemas - Seguros»): descartan
# sólo si el título no dice también que el puesto es de sistemas (ver FUNCIONAL_MARCAS_IT).
FUNCIONAL_RUBROS = (
    "credito", "creditos", "contable", "contabilidad", "impuestos", "compras", "riesgo", "seguros", "finanzas",
    "financier", "operaciones", "logistica",
)
FUNCIONAL_MARCAS_IT = (
    "sistemas", "systems", "funcional", "functional", "it", "ti", "tecnolog", "technology", "software",
)

# En la descripción: módulos de ERP o telemarketing, que no son el puesto que buscás.
FUNCIONAL_DESC_EXCLUYENTES = (
    "sap fi", "sap mm", "sap sd", "sap hcm", "sap pp", "sap wm", "s/4hana", "modulos de sap", "modulo de sap",
    "funcional sap", "consultor sap", "sap business one", "sap b1", "oracle ebs", "e-business suite", "jd edwards",
    "dynamics 365", "d365", "s4hana", "s/4 hana", "jde", "netsuite", "peoplesoft", "protheus", "totvs", "call center",
    "callcenter", "telemarketing",
)

# Lo que descarta un funcional por la descripción: lo de desarrollo (zona, mesa de ayuda, hardware) más lo suyo.
DESC_EXCLUYENTES_FUNCIONAL = [
    t for t in DESC_EXCLUYENTES_NO_DEV if t != "no son puestos para perfiles de desarrollo"
] + list(FUNCIONAL_DESC_EXCLUYENTES)

FUNCIONAL_PUNTOS_POR_HABILIDAD = 10
FUNCIONAL_TOPE_HABILIDADES = 30


def firma_reglas(cfg: dict) -> str:
    """Huella de las reglas con las que se puntúa: la versión de este archivo más `filtros` y `perfil` de config.json."""
    datos = json.dumps({"version": VERSION_REGLAS, "filtros": cfg.get("filtros"), "perfil": cfg.get("perfil")},
                       sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(datos.encode("utf-8")).hexdigest()[:16]


def empresas_excluidas(cfg: dict) -> list[str]:
    """Tu lista negra de empresas (`filtros.empresas_excluidas`): un texto suelto cuenta como una lista de uno, y lo que
    no es texto se ignora (un número o un `true` no rompen la búsqueda)."""
    lista = cfg.get("filtros", {}).get("empresas_excluidas")
    if isinstance(lista, str):
        lista = [lista]
    if not isinstance(lista, list):
        return []
    return [e.strip() for e in lista if isinstance(e, str) and e.strip()]


def empresa_excluida(company: str | None, cfg: dict) -> str | None:
    """La entrada de tu lista negra que coincide con la empresa («Globex» excluye «Globex S.A.»), o None.

    Una empresa sin nombre («Confidencial») nunca coincide.
    """
    nombre = empresa_normalizada(company)
    if not nombre:
        return None
    return next((e for e in empresas_excluidas(cfg) if empresa_normalizada(e) == nombre), None)


def funcional_cfg(cfg: dict) -> dict:
    """La sección `perfil.funcional` de config.json (vacía si no está)."""
    return cfg.get("perfil", {}).get("funcional") or {}


def funcional_habilitado(cfg: dict) -> bool:
    """True si el perfil «funcional» está encendido. Sin la sección en config.json queda apagado."""
    return bool(funcional_cfg(cfg).get("habilitado", False))


def habilidades_funcional(cfg: dict) -> dict:
    """Habilidades del perfil funcional {nombre: [alias]} según config.json; si faltan, el default."""
    return funcional_cfg(cfg).get("habilidades") or FUNCIONAL_HABILIDADES


def palabras_clave_funcional(cfg: dict) -> list:
    """Búsquedas extra del perfil funcional (vacías si está apagado): se suman a `busqueda.palabras_clave`."""
    return list(funcional_cfg(cfg).get("palabras_clave") or []) if funcional_habilitado(cfg) else []


def es_de_funcional(title: str | None, description: str | None, cfg: dict) -> bool:
    """True si el aviso es de Analista Funcional / de Sistemas / Business Analyst y el perfil está habilitado.

    Un título que también nombra un puesto de desarrollo, datos o cloud («Analista de Sistemas / Desarrollador Python»)
    sigue su camino de siempre, y uno que nombra un puesto de soporte técnico («Analista de Sistemas - Soporte IT») va
    a soporte si ese perfil está encendido. «Analista de Sistemas» es funcional sólo si la descripción no pide stack de
    desarrollo ni infraestructura (ver FUNCIONAL_TITULOS_AMBIGUOS).
    """
    if not funcional_habilitado(cfg):
        return False
    titulo = norm(title or "")
    if find_term(titulo, [t for terms in puestos_objetivo(cfg).values() for t in terms]):
        return False
    if soporte_habilitado(cfg) and find_term(titulo, soporte_cfg(cfg).get("titulos") or SOPORTE_TITULOS):
        return False
    titulos = funcional_cfg(cfg).get("titulos") or FUNCIONAL_TITULOS
    if find_term(titulo, [t for t in titulos if norm(t) not in FUNCIONAL_TITULOS_AMBIGUOS]):
        return True
    if not find_term(titulo, [t for t in titulos if norm(t) in FUNCIONAL_TITULOS_AMBIGUOS]):
        return False
    return not _desc_de_desarrollo(norm(description or ""), cfg)


def _desc_de_desarrollo(desc: str, cfg: dict) -> bool:
    """True si la descripción pide stack de desarrollo (propio o ajeno) o infraestructura. Salesforce no cuenta: también
    es una habilidad del perfil funcional."""
    propio = [n for n in _nucleo_distintivo(desc, stack_core(cfg)) if n != "Salesforce"]
    return bool(propio or find_term(desc, DESC_STACK_AJENO_ESTRICTO) or find_term(desc, FUNCIONAL_DESC_INFRA))


def soporte_cfg(cfg: dict) -> dict:
    """La sección `perfil.soporte` de config.json (vacía si no está)."""
    return cfg.get("perfil", {}).get("soporte") or {}


def soporte_habilitado(cfg: dict) -> bool:
    """True si el perfil «soporte» está encendido. Sin la sección en config.json queda apagado."""
    return bool(soporte_cfg(cfg).get("habilitado", False))


def habilidades_soporte(cfg: dict) -> dict:
    """Habilidades de soporte {nombre: [alias]} según config.json; si faltan, el default."""
    return soporte_cfg(cfg).get("habilidades") or SOPORTE_HABILIDADES


def palabras_clave_soporte(cfg: dict) -> list:
    """Búsquedas extra de soporte (vacías si el perfil está apagado): se suman a `busqueda.palabras_clave`."""
    return list(soporte_cfg(cfg).get("palabras_clave") or []) if soporte_habilitado(cfg) else []


def palabras_clave_perfiles(cfg: dict) -> list:
    """Las búsquedas extra de los perfiles opcionales encendidos: primero funcional y después soporte."""
    return palabras_clave_funcional(cfg) + palabras_clave_soporte(cfg)


def es_de_soporte(title: str | None, description: str | None, cfg: dict) -> bool:
    """True si el aviso es de soporte técnico / mesa de ayuda / técnico de PC y el perfil está habilitado.

    Un título que también nombra un puesto de desarrollo, datos o cloud («Desarrollador / Soporte de aplicaciones»)
    sigue su camino de siempre. «Soporte» a secas cuenta sólo si el aviso es de informática.
    """
    if not soporte_habilitado(cfg):
        return False
    titulo = norm(title or "")
    if find_term(titulo, [t for terms in puestos_objetivo(cfg).values() for t in terms]):
        return False
    if find_term(titulo, soporte_cfg(cfg).get("titulos") or SOPORTE_TITULOS):
        return True
    return bool(find_term(titulo, ["soporte", "support"]) and find_term(norm(description or ""), SOPORTE_SENALES_IT))


def stack_core(cfg: dict) -> dict:
    """Stack propio {nombre: [alias]} según config.json; si falta, el default."""
    return cfg.get("perfil", {}).get("stack_core") or STACK_CORE


def stack_ajeno(cfg: dict) -> list:
    """Términos del título que descartan la oferta, según config.json; si faltan, el default."""
    return cfg.get("perfil", {}).get("stack_ajeno") or TITULO_STACK_AJENO


def puestos_objetivo(cfg: dict) -> dict:
    """Puestos objetivo {nombre: [términos del título]} según config.json; si faltan, el default."""
    return cfg.get("perfil", {}).get("puestos_objetivo") or PUESTOS_OBJETIVO


def es_puesto_objetivo(title: str | None, cfg: dict) -> bool:
    """True si el título nombra uno de tus puestos objetivo o un puesto de los perfiles opcionales encendidos
    (funcional, soporte). Se usa para decidir qué avisos completos pedir primero."""
    titulo = norm(title or "")
    if find_term(titulo, [t for terms in puestos_objetivo(cfg).values() for t in terms]):
        return True
    if soporte_habilitado(cfg) and find_term(titulo, soporte_cfg(cfg).get("titulos") or SOPORTE_TITULOS):
        return True
    return es_de_funcional(title, None, cfg)


def perfil_de_oferta(title: str | None, description: str | None, cfg: dict) -> str:
    """«funcional» si es de Analista Funcional / Business Analyst y «soporte» si es de soporte técnico (cada uno con su
    perfil habilitado), «datos» si es de Analista de Datos / BI y «desarrollo» en cualquier otro caso.

    Entre datos y desarrollo manda el título: uno de datos sin términos de otro puesto objetivo es de datos («Analista de Datos Jr»), y uno
    con ambos («Data Analyst / Python Developer») se trata como desarrollo. Si el título no da pistas, decide el
    stack: dos o más tecnologías de datos / BI en el aviso.
    """
    if es_de_funcional(title, description, cfg):
        return "funcional"
    if es_de_soporte(title, description, cfg):
        return "soporte"
    titulo = norm(title or "")
    objetivos = puestos_objetivo(cfg)
    de_datos =[t for nombre, terms in objetivos.items() if "datos" in norm(nombre) for t in terms]
    de_otros = [t for nombre, terms in objetivos.items() if "datos" not in norm(nombre) for t in terms]
    if find_term(titulo, de_otros):
        return "desarrollo"
    if find_term(titulo, de_datos):
        return "datos"
    senales = find_all(norm(f"{title or ''} {description or ''}"), stack_core(cfg).get("Datos/BI", []))
    return "datos" if len(senales) >= 2 else "desarrollo"


@lru_cache(maxsize=2048)
def _rx(term: str) -> re.Pattern:
    t = norm(term.strip())
    # Términos cortos (o que terminan en símbolo) van como palabra exacta; los largos aceptan sufijos
    # (ej. "desarroll" -> desarrollador, "senior" -> seniority).
    right = r"(?![a-z0-9])" if len(t) <= 5 or not t[-1].isalnum() or t in PALABRAS_EXACTAS else ""
    return re.compile(r"(?<![a-z0-9])" + re.escape(t) + right)


def find_term(text: str, terms) -> str | None:
    """El primer término que aparece en el texto como palabra (no como parte de otra), o None."""
    for term in terms:
        if term.strip() and _rx(term).search(text):
            return term.strip()
    return None


def find_all(text: str, terms) -> list:
    """Todos los términos que aparecen en el texto como palabra."""
    return [t.strip() for t in terms if t.strip() and _rx(t).search(text)]


# «Al menos 2 años», «minimum 3 years»: justo antes de la cifra, dice que es un piso de experiencia.
MINIMO_DE_ANIOS = r"(?:at least|minimum(?: of)?|minimo(?: de)?|al menos|como minimo|min\.)\s*$"
# «5+ años en el mercado», «8 años de trayectoria»: hablan de la empresa, no de lo que se pide.
ANIOS_DE_LA_EMPRESA = re.compile(
    r"\s*(?:de\s+experiencia\s+)?(?:en\s+el\s+(?:mercado|rubro|sector)|en\s+la\s+industria|de\s+trayectoria"
    r"|de\s+historia|in\s+the\s+(?:market|industry)|in\s+business)(?![a-z])"
)


def _menciones_anios(desc: str) -> list:
    """Cada «X años de experiencia» del texto como (años, inicio, fin). En un rango vale el mínimo («0 a 4» es 0);
    «hasta X años» no cuenta."""
    found = []
    rangos = []
    unidad = r"(?:anos?|years?|yrs?)(?![a-z])"  # «1 año», «2 años», «3 years»
    for m in re.finditer(rf"(\d{{1,2}})\s*(?:a|-|–|o|y|to)\s*(\d{{1,2}})\s*\+?\s*{unidad}", desc):
        ctx = desc[max(0, m.start() - 50): m.end() + 50]
        if "experien" in ctx:
            found.append((int(m.group(1)), m.start(), m.end()))
            rangos.append((m.start(), m.end()))
    for m in re.finditer(rf"(\d{{1,2}})\s*(\+)?\s*{unidad}", desc):
        if any(a <= m.start() < b for a, b in rangos):  # el tope de un rango ya contado
            continue
        before = desc[max(0, m.start() - 35): m.start()]
        if any(w in before for w in ("hasta", "menos de", "maximo")) or ANIOS_DE_LA_EMPRESA.match(desc, m.end()):
            continue
        ctx = desc[max(0, m.start() - 50): m.end() + 50]
        # «5+ years in analytics» o «al menos 2 años» hablan del candidato aunque no digan «experiencia»;
        # «10 años en el mercado» no.
        del_candidato = bool(m.group(2)) or bool(re.search(MINIMO_DE_ANIOS, before))
        if "experien" in ctx or del_candidato:
            found.append((int(m.group(1)), m.start(), m.end()))
    return [(n, a, b) for n, a, b in found if 0 <= n <= 10]


def years_required(desc: str) -> int | None:
    """Detecta 'X años de experiencia' como requisito. Ignora 'hasta X años' y lo marcado como deseable.

    Si el aviso dice que acepta sin experiencia (proyectos personales, pasantía…) devuelve 0, salvo que pida
    3 años o más en otra parte del texto: un requisito explícito pesa más que una frase de bienvenida. Una cifra
    en la misma oración que esa frase («3 años o proyectos equivalentes») no cuenta como requisito.
    """
    found = [(n, a, b) for n, a, b in _menciones_anios(desc) if not _es_deseable(desc, a, b)]
    if any(p in desc for p in ACEPTA_SIN_EXPERIENCIA):
        firmes = [n for n, a, b in found if not any(p in _oracion(desc, a, b) for p in ACEPTA_SIN_EXPERIENCIA)]
        return min(firmes) if firmes and min(firmes) >= 3 else 0
    return min(n for n, _, _ in found) if found else None


def years_deseables(desc: str) -> int | None:
    """Los años de experiencia que el aviso marca como deseables (no como requisito), o None."""
    found = [n for n, a, b in _menciones_anios(desc) if _es_deseable(desc, a, b)]
    return min(found) if found else None


def _califica(oracion: str, inicio: int, fin: int, terminos) -> int | None:
    """La distancia a la marca de `terminos` más cercana que califica a oracion[inicio:fin], o None si no hay.

    Una marca que va después califica sólo si cierra la frase («inglés avanzado (deseable)», «… es un plus.»):
    «5 años, preferentemente en banca» habla de la banca, no de los años. Una que va antes califica si la siguen dos
    puntos («Deseable: …») o si no hay una coma de por medio («Se valorará inglés avanzado»). «No excluyente» no es
    una marca de requisito.
    """
    mejor = None
    for t in terminos:
        for m in _rx(t).finditer(oracion):
            if norm(t).startswith("excluyente") and re.search(r"(?<![a-z])no\s+(?:es\s+)?$", oracion[:m.start()]):
                continue
            if m.start() >= fin:
                if not re.match(r"[\s)]*(?:[a-z]{1,10}\s*)?(?:[.,;)!\n]|$)", oracion[m.end():]):
                    continue
                distancia = m.start() - fin
            elif m.end() <= inicio:
                entre = oracion[m.end():inicio]
                if not entre.lstrip().startswith(":") and re.search(r"[,;]", entre):
                    continue
                distancia = inicio - m.end()
            else:
                continue
            if distancia <= DISTANCIA_MARCA and (mejor is None or distancia < mejor):
                mejor = distancia
    return mejor


FIN_DE_ORACION = re.compile(r"\.(?=\s|$)|\n")


def _limites_oracion(texto: str, inicio: int, fin: int) -> tuple:
    """(desde, hasta) de la oración que contiene texto[inicio:fin]: la cortan un salto de línea o un punto seguido de
    un espacio o del final («Node.js» o «ASP.NET» no la cortan)."""
    ant = texto.rfind("\n", 0, inicio)
    punto = texto.rfind(".", 0, inicio)
    while punto > ant and punto + 1 < len(texto) and not texto[punto + 1].isspace():
        punto = texto.rfind(".", 0, punto)
    m = FIN_DE_ORACION.search(texto, fin)
    return max(ant, punto) + 1, m.start() if m else len(texto)


def _es_deseable(texto: str, inicio: int, fin: int) -> bool:
    """True si lo que está en texto[inicio:fin] figura como deseable y no como requisito.

    Mira primero la oración (sin los paréntesis que hablan de otra cosa): manda la marca más cercana que lo califica,
    de deseable o de requisito (ver `_califica`). Si la oración no aclara, mira el título de la sección en la que está.
    Si nada aclara, es requisito.
    """
    ant, hasta = _limites_oracion(texto, inicio, fin)
    oracion = texto[ant:hasta]
    ini, fn = inicio - ant, fin - ant
    for m in re.finditer(r"\([^()]*\)", oracion):  # «(se valorará Java)» más adelante habla de otra cosa
        contiene = m.start() <= ini and fn <= m.end()
        pegado = 0 <= m.start() - fn <= 3  # «inglés avanzado (deseable)» sí lo califica
        if not (contiene or pegado):
            oracion = oracion[:m.start()] + " " * (m.end() - m.start()) + oracion[m.end():]
    a_deseable = _califica(oracion, ini, fn, DESEABLE)
    a_requisito = _califica(oracion, ini, fn, REQUISITO)
    if a_deseable is not None or a_requisito is not None:
        return a_requisito is None or (a_deseable is not None and a_deseable < a_requisito)
    for linea in reversed(texto[:ant].split("\n")[:-1][-15:]):  # el título de la sección, en las líneas anteriores
        linea = linea.strip(" \t•-*·")
        if not linea or not _es_titulo_de_seccion(linea):
            continue
        if find_term(linea, DESEABLE):
            return True
        if find_term(linea, REQUISITO):
            return False
    return False


def _es_titulo_de_seccion(linea: str) -> bool:
    """«Requisitos:», «Deseables», «Nice to have»: una línea que termina en dos puntos, o corta y que arranca con una
    marca de deseable o de requisito («Python deseable» es un ítem, no un título)."""
    if linea.endswith(":"):
        return True
    if len(linea.split()) > 4 or "," in linea or linea.endswith("."):
        return False
    return any(_rx(t).match(linea) for t in (*DESEABLE, *REQUISITO))


@lru_cache(maxsize=256)
def _patron_flexible(termino: str) -> re.Pattern:
    """Un término de varias palabras que acepta signos entre ellas («inglés: avanzado», «English (fluent)»)."""
    palabras = [re.escape(p) for p in norm(termino).split()]
    return re.compile(r"(?<![a-z0-9])" + r"[\s:()\-–/]+".join(palabras) + r"(?![a-z0-9])")


def exigencia_ingles(texto: str) -> tuple:
    """(término, deseable) de la exigencia de inglés avanzado o bilingüe del texto; (None, False) si no hay.

    Si alguna mención es requisito, gana esa; si todas son deseables, se devuelve la primera con deseable=True. Los
    rangos que arrancan en B2 («intermedio-avanzado») no cuentan.
    """
    limpio = RANGO_B2_A_AVANZADO.sub(lambda m: " " * len(m.group()), texto)  # mantiene las posiciones
    deseable = None
    for termino in INGLES_AVANZADO:
        for m in _patron_flexible(termino).finditer(limpio):
            if not _es_deseable(limpio, m.start(), m.end()):
                return termino, False
            deseable = deseable or termino
    return (deseable, True) if deseable else (None, False)


def requisito_en_texto(texto: str, terminos) -> str | None:
    """El primer término de la lista que figura en el texto como requisito (no como deseable), o None."""
    for t in terminos:
        for m in _rx(t).finditer(texto):
            if not _es_deseable(texto, m.start(), m.end()):
                return t
    return None


def modalidad(title: str, desc: str, loc: str, modality: str) -> tuple:
    """(remoto, remoto_total) leyendo el aviso completo además de lo que carga el portal (todo ya normalizado).

    «100% remoto» en el aviso vale más que la ciudad y que la modalidad del portal. «No es remoto» o «un día remoto»
    lo dejan en presencial o híbrido, y «soporte remoto» habla de la tarea, no de la modalidad.
    """
    texto = REMOTO_TAREA.sub(" ", f"{title}\n{desc}")
    negado = bool(NO_REMOTO.search(texto))
    texto = NO_REMOTO.sub(" presencial ", texto)
    algunos_dias = bool(DIAS_REMOTOS.search(texto))
    texto = DIAS_REMOTOS.sub(" hibrido ", texto)
    if REMOTO_TOTAL.search(texto) or (REMOTO_GENERICO.search(texto) and not OTRA_MODALIDAD.search(texto)):
        return True, True
    if negado or algunos_dias:
        return False, False
    portal = REMOTO_TAREA.sub(" ", f"{loc} {modality} {title}")
    remoto = bool(find_term(portal, REMOTO))
    otra = bool(find_term(texto, HIBRIDO) or find_term(portal, PRESENCIAL))
    return remoto, remoto and not otra


def _sin_contenidos(terminos: list) -> list:
    """Saca los términos que están dentro de otro de la lista («.net» si también está «asp.net»)."""
    return [t for t in terminos if not any(t != o and norm(t) in norm(o) for o in terminos)]


def _oracion(texto: str, inicio: int, fin: int) -> str:
    """La oración (hasta el punto o el salto de línea más cercano) que contiene texto[inicio:fin]."""
    ant, hasta = _limites_oracion(texto, inicio, fin)
    return texto[ant:hasta]


def dias_desde(fecha, hoy: date | None = None) -> int | None:
    """Días desde una fecha ISO («2026-11-02» o con hora). None si falta o no se entiende; nunca negativo."""
    if not fecha:
        return None
    try:
        dia = datetime.fromisoformat(str(fecha)[:19]).date() if "T" in str(fecha) else date.fromisoformat(str(fecha)[:10])
    except ValueError:
        return None
    return max(0, ((hoy or date.today()) - dia).days)


def _nucleo_distintivo(texto: str, stack: dict) -> list:
    """Tecnologías del stack propio que prueban un puesto de tu palo (sin SQL, HTML ni REST, que son genéricas)."""
    return [n for n, aliases in stack.items() if n not in STACK_CORE_NO_DISTINTIVO and find_term(texto, aliases)]


def _is_mostly_english(text: str) -> bool:
    if len(text) < 120:
        return False
    es_hits = sum(1 for w in (" de ", " la ", " el ", " en ", " con ", " para ", " que ", " por ", " los ", " las ") if w in text)
    en_hits = sum(1 for w in (" the ", " and ", " with ", " for ", " you ", " our ", " will ", " work ", " team ", " experience ") if w in text)
    return en_hits >= 5 and en_hits > es_hits * 2


def evaluate(job: dict, cfg: dict) -> dict:
    """Filtra y puntúa una oferta contra el perfil: puntaje, motivos, descarte, etiqueta y perfil."""
    f = cfg["filtros"]
    extra = job.get("extra") or {}
    parcial = bool(extra.get(DESC_PARCIAL))  # el fragmento del listado no cuenta: decide el título y la zona
    descripcion = "" if parcial else job.get("description")
    title = norm(job.get("title"))
    desc = norm(descripcion)
    # Con solo el título y la zona (sin aviso o con el fragmento del listado) descartan únicamente las exclusiones
    # explícitas: seniority, puesto no IT, tecnología ajena o zona. Lo que no se sabe se confirma pidiendo el aviso.
    solo_titulo = not desc.strip()
    incompleta = not solo_titulo and bool(extra.get(DESC_INCOMPLETA))  # no descarta por lo que falta del aviso
    sin_aviso = solo_titulo or incompleta
    loc = norm(job.get("location"))
    modality = norm(job.get("modality"))
    reasons = []
    exclude = None

    def add(points: int, text: str) -> None:
        """Suma un motivo (puntos y texto) a la lista de la oferta."""
        reasons.append({"p": points, "t": text})

    # Los avisos funcionales y los de soporte técnico siguen otras reglas (sin stack de desarrollo): ver FUNCIONAL_* y
    # SOPORTE_* más arriba. Un título funcional manda sobre uno de soporte, salvo que nombre un puesto de soporte técnico.
    funcional = es_de_funcional(job.get("title"), descripcion, cfg)
    soporte = not funcional and es_de_soporte(job.get("title"), descripcion, cfg)
    propio = funcional or soporte  # un perfil opcional, con reglas propias

    full = f"{title} {desc}"
    if funcional:
        matched_core = [name for name, aliases in habilidades_funcional(cfg).items() if find_term(full, aliases)]
        matched_comp = []
    elif soporte:
        matched_core = [name for name, aliases in habilidades_soporte(cfg).items() if find_term(full, aliases)]
        matched_comp = []
    else:
        matched_core = [name for name, aliases in stack_core(cfg).items() if find_term(full, aliases)]
        matched_comp = [name for name, aliases in STACK_COMPLEMENTARIO.items() if find_term(full, aliases)]
    matched = matched_core + matched_comp

    # Tecnologías de desarrollo web/datos/cloud del candidato para validar si la oferta es de su perfil
    has_primary_dev_stack = not propio and any(k not in STACK_CORE_NO_PRIMARIO for k in matched_core)

    # ---------- exclusiones duras ----------
    # 1. Seniority alto o Semi-Senior en el título
    hit = find_term(title, f["excluir_titulo"])
    if hit:
        exclude = f"Seniority excluido en el título («{hit}»)"

    # 1 bis. Empresa de tu lista negra
    if not exclude:
        excluida = empresa_excluida(job.get("company"), cfg)
        if excluida:
            exclude = f"Empresa de tu lista negra («{excluida}»)"

    # 2. Títulos no técnicos o no IT
    if not exclude and funcional:
        hit = find_term(title, FUNCIONAL_TITULO_NO_IT) or (
            not find_term(title, FUNCIONAL_MARCAS_IT) and find_term(title, FUNCIONAL_RUBROS))
        if hit:
            exclude = f"Es un puesto de analista de otro rubro, no de sistemas («{hit}»)"
    elif not exclude and soporte:
        hit = find_term(title, SOPORTE_TITULO_NO_IT)
        if hit:
            exclude = f"No es un puesto de soporte IT («{hit}»)"
    elif not exclude:
        hit = find_term(title, f["titulo_no_tecnico"])
        if hit:
            exclude = f"No es un puesto de desarrollo («{hit}»)"

    # 3. Tecnología o rubro en el título que no coincide con el perfil del candidato (.NET, Java, Angular, SAP, PLC, Soporte, etc.)
    ajeno_con_stack_propio = None  # tecnología ajena en el título junto a una de tu stack: se conserva, con penalización
    if not exclude and funcional:
        hit = find_term(title, FUNCIONAL_ERP)
        if hit:
            exclude = f"Funcional de ERP (SAP u otro), fuera de tu perfil («{hit}»)"
        else:
            hit = find_term(title, stack_ajeno(cfg))
            if hit:
                exclude = f"Pide tecnología/rubro ajeno a tu CV en el título («{hit}»)"
    elif not exclude and soporte:
        hit = find_term(title, SOPORTE_TITULO_AJENO)
        if hit:
            exclude = f"Puesto de soporte fuera de tu perfil («{hit}»)"
        elif find_term(title, SOPORTE_NIVEL_2) and not find_term(title, SOPORTE_NIVEL_1):
            exclude = "Soporte de nivel 2 o superior (buscás un primer empleo)"
    elif not exclude:
        ajenos_titulo = _sin_contenidos(find_all(title, stack_ajeno(cfg)))
        hit_foreign_title = ajenos_titulo[0] if ajenos_titulo else None
        if hit_foreign_title and not has_primary_dev_stack:
            exclude = f"Pide tecnología/rubro ajeno a tu CV en el título («{hit_foreign_title}»)"
        elif hit_foreign_title and (hit_foreign_title in TITULO_AJENO_DURO or len(ajenos_titulo) >= 2):
            # «Frontend (React y/o Angular)» no es un puesto centrado en Angular: el título también pide tu stack. Sí
            # lo es si nombra más tecnologías ajenas que tuyas («PL/SQL – Oracle Forms – JavaScript»).
            sin_ajenos = title
            for t in ajenos_titulo:
                sin_ajenos = _rx(t).sub(" ", sin_ajenos)
            propio_en_titulo = _nucleo_distintivo(sin_ajenos, stack_core(cfg))
            if propio_en_titulo and len(propio_en_titulo) >= len(ajenos_titulo):
                ajeno_con_stack_propio = hit_foreign_title
            else:
                exclude = f"Puesto centrado en «{hit_foreign_title}» (no coincide con tu stack principal)"

    # Un título que nombra uno de tus puestos objetivo («Business Intelligence Analyst») es de IT aunque no use
    # ninguna de las palabras técnicas de la lista.
    puesto = next((n for n, terms in puestos_objetivo(cfg).items() if find_term(title, terms)), None)
    en_desc = [t for t in f["palabras_tecnicas"] if norm(t).strip() not in PALABRAS_TECNICAS_SOLO_TITULO]
    it_extra = bool(find_term(title, PUESTOS_IT_EXTRA)
                    or (find_term(title, PUESTOS_CALIDAD) and (sin_aviso or find_term(desc, en_desc))))
    if (not exclude and not propio and not puesto and not find_term(title, f["palabras_tecnicas"])
            and not it_extra):
        if not (find_term(title, f["senales_junior"]) and find_term(desc, en_desc)):
            exclude = "No parece un puesto de desarrollo / IT"

    # 4. Seniority según metadatos del portal (Get on Board, LinkedIn)
    sen_id = extra.get("seniority_id")
    if not exclude and sen_id in (3, 4, 5):
        exclude = f"Seniority {extra.get('nivel', 'Semi Senior / Senior')} según el portal"

    sen_txt = norm(extra.get("seniority_text", ""))
    if not exclude and sen_txt:
        if any(k in sen_txt for k in ("intermedio", "mid-senior", "mid senior", "mid level", "semi senior", "semisenior", "senior", "director", "ejecutivo", "lead")):
            exclude = f"Seniority no junior según el portal («{extra.get('seniority_text')}»)"

    # 5. Señal de Junior / Trainee / Pasante / Estudiante / Primer Empleo. Sin ella el aviso no se descarta si es
    #    claramente de tu stack: muchas empresas piden perfil inicial sin escribir «junior» (se marca «revisá el nivel»).
    years = years_required(desc)
    years_valorados = years_deseables(desc) if years is None else None
    has_jr_title = bool(find_term(title, f["senales_junior"])) or bool(NIVEL_INICIAL_EN_TITULO.search(title))
    senales_desc = [s for s in f["senales_junior"] if s not in SENALES_JUNIOR_SOLO_TITULO]
    has_jr_desc = (bool(find_term(desc, senales_desc + list(SENALES_JUNIOR_EN_DESCRIPCION)))
                   or any(p in desc for p in ACEPTA_SIN_EXPERIENCIA)
                   or (soporte and bool(find_term(full, SOPORTE_NIVEL_1))))  # «Soporte N1» es el nivel de entrada
    has_jr_portal = (sen_id in (1, 2)) or any(k in sen_txt for k in ("sin experiencia", "practicas", "entry", "intern"))
    has_jr_exp = (years is not None and years <= 1) or (years_valorados is not None and years_valorados <= 1)
    nivel_no_declarado = False
    if not exclude and not (has_jr_title or has_jr_desc or has_jr_portal or has_jr_exp):
        stack = stack_core(cfg)
        # Un puesto funcional o de soporte sin nivel declarado se conserva (el título ya dice que es de tu perfil):
        # se marca «revisá el nivel».
        es_de_tu_palo = propio or len(_nucleo_distintivo(full, stack)) >= 2 or bool(_nucleo_distintivo(title, stack))
        senior_en_desc = find_term(desc, SENIOR_EN_DESCRIPCION)
        # Con años explícitos deciden los años (paso 6); sin cifra, «experiencia comprobable» ya dice que no es de entrada.
        exp_comprobable = requisito_en_texto(desc, EXPERIENCIA_COMPROBABLE) if years is None else None
        if senior_en_desc:
            exclude = f"El aviso pide perfil senior («{senior_en_desc}»)"
        elif exp_comprobable:
            exclude = f"Pide experiencia previa («{exp_comprobable}») y no dice que acepte perfiles iniciales"
        elif es_de_tu_palo or sin_aviso:  # sin el aviso completo, que no diga el nivel no es motivo para descartar
            nivel_no_declarado = True
        else:
            exclude = "No está orientada a perfiles Junior / Trainee / Estudiantes"

    # 6. Años de experiencia o mención explícita de Semi Senior en la descripción
    if not exclude and years is not None and years >= 3:
        exclude = f"Exige {years}+ años de experiencia (buscás primer empleo / trainee / junior)"
    aplica_igual = years == 2 or bool(ajeno_con_stack_propio)  # no se excluye: se avisa que conviene postular igual

    if not exclude and any(k in desc for k in (
        "semi senior", "semisenior", "semi-senior", "perfil ssr", "desarrollador ssr", "programador ssr",
        "jr/ssr", "jr / ssr", "jr o ssr", "jr a ssr",
    )):
        exclude = "El texto del aviso indica perfil Semi Senior (SSR)"

    # 7. Ubicación: Argentina. Un remoto desde el exterior se acepta si dice que admite Argentina/LATAM.
    is_remote, remoto_total = modalidad(title, desc, loc, modality)

    pais_extranjero = find_term(f"{loc} {title}", PAISES_EXTRANJEROS)
    countries = extra.get("countries")
    # Un aviso abierto en varios países que incluye Argentina ("Argentina / Perú") se puede tomar desde acá.
    incluye_argentina = bool(find_term(loc, EN_ARGENTINA)) or (countries is not None and "Argentina" in countries)
    fuera_de_argentina = not incluye_argentina and (bool(pais_extranjero) or countries is not None)
    remoto_exterior = False
    if not exclude and fuera_de_argentina:
        lugar = pais_extranjero.title() if pais_extranjero else (", ".join(countries) or "Exterior")
        residencia = find_term(full, EXIGE_RESIDENCIA)
        if residencia:
            exclude = f"Exige residir/trabajar en otro país («{residencia}», {lugar})"
        elif not remoto_total:
            exclude = f"Presencial/híbrido fuera de Argentina ({lugar})"
        elif not sin_aviso and not find_term(full, ACEPTA_ARGENTINA):
            exclude = f"Remoto desde el exterior sin aclarar que acepta Argentina/LATAM ({lugar})"
        else:
            remoto_exterior = True

    # 8. Presencial o híbrido fuera de Buenos Aires (CABA / GBA)
    if not exclude and not is_remote:
        far_local = find_term(loc, PROVINCIAS_LEJANAS)
        if far_local:
            exclude = f"Presencial/híbrido fuera de Buenos Aires ({far_local.title()})"

    # 9. Inglés avanzado / bilingüe como requisito, o aviso íntegro en inglés que no acepta Argentina. En una pasantía o
    #    un trainee el inglés exigido no descarta (resta fuerte); deseable, o un aviso en inglés desde Argentina, resta.
    ingles_pasantia = ingles_deseable = aviso_en_ingles = None
    if not exclude:
        hit_eng, eng_deseable = exigencia_ingles(full)
        if hit_eng and eng_deseable:
            ingles_deseable = hit_eng
        elif hit_eng and find_term(title, ES_PASANTIA):
            ingles_pasantia = hit_eng
        elif hit_eng:
            exclude = f"Exige inglés avanzado/bilingüe («{hit_eng}»; tu CV indica B2 lectura técnica)"
        if not exclude and not sin_aviso and _is_mostly_english(desc):  # de un fragmento no se sabe el idioma
            if incluye_argentina or find_term(full, ACEPTA_ARGENTINA):
                aviso_en_ingles = True
            else:
                exclude = "Aviso redactado íntegramente en inglés sin aclarar que acepta Argentina (contractor internacional)"

    # 10. Descripción de soporte / mesa de ayuda / hardware o stack excluyente que no manejás
    if not exclude:
        # El funcional suma las suyas a las de desarrollo (zona, mesa de ayuda, hardware), salvo la frase que
        # justamente lo admite («no son puestos para perfiles de desarrollo»).
        excluyentes = (DESC_EXCLUYENTES_FUNCIONAL if funcional else SOPORTE_DESC_EXCLUYENTES if soporte
                       else DESC_EXCLUYENTES_NO_DEV)
        hit_nodev = find_term(desc, excluyentes)
        if hit_nodev:
            exclude = f"No aplicable a tu perfil («{hit_nodev}»)"

    if not exclude and desc and not propio:
        hit_strict_foreign = find_all(desc, DESC_STACK_AJENO_ESTRICTO)
        # Si pide explícitamente .NET, Java/Spring, Angular, SAP, GeneXus, etc. y NO menciona Node, React, Python ni JS
        if hit_strict_foreign and not any(k in matched_core for k in ("Node.js", "Express", "React", "Python", "Django")):
            exclude = "Pide stack que no manejás (" + ", ".join(hit_strict_foreign[:3]) + ")"

    # Regla de portfolio: tiene que mencionar tecnología de tu stack core o encajar con uno de tus puestos objetivo. Una
    # búsqueda de entrada de IT sin stack no se descarta: el título tiene que ser de IT y, si es un junior o trainee
    # suelto, el aviso no tiene que pedir tecnologías ajenas ni infraestructura. Una base de talentos o un programa de
    # graduados enumera áreas («SAP, RPA, Data, Desarrollo»): ahí nombrar una ajena no la vuelve un puesto de esa.
    titulo_it = bool(puesto or find_term(title, f["palabras_tecnicas"]) or it_extra)
    sin_stack = not find_term(desc, stack_ajeno(cfg)) and not find_term(desc, FUNCIONAL_DESC_INFRA)
    busqueda_inicial = titulo_it and (bool(find_term(full, BUSQUEDA_INICIAL))
                                      or (sin_stack and (has_jr_title or has_jr_desc or has_jr_portal)))
    if (not exclude and not sin_aviso and not propio and not has_primary_dev_stack and not puesto
            and not busqueda_inicial):
        exclude = "No menciona tecnologías de tu stack ni encaja con tus puestos objetivo (Desarrollo, Datos/BI, Cloud)"

    # ---------- puntaje ----------
    score = 35

    if parcial:
        add(0, "Solo se evaluaron el título y la zona: el aviso completo todavía no se bajó")
    elif solo_titulo:
        add(0, "Sin descripción: solo se evaluaron el título y la zona")
    elif incompleta:
        add(0, "Descripción incompleta: no se pudo bajar el aviso completo, así que no se descarta por lo que falta")

    if has_jr_title:
        score += 25
        add(25, "Junior / Trainee / Pasante en el título")
    elif sen_id in (1, 2):
        score += 25
        add(25, "El portal la marca como Junior / Sin experiencia")
    elif has_jr_desc:
        score += 15
        add(15, "Menciona perfil junior / estudiante en la descripción")

    if any(p in desc for p in ACEPTA_SIN_EXPERIENCIA):
        score += 10
        add(10, "Acepta experiencia académica / proyectos / primer empleo")

    if years == 1:
        add(0, "Piden hasta 1 año de experiencia (podés postular con tus proyectos)")
    elif years == 2:
        score -= 10
        add(-10, "Piden 2 años de experiencia: aplicá igual, destacando tus proyectos")
    elif years_valorados is not None and years_valorados >= 2:
        pts = 10 if years_valorados >= 3 else 5
        score -= pts
        add(-pts, f"Valoran {years_valorados} años de experiencia, pero no es requisito")

    if nivel_no_declarado and incompleta:  # no es que no lo diga: no se pudo leer el aviso entero
        add(0, "No se sabe el nivel (el aviso está incompleto): confirmá que aceptan perfiles iniciales")
    elif nivel_no_declarado and solo_titulo:  # no se descarta (se pide el aviso), pero tampoco se muestra a ciegas
        score -= 15
        add(-15, "Sin el aviso completo no se sabe el nivel: confirmá que aceptan perfiles iniciales")
    elif nivel_no_declarado:
        score -= 15
        add(-15, "No dice el nivel (ni junior ni años de experiencia): confirmá que aceptan perfiles iniciales")
    if ajeno_con_stack_propio:
        score -= 10
        add(-10, f"El título pide también «{ajeno_con_stack_propio}», que no está en tu CV: aplicá igual si dominás lo otro")

    dias = dias_desde(job.get("published_at"))
    if dias is not None:
        if dias <= DIAS_MUY_FRESCA:
            score += 8
            add(8, "Publicada hoy o ayer: postularte temprano mejora tus chances")
        elif dias <= DIAS_FRESCA:
            score += 4
            add(4, f"Publicada hace {dias} días: todavía estás a tiempo de ser de los primeros")
        elif dias >= DIAS_VIEJA:
            score -= 10
            add(-10, f"Publicada hace {dias} días: puede estar cubierta o abierta sin urgencia")

    if matched_core:
        if funcional:
            pts = min(FUNCIONAL_TOPE_HABILIDADES, FUNCIONAL_PUNTOS_POR_HABILIDAD * len(matched_core))
            motivo = "Coincide con lo que tu CV aporta a un puesto funcional: "
        elif soporte:
            pts = min(SOPORTE_TOPE_HABILIDADES, SOPORTE_PUNTOS_POR_HABILIDAD * len(matched_core))
            motivo = "Coincide con lo que sabés de soporte y hardware: "
        else:
            pts = min(35, 7 * len(matched_core))
            motivo = "Coincide con tu stack principal: "
        score += pts
        add(pts, motivo + ", ".join(matched_core))
    if matched_comp:
        pts = min(9, 3 * len(matched_comp))
        score += pts
        add(pts, "Herramientas de tu CV: " + ", ".join(matched_comp))

    # En soporte «Android» o «iOS» no restan, y en funcional el stack del equipo de desarrollo tampoco: sí el ERP.
    if funcional:
        foreign_desc = find_all(desc, FUNCIONAL_ERP)
    else:
        foreign_desc = [] if soporte else find_all(desc, f["tecnologias_ajenas"])
    if foreign_desc:
        pts = min(9, 3 * len(foreign_desc))
        score -= pts
        add(-pts, "También mencionan: " + ", ".join(foreign_desc[:5]))

    if ingles_pasantia:
        score -= 20
        add(-20, f"Piden inglés avanzado («{ingles_pasantia}»): por ser pasantía o trainee se muestra igual")
    elif ingles_deseable:
        score -= 5
        add(-5, f"Valoran inglés avanzado («{ingles_deseable}»), pero no es requisito")
    if aviso_en_ingles:
        score -= 10
        add(-10, "Aviso escrito en inglés: la entrevista y el trabajo pueden ser en inglés")

    jornada = find_term(f"{title} {desc} {modality}", JORNADA_PARCIAL)
    if jornada:
        score -= 10
        add(-10, f"Jornada parcial o freelance («{jornada}»): preferís full time")

    if is_remote:
        score += 10
        add(10, "Modalidad remota")
    if remoto_exterior:
        score -= 5
        add(-5, "Remoto desde el exterior (acepta Argentina/LATAM)")
    if find_term(loc, f["zona_sur"]):
        score += 15
        add(15, "En Zona Sur, cerca tuyo")
    elif find_term(loc, f["zona_preferida"]):
        score += 12
        add(12, "En CABA")
    elif find_term(loc, f["gba_lejano"]):
        far = find_term(loc, f["gba_lejano"])
        score -= 12
        add(-12, f"GBA alejado de Zona Sur ({far.title()})")
    elif "buenos aires" in loc or "gba" in loc:
        score += 5
        add(5, "Buenos Aires / AMBA")
    elif countries and "Argentina" in countries:
        score += 5
        add(5, "Argentina")

    score = max(0, min(100, score))
    if exclude:
        reasons.insert(0, {"p": None, "t": "Filtrada: " + exclude})
    if exclude:
        etiqueta = None
    elif aplica_igual:
        etiqueta = "aplicá igual"
    elif nivel_no_declarado:
        etiqueta = "revisá el nivel"
    else:
        etiqueta = "encaja"
    return {"score": score, "reasons": reasons, "excluded": bool(exclude), "exclude_reason": exclude,
            "matched_stack": matched, "etiqueta": etiqueta,
            "perfil": perfil_de_oferta(job.get("title"), descripcion, cfg)}
