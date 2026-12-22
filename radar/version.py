"""Huella del código del panel: dice si el que está abierto arrancó con el código que hay ahora en la carpeta."""

import hashlib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def huella_codigo(raiz: Path = BASE_DIR) -> str:
    """Huella de lo que el panel carga una sola vez al arrancar: el código, las plantillas y las dependencias.

    `config.json` y `perfil/` no cuentan: se releen solos.
    """
    archivos = [*sorted((raiz / "radar").rglob("*.py")), *sorted((raiz / "radar" / "templates").glob("*.html")),
                raiz / "requirements.txt"]
    huella = hashlib.sha256()
    for archivo in archivos:
        if archivo.is_file():
            huella.update(archivo.relative_to(raiz).as_posix().encode("utf-8"))
            huella.update(archivo.read_bytes())
    return huella.hexdigest()[:16]
