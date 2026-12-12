"""Acciones sobre una oferta del panel con datos que no corresponden: nunca un error 500."""

import pytest

from radar import ai, db

from .helpers import guardar


@pytest.fixture
def cliente(panel):
    return panel[0]


@pytest.mark.parametrize("ruta, datos", [
    ("/oferta/999/estado", {"estado": "interesa"}),
    ("/oferta/999/notas", {"notas": "algo"}),
    ("/oferta/999/analizar", {}),
    ("/oferta/999/carta", {"modo": "plantilla"}),
    ("/oferta/999/carta/guardar", {"carta": "Hola", "mensaje": ""}),
])
def test_una_oferta_que_no_existe_vuelve_a_la_lista(cliente, monkeypatch, ruta, datos):
    monkeypatch.setattr(ai, "analyze", lambda job: pytest.fail("no debería llamar a la IA"))
    r = cliente.post(ruta, data=datos)
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/")


def test_un_estado_invalido_no_cambia_la_oferta(cliente):
    job_id = guardar()
    r = cliente.post(f"/oferta/{job_id}/estado", data={"estado": "inventado"})
    assert r.status_code == 302
    assert db.get_job(job_id)["status"] == "nueva"


def test_un_estado_invalido_por_fetch_responde_error(cliente):
    job_id = guardar()
    r = cliente.post(f"/oferta/{job_id}/estado", data={"estado": "inventado"},
                     headers={"X-Requested-With": "fetch"})
    assert r.status_code == 400
    assert r.get_json()["ok"] is False


def test_sin_estado_no_falla(cliente):
    job_id = guardar()
    r = cliente.post(f"/oferta/{job_id}/estado", data={})
    assert r.status_code == 302
    assert db.get_job(job_id)["status"] == "nueva"


def test_un_estado_valido_sigue_funcionando(cliente):
    job_id = guardar()
    r = cliente.post(f"/oferta/{job_id}/estado", data={"estado": "interesa"},
                     headers={"X-Requested-With": "fetch"})
    assert r.get_json() == {"ok": True}
    assert db.get_job(job_id)["status"] == "interesa"
