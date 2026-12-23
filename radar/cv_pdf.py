"""Qué CV en PDF va a cada oferta, según su perfil, y qué decirte si ése no está. Sin IA.

Dónde está cada uno sale del `.env` (`config.CV_PDF_ENV`). El principal va a desarrollo y cloud, y a los perfiles que no
tienen uno propio.
"""

from pathlib import Path
from typing import NamedTuple

from .config import CV_PDF_ENV, cv_pdf_path

NOMBRES = {"principal": "CV principal", "datos": "CV de datos", "funcional": "CV funcional", "soporte": "CV de soporte"}


class CvPdf(NamedTuple):
    """Uno de tus CV: cuál es (`tipo`, una clave de `NOMBRES`), dónde dice el `.env` que está y si el archivo sigue ahí.
    `aviso` es lo que tenés que saber antes de mandarlo; vacío si es el que toca."""
    tipo: str
    ruta: Path | None
    encontrado: bool
    aviso: str = ""

    @property
    def nombre(self) -> str:
        return NOMBRES[self.tipo]


def _se_movio(cv: CvPdf, mientras: str = "") -> str:
    return (f"No encuentro tu {cv.nombre} en «{cv.ruta}»{mientras}. Si lo moviste o le cambiaste el nombre, corregí "
            f"{CV_PDF_ENV[cv.tipo]} en el archivo .env y recargá la página.")


def buscar(tipo: str) -> CvPdf:
    """Ese CV, con el aviso si ya no está donde dice el `.env`."""
    ruta = cv_pdf_path(tipo)
    cv = CvPdf(tipo, ruta, bool(ruta and ruta.is_file()))
    return cv._replace(aviso=_se_movio(cv)) if ruta and not cv.encontrado else cv


def para(perfil: str | None) -> CvPdf:
    """El CV para una oferta de ese perfil: el suyo o, si no está, el principal con el aviso."""
    propio, principal = buscar(perfil if perfil in NOMBRES else "principal"), buscar("principal")
    if propio.encontrado or not principal.encontrado:
        return propio if propio.ruta else principal
    va = ", así que va el principal"
    return principal._replace(aviso=_se_movio(propio, va) if propio.ruta else f"No tenés un {propio.nombre}{va}.")
