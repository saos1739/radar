"""Modo demo: un panel con ofertas ficticias para mostrar la herramienta sin datos personales.

`python -m radar panel --demo` arma una base descartable en la carpeta temporal (nunca toca la real),
no lee el CV ni el .env, y bloquea la búsqueda, la IA (cartas y CVs), los avisos y la configuración.
Las empresas, avisos y personas son inventados; los links apuntan a example.com.
"""

import gc
import json
import os
import tempfile
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

from . import db, scoring

PUERTO = 5051  # distinto del panel real (5050) para poder tener los dos abiertos
RUTA_BASE = Path(tempfile.gettempdir()) / "radar-empleo-demo" / "demo.db"
CANDIDATA = "Ana Demo"
CONTACTO = "ana.demo@example.com | +54 9 11 5555-0000"

# Lo que la página «Respuestas» muestra en la demo, en lugar de `candidato` de tu perfil/candidato.json.
CANDIDATO_DEMO = {
    "zona": "Lanús, con fácil acceso a CABA",
    "disponibilidad": "Inmediata",
    "modalidades_aceptadas": "Presencial, híbrido o remoto",
    "jornada": "Full time",
    "ingles": "Intermedio (B1)",
    "formacion": "Tecnicatura en Programación (en curso, último año)",
    "experiencia": "Sin experiencia laboral formal en IT todavía: proyectos personales con React, Node.js y Python en "
                   "mi GitHub",
}


def _dia(dias_atras: int) -> str:
    return (date.today() - timedelta(days=dias_atras)).isoformat()


def _momento(dias_atras: int) -> str:
    return (datetime.now() - timedelta(days=dias_atras)).isoformat(timespec="seconds")


def _razones(*pares) -> list:
    return [{"p": p, "t": t} for p, t in pares]


_CARTA = f"""Estimado equipo de selección de {{empresa}}:

Me presento: soy {CANDIDATA}, desarrolladora junior con foco en JavaScript (React y Node.js) y Python. Vi la búsqueda de {{puesto}} y me interesó porque el stack coincide con el de mis proyectos personales, donde armé una API REST con Express, un front en React y una base SQL.

Busco mi primer empleo en IT, con ganas de aprender del equipo y aportar desde el primer día. Quedo a disposición para ampliar cualquier punto.

Saludos,
{CANDIDATA}
{CONTACTO}"""

_MENSAJE = ("Hola, un gusto. Vi la búsqueda de {puesto} en {empresa} y me postulé. "
            "Soy desarrolladora junior (React, Node.js, Python); te comparto mi GitHub: github.com/ana-demo. ¡Gracias!")

_PREGUNTAS = [
    {"pregunta": "Contanos un proyecto del que estés orgullosa.",
     "respuesta": "Mi API de turnos: modelé la base, escribí los tests y la desplegué. Aprendí a priorizar y a pedir feedback."},
    {"pregunta": "¿Cómo manejás un bug que no podés reproducir?",
     "respuesta": "Reviso logs, acoto el caso mínimo, escribo un test que falle y recién ahí lo arreglo."},
]


# Preparación de la entrevista de ejemplo: lo que devolvería `ai.write_letter`, con datos inventados.
ENTREVISTA_DEMO = {
    "speech": f"Hola, soy {CANDIDATA}. Estoy terminando mi formación como desarrolladora full stack y busco mi primer "
              "empleo en IT. Trabajo sobre todo con React y Node.js: mi proyecto más completo es una API de turnos con "
              "Express y PostgreSQL, con tests y desplegada, y un panel en React que la consume con formularios validados. "
              "Lo armé en un equipo de "
              "formación donde trabajábamos con pull requests y revisión de código, algo que vi que ustedes también "
              "valoran. Me interesa este puesto porque el producto es justamente de gestión de turnos y porque quiero "
              "aprender en un equipo chico, donde pueda aportar desde el primer día, hacer preguntas y crecer con feedback "
              "constante.",
    "investigar": [
        "Qué resuelve su producto de turnos y para qué clientes (su sitio y la sección de casos de éxito).",
        "Cómo es el equipo de desarrollo y qué stack usan además de Next.js (LinkedIn de la empresa y del equipo).",
        "Si tienen noticias recientes: lanzamientos, rondas de inversión o nuevos mercados (sus redes y LinkedIn).",
    ],
    "preguntas_para_hacer": [
        "¿Cómo es el acompañamiento de una persona junior en los primeros meses?",
        "¿Cómo se organizan las revisiones de código y el despliegue en el equipo?",
        "¿Qué desafío técnico del producto les gustaría que encare quien entre?",
    ],
}

# CV de base ficticio de la demo: contra éste se calcula la cobertura de palabras clave (nunca se lee tu cv.md).
CV_BASE_DEMO = f"""# CV — {CANDIDATA}

## Stack
JavaScript, TypeScript, React, Node.js, Express, Python, Flask, SQL, PostgreSQL, Git/GitHub, Postman, Jest.

## Proyectos
- API de turnos (Node.js, Express, PostgreSQL). - Panel de reservas (React).
"""

# Silueta dibujada para mostrar la foto en la demo: nunca una foto real.
FOTO_DEMO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 112 136" role="img" aria-label="Foto ficticia">
<rect width="112" height="136" fill="#dbe4ee"/><circle cx="56" cy="50" r="24" fill="#9fb3c8"/>
<path d="M14 136c4-30 22-46 42-46s38 16 42 46z" fill="#9fb3c8"/>
<text x="56" y="128" font-family="Arial" font-size="9" text-anchor="middle" fill="#52606d">FOTO FICTICIA</text></svg>"""

# El CV principal de la demo: una ubicación inventada y una hoja dibujada, nunca tu PDF.
CV_PRINCIPAL = Path("Documentos/CV/Ana_Demo_CV.pdf")
CV_PRINCIPAL_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 595 842" role="img" aria-label="CV ficticio">
<rect width="595" height="842" fill="#ffffff"/><g font-family="Arial" fill="#1d2433">
<text x="50" y="80" font-size="28" font-weight="bold">{CANDIDATA}</text>
<text x="50" y="104" font-size="14" fill="#52606d">Desarrolladora junior · React, Node.js y Python</text>
<text x="50" y="124" font-size="11" fill="#52606d">{CONTACTO}</text>
<text x="50" y="176" font-size="15" font-weight="bold">Proyectos</text>
<text x="50" y="200" font-size="12">API de turnos: Node.js, Express y PostgreSQL, con tests y desplegada.</text>
<text x="50" y="220" font-size="12">Panel de reservas: front en React que consume la API, con formularios validados.</text>
<text x="50" y="266" font-size="15" font-weight="bold">Conocimientos</text>
<text x="50" y="290" font-size="12">JavaScript, TypeScript, React, Node.js, Express, Python, Flask, SQL, Git/GitHub, Postman y Jest.</text>
<text x="50" y="336" font-size="15" font-weight="bold">Formación</text>
<text x="50" y="360" font-size="12">Curso de Desarrollo Web Full Stack, Instituto de ejemplo (2025-2026).</text></g>
<text x="298" y="810" font-family="Arial" font-size="11" text-anchor="middle" fill="#9aa3b8">CV FICTICIO</text></svg>"""

# CV adaptado de ejemplo (oferta de Río Digital): lo que devolvería `ai.tailor_cv`, con datos inventados.
ENCABEZADO_CV = {"nombre": CANDIDATA,
                 "datos": ["Buenos Aires, Argentina", "+54 9 11 5555-0000", "ana.demo@example.com", "github.com/ana-demo"]}

CV_DEMO = {
    "idioma": "es",
    "titulo": "Desarrolladora Full Stack Jr | React · Node.js · SQL",
    "resumen": "Desarrolladora Full Stack junior con proyectos en React y Node.js que consumen y exponen APIs REST sobre "
               "bases SQL. Acostumbrada a trabajar con revisión de código, Git y tests. Busco mi primer empleo en un "
               "equipo de producto donde aprender y aportar desde el primer día.",
    "habilidades": [
        {"grupo": "Frontend", "items": ["React", "JavaScript", "HTML/CSS"]},
        {"grupo": "Backend", "items": ["Node.js", "Express", "APIs REST", "Python"]},
        {"grupo": "Bases de datos", "items": ["PostgreSQL", "SQL"]},
        {"grupo": "Herramientas", "items": ["Git/GitHub", "Postman", "Jest"]},
    ],
    "experiencia": [
        {"puesto": "Desarrolladora Full Stack", "organizacion": "Proyecto final del curso de desarrollo web",
         "periodo": "2026", "detalle": "Proyecto en equipo de formación, no fue un empleo.",
         "vinetas": ["Desarrollé la API REST con Node.js y Express y el front en React.",
                     "Trabajamos con pull requests y revisión de código entre compañeros."]},
    ],
    "proyectos": [
        {"nombre": "API de turnos", "contexto": "Node.js, Express, PostgreSQL",
         "vinetas": ["Modelé la base de datos, escribí los tests y la desplegué.",
                     "Gestión de turnos con usuarios, horarios y recordatorios."]},
        {"nombre": "Panel de reservas", "contexto": "React",
         "vinetas": ["Front que consume la API de turnos, con formularios validados."]},
    ],
    "formacion": [{"titulo": "Curso de Desarrollo Web Full Stack", "institucion": "Instituto de ejemplo",
                   "periodo": "2025-2026"}],
    "certificaciones": ["Fundamentos de bases de datos (curso de ejemplo)"],
    "idiomas": ["Inglés intermedio (B2)"],
    "requisitos_faltantes": ["Next.js: no figura en tu CV (tu base en React te sirve para aprenderlo rápido)",
                             "Docker (deseable): no figura en tu CV"],
    "cambios": ["Puse primero el stack que pide el aviso (React, Node.js y PostgreSQL).",
                "Destaqué la API de turnos porque el producto es de gestión de turnos.",
                "Dejé afuera Python y Flask del resumen: el aviso no los pide.",
                "Apliqué las pautas de HiringRoom: puestos y formación con nombres claros y la ubicación visible."],
    "foto": {"conviene": True, "motivo": "Es una empresa local y HiringRoom muestra la foto en la tarjeta del candidato."},
    "programa": {"clave": "hiringroom", "nombre": "HiringRoom", "tipo": "ats", "metodo": "pagina",
                 "evidencia": "la página del aviso enlaza a hiringroom.com", "pagina": "descargada"},
    "alertas": [],
    "modelo": "ejemplo (modo demo)",
}


def _ia(veredicto, puntaje, resumen, seniority, modalidad, a_favor, en_contra, consejo, faltantes=None) -> dict:
    return {"veredicto": veredicto, "puntaje": puntaje, "resumen": resumen, "seniority_real": seniority,
            "modalidad": modalidad, "a_favor": a_favor, "en_contra": en_contra,
            "requisitos_faltantes": faltantes or [], "consejo": consejo}


# Cada oferta: lo que guarda el panel. `dias` es la antigüedad de la publicación; `estado_hace` cuándo se marcó el estado.
OFERTAS = [
    # ---- Desarrollo, nuevas ----
    dict(uid="demo-001", fuente="getonbrd", titulo="Desarrollador/a Full Stack Jr (React + Node.js)", empresa="Aurora Tech",
         lugar="Remoto (Argentina)", modalidad="Remoto", sueldo="USD 1.200 - 1.600", dias=0, perfil="desarrollo", puntaje=88,
         etiqueta="encaja", postulantes=14,
         razones=_razones((25, "Stack propio: React, Node.js, SQL"), (15, "Busca perfil junior"), (10, "Remoto en Argentina"),
                          (8, "Publicada hoy")),
         descripcion="Sumamos una persona junior al equipo de producto. Vas a desarrollar pantallas en React y endpoints en "
                     "Node.js con Express, escribir tests y participar de las revisiones de código.\n\nRequisitos: JavaScript, "
                     "React, Node.js, SQL básico, Git. Se valora TypeScript, Next.js y Docker. Sin experiencia previa "
                     "excluyente.",
         ia=_ia("postular", 91, "Encaja con tu stack: React y Node.js son tu núcleo y piden perfil junior, remoto en Argentina.",
                "Junior", "Remoto", ["Stack idéntico al de tus proyectos", "No exige experiencia previa", "Remoto en tu país"],
                ["Piden inglés para leer documentación"], "Destacá tu API REST y mencioná que ya trabajaste con tests.",
                ["Next.js y Docker (deseables)"])),
    dict(uid="demo-002", fuente="bumeran", titulo="Frontend Developer Jr (React / TypeScript)", empresa="Nimbo Cloud",
         lugar="CABA", modalidad="Híbrido", dias=1, perfil="desarrollo", puntaje=82, etiqueta="encaja", postulantes=37,
         preguntas=True,
         razones=_razones((25, "Stack propio: React, TypeScript"), (15, "Busca perfil junior"), (8, "Zona preferida: CABA"),
                          (8, "Publicada ayer")),
         descripcion="Equipo de producto busca un/a frontend junior para trabajar sobre un panel de métricas. "
                     "React, TypeScript, consumo de APIs REST y buenas prácticas de CSS. Modalidad híbrida, 2 días en oficina."),
    dict(uid="demo-003", fuente="computrabajo", titulo="Desarrollador/a Backend Jr Python / Django", empresa="Pampa Software",
         lugar="Lomas de Zamora, Buenos Aires", modalidad="Híbrido", dias=1, perfil="desarrollo", puntaje=79,
         etiqueta="encaja", postulantes=21,
         razones=_razones((22, "Stack propio: Python, Django, SQL"), (15, "Busca perfil junior"), (10, "Zona sur"),
                          (8, "Publicada ayer")),
         descripcion="Incorporamos un/a backend junior para mantener y ampliar servicios en Django. Base PostgreSQL, "
                     "tests con pytest y despliegues en la nube. Capacitación interna incluida."),
    dict(uid="demo-004", fuente="empresas", titulo="Desarrollador/a React Native Jr", empresa="Mate Labs",
         lugar="Remoto (LATAM)", modalidad="Remoto", sueldo="USD 1.000 - 1.400", dias=2, perfil="desarrollo", puntaje=74,
         etiqueta="encaja",
         razones=_razones((22, "Stack propio: React Native, Expo"), (15, "Busca perfil junior"), (6, "Remoto LATAM"),
                          (4, "Publicada hace 2 días")),
         descripcion="App móvil de logística. Buscamos una persona junior con React Native y Expo, que pueda "
                     "trabajar con APIs REST y publicar versiones en las tiendas."),
    dict(uid="demo-005", fuente="zonajobs", titulo="Trainee en Desarrollo Web", empresa="Sur Soft",
         lugar="Quilmes, Buenos Aires", modalidad="Presencial", dias=2, perfil="desarrollo", puntaje=66, etiqueta="encaja",
         primera_vez=26,
         razones=_razones((18, "Stack propio: JavaScript, HTML/CSS"), (15, "Busca trainee"), (10, "Zona sur"),
                          (-5, "Presencial")),
         descripcion="Programa de formación para estudiantes avanzados y recién egresados. Trabajarás con JavaScript, "
                     "HTML, CSS y SQL junto a un mentor. Jornada de 9 a 17 h."),
    dict(uid="demo-006", fuente="linkedin", titulo="Desarrollador/a Node.js Semi Senior", empresa="Tango Pay",
         lugar="CABA", modalidad="Híbrido", dias=5, perfil="desarrollo", puntaje=58, etiqueta="aplicá igual",
         razones=_razones((22, "Stack propio: Node.js, Express, SQL"), (-10, "Piden 2 años de experiencia: aplicá igual, "
                                                                          "destacando tus proyectos"),
                          (8, "Zona preferida: CABA")),
         descripcion="Plataforma de pagos. Buscamos una persona con 2 años de experiencia en Node.js, APIs REST y "
                     "bases de datos relacionales para sumarse a un equipo de 6 desarrolladores."),
    dict(uid="demo-007", fuente="empleosit", titulo="Desarrollador/a de Software", empresa="Fogón Apps",
         lugar="Remoto", modalidad="Remoto", dias=6, perfil="desarrollo", puntaje=52, etiqueta="revisá el nivel",
         razones=_razones((20, "Stack propio: JavaScript, React"), (-15, "No dice el nivel: revisalo en el aviso")),
         descripcion="Estamos creciendo y buscamos desarrolladores/as con React y JavaScript para proyectos de "
                     "clientes. El aviso no aclara el nivel de experiencia requerido."),
    dict(uid="demo-008", fuente="linkedin", titulo="Cloud Engineer Jr (AWS)", empresa="Ombú Cloud",
         lugar="Remoto (Argentina)", modalidad="Remoto", dias=1, perfil="desarrollo", puntaje=69, etiqueta="encaja",
         razones=_razones((18, "Puesto objetivo: Cloud Jr"), (15, "Busca perfil junior"), (6, "Remoto en Argentina")),
         descripcion="Sumamos una persona junior al equipo de plataforma. AWS (EC2, S3, Lambda), scripting en Python "
                     "y nociones de CI/CD. Certificaciones cloud valoradas."),
    # ---- Datos, nuevas ----
    dict(uid="demo-009", fuente="getonbrd", titulo="Analista de Datos Jr (SQL + Power BI)", empresa="Cóndor Datos",
         lugar="CABA", modalidad="Híbrido", dias=0, perfil="datos", puntaje=85, etiqueta="encaja", postulantes=19,
         razones=_razones((24, "Puesto objetivo: Analista de Datos Jr"), (15, "Busca perfil junior"),
                          (8, "Zona preferida: CABA"), (8, "Publicada hoy")),
         descripcion="Armarás tableros de ventas y operaciones, escribirás consultas SQL y presentarás resultados al "
                     "equipo comercial. Valoramos Python (Pandas) y Excel avanzado.",
         ia=_ia("postular", 88, "Puesto de entrada en datos con SQL y BI, justo el perfil que buscás.", "Junior", "Híbrido",
                ["SQL y BI como requisitos centrales", "Piden perfil junior", "CABA, híbrido"],
                ["Power BI no figura en tu CV"], "Mostrá tus proyectos de análisis con Pandas y cómo presentaste los resultados.",
                ["Power BI"])),
    dict(uid="demo-010", fuente="empresas", titulo="BI Analyst Jr", empresa="Ceibo Analytics", lugar="Remoto (Argentina)",
         modalidad="Remoto", dias=1, perfil="datos", puntaje=77, etiqueta="encaja",
         razones=_razones((22, "Puesto objetivo: Datos / BI"), (15, "Busca perfil junior"), (10, "Remoto en Argentina")),
         descripcion="Equipo de inteligencia de negocios. Modelado de datos, SQL, visualización y documentación de "
                     "métricas. Inglés intermedio."),
    dict(uid="demo-011", fuente="getonbrd", titulo="Data Analyst Trainee (Python / Pandas)", empresa="Delta Studio",
         lugar="Remoto (LATAM)", modalidad="Remoto", dias=2, perfil="datos", puntaje=71, etiqueta="encaja",
         razones=_razones((22, "Stack propio: Python, Pandas"), (15, "Busca trainee"), (6, "Remoto LATAM")),
         descripcion="Programa trainee de analítica. Limpieza y exploración de datos con Python y Pandas, "
                     "visualizaciones y reportes semanales."),
    dict(uid="demo-012", fuente="computrabajo", titulo="Analista de Reportes (Excel / SQL)", empresa="Quebracho Systems",
         lugar="CABA", modalidad="Presencial", dias=4, perfil="datos", puntaje=55, etiqueta="aplicá igual",
         razones=_razones((18, "Puesto objetivo: Datos / BI"), (-10, "Piden 2 años de experiencia: aplicá igual, "
                                                                    "destacando tus proyectos"), (-5, "Presencial")),
         descripcion="Generación de reportes operativos con Excel y SQL para el área de logística. "
                     "Se requieren 2 años en puestos similares."),
    # ---- Me interesan ----
    dict(uid="demo-013", fuente="getonbrd", titulo="Desarrollador/a Full Stack Jr (Next.js)", empresa="Río Digital",
         lugar="Remoto (Argentina)", modalidad="Remoto", dias=2, perfil="desarrollo", puntaje=80, etiqueta="encaja",
         estado="interesa", estado_hace=1,
         razones=_razones((25, "Stack propio: React, Node.js"), (15, "Busca perfil junior"), (10, "Remoto en Argentina")),
         descripcion="Producto SaaS para gestión de turnos. Next.js, Node.js y PostgreSQL; se valora TypeScript y Docker. "
                     "Equipo chico, mucho aprendizaje y revisión de código.",
         notas="Parece un buen equipo. Preparar el proyecto de turnos para mostrar en la entrevista.",
         carta=True, cv=True),
    dict(uid="demo-014", fuente="bumeran", titulo="Analista de Datos Jr", empresa="Andes Fintech", lugar="CABA",
         modalidad="Híbrido", dias=3, perfil="datos", puntaje=76, etiqueta="encaja", estado="interesa", estado_hace=2,
         razones=_razones((24, "Puesto objetivo: Analista de Datos Jr"), (15, "Busca perfil junior"), (8, "Zona preferida: CABA")),
         descripcion="Fintech en crecimiento. Análisis de cohortes, SQL y tableros en Metabase. Híbrido, 3 días remotos."),
    # ---- Postulé ----
    dict(uid="demo-015", fuente="bumeran", titulo="Frontend Developer Jr", empresa="Alfajor Apps", lugar="CABA",
         modalidad="Híbrido", dias=12, perfil="desarrollo", puntaje=78, etiqueta="encaja", estado="postulada", estado_hace=9,
         razones=_razones((25, "Stack propio: React"), (15, "Busca perfil junior"), (8, "Zona preferida: CABA")),
         descripcion="Estudio de producto con clientes de e-commerce. React, Redux y pruebas con Jest.",
         notas="Postulada el lunes. Falta mandar mensaje al recruiter.", carta=True),
    dict(uid="demo-016", fuente="computrabajo", titulo="Backend Jr Python", empresa="Yerba Systems",
         lugar="Remoto (Argentina)", modalidad="Remoto", dias=6, perfil="desarrollo", puntaje=72, etiqueta="encaja",
         estado="rechazada", estado_hace=1, notas="Respondieron que siguieron con otro perfil. Pedir feedback.",
         razones=_razones((22, "Stack propio: Python, Flask, SQL"), (15, "Busca perfil junior"), (10, "Remoto en Argentina")),
         descripcion="Servicios en Flask y SQLAlchemy para una plataforma educativa. Tests con pytest."),
    dict(uid="demo-017", fuente="empresas", titulo="Analista BI Jr", empresa="Pehuén Analytics", lugar="Remoto (Argentina)",
         modalidad="Remoto", dias=18, perfil="datos", puntaje=70, etiqueta="encaja", estado="postulada", estado_hace=16,
         escribiste_hace=8,
         razones=_razones((22, "Puesto objetivo: Datos / BI"), (15, "Busca perfil junior"), (10, "Remoto en Argentina")),
         descripcion="Analítica para el sector agro. SQL, modelado dimensional y tableros."),
    # ---- Entrevista ----
    dict(uid="demo-018", fuente="getonbrd", titulo="Desarrollador/a Full Stack Jr", empresa="Calden Tech",
         lugar="Remoto (Argentina)", modalidad="Remoto", dias=20, perfil="desarrollo", puntaje=83, etiqueta="encaja",
         estado="entrevista", estado_hace=2,
         razones=_razones((25, "Stack propio: React, Node.js"), (15, "Busca perfil junior"), (10, "Remoto en Argentina")),
         descripcion="Consultora de software con proyectos para clientes de salud y logística. React, Node.js y SQL.",
         notas="Entrevista técnica el jueves a las 15 h. Repasar SQL (joins) y React hooks.", carta=True),
    # ---- Descartada ----
    dict(uid="demo-019", fuente="zonajobs", titulo="Desarrollador/a Jr", empresa="Pampa Retail", lugar="Rosario, Santa Fe",
         modalidad="Presencial", dias=9, perfil="desarrollo", puntaje=61, etiqueta="encaja", estado="descartada", estado_hace=4,
         razones=_razones((20, "Stack propio: JavaScript"), (15, "Busca perfil junior"), (-15, "Fuera de la zona preferida")),
         descripcion="Desarrollo de un sistema de gestión para retail. Presencial en Rosario.",
         notas="Descartada: es en Rosario y no hay opción remota."),
    # ---- Filtradas automáticamente ----
    dict(uid="demo-020", fuente="linkedin", titulo="Senior Java Developer", empresa="Ñandú Bank", lugar="CABA",
         modalidad="Presencial", dias=1, perfil="desarrollo", puntaje=12, excluido="Nivel senior: pide 5 o más años de experiencia",
         razones=_razones((-40, "Senior: pide 5 o más años de experiencia"), (-20, "Tecnología ajena al perfil: Java")),
         descripcion="Buscamos una persona senior con más de 5 años de experiencia en Java y microservicios."),
    dict(uid="demo-021", fuente="computrabajo", titulo="Ejecutivo/a de Ventas IT", empresa="Sur Soft", lugar="CABA",
         modalidad="Presencial", dias=2, perfil="desarrollo", puntaje=8, excluido="Puesto no técnico (ventas)",
         razones=_razones((-50, "Puesto no técnico")),
         descripcion="Venta consultiva de servicios de software a empresas medianas."),
    dict(uid="demo-022", fuente="empleosit", titulo="Backend Developer (residentes en España)", empresa="Quebracho Systems",
         lugar="Madrid, España", modalidad="Híbrido", dias=3, perfil="desarrollo", puntaje=10,
         excluido="Presencial o híbrido fuera de Argentina", razones=_razones((-50, "Fuera de Argentina")),
         descripcion="Se requiere residir en España y disponibilidad para ir a la oficina de Madrid."),
    dict(uid="demo-023", fuente="bumeran", titulo="Desarrollador/a .NET", empresa="Delta Studio", lugar="CABA",
         modalidad="Híbrido", dias=4, perfil="desarrollo", puntaje=15, excluido="Tecnología ajena a tu perfil en el título: .NET",
         razones=_razones((-30, "Tecnología ajena al perfil: .NET")),
         descripcion="Sistema de facturación en C# y .NET Framework."),
    # ---- Soporte técnico (plan B), con la experiencia de hardware como informal ----
    dict(uid="demo-024", fuente="computrabajo", titulo="Técnico/a de Soporte IT Jr", empresa="Nogal Servicios",
         lugar="Lanús, Buenos Aires", modalidad="Presencial", dias=0, perfil="soporte", puntaje=84, etiqueta="encaja",
         postulantes=22,
         razones=_razones((20, "Coincide con lo que sabés de soporte y hardware: Instalación y formateo de Windows, "
                               "Armado y cambio de componentes"),
                          (25, "Junior / Trainee / Pasante en el título"), (15, "En Zona Sur, cerca tuyo"),
                          (8, "Publicada hoy")),
         descripcion="Soporte a usuarios internos de una empresa de servicios: instalación y formateo de Windows, cambio de "
                     "componentes y mantenimiento preventivo de PCs y notebooks. Presencial en zona sur. No requiere "
                     "experiencia previa.",
         ia=_ia("postular", 82, "Puesto de entrada en soporte técnico, en zona sur: Windows y hardware son justo lo que sabés hacer.",
                "Junior", "Presencial", ["Pide formateo de Windows y cambio de componentes",
                                         "Zona sur, cerca de tu casa", "No exige experiencia previa"],
                ["Tu experiencia con hardware es informal, no laboral"],
                "Contá con honestidad que lo hiciste en casa y con equipos de amigos, y sumá tu formación técnica como base.")),
    dict(uid="demo-025", fuente="bumeran", titulo="Soporte Técnico Nivel 1 (Mesa de ayuda)", empresa="Cardón Logística",
         lugar="CABA", modalidad="Híbrido", dias=2, perfil="soporte", puntaje=71, etiqueta="encaja", postulantes=41,
         razones=_razones((15, "Menciona perfil junior / estudiante en la descripción"),
                          (10, "Coincide con lo que sabés de soporte y hardware: Instalación y formateo de Windows"),
                          (12, "En CABA")),
         descripcion="Mesa de ayuda de primer nivel para usuarios de una empresa de logística: atención de tickets, "
                     "instalación de Windows y soporte de PCs y notebooks. Híbrido, tres días en la oficina."),
    dict(uid="demo-026", fuente="empleosit", titulo="Técnico de PC y Notebooks", empresa="Pampa Compu",
         lugar="Quilmes, Buenos Aires", modalidad="Presencial", dias=4, perfil="soporte", puntaje=58, etiqueta="aplicá igual",
         razones=_razones((20, "Coincide con lo que sabés de soporte y hardware: Armado y cambio de componentes, "
                               "Limpieza y mantenimiento de equipos"),
                          (-10, "Piden 2 años de experiencia: aplicá igual, destacando tus proyectos"),
                          (15, "En Zona Sur, cerca tuyo")),
         descripcion="Taller de reparación: armado, cambio de componentes, limpieza y formateo de equipos. Se valoran 2 años "
                     "de experiencia en el rubro."),
    dict(uid="demo-027", fuente="linkedin", titulo="Soporte Técnico SAP Jr", empresa="Ñire Consulting", lugar="CABA",
         modalidad="Presencial", dias=2, perfil="soporte", puntaje=18, excluido="Puesto de soporte fuera de tu perfil («sap»)",
         razones=_razones((-50, "Puesto de soporte fuera de tu perfil")),
         descripcion="Soporte funcional de módulos SAP para clientes corporativos."),
    # ---- Analista Funcional / Business Analyst, sin experiencia formal como funcional ----
    dict(uid="demo-029", fuente="getonbrd", titulo="Analista Funcional Trainee", empresa="Tala Software", lugar="CABA",
         modalidad="Híbrido", dias=1, perfil="funcional", puntaje=76, etiqueta="encaja", postulantes=35,
         razones=_razones((25, "Junior / Trainee / Pasante en el título"),
                          (20, "Coincide con lo que tu CV aporta a un puesto funcional: SQL y modelado de datos, "
                               "Prototipos en Figma"),
                          (12, "En CABA"), (8, "Publicada hoy o ayer: postularte temprano mejora tus chances")),
         descripcion="Programa de trainees: relevamiento de requerimientos con usuarios, documentación de historias de "
                     "usuario y prototipos en Figma junto al equipo de desarrollo. Consultas SQL básicas. Valoramos "
                     "estudiantes o recién recibidos de carreras de sistemas.",
         ia=_ia("postular", 74, "Programa de trainees funcionales: relevar requerimientos y documentarlos con el equipo de "
                "desarrollo.", "Trainee", "Híbrido (CABA)",
                ["Es un programa de trainees", "Pide SQL y prototipos en Figma, que están en tu CV"],
                ["No tenés experiencia formal relevando requerimientos"],
                "Contá cómo trabajaste a diario con UX/UI, Backend y QA en tu proyecto en equipo, sin presentarlo como "
                "experiencia de analista.", ["Relevamiento de requerimientos", "Historias de usuario"])),
    dict(uid="demo-030", fuente="empresas", titulo="Analista de Sistemas", empresa="Algarrobo Digital",
         lugar="Buenos Aires, Argentina", modalidad="Remoto", dias=3, perfil="funcional", puntaje=52,
         etiqueta="revisá el nivel",
         razones=_razones((20, "Coincide con lo que tu CV aporta a un puesto funcional: Scrum / Kanban, APIs REST y Postman"),
                          (-15, "No dice el nivel (ni junior ni años de experiencia): confirmá que aceptan perfiles "
                                "iniciales"),
                          (10, "Modalidad remota"), (4, "Publicada hace 3 días: todavía estás a tiempo de ser de los "
                                                    "primeros")),
         descripcion="Análisis de integraciones entre sistemas internos: documentación de APIs REST, pruebas con Postman y "
                     "seguimiento del equipo en Scrum."),
    dict(uid="demo-031", fuente="linkedin", titulo="Analista Funcional SAP FI Jr", empresa="Caldén Consultores",
         lugar="CABA", modalidad="Presencial", dias=2, perfil="funcional", puntaje=20,
         excluido="Funcional de ERP (SAP u otro), fuera de tu perfil («sap»)",
         razones=_razones((-50, "Funcional de ERP, fuera de tu perfil")),
         descripcion="Implementación del módulo SAP FI para clientes corporativos."),
    # ---- Aviso cargado a mano (fuera del radar) como Postulé, hoy: alimenta la meta diaria ----
    dict(uid="demo-028", fuente="linkedin", titulo="Desarrollador/a React Jr", empresa="Tero Labs", lugar="CABA",
         modalidad="Híbrido", dias=0, perfil="desarrollo", puntaje=60, estado="postulada", estado_hace=0, manual=True,
         razones=_razones((0, "Aviso cargado a mano (LinkedIn)")),
         descripcion="Postulación por LinkedIn Easy Apply a un equipo de producto con React y TypeScript."),
]


def _insertar(conn, o: dict) -> None:
    ts = _momento(o["dias"])
    estado = o.get("estado", "nueva")
    ia = o.get("ia")
    carta = mensaje = entrevista = None
    preguntas = []
    if o.get("carta"):
        carta = _CARTA.format(empresa=o["empresa"], puesto=o["titulo"])
        mensaje = _MENSAJE.format(empresa=o["empresa"], puesto=o["titulo"])
        preguntas = _PREGUNTAS
        entrevista = json.dumps(ENTREVISTA_DEMO, ensure_ascii=False)
    # En «Entrevista» o «Rechazada» se postuló unos días antes de la respuesta.
    postulada = (_momento(o.get("estado_hace", o["dias"]) + (5 if estado in ("entrevista", "rechazada") else 0))
                 if estado in (*db.POSTULADAS, "rechazada") else None)
    conn.execute(
        """INSERT INTO jobs (uid, source, title, company, location, modality, url, alt_urls, description, salary,
               published_at, fingerprint, extra, found_at, last_seen_at, rule_score, rule_reasons, excluded,
               exclude_reason, etiqueta, perfil, ai_score, ai_json, ai_at, cover_letter, recruiter_msg, letter_by_ai,
               questions, status, status_at, notes, notified_at, cv_adaptado, entrevista, postulada_at,
               entrevista_at, cv_enviado, seguimientos, seguimiento_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (o["uid"], o["fuente"], o["titulo"], o["empresa"], o["lugar"], o["modalidad"],
         f"https://example.com/avisos/{o['uid']}", "[]", o["descripcion"], o.get("sueldo"),
         _dia(o["dias"]), f"{o['titulo'].lower()}|{o['empresa'].lower()}",
         json.dumps({**({"postulantes": o["postulantes"]} if o.get("postulantes") else {}),
                     **({"manual": True} if o.get("manual") else {}),
                     **({"tiene_preguntas": True} if o.get("preguntas") else {}),
                     **({scoring.REPUBLICADA: {"primera": _dia(o["primera_vez"]), "ultima": _dia(o["dias"])}}
                        if o.get("primera_vez") else {})}), ts, ts,
         o["puntaje"], json.dumps(o["razones"], ensure_ascii=False), int(bool(o.get("excluido"))), o.get("excluido"),
         o.get("etiqueta"), o["perfil"], ia["puntaje"] if ia else None,
         json.dumps(ia, ensure_ascii=False) if ia else None, ts if ia else None,
         carta, mensaje, 0, json.dumps(preguntas, ensure_ascii=False), estado,
         _momento(o.get("estado_hace", o["dias"])), o.get("notas", ""), ts,
         json.dumps({**CV_DEMO, "generado": ts}, ensure_ascii=False) if o.get("cv") else None, entrevista,
         postulada,
         _momento(o.get("estado_hace", o["dias"])) if estado == "entrevista" else None,
         json.dumps({"tipo": "adaptado" if o.get("cv") else "base",
                     "detalle": "CV adaptado a este aviso" if o.get("cv") else db.TIPOS_CV_ENVIADO["base"],
                     "huella": db._huella_texto(CV_BASE_DEMO), "registrado": postulada}, ensure_ascii=False)
         if postulada else None,
         1 if o.get("escribiste_hace") else 0, _momento(o["escribiste_hace"]) if o.get("escribiste_hace") else None),
    )


def sembrar() -> int:
    """Carga las ofertas ficticias en la base actual y un registro de búsqueda reciente. Devuelve cuántas cargó."""
    with db.connect() as conn:
        for oferta in OFERTAS:
            _insertar(conn, oferta)
    corrida = db.start_run("demo")
    db.finish_run(corrida, found=len(OFERTAS), new=7, relevant=7, errors=[])
    return len(OFERTAS)


def preparar() -> Path:
    """Apunta el panel a una base de demo nueva (`RADAR_DB`) y la llena. La base real no se abre nunca."""
    RUTA_BASE.parent.mkdir(parents=True, exist_ok=True)
    gc.collect()  # sqlite3 no cierra la conexión al salir del `with`; en Windows eso traba el borrado del archivo
    for sufijo in ("", "-wal", "-shm", "-journal"):
        try:
            Path(f"{RUTA_BASE}{sufijo}").unlink(missing_ok=True)
        except PermissionError:
            pass  # sigue abierto en este mismo proceso: se vacía más abajo
    os.environ["RADAR_DB"] = str(RUTA_BASE)
    db.init_db()
    with closing(db.connect()) as conn, conn:
        conn.execute("DELETE FROM jobs")
        conn.execute("DELETE FROM runs")
    sembrar()
    return RUTA_BASE
