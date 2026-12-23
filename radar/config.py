"""Carga de configuración, variables de entorno y rutas del proyecto."""

import json
import os
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config.json"
CV_PATH = BASE_DIR / "perfil" / "cv.md"
CANDIDATO_PATH = BASE_DIR / "perfil" / "candidato.json"
CANDIDATO_EJEMPLO = BASE_DIR / "perfil" / "candidato.example.json"
RESPUESTAS_PATH = BASE_DIR / "perfil" / "respuestas.md"
RESPUESTAS_EJEMPLO = BASE_DIR / "perfil" / "respuestas.example.md"
# Secciones de candidato.json: respuestas de pre-filtro, enlaces, stack por defecto, datos para la IA, plantillas sin IA
# y palabras que nunca tienen que aparecer en archivos versionados (lo controla tests/test_candidato.py).
SECCIONES_CANDIDATO = {"candidato": dict, "enlaces": dict, "stack": str, "ia": dict, "carta": dict, "mensaje": dict,
                       "vigilar": list}
ENV_PATH = BASE_DIR / ".env"


def _leer_env() -> dict:
    """Las variables del archivo .env, sin dependencias externas; vacío si no existe."""
    variables = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            variables.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    return variables


def load_env() -> None:
    """Carga las variables del .env en el proceso (no pisa las ya definidas)."""
    for key, value in _leer_env().items():
        os.environ.setdefault(key, value)


def save_env_value(key: str, value: str) -> None:
    """Guarda o reemplaza una variable en .env y la aplica al proceso actual."""
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    lines = [linea for linea in lines if not linea.strip().startswith(f"{key}=")]
    if value:
        lines.append(f"{key}={value}")
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if value:
        os.environ[key] = value
    else:
        os.environ.pop(key, None)


def db_path() -> Path:
    """La base se guarda fuera de Google Drive para evitar conflictos de sincronización con SQLite."""
    custom = os.environ.get("RADAR_DB")
    if custom:
        path = Path(custom)
    elif os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        path = Path(os.environ["LOCALAPPDATA"]) / "RadarEmpleo" / "radar.db"
    else:
        path = BASE_DIR / "data" / "radar.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def load_config() -> dict:
    """Se relee en cada búsqueda para que los cambios del panel apliquen sin reiniciar."""
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_config(cfg: dict) -> None:
    """Guarda config.json con acentos legibles y sangría de 2 espacios."""
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def load_cv() -> str:
    """El texto de perfil/cv.md, o vacío si todavía no existe."""
    return CV_PATH.read_text(encoding="utf-8") if CV_PATH.exists() else ""


def load_respuestas() -> str:
    """Tus textos para las preguntas de los formularios (`perfil/respuestas.md`, que no se versiona), o vacío.

    Un archivo ilegible avisa y cuenta como vacío, para que la página se vea igual.
    """
    if not RESPUESTAS_PATH.is_file():
        return ""
    try:
        return RESPUESTAS_PATH.read_text(encoding="utf-8-sig")  # «-sig»: acepta el BOM del Bloc de notas
    except (OSError, UnicodeDecodeError) as e:
        print(f"No pude leer {RESPUESTAS_PATH.name} ({e}); guardalo en UTF-8.", file=sys.stderr)
        return ""


# Tu foto para el CV adaptado, junto al cv.md. Nunca se versiona (está en .gitignore).
FOTOS = ("foto.jpg", "foto.jpeg", "foto.png", "foto.webp")


def foto_path() -> Path | None:
    """La foto local para el CV (perfil/foto.jpg, .jpeg, .png o .webp), o None si no hay."""
    return next((CV_PATH.parent / nombre for nombre in FOTOS if (CV_PATH.parent / nombre).is_file()), None)


# Tus CV en PDF, los que mandás, y la variable del .env que dice dónde está cada uno (ver `cv_pdf.py`).
CV_PDF_ENV = {"principal": "CANDIDATO_CV_PDF", "datos": "CANDIDATO_CV_PDF_DATOS",
              "funcional": "CANDIDATO_CV_PDF_FUNCIONAL", "soporte": "CANDIDATO_CV_PDF_SOPORTE"}


def cv_pdf_path(tipo: str) -> Path | None:
    """Dónde está ese CV en PDF, o None si no lo configuraste. Puede que el archivo ya no esté ahí.

    Se lee del .env en el momento: si lo moviste, alcanza con corregir la línea y recargar la página.
    """
    clave = CV_PDF_ENV[tipo]
    valor = _leer_env().get(clave, os.environ.get(clave, "")).strip()
    return Path(valor) if valor else None


def gemini_key() -> str:
    """La clave de la API de Gemini (GEMINI_API_KEY del entorno o del .env), sin espacios."""
    return os.environ.get("GEMINI_API_KEY", "").strip()


_LINEA_CONTACTO_CV = re.compile(r"^\*\*Contacto:\*\*\s*(.+)$", re.MULTILINE)
_TELEFONO = re.compile(r"\+?\d[\d\s().-]{7,}\d")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _contacto_del_cv() -> dict:
    """Lee teléfono y mail de la línea '**Contacto:**' del cv local (si existe)."""
    linea = _LINEA_CONTACTO_CV.search(load_cv())
    texto = linea.group(1) if linea else ""
    telefono = _TELEFONO.search(texto)
    email = _EMAIL.search(texto)
    return {"telefono": telefono.group(0) if telefono else "", "email": email.group(0) if email else ""}


def contacto_candidato() -> dict:
    """Contacto que firma las cartas. Cada dato sale de CANDIDATO_TELEFONO / CANDIDATO_EMAIL
    y, si falta, del cv local. Si no está en ninguno queda vacío: nunca se escribe en el código."""
    del_cv = _contacto_del_cv()
    return {
        "telefono": os.environ.get("CANDIDATO_TELEFONO", "").strip() or del_cv["telefono"],
        "email": os.environ.get("CANDIDATO_EMAIL", "").strip() or del_cv["email"],
    }


def load_candidato() -> dict:
    """Tus datos para las respuestas, la IA y las plantillas: `perfil/candidato.json`, que no se versiona.

    Sin ese archivo (la nube, un clon nuevo) se leen de la variable RADAR_CANDIDATO_JSON, si existe; si tampoco, todas
    las secciones quedan vacías y el código usa textos genéricos, sin datos de nadie. Un archivo roto avisa y cuenta
    como vacío, para que la búsqueda diaria no se corte.
    """
    origen, datos = "", {}
    try:
        if CANDIDATO_PATH.is_file():
            origen = CANDIDATO_PATH.name
            datos = json.loads(CANDIDATO_PATH.read_text(encoding="utf-8-sig"))  # «-sig»: acepta el BOM del Bloc de notas
        elif os.environ.get("RADAR_CANDIDATO_JSON", "").strip():
            origen = "RADAR_CANDIDATO_JSON"
            datos = json.loads(os.environ["RADAR_CANDIDATO_JSON"])
    except (OSError, ValueError) as e:  # ValueError incluye el JSON roto y un archivo que no está en UTF-8
        print(f"No pude leer {origen} ({e}); guardalo como JSON en UTF-8. Sigo con textos genéricos.", file=sys.stderr)
        datos = {}
    if not isinstance(datos, dict):
        datos = {}
    return {clave: datos[clave] if isinstance(datos.get(clave), tipo) else tipo()
            for clave, tipo in SECCIONES_CANDIDATO.items()}


def texto_de(valor) -> str:
    """Un texto de candidato.json, o vacío si falta o no es un texto (null, una lista, un número)."""
    return valor.strip() if isinstance(valor, str) else ""


def nombre_candidato() -> str:
    """Nombre que firma las cartas: CANDIDATO_NOMBRE o, si falta, `candidato.nombre` de perfil/candidato.json."""
    return os.environ.get("CANDIDATO_NOMBRE", "").strip() or texto_de(load_candidato()["candidato"].get("nombre"))


def destinatario() -> str:
    """Destinatario del resumen por mail: RADAR_DESTINATARIO o, si no existe, GMAIL_USER."""
    return os.environ.get("RADAR_DESTINATARIO", "").strip() or os.environ.get("GMAIL_USER", "").strip()


load_env()
