"""Perfil «soporte» (opcional, plan B): soporte técnico, mesa de ayuda y técnico de PC."""

from ..util import norm
from .desarrollo import puestos_objetivo
from .texto import find_term

# ---------- perfil «soporte»: soporte técnico, mesa de ayuda y técnico de PC (plan B al desarrollo) ----------
# Se enciende con `perfil.soporte.habilitado` en config.json; sin esa sección (o en false) los avisos de soporte se
# descartan como siempre. Los avisos de soporte se evalúan con reglas propias: no tienen stack de desarrollo, así que
# suman por lo que el candidato sabe de soporte y hardware y se descartan por lo que no es IT o no es de entrada.
#
# Títulos que, solos, definen un puesto de soporte (config.json los puede pisar con `perfil.soporte.titulos`).
SOPORTE_TITULOS = [
    "soporte tecnico", "soporte it", "soporte informatico", "it support", "technical support", "tecnico de soporte",
    "tecnico en soporte", "tecnico soporte", "tecnico/a de soporte", "tecnico/a soporte", "analista de soporte", "mesa de ayuda", "service desk", "help desk", "helpdesk",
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


# ---------- reglas del perfil dentro de `scoring.evaluate` ----------
# Los tres perfiles (desarrollo, funcional y soporte) exponen las mismas: `evaluate` elige el módulo según el aviso.

COMPLEMENTARIAS = False
EXCLUYENTES_DESC = SOPORTE_DESC_EXCLUYENTES


def habilidades(cfg: dict) -> dict:
    """Lo que suma puntos en este perfil: lo que sabés de soporte y hardware."""
    return habilidades_soporte(cfg)


def excluye_titulo(title: str, f: dict, cfg: dict) -> str | None:
    """Paso 2 del filtro: un «soporte» que no es de IT."""
    hit = find_term(title, SOPORTE_TITULO_NO_IT)
    return f"No es un puesto de soporte IT («{hit}»)" if hit else None


def excluye_titulo_ajeno(title: str, cfg: dict, matched_core: list) -> tuple:
    """Paso 3: soporte fuera de tu perfil o de nivel 2 o superior. Devuelve (motivo del descarte, None)."""
    hit = find_term(title, SOPORTE_TITULO_AJENO)
    if hit:
        return f"Puesto de soporte fuera de tu perfil («{hit}»)", None
    if find_term(title, SOPORTE_NIVEL_2) and not find_term(title, SOPORTE_NIVEL_1):
        return "Soporte de nivel 2 o superior (buscás un primer empleo)", None
    return None, None


def nivel_de_entrada(texto: str) -> bool:
    """«Soporte N1» es el nivel de entrada."""
    return bool(find_term(texto, SOPORTE_NIVEL_1))


def puntos_por_habilidades(n: int) -> tuple:
    """Puntos y comienzo del motivo por las `n` habilidades del perfil que nombra el aviso."""
    return (min(SOPORTE_TOPE_HABILIDADES, SOPORTE_PUNTOS_POR_HABILIDAD * n),
            "Coincide con lo que sabés de soporte y hardware: ")


def ajenos_en_desc(desc: str, f: dict) -> list:
    """En soporte, «Android» o «iOS» en la descripción no restan."""
    return []
