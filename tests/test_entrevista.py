"""Speech y preparación de la entrevista, y el historial de postulaciones que usa la IA como contexto."""

import json
import sqlite3
from datetime import datetime, timedelta

import pytest

from radar import ai, db
from tests.helpers import guardar

ENTREVISTA = {"speech": "Hola, soy Persona de Prueba y busco mi primer empleo en IT.",
              "investigar": ["Qué hace la empresa (su sitio)."],
              "preguntas_para_hacer": ["¿Cómo es el equipo?", "¿Cómo se aprende acá?", "¿Qué desafío tiene el puesto?"]}


def _hace(dias: int) -> str:
    return (datetime.now() - timedelta(days=dias)).isoformat(timespec="seconds")


class TestHistorial:
    def test_cuenta_postulaciones_y_entrevistas_por_perfil(self, base):
        a = guardar(uid="a", titulo="Frontend Jr")
        b = guardar(uid="b", titulo="Backend Jr")
        c = guardar(uid="c", titulo="Analista de Datos Jr")
        guardar(uid="d", titulo="Fullstack Jr")  # nueva: no es una postulación
        for job_id, estado in ((a, "entrevista"), (b, "postulada"), (c, "postulada")):
            db.set_status(job_id, estado)
        historial = db.historial_postulaciones()
        assert historial["por_perfil"]["desarrollo"] == {"postuladas": 2, "entrevistas": 1, "rechazadas": 0}
        assert historial["por_perfil"]["datos"] == {"postuladas": 1, "entrevistas": 0, "rechazadas": 0}
        resultados = {p["titulo"]: p["resultado"] for p in historial["postulaciones"]}
        assert resultados["Frontend Jr"] == "llegó a entrevista"
        assert "sin respuesta" in resultados["Backend Jr"]

    def test_dias_sin_respuesta_y_programa_del_cv(self, base):
        job_id = guardar(uid="a")
        db.set_status(job_id, "postulada")
        db.set_cv_adaptado(job_id, {"programa": {"nombre": "Workday"}})
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET status_at = ? WHERE id = ?", (_hace(12), job_id))
        p = db.historial_postulaciones()["postulaciones"][0]
        assert p["resultado"] == "sin respuesta hace 12 días" and p["programa"] == "Workday"

    def test_no_manda_empresa_ni_notas_y_excluye_la_oferta_actual(self, base):
        vieja, actual = guardar(uid="a"), guardar(uid="b")
        db.set_notes(vieja, "Me atendió Laura, de RR. HH.")
        for job_id in (vieja, actual):
            db.set_status(job_id, "postulada")
        historial = db.historial_postulaciones(excluir=actual)
        assert len(historial["postulaciones"]) == 1
        texto = json.dumps(historial, ensure_ascii=False)
        assert "Laura" not in texto and "ACME" not in texto

    def test_las_descartadas_no_cuentan(self, base):
        db.set_status(guardar(uid="a"), "descartada")
        assert db.historial_postulaciones() == {"por_perfil": {}, "postulaciones": []}

    def test_respeta_el_limite_pero_cuenta_todo(self, base):
        for i in range(5):
            db.set_status(guardar(uid=str(i)), "postulada")
        historial = db.historial_postulaciones(limite=2)
        assert len(historial["postulaciones"]) == 2
        assert historial["por_perfil"]["desarrollo"]["postuladas"] == 5


class TestBase:
    def test_guarda_la_preparacion_con_la_carta(self, base):
        job_id = guardar()
        db.set_letter(job_id, "Carta", "Mensaje", True, [], ENTREVISTA)
        assert json.loads(db.get_job(job_id)["entrevista"]) == ENTREVISTA

    def test_editar_la_carta_no_borra_la_preparacion(self, base):
        job_id = guardar()
        db.set_letter(job_id, "Carta", "Mensaje", True, [], ENTREVISTA)
        db.set_letter(job_id, "Carta editada", "Mensaje", True)
        assert json.loads(db.get_job(job_id)["entrevista"]) == ENTREVISTA

    def test_la_plantilla_sin_ia_la_deja_vacia(self, base):
        job_id = guardar()
        db.set_letter(job_id, "Carta", "Mensaje", True, [], ENTREVISTA)
        db.set_letter(job_id, "Carta", "Mensaje", False, [], ai.normalizar_entrevista(None))
        guardada = json.loads(db.get_job(job_id)["entrevista"])
        assert guardada == {"speech": "", "investigar": [], "preguntas_para_hacer": []}

    def test_migra_una_base_anterior_sin_la_columna(self, tmp_path, monkeypatch):
        ruta = tmp_path / "vieja.db"
        monkeypatch.setenv("RADAR_DB", str(ruta))
        esquema_anterior = "\n".join(linea for linea in db.SCHEMA.splitlines()
                                     if not linea.strip().startswith("entrevista "))
        with sqlite3.connect(ruta) as conn:
            conn.executescript(esquema_anterior)
        db.init_db()
        with sqlite3.connect(ruta) as conn:
            assert "entrevista" in {fila[1] for fila in conn.execute("PRAGMA table_info(jobs)")}


class TestPanel:
    @pytest.fixture
    def cliente(self, panel, monkeypatch):
        cliente, _, _ = panel
        monkeypatch.setattr(ai, "available", lambda: True)
        monkeypatch.setattr(ai, "nombre_candidato", lambda: "Persona de Prueba")
        return cliente

    def test_la_carta_con_ia_guarda_y_muestra_la_preparacion(self, cliente, monkeypatch):
        previa = guardar(uid="previa", titulo="Frontend Jr")
        db.set_status(previa, "entrevista")
        job_id = guardar(uid="actual")
        recibido = {}

        def falsa_carta(job, historial=None):
            recibido["historial"] = historial
            return {"carta": "Carta", "mensaje_recruiter": "Hola", "preguntas_probables": [], "entrevista": ENTREVISTA}

        monkeypatch.setattr(ai, "write_letter", falsa_carta)
        cliente.post(f"/oferta/{job_id}/carta", data={"modo": "ia"})
        assert [p["titulo"] for p in recibido["historial"]["postulaciones"]] == ["Frontend Jr"]
        html = cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
        assert "Preparación de la entrevista" in html and ENTREVISTA["speech"] in html
        assert "Qué averiguar de ACME antes de ir" in html and "¿Cómo se aprende acá?" in html
        assert "12 palabras, unos 5 segundos" in html  # la duración se calcula a 150 palabras por minuto

    def test_con_la_plantilla_invita_a_generarla_con_ia(self, cliente):
        job_id = guardar()
        cliente.post(f"/oferta/{job_id}/carta", data={"modo": "plantilla"})
        html = cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
        assert "Generá la carta con IA para tener tu speech" in html
        assert 'id="speech-txt"' not in html
