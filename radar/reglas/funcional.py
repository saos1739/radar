"""Perfil «funcional» (opcional): Analista Funcional Jr / Trainee, Analista de Sistemas Jr y Business Analyst Jr."""

from ..util import norm
from .desarrollo import (
    DESC_EXCLUYENTES_NO_DEV,
    DESC_STACK_AJENO_ESTRICTO,
    _nucleo_distintivo,
    puestos_objetivo,
    stack_ajeno,
    stack_core,
)
from .soporte import SOPORTE_TITULOS, soporte_cfg, soporte_habilitado
from .texto import find_all, find_term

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


# ---------- reglas del perfil dentro de `scoring.evaluate` ----------
# Los tres perfiles (desarrollo, funcional y soporte) exponen las mismas: `evaluate` elige el módulo según el aviso.

COMPLEMENTARIAS = False
# Las de desarrollo (zona, mesa de ayuda, hardware) más las propias, salvo la frase que justamente lo admite («no son
# puestos para perfiles de desarrollo»).
EXCLUYENTES_DESC = DESC_EXCLUYENTES_FUNCIONAL


def habilidades(cfg: dict) -> dict:
    """Lo que suma puntos en este perfil: lo que tu CV aporta a un puesto funcional."""
    return habilidades_funcional(cfg)


def excluye_titulo(title: str, f: dict, cfg: dict) -> str | None:
    """Paso 2 del filtro: un «analista» de otro rubro."""
    hit = find_term(title, FUNCIONAL_TITULO_NO_IT) or (
        not find_term(title, FUNCIONAL_MARCAS_IT) and find_term(title, FUNCIONAL_RUBROS))
    return f"Es un puesto de analista de otro rubro, no de sistemas («{hit}»)" if hit else None


def excluye_titulo_ajeno(title: str, cfg: dict, matched_core: list) -> tuple:
    """Paso 3: funcional de ERP o tecnología ajena en el título. Devuelve (motivo del descarte, None)."""
    hit = find_term(title, FUNCIONAL_ERP)
    if hit:
        return f"Funcional de ERP (SAP u otro), fuera de tu perfil («{hit}»)", None
    hit = find_term(title, stack_ajeno(cfg))
    if hit:
        return f"Pide tecnología/rubro ajeno a tu CV en el título («{hit}»)", None
    return None, None


def nivel_de_entrada(texto: str) -> bool:
    """El perfil funcional no tiene una señal de nivel propia."""
    return False


def puntos_por_habilidades(n: int) -> tuple:
    """Puntos y comienzo del motivo por las `n` habilidades del perfil que nombra el aviso."""
    return (min(FUNCIONAL_TOPE_HABILIDADES, FUNCIONAL_PUNTOS_POR_HABILIDAD * n),
            "Coincide con lo que tu CV aporta a un puesto funcional: ")


def ajenos_en_desc(desc: str, f: dict) -> list:
    """En funcional el stack del equipo de desarrollo no resta: el ERP sí."""
    return find_all(desc, FUNCIONAL_ERP)
