"""Programa de selección (ATS) de un aviso: página pública, detección por reglas y pautas para el CV.

No usa IA. `ai.detectar_programa` baja la página del aviso, prueba estas reglas y, si no hay ninguna marca,
le pasa a Gemini un extracto del HTML. Si tampoco aparece un ATS conocido, el «programa» es el propio portal,
que también ordena a los candidatos por palabras clave.

Las pautas de cada programa salen de su documentación pública (ver `fuentes`). Donde no hay nada específico para
candidatos, el CV sigue sólo las pautas generales de ATS.
"""

import json
import re

from .util import html_to_text, http_get, norm

MAX_HTML = 2_000_000  # una página de aviso no pesa más; lo demás se descarta
MAX_EXTRACTO = 6000  # lo que se le manda a Gemini cuando las reglas no alcanzan
TIMEOUT = 15

# Pautas que valen para cualquier ATS: las cumple el CV generado (las pide el prompt) o la plantilla.
PAUTAS_GENERALES = (
    "Usá los términos tal como los escribe el aviso para lo que el CV ya respalda (si el aviso dice «ReactJS» y el CV "
    "«React», escribí «React (ReactJS)»).",
    "La primera vez que aparece, sigla y nombre completo: «Amazon Web Services (AWS)», «Google Cloud Platform (GCP)».",
    "Grupos de habilidades con nombres estándar (Lenguajes, Frontend, Backend, Bases de datos, Cloud, Herramientas), no "
    "nombres creativos.",
    "Todos los períodos con el mismo formato (por ejemplo «may. 2026 – ago. 2026»; si el CV sólo da el año, sólo el año).",
    "Primero lo excluyente del aviso que el candidato sí tiene, escrito de forma explícita en el resumen y en habilidades.",
)

# Lo resuelve la plantilla del CV (cv.html) o cómo lo guardás: se muestra en el panel, no va al prompt.
PAUTAS_DE_FORMATO = (
    "Una sola columna, sin tablas, gráficos ni texto dentro de imágenes (la plantilla ya es así).",
    "Títulos de sección estándar, en el idioma del CV (los pone la plantilla).",
    "Guardalo como PDF desde el navegador (Ctrl+P): queda con texto seleccionable. No lo escanees ni le saques captura.",
)

# Los ATS que se reconocen. `marcas`: dominios que delatan al sistema en la URL, la descripción o el HTML.
PROGRAMAS = {
    "workday": {
        "nombre": "Workday",
        "marcas": ("myworkdayjobs.com", "myworkdaysite.com", "myworkday.com"),
        "pautas": (
            "Workday calcula un «Skills Match» comparando las habilidades de la postulación con las del requisito, y pesa "
            "más las obligatorias: cada habilidad que pide el aviso y el CV respalda va en «habilidades» con el nombre del "
            "aviso, primero las obligatorias.",
            "Ese puntaje no mide años ni recencia de cada habilidad: no hace falta (ni se puede) estirar tiempos.",
            "HiredScore, la IA de Workday, pone una nota de A a D según cuántas calificaciones básicas y preferidas del "
            "aviso cumple el CV: cada requisito básico que el candidato cumple tiene que estar escrito de forma explícita.",
            "Al cargar el CV, Workday completa experiencia y formación desde el archivo (pdf, doc, docx, htm o txt; no lee "
            "imágenes): puesto, organización y período separados y fáciles de leer.",
        ),
        "fuentes": (
            "https://doc.workday.com/admin-guide/en-us/human-capital-management/recruiting/candidates/"
            "candidate-skills-match/bmj1604095304483.html",
            "https://doc.workday.com/hiredscore/en-us/workday-hiredscore/recruiter-productivity-/"
            "reference--candidate-grades.html",
            "https://doc.workday.com/admin-guide/en-us/human-capital-management/talent/professional-profiles/"
            "dan1370796362689.html",
        ),
    },
    "successfactors": {
        "nombre": "SAP SuccessFactors",
        "marcas": ("successfactors.com", "successfactors.eu", "sapsf.com", "sapsf.eu", "jobs.sap.com"),
        "pautas": (
            "SuccessFactors lee el CV con Textkernel al subirlo y lo pasa a campos (puesto, organización, fechas): "
            "secciones claras y una experiencia por bloque.",
            "SAP documenta una limitación al leer las fechas del CV: usá un único formato de fecha en todo el CV.",
            "Su selección con IA extrae las habilidades del CV y las compara con las del requisito: nombrá cada habilidad "
            "del aviso que el CV respalda con el mismo nombre que usa el aviso.",
            "Acepta pdf, doc, docx, txt y rtf: mandá el PDF con texto seleccionable.",
        ),
        "fuentes": (
            "https://userapps.support.sap.com/sap/support/knowledge/en/2951470",
            "https://userapps.support.sap.com/sap/support/knowledge/en/2733185",
            "https://userapps.support.sap.com/sap/support/knowledge/en/3777956",
            "https://www.sap.com/products/hcm/successfactors-recruiting-applicant-screening.html",
        ),
    },
    "hiringroom": {
        "nombre": "HiringRoom",
        "marcas": ("hiringroom.com",),
        "pautas": (
            "La carga de CV con IA de HiringRoom sólo lee PDF con texto seleccionable: un escaneo o una foto del CV no se "
            "lee.",
            "Su recomendador con IA compara experiencia, educación y ubicación (ésta sólo si el puesto es presencial o "
            "híbrido) con el título y la descripción de la vacante: puestos y formación con nombres claros, cercanos al "
            "título del aviso cuando el CV lo respalda, y la ubicación visible.",
            "Si la empresa marca la experiencia o la formación como obligatorias, el formulario no deja postular sin "
            "completarlas.",
            "Las preguntas de pre-filtro rechazan automáticamente (si te postulaste desde Bumeran o ZonaJobs llegan por "
            "mail): respondelas con la verdad.",
            "La tarjeta del candidato muestra la foto si la hay (si no, las iniciales).",
        ),
        "fuentes": (
            "https://intercom.help/hiringroom/es/articles/12811299-recomendador-con-ia",
            "https://intercom.help/hiringroom/es/articles/4359831-recomendaciones",
            "https://intercom.help/hiringroom/es/articles/4339040-preguntas-de-pre-filtro",
            "https://intercom.help/hiringroom/es/articles/4269772-tarjetas-de-candidatos",
        ),
    },
    # Sin pautas públicas específicas para candidatos: el CV sigue las generales.
    "greenhouse": {"nombre": "Greenhouse", "marcas": ("greenhouse.io",), "pautas": (), "fuentes": ()},
    "lever": {"nombre": "Lever", "marcas": ("lever.co",), "pautas": (), "fuentes": ()},
    "ashby": {"nombre": "Ashby", "marcas": ("ashbyhq.com",), "pautas": (), "fuentes": ()},
}
CLAVES_ATS = tuple(PROGRAMAS)

# Sin ATS a la vista, el programa es el portal donde se publicó el aviso.
PORTALES = {
    "bumeran": {"nombre": "Bumeran", "pautas": (), "fuentes": ()},
    "zonajobs": {"nombre": "ZonaJobs", "pautas": (), "fuentes": ()},
    "computrabajo": {
        "nombre": "Computrabajo",
        "pautas": (
            "Computrabajo recomienda un título de cargo específico y las palabras clave del sector, sin repetirlas de más "
            "ni sumar palabras que no aportan.",
            "Acepta el CV en PDF o Word, con formato limpio y la información actualizada.",
        ),
        "fuentes": (
            "https://co.computrabajo.com/desarrollo-profesional/recursos-y-plantillas/palabras-clave-en-un-cv",
            "https://pe.computrabajo.com/desarrollo-profesional/novedades/crear-un-buen-cv-en-computrabajo",
        ),
    },
    "linkedin": {"nombre": "LinkedIn", "pautas": (), "fuentes": ()},
    "getonbrd": {"nombre": "Get on Board", "pautas": (), "fuentes": ()},
    "empleosit": {"nombre": "Empleos IT", "pautas": (), "fuentes": ()},
    "talent": {"nombre": "Talent.com", "pautas": (), "fuentes": ()},
}
# Cómo aparece cada portal en `jobs.source` (sin espacios ni signos): «Get on Board» -> «getonboard».
_ALIAS_PORTAL = {"getonboard": "getonbrd", "talentcom": "talent"}

# Una página que redirige al inicio de sesión no sirve: el radar nunca inicia sesión en ningún portal.
MURO_DE_LOGIN = re.compile(r"authwall|/login|/signin|/sign-in|/uas/|/checkpoint/", re.IGNORECASE)


def _marca_rx(marca: str) -> re.Pattern:
    # Dominio entero: «lever.co» no se confunde con «clever.com» ni con «lever.com».
    return re.compile(r"(?<![a-z0-9-])" + re.escape(marca) + r"(?![a-z0-9-])")


_MARCAS = [(clave, marca, _marca_rx(marca)) for clave, p in PROGRAMAS.items() for marca in p["marcas"]]


def _campo(job, nombre: str):
    try:
        return job[nombre]
    except (KeyError, IndexError, TypeError):
        return None


def _json(valor, defecto):
    if isinstance(valor, (dict, list)):
        return valor
    try:
        return json.loads(valor) if valor else defecto
    except (TypeError, ValueError):
        return defecto


def resultado(clave: str, metodo: str, evidencia: str) -> dict:
    """El programa detectado, listo para guardar con el CV y mostrar en el panel."""
    if clave in PROGRAMAS:
        nombre, tipo = PROGRAMAS[clave]["nombre"], "ats"
    else:
        nombre, tipo = PORTALES.get(clave, {}).get("nombre", clave), "portal"
    return {"clave": clave, "nombre": nombre, "tipo": tipo, "metodo": metodo, "evidencia": evidencia[:200]}


def buscar_marca(texto: str) -> tuple | None:
    """(clave, marca) del primer ATS cuya marca aparece en el texto."""
    texto = (texto or "").lower()
    for clave, marca, rx in _MARCAS:
        if rx.search(texto):
            return clave, marca
    return None


def por_reglas(job, html: str = "") -> dict | None:
    """Detección sin IA: el ATS que trae la fuente, la URL del aviso (y sus copias), la descripción y la página."""
    ats = str(_json(_campo(job, "extra"), {}).get("ats") or "").lower()
    if ats in PROGRAMAS:
        return resultado(ats, "fuente", f"el aviso llegó por la API pública de {PROGRAMAS[ats]['nombre']}")
    urls = [_campo(job, "url") or ""] + [a.get("url", "") for a in _json(_campo(job, "alt_urls"), [])
                                          if isinstance(a, dict)]
    for url in urls:
        if hallado := buscar_marca(url):
            return resultado(hallado[0], "url", f"la dirección del aviso es de {hallado[1]}")
    if hallado := buscar_marca(_campo(job, "description") or ""):
        return resultado(hallado[0], "descripcion", f"la descripción del aviso menciona {hallado[1]}")
    if hallado := buscar_marca(html):
        return resultado(hallado[0], "pagina", f"la página del aviso enlaza a {hallado[1]}")
    return None


def del_portal(job) -> dict:
    """Sin ATS conocido, el programa es el portal donde se publicó el aviso."""
    fuente = _campo(job, "source") or ""
    clave = re.sub(r"[^a-z0-9]", "", norm(fuente))
    clave = _ALIAS_PORTAL.get(clave, clave)
    if clave not in PORTALES:
        clave = next((p for p in PORTALES if p in clave), clave)
    if clave not in PORTALES:
        return {"clave": "portal", "nombre": fuente or "el portal", "tipo": "portal", "metodo": "portal",
                "evidencia": "no apareció ningún ATS conocido: el CV sigue las pautas generales"}
    return resultado(clave, "portal", f"no apareció ningún ATS conocido: el aviso se publicó en {PORTALES[clave]['nombre']}")


def pautas(programa: dict | None) -> list:
    """Las pautas específicas del programa (vacías si su documentación pública no da ninguna)."""
    clave = (programa or {}).get("clave", "")
    return list((PROGRAMAS.get(clave) or PORTALES.get(clave) or {}).get("pautas", ()))


def fuentes(programa: dict | None) -> list:
    """Las páginas públicas que respaldan las pautas de ese programa o portal (vacío si no hay)."""
    clave = (programa or {}).get("clave", "")
    return list((PROGRAMAS.get(clave) or PORTALES.get(clave) or {}).get("fuentes", ()))


# ---------- página pública del aviso ----------

def cargado_a_mano(job) -> bool:
    """True si el aviso lo cargaste a mano: se usa sólo lo que pegaste, nunca se baja su página."""
    return bool(_json(_campo(job, "extra"), {}).get("manual"))


def descargar_aviso(url: str) -> tuple:
    """(html, motivo): baja la página pública del aviso, sin iniciar sesión. Si no se puede, html vacío y el motivo."""
    if not url or not str(url).startswith(("http://", "https://")):
        return "", "el aviso no tiene una dirección web"
    try:
        r = http_get(url, timeout=TIMEOUT)
    except Exception as e:  # sin conexión, portal caído, timeout: se sigue con la descripción guardada
        return "", f"no se pudo bajar la página ({type(e).__name__})"
    if r.status_code != 200:
        return "", f"el portal respondió {r.status_code}"
    if MURO_DE_LOGIN.search(str(getattr(r, "url", "") or "")):
        return "", "la página pide iniciar sesión"
    tipo = (getattr(r, "headers", None) or {}).get("Content-Type", "")
    if tipo and "html" not in tipo.lower():
        return "", "la dirección no devuelve una página web"
    return (r.text or "")[:MAX_HTML], ""


_REFERENCIA = re.compile(r"""(?:src|href|action|content)\s*=\s*["']([^"'\s]{4,300})["']""", re.IGNORECASE)
_SCRIPTS = re.compile(r"(?is)<(script|style|noscript)\b[^>]*>.*?</\1>")


def extracto(html: str) -> str:
    """Lo que puede delatar al sistema: direcciones de scripts, enlaces y formularios, y el comienzo del texto."""
    if not html:
        return ""
    referencias = list(dict.fromkeys(m.group(1) for m in _REFERENCIA.finditer(html)))[:80]
    texto = html_to_text(_SCRIPTS.sub(" ", html))[:3000]
    partes = ["DIRECCIONES EN LA PÁGINA:", *referencias, "", "TEXTO DE LA PÁGINA:", texto]
    return "\n".join(partes)[:MAX_EXTRACTO]
