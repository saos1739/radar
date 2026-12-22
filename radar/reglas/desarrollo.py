"""Perfil «desarrollo» (y «datos», que usa las mismas reglas): tu stack, el ajeno y los puestos objetivo.

Es el perfil por defecto: un aviso que no es funcional ni de soporte se evalúa con estas reglas."""

import re

from .texto import _rx, _sin_contenidos, find_all, find_term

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


# «Globex selecciona Desarrollador», «Seleccionamos...»: la empresa busca gente, no es un puesto de selección de personal.
EMPRESA_SELECCIONA = re.compile(r"(?<![a-z])selecciona(?:mos|n)?(?![a-z])")


def stack_core(cfg: dict) -> dict:
    """Stack propio {nombre: [alias]} según config.json; si falta, el default."""
    return cfg.get("perfil", {}).get("stack_core") or STACK_CORE


def stack_ajeno(cfg: dict) -> list:
    """Términos del título que descartan la oferta, según config.json; si faltan, el default."""
    return cfg.get("perfil", {}).get("stack_ajeno") or TITULO_STACK_AJENO


def puestos_objetivo(cfg: dict) -> dict:
    """Puestos objetivo {nombre: [términos del título]} según config.json; si faltan, el default."""
    return cfg.get("perfil", {}).get("puestos_objetivo") or PUESTOS_OBJETIVO


def _nucleo_distintivo(texto: str, stack: dict) -> list:
    """Tecnologías del stack propio que prueban un puesto de tu palo (sin SQL, HTML ni REST, que son genéricas)."""
    return [n for n, aliases in stack.items() if n not in STACK_CORE_NO_DISTINTIVO and find_term(texto, aliases)]


# ---------- reglas del perfil dentro de `scoring.evaluate` ----------
# Los tres perfiles (desarrollo, funcional y soporte) exponen las mismas: `evaluate` elige el módulo según el aviso.

COMPLEMENTARIAS = True  # también suma las herramientas de STACK_COMPLEMENTARIO
EXCLUYENTES_DESC = DESC_EXCLUYENTES_NO_DEV  # paso 10: frases de la descripción que descartan


def habilidades(cfg: dict) -> dict:
    """Lo que suma puntos en este perfil: tu stack principal."""
    return stack_core(cfg)


def excluye_titulo(title: str, f: dict, cfg: dict) -> str | None:
    """Paso 2 del filtro: el título no es de un puesto técnico."""
    hit = find_term(EMPRESA_SELECCIONA.sub(" ", title), f["titulo_no_tecnico"])
    return f"No es un puesto de desarrollo («{hit}»)" if hit else None


def excluye_titulo_ajeno(title: str, cfg: dict, matched_core: list) -> tuple:
    """Paso 3: tecnología o rubro ajeno en el título. Devuelve (motivo del descarte, tecnología ajena que se conserva
    con penalización porque el título también pide tu stack); cada uno None si no corresponde."""
    has_primary_dev_stack = any(k not in STACK_CORE_NO_PRIMARIO for k in matched_core)
    ajenos_titulo = _sin_contenidos(find_all(title, stack_ajeno(cfg)))
    hit_foreign_title = ajenos_titulo[0] if ajenos_titulo else None
    if hit_foreign_title and not has_primary_dev_stack:
        return f"Pide tecnología/rubro ajeno a tu CV en el título («{hit_foreign_title}»)", None
    if hit_foreign_title and (hit_foreign_title in TITULO_AJENO_DURO or len(ajenos_titulo) >= 2):
        # «Frontend (React y/o Angular)» no es un puesto centrado en Angular: el título también pide tu stack. Sí
        # lo es si nombra más tecnologías ajenas que tuyas («PL/SQL – Oracle Forms – JavaScript»).
        sin_ajenos = title
        for t in ajenos_titulo:
            sin_ajenos = _rx(t).sub(" ", sin_ajenos)
        propio_en_titulo = _nucleo_distintivo(sin_ajenos, stack_core(cfg))
        if propio_en_titulo and len(propio_en_titulo) >= len(ajenos_titulo):
            return None, hit_foreign_title
        return f"Puesto centrado en «{hit_foreign_title}» (no coincide con tu stack principal)", None
    return None, None


def nivel_de_entrada(texto: str) -> bool:
    """Una señal de nivel de entrada propia del perfil, además de junior, trainee y compañía. Desarrollo no tiene."""
    return False


def puntos_por_habilidades(n: int) -> tuple:
    """Puntos y comienzo del motivo por las `n` habilidades del perfil que nombra el aviso."""
    return min(35, 7 * n), "Coincide con tu stack principal: "


def ajenos_en_desc(desc: str, f: dict) -> list:
    """Tecnologías ajenas de la descripción que restan puntos."""
    return find_all(desc, f["tecnologias_ajenas"])
