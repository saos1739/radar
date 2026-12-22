"""CV adaptado a un aviso: formato fijo, control contra tu cv.md, cobertura de palabras clave y encabezado.

La IA (`ai.tailor_cv`) elige, ordena y reescribe con el vocabulario del aviso. Este módulo no usa IA: deja la
respuesta en un formato fijo para la plantilla, avisa si aparece algo que tu cv.md no respalda, cuenta qué palabras
clave del aviso cubre el CV y arma el encabezado con tus datos (que nunca pasan por la IA).
"""

import re
from functools import lru_cache

from .config import contacto_candidato, nombre_candidato
from .scoring import (
    STACK_COMPLEMENTARIO,
    _rx,
    find_all,
    funcional_habilitado,
    habilidades_funcional,
    habilidades_soporte,
    soporte_habilitado,
    stack_core,
)
from .util import norm

# Títulos de las secciones según el idioma del CV (si el aviso está en inglés, el CV sale en inglés).
TITULOS = {
    "es": {"resumen": "Perfil", "habilidades": "Habilidades", "experiencia": "Experiencia", "proyectos": "Proyectos",
           "formacion": "Formación", "certificaciones": "Certificaciones y cursos", "idiomas": "Idiomas"},
    "en": {"resumen": "Summary", "habilidades": "Skills", "experiencia": "Experience", "proyectos": "Projects",
           "formacion": "Education", "certificaciones": "Certifications", "idiomas": "Languages"},
}

# Topes para que entre en una página.
MAX_GRUPOS = 6
MAX_ITEMS_POR_GRUPO = 12
MAX_EXPERIENCIAS = 3
MAX_PROYECTOS = 4
MAX_VINETAS = 4
MAX_CERTIFICACIONES = 8

# Grupos del stack cuyos alias NO son sinónimos entre sí: «Pandas» en tu CV no respalda «Power BI» en el generado.
# En el resto («Node.js», «node», «nodejs») cualquier alias cuenta como el mismo dato.
GRUPOS_SIN_SINONIMOS = {"Datos/BI", "SQL", "HTML/CSS"}

# Tecnologías ajenas a tu stack que suelen aparecer en los avisos: si el CV generado las nombra y tu cv.md no,
# es casi seguro que la IA las tomó del aviso.
TECNOLOGIAS_A_VIGILAR = (
    "Java", "Spring", "Angular", "Vue", "PHP", "Laravel", ".NET", "C++", "Golang", "Ruby", "Kotlin", "Swift",
    "Flutter", "Next.js", "Redux", "Tailwind", "GraphQL", "Docker", "Kubernetes", "Azure", "Terraform", "Jenkins",
    "CI/CD", "MongoDB", "Firebase", "Redis", "Oracle", "NumPy", "Matplotlib", "Excel", "Metabase", "Jest", "Cypress",
    "Selenium", "Jira", "Linux", "Active Directory", "Windows Server", "redes", "TCP/IP", "Cisco", "SAP",
)

# Formas de decir lo mismo en tu cv.md (normalizadas): «integración continua» respalda «CI/CD».
SINONIMOS_A_VIGILAR = {
    "CI/CD": ("CI/CD", "integracion continua", "despliegue continuo", "entrega continua"),
}

# «2 años de experiencia», «3+ years of experience» (sobre texto normalizado, sin acentos ni eñes).
ANOS_DE_EXPERIENCIA = re.compile(r"\d+\+?\s*(?:anos?|years?)\s+(?:de\s+|of\s+)?(?:experiencia|experience)")

# Fechas (sobre texto normalizado): un año y un período que sigue abierto («2024 – Actualidad»).
ANIO = re.compile(r"\b(?:19|20)\d{2}\b")
HASTA_HOY = re.compile(r"\b(?:actualidad|presente|hoy|present|current|now)\b")
PERIODO_ABIERTO = re.compile(r"\b(?:19|20)\d{2}\s*(?:-|–|—|a|al|hasta)\s*(?:la\s+)?(?:actualidad|presente|hoy|present|now)\b")

_UBICACION = re.compile(r"^\*\*Ubicaci[oó]n:\*\*\s*(.+)$", re.MULTILINE)
_ENLACE = re.compile(r"(?:https?://)?(?:www\.)?((?:linkedin\.com/in|github\.com)/[\w-]+)", re.IGNORECASE)
_PRIMERA_SECCION = re.compile(r"^##\s", re.MULTILINE)


# ---------- formato fijo ----------

def _texto(valor) -> str:
    return re.sub(r"\s+", " ", valor).strip() if isinstance(valor, str) else ""


def _lista(valor, maximo: int) -> list:
    if isinstance(valor, str):
        valor = [valor]
    if not isinstance(valor, list):
        return []
    return [t for t in (_texto(v) for v in valor) if t][:maximo]


def _bloques(valor, campos: tuple, maximo: int, lista: str | None = None, max_lista: int = MAX_VINETAS) -> list:
    """Lista de dicts con los campos de texto pedidos (y, opcionalmente, una lista); descarta los vacíos."""
    if not isinstance(valor, list):
        return []
    salida = []
    for item in valor:
        if not isinstance(item, dict):
            continue
        bloque = {campo: _texto(item.get(campo)) for campo in campos}
        if lista:
            bloque[lista] = _lista(item.get(lista), max_lista)
        if any(bloque.values()):
            salida.append(bloque)
    return salida[:maximo]


def _foto(valor) -> dict:
    """Si la IA recomienda foto para este aviso y por qué. Sin respuesta clara, no conviene."""
    if isinstance(valor, bool):
        return {"conviene": valor, "motivo": ""}
    if not isinstance(valor, dict):
        return {"conviene": False, "motivo": ""}
    conviene = valor.get("conviene")
    if isinstance(conviene, str):
        conviene = conviene.strip().lower() in ("true", "si", "sí", "yes")
    return {"conviene": conviene is True, "motivo": _texto(valor.get("motivo"))}


def normalizar(datos) -> dict:
    """Deja la respuesta de Gemini en un formato fijo: textos limpios, listas de textos y topes de largo."""
    if not isinstance(datos, dict):
        datos = {}
    habilidades = datos.get("habilidades")
    if isinstance(habilidades, list) and all(isinstance(h, str) for h in habilidades):
        habilidades = [{"grupo": "", "items": habilidades}]  # una lista suelta de habilidades, sin grupos
    return {
        "idioma": "en" if _texto(datos.get("idioma")).lower() == "en" else "es",
        "titulo": _texto(datos.get("titulo")),
        "resumen": _texto(datos.get("resumen")),
        "habilidades": [g for g in _bloques(habilidades, ("grupo",), MAX_GRUPOS, "items", MAX_ITEMS_POR_GRUPO)
                        if g["items"]],
        "experiencia": _bloques(datos.get("experiencia"), ("puesto", "organizacion", "periodo", "detalle"),
                                MAX_EXPERIENCIAS, "vinetas"),
        "proyectos": _bloques(datos.get("proyectos"), ("nombre", "contexto"), MAX_PROYECTOS, "vinetas"),
        "formacion": _bloques(datos.get("formacion"), ("titulo", "institucion", "periodo"), 4),
        "certificaciones": _lista(datos.get("certificaciones"), MAX_CERTIFICACIONES),
        "idiomas": _lista(datos.get("idiomas"), 4),
        "requisitos_faltantes": _lista(datos.get("requisitos_faltantes"), 10),
        "cambios": _lista(datos.get("cambios"), 6),
        "foto": _foto(datos.get("foto")),
    }


def esta_vacio(cv: dict) -> bool:
    """True si el CV no tiene resumen, experiencia ni proyectos (la respuesta de la IA no sirve)."""
    return not (cv["resumen"] or cv["experiencia"] or cv["proyectos"])


def titulos(idioma: str | None) -> dict:
    """Los títulos de las secciones del CV en su idioma (español si no se reconoce)."""
    return TITULOS.get(idioma or "es", TITULOS["es"])


def texto_del_cv(cv: dict) -> str:
    """Todo lo que se imprime del CV, en un solo texto (sin los requisitos faltantes ni los cambios)."""
    partes = [cv.get("titulo", ""), cv.get("resumen", "")]
    for grupo in cv.get("habilidades", []):
        partes += [grupo.get("grupo", ""), *grupo.get("items", [])]
    for clave in ("experiencia", "proyectos", "formacion"):
        for bloque in cv.get(clave, []):
            for valor in bloque.values():
                partes += valor if isinstance(valor, list) else [valor]
    partes += cv.get("certificaciones", []) + cv.get("idiomas", [])
    return "\n".join(p for p in partes if p)


# ---------- control contra tu cv.md ----------

def _vocabulario(cfg: dict) -> list:
    """(cómo se nombra en la alerta, alias que cuentan como el mismo dato)."""
    vocabulario = []
    for nombre, alias in {**stack_core(cfg), **STACK_COMPLEMENTARIO}.items():
        if nombre in GRUPOS_SIN_SINONIMOS:
            vocabulario += [(a, [a]) for a in alias]
        else:
            vocabulario.append((nombre, list(alias)))
    return vocabulario + [(t, list(SINONIMOS_A_VIGILAR.get(t, (t,)))) for t in TECNOLOGIAS_A_VIGILAR]


def _fechas_sin_respaldo(cv: dict, texto: str, base: str) -> list:
    """Períodos y años del CV generado que tu cv.md no tiene (la IA no puede ponerle fecha a lo que no la tiene)."""
    anios_base = set(ANIO.findall(base))
    alertas, avisados = [], set()
    for clave, nombre in (("experiencia", "puesto"), ("formacion", "titulo")):
        for bloque in cv.get(clave, []):
            periodo = norm(bloque.get("periodo", ""))
            nuevos = [a for a in ANIO.findall(periodo) if a not in anios_base]
            abierto = HASTA_HOY.search(periodo) and not PERIODO_ABIERTO.search(base)
            if nuevos or abierto:
                avisados.update(nuevos)
                alertas.append(f"Pone «{bloque['periodo']}» como período de «{bloque.get(nombre) or clave}»: "
                               "tu cv.md no tiene esa fecha, revisala.")
    for anio in dict.fromkeys(ANIO.findall(texto)):
        if anio not in anios_base and anio not in avisados:
            alertas.append(f"Menciona el año {anio}, que no aparece en tu cv.md: revisá las fechas.")
    return alertas


def verificar(cv: dict, cv_base: str, cfg: dict) -> list:
    """Alertas para revisar a mano: tecnologías, años de experiencia o fechas del CV generado que tu cv.md no
    respalda."""
    if not cv_base.strip():
        return ["No encontré tu perfil/cv.md, así que no pude comparar el CV generado con tu CV."]
    texto, base = norm(texto_del_cv(cv)), norm(cv_base)
    alertas, vistos = [], set()
    for nombre, alias in _vocabulario(cfg):
        if norm(nombre) in vistos:
            continue
        vistos.add(norm(nombre))
        if find_all(texto, alias) and not find_all(base, alias):
            alertas.append(f"Menciona «{nombre}», que no aparece en tu cv.md: revisá que sea cierto.")
    for frase in dict.fromkeys(m.group(0) for m in ANOS_DE_EXPERIENCIA.finditer(texto)):
        if frase not in base:
            alertas.append(f"Dice «{frase}»: tu cv.md no lo dice así, revisalo.")
    return alertas + _fechas_sin_respaldo(cv, texto, base)


# ---------- cobertura de palabras clave del aviso ----------

# Cómo se muestran los alias de los grupos sin sinónimos (en el config están en minúsculas y sin acentos).
NOMBRES_VISIBLES = {
    "power bi": "Power BI", "business intelligence": "Business Intelligence", "data analytics": "Data Analytics",
    "analisis de datos": "Análisis de datos", "etl": "ETL", "sql": "SQL", "mysql": "MySQL", "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL", "sqlite": "SQLite", "html": "HTML", "html5": "HTML5", "css": "CSS", "css3": "CSS3",
}


def nombre_visible(nombre: str) -> str:
    """Una palabra clave como se muestra en el panel («power bi» → «Power BI»)."""
    return NOMBRES_VISIBLES.get(nombre, nombre[:1].upper() + nombre[1:])


@lru_cache(maxsize=1024)
def _rx_palabra(alias: str) -> re.Pattern:
    # Como el filtro, pero lo que sigue a un punto no cuenta: «js» no aparece en «Next.js» ni en «react.js».
    return re.compile(r"(?<!\.)" + _rx(alias).pattern)


def aparece(texto: str, alias) -> bool:
    """True si el texto (ya normalizado con `norm`) nombra alguna de las formas de una palabra clave."""
    return any(a.strip() and _rx_palabra(a.strip()).search(texto) for a in alias)


def vocabulario_del_aviso(cfg: dict) -> list:
    """El vocabulario del control más las habilidades de los perfiles funcional y soporte (si están encendidos).

    Una habilidad que comparte un alias con una entrada del vocabulario le suma a esa entrada los alias que nadie
    tiene (SQL suma «bases de datos», Scrum suma «metodologías ágiles»): así no se cuenta dos veces ni queda como algo
    que no tenés. Las demás entran como entradas nuevas.
    """
    vocabulario = _vocabulario(cfg)
    conocidos = {norm(a) for _, alias in vocabulario for a in alias}
    funcional = list(habilidades_funcional(cfg).items()) if funcional_habilitado(cfg) else []
    soporte = list(habilidades_soporte(cfg).items()) if soporte_habilitado(cfg) else []
    for nombre, alias in funcional + soporte:
        propios = {norm(a) for a in alias}
        nuevos = [a for a in alias if norm(a) not in conocidos]
        entrada = next((e for e in vocabulario if propios & {norm(a) for a in e[1]}), None)
        if entrada is None:
            vocabulario.append((nombre, list(alias)))
        else:
            entrada[1].extend(nuevos)
        conocidos.update(norm(a) for a in nuevos)
    return vocabulario


def cobertura(cv: dict, cv_base: str, aviso: str, cfg: dict) -> dict:
    """Las palabras clave del aviso, en tres grupos: las que ya están en el CV generado, las que tu cv.md tiene pero
    quedaron afuera (podés sumarlas) y las que no tenés (esas no se ponen: no se miente en el CV)."""
    texto, base, pedido = norm(texto_del_cv(cv)), norm(cv_base), norm(aviso)
    grupos = {"en_el_cv": [], "afuera": [], "no_tenes": []}
    vistos = set()
    for nombre, alias in vocabulario_del_aviso(cfg):
        visible = nombre_visible(nombre)
        if norm(visible) in vistos or not aparece(pedido, alias):
            continue
        vistos.add(norm(visible))
        if aparece(texto, alias):
            grupos["en_el_cv"].append(visible)
        elif aparece(base, alias):
            grupos["afuera"].append(visible)
        else:
            grupos["no_tenes"].append(visible)
    grupos["total"] = sum(len(v) for v in grupos.values())
    return grupos


# ---------- encabezado (tus datos, sin IA) ----------

def encabezado(cv_base: str) -> dict:
    """Nombre y datos de contacto del CV: salen de .env y de tu cv.md, nunca de la respuesta de la IA.

    Los links salen solo de la cabecera del cv.md (antes de la primera sección «## »): los repositorios de tus
    proyectos, que pueden ser de otras personas, no van al encabezado.
    """
    ubicacion = _UBICACION.search(cv_base)
    contacto = contacto_candidato()
    cabecera = _PRIMERA_SECCION.split(cv_base, maxsplit=1)[0]
    enlaces = dict.fromkeys(m.group(1) for m in _ENLACE.finditer(cabecera))
    datos = [ubicacion.group(1).strip() if ubicacion else "", contacto["telefono"], contacto["email"], *enlaces]
    return {"nombre": nombre_candidato(), "datos": [d for d in datos if d]}
