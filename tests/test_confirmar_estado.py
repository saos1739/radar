"""Volver a «Nueva» o «Me interesa» una oferta en la que te postulaste borra la postulación: el panel pide confirmarlo."""

import pytest

from radar import db

from .helpers import guardar

FETCH = {"X-Requested-With": "fetch"}


@pytest.fixture
def cliente(panel):
    return panel[0]


def _postulada(entrevista=False):
    job_id = guardar()
    db.set_status(job_id, "postulada", cv_base="cv base")
    if entrevista:
        db.set_status(job_id, "entrevista")
    return job_id


def _dia(campo, job_id):
    return db._dia(db.get_job(job_id)[campo])


class TestPideConfirmacion:
    @pytest.mark.parametrize("estado", db.SIN_POSTULAR)
    def test_sin_confirmar_no_cambia_nada_y_muestra_que_se_borra(self, cliente, estado):
        job_id = _postulada()
        antes = dict(db.get_job(job_id))
        r = cliente.post(f"/oferta/{job_id}/estado", data={"estado": estado})
        assert r.status_code == 302 and f"confirmar={estado}" in r.headers["Location"]
        assert dict(db.get_job(job_id)) == antes

        pagina = cliente.get(r.headers["Location"]).get_data(as_text=True)
        assert f"Pasarla a «{db.ESTADOS[estado]}» borra la fecha de postulación ({_dia('postulada_at', job_id)})" in pagina
        assert "el registro del CV que mandaste" in pagina
        assert f"Sí, pasarla a «{db.ESTADOS[estado]}»" in pagina

    def test_con_confirmar_la_cambia_y_la_borra(self, cliente):
        job_id = _postulada()
        cliente.post(f"/oferta/{job_id}/estado", data={"estado": "nueva", "confirmar": "1"})
        job = db.get_job(job_id)
        assert job["status"] == "nueva"
        assert (job["postulada_at"], job["entrevista_at"], job["cv_enviado"]) == (None, None, None)

    def test_con_entrevista_tambien_nombra_esa_fecha(self, cliente):
        job_id = _postulada(entrevista=True)
        r = cliente.post(f"/oferta/{job_id}/estado", data={"estado": "interesa"}, follow_redirects=True)
        assert f"la de entrevista ({_dia('entrevista_at', job_id)})" in r.get_data(as_text=True)
        assert db.get_job(job_id)["status"] == "entrevista"

    def test_una_descartada_despues_de_postular_tambien_pregunta(self, cliente):
        # El «↺» del listado la devuelve a Nueva: también borraría la postulación.
        job_id = _postulada()
        db.set_status(job_id, "descartada")
        r = cliente.post(f"/oferta/{job_id}/estado", data={"estado": "nueva"}, headers=FETCH)
        assert r.status_code == 409
        assert db.get_job(job_id)["postulada_at"] is not None


class TestPorFetch:
    def test_responde_409_con_el_aviso_y_no_cambia(self, cliente):
        job_id = _postulada()
        r = cliente.post(f"/oferta/{job_id}/estado", data={"estado": "interesa"}, headers=FETCH)
        assert r.status_code == 409
        aviso = r.get_json()["confirmar"]
        assert "borra la fecha de postulación" in aviso and aviso.endswith("¿Seguís?")
        assert db.get_job(job_id)["status"] == "postulada"

    def test_confirmado_la_cambia(self, cliente):
        job_id = _postulada()
        r = cliente.post(f"/oferta/{job_id}/estado", data={"estado": "interesa", "confirmar": "1"}, headers=FETCH)
        assert r.get_json() == {"ok": True}
        assert db.get_job(job_id)["postulada_at"] is None


class TestNoPreguntaSiNoBorraNada:
    def test_una_oferta_sin_postular(self, cliente):
        job_id = guardar()
        r = cliente.post(f"/oferta/{job_id}/estado", data={"estado": "interesa"}, headers=FETCH)
        assert r.get_json() == {"ok": True}

    @pytest.mark.parametrize("estado", ["rechazada", "descartada", "entrevista"])
    def test_los_estados_que_conservan_la_postulacion(self, cliente, estado):
        job_id = _postulada()
        r = cliente.post(f"/oferta/{job_id}/estado", data={"estado": estado}, headers=FETCH)
        assert r.get_json() == {"ok": True}
        assert db.get_job(job_id)["postulada_at"] is not None


class TestBotonesDeLaOferta:
    def test_con_postulacion_nueva_y_me_interesa_piden_confirmar(self, cliente):
        pagina = cliente.get(f"/oferta/{_postulada()}").get_data(as_text=True)
        assert pagina.count(" js-confirmar") == 2
        assert 'data-confirmar="Pasarla a «Nueva» borra' in pagina
        assert 'id="confirmar"' not in pagina  # el recuadro sólo aparece después de un intento sin confirmar

    def test_sin_postulacion_ningun_boton_pregunta(self, cliente):
        pagina = cliente.get(f"/oferta/{guardar()}").get_data(as_text=True)
        assert "js-confirmar" not in pagina and "data-confirmar" not in pagina

    def test_un_confirmar_que_no_aplica_no_muestra_el_recuadro(self, cliente):
        pagina = cliente.get(f"/oferta/{guardar()}?confirmar=nueva").get_data(as_text=True)
        assert 'id="confirmar"' not in pagina
