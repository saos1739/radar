"""Si las reglas cambian (otra versión del código o config.json editado a mano), las ofertas guardadas se recalculan
solas al abrir el panel o al buscar, sin llenar el próximo resumen de ofertas viejas."""

import copy
from datetime import datetime, timedelta

from radar import db, runner, scoring
from radar.config import load_config
from tests.helpers import oferta

FUNCIONAL = "Analista Funcional Jr"
DESC = "Relevamiento con usuarios, prototipos en Figma y consultas SQL. Trabajamos con Scrum."
VIEJO = {"score": 40, "reasons": [], "excluded": True, "exclude_reason": "Regla vieja", "etiqueta": None,
         "perfil": "desarrollo"}


def guardar_con_reglas_viejas(uid, dias=0, puntaje=VIEJO):
    job_id = db.insert_job(oferta(uid, DESC, FUNCIONAL), puntaje)
    hace = (datetime.now() - timedelta(days=dias)).isoformat(timespec="seconds")
    with db.connect() as conn:
        conn.execute("UPDATE jobs SET found_at = ? WHERE id = ?", (hace, job_id))
    return job_id


def test_la_primera_vez_recalcula_y_despues_no(base):
    job_id = guardar_con_reglas_viejas("a")
    assert runner.recalcular_si_cambiaron_reglas(load_config()) == 1
    fila = db.get_job(job_id)
    assert fila["perfil"] == "funcional" and not fila["excluded"]
    assert runner.recalcular_si_cambiaron_reglas(load_config()) == 0


def test_cambiar_config_a_mano_vuelve_a_recalcular(base):
    job_id = guardar_con_reglas_viejas("a")
    runner.recalcular_si_cambiaron_reglas(load_config())
    cfg = copy.deepcopy(load_config())
    cfg["perfil"]["funcional"]["habilitado"] = False
    assert scoring.firma_reglas(cfg) != scoring.firma_reglas(load_config())
    assert runner.recalcular_si_cambiaron_reglas(cfg) == 1
    assert db.get_job(job_id)["perfil"] == "desarrollo"


def test_las_viejas_que_pasan_a_visibles_no_van_al_resumen(base):
    vieja = guardar_con_reglas_viejas("vieja", dias=10)
    nueva = guardar_con_reglas_viejas("nueva", dias=2)
    ya_visible = guardar_con_reglas_viejas("visible", dias=10, puntaje={**VIEJO, "excluded": False,
                                                                       "exclude_reason": None})
    runner.recalcular_si_cambiaron_reglas(load_config())
    assert db.get_job(vieja)["notified_at"] is not None
    assert db.get_job(nueva)["notified_at"] is None
    assert db.get_job(ya_visible)["notified_at"] is None


def test_recalcular_a_mano_guarda_la_firma(base):
    guardar_con_reglas_viejas("a")
    runner.rescore_all()
    assert runner.recalcular_si_cambiaron_reglas(load_config()) == 0
