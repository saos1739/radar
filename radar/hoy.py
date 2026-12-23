"""La cola de «Hoy»: qué oferta toca, qué hiciste con la última y cómo deshacerlo. Sin IA.

Lo del día se guarda en la tabla `meta`: las que dejaste para más tarde y la última decisión. Mañana empieza de cero.
"""

import json
from collections.abc import Callable
from datetime import date

from . import db

CLAVE = "hoy"
MAS_TARDE = "mas_tarde"
DECISIONES = ("postulada", "descartada", MAS_TARDE)


def _del_dia() -> tuple[list, dict | None]:
    """Los ids que hoy dejaste para más tarde, en orden, y la última decisión. Vacío si es de otro día o está roto."""
    try:
        datos = json.loads(db.get_meta(CLAVE) or "{}")
    except ValueError:
        datos = {}
    if not isinstance(datos, dict) or datos.get("dia") != date.today().isoformat():
        datos = {}
    mas_tarde, ultima = datos.get("mas_tarde"), datos.get("ultima")
    return mas_tarde if isinstance(mas_tarde, list) else [], ultima if isinstance(ultima, dict) else None


def _anotar(mas_tarde: list, ultima: dict | None) -> None:
    db.set_meta(CLAVE, json.dumps({"dia": date.today().isoformat(), "mas_tarde": mas_tarde, "ultima": ultima}))


def cola(dias: int = db.DIAS_PARA_POSTULAR) -> list:
    """Las ofertas para postular hoy, en orden (`db.para_postular`); al final, las que dejaste para más tarde."""
    lugar = {job_id: i for i, job_id in enumerate(_del_dia()[0], 1)}
    return sorted(db.para_postular(dias), key=lambda job: lugar.get(job["id"], 0))


def decidir(job_id: int, decision: str, cv_base: str | None = None, pdf_para: Callable | None = None) -> bool:
    """Anota qué hiciste con la oferta: te postulaste, no te interesa o la dejás para más tarde.

    Devuelve False, sin cambiar nada, si ya estaba decidida: un doble clic no cuenta dos veces. `cv_base` y `pdf_para`
    son los de `db.set_status`.
    """
    if decision not in DECISIONES:
        raise ValueError(f"Decisión inválida: {decision}")
    estado, antes = db.get_job(job_id)["status"], _del_dia()[0]
    if estado not in db.SIN_POSTULAR or (decision == MAS_TARDE and antes[-1:] == [job_id]):
        return False
    if decision == MAS_TARDE:
        mas_tarde = [*(i for i in antes if i != job_id), job_id]
    else:
        mas_tarde = antes
        db.set_status(job_id, decision, cv_base, pdf_para)
    _anotar(mas_tarde, {"id": job_id, "decision": decision, "antes": estado, "mas_tarde": antes})
    return True


def ultima() -> dict | None:
    """Lo último que decidiste hoy, con su oferta (`job`), o None. Si después le cambiaste el estado desde su página
    tampoco: deshacerlo borraría, por ejemplo, la fecha de la entrevista."""
    anotada = _del_dia()[1]
    job = db.get_job(anotada["id"]) if anotada else None
    if not job or job["status"] != (anotada["antes"] if anotada["decision"] == MAS_TARDE else anotada["decision"]):
        return None
    return {**anotada, "job": job}


def deshacer() -> bool:
    """Devuelve la última oferta que decidiste a donde estaba. False si no hay nada para deshacer."""
    anotada = ultima()
    if not anotada:
        return False
    if anotada["decision"] != MAS_TARDE:
        db.set_status(anotada["id"], anotada["antes"])
    _anotar(anotada["mas_tarde"], None)
    return True
