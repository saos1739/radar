"""Preparación automática: CV adaptado y speech de las mejores ofertas nuevas, con un tope diario.

La dispara n8n todos los días (flujo en `n8n/radar-preparar.json`) con un pedido a la API local del panel
(`POST /api/preparar`), o vos a mano con `python -m radar preparar`. Para n8n está apagada salvo que
`ia.preparacion_automatica.habilitada` sea true en config.json. El tope diario cuida la cuota gratuita de Gemini:
cada oferta gasta 2 o 3 pedidos (programa del aviso, CV y carta con speech).

Nunca postula ni inicia sesión en ningún portal: deja el CV y la preparación listos en el panel para que los revises.
"""

import json
import threading
import time
from datetime import date

from . import ai, db
from .config import load_config

DEFAULTS = {"habilitada": False, "max_por_dia": 3, "puntaje_minimo": 70, "dias": 7}
CLAVE_META = "preparacion_automatica"  # {"fecha": "AAAA-MM-DD", "n": ofertas preparadas ese día}
PAUSA_SEG = 10  # entre oferta y oferta: el plan gratuito de Gemini limita los pedidos por minuto

_lock = threading.Lock()


def opciones(cfg: dict) -> dict:
    """`ia.preparacion_automatica` de config.json con sus valores por defecto (sin la sección queda apagada)."""
    return {**DEFAULTS, **(cfg.get("ia", {}).get("preparacion_automatica") or {})}


def en_curso() -> bool:
    """True si ya hay una preparación automática corriendo."""
    return _lock.locked()


def hechas_hoy() -> int:
    """Cuántas ofertas se prepararon hoy (el contador vuelve a cero cada día)."""
    try:
        dato = json.loads(db.get_meta(CLAVE_META) or "{}")
    except (TypeError, ValueError):
        return 0
    return int(dato.get("n", 0)) if dato.get("fecha") == date.today().isoformat() else 0


def _anotar_hoy(n: int) -> None:
    db.set_meta(CLAVE_META, json.dumps({"fecha": date.today().isoformat(), "n": n}))


def preparar(maximo: int | None = None, forzar: bool = False, log=print) -> dict:
    """Prepara las mejores ofertas recientes que todavía no tienen CV adaptado, hasta el tope del día.

    `forzar` (el comando a mano) no mira el interruptor de config.json, pero sí el tope diario.
    Devuelve cuántas preparó; si no hizo nada, `motivo` dice por qué.
    """
    if not _lock.acquire(blocking=False):
        return {"hechas": 0, "motivo": "Ya hay una preparación en curso."}
    try:
        db.init_db()
        conf = opciones(load_config())
        if not (conf["habilitada"] or forzar):
            return {"hechas": 0, "motivo": "La preparación automática está apagada "
                                           "(ia.preparacion_automatica.habilitada en config.json)."}
        if not ai.available():
            return {"hechas": 0, "motivo": "Falta la clave de Gemini (pestaña Configuración)."}
        tope, previas = int(conf["max_por_dia"]), hechas_hoy()
        cupo = tope - previas if maximo is None else min(tope - previas, maximo)
        if cupo <= 0:
            return {"hechas": 0, "motivo": f"Hoy ya se prepararon {previas} de {tope} ofertas (tope diario)."}
        ofertas = db.para_preparar(int(conf["puntaje_minimo"]), cupo, int(conf["dias"]))
        if not ofertas:
            return {"hechas": 0, "motivo": "No hay ofertas nuevas para preparar."}
        log(f"Preparación: CV y speech de {len(ofertas)} ofertas…")
        hechas, preparadas, errores = 0, [], []
        for i, job in enumerate(ofertas):
            if i:
                time.sleep(PAUSA_SEG)
            historial = db.historial_postulaciones(excluir=job["id"])
            try:
                cv = ai.tailor_cv(job, programa=ai.detectar_programa(job), historial=historial)
            except ai.AIRateLimit as e:
                errores.append(str(e))
                log(f"   Preparación pausada: {e}")
                break
            except ai.AIError as e:
                errores.append(f"{job['title']}: {e}")
                log(f"   ⚠ {job['title']}: {e}")
                continue
            db.set_cv_adaptado(job["id"], cv)
            hechas += 1
            _anotar_hoy(previas + hechas)
            preparadas.append({"id": job["id"], "titulo": job["title"]})
            log(f"   CV listo: {job['title']}")
            if job["cover_letter"]:
                continue  # una carta que ya generaste (y quizás editaste) no se pisa
            try:
                out = ai.write_letter(job, historial=historial)
            except ai.AIError as e:
                errores.append(f"{job['title']} (carta y speech): {e}")
                log(f"   ⚠ carta y speech de {job['title']}: {e}")
                if isinstance(e, ai.AIRateLimit):
                    break
                continue
            db.set_letter(job["id"], out.get("carta", ""), out.get("mensaje_recruiter", ""), True,
                          out.get("preguntas_probables", []), out.get("entrevista"))
        return {"hechas": hechas, "preparadas": preparadas, "errores": errores, "hoy": previas + hechas, "tope": tope}
    finally:
        _lock.release()
