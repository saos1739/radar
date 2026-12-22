"""Republicados: el mismo aviso en el mismo portal, con otro id y otra fecha de publicación. Se muestra «republicado» y
la frescura se cuenta desde la primera publicación. Ofertas ficticias."""

import json
from datetime import date, timedelta

import pytest

from radar import db, runner, scoring
from radar.config import load_config
from radar.notifiers import formato
from radar.notifiers.email import _job_html, _job_text
from tests.fuentes_falsas import fuente, oferta

CORTA = {"score": 80, "reasons": [], "excluded": False, "exclude_reason": None}


def hace(dias: int) -> str:
    return (date.today() - timedelta(days=dias)).isoformat()


def aviso(uid, dias, lugar="CABA", portal="Bumeran", empresa="Globex"):
    return oferta(uid, empresa=empresa) | {"source": portal, "location": lugar,
                                           "published_at": hace(dias) if dias is not None else None}


@pytest.fixture
def buscar(base, monkeypatch):
    monkeypatch.setattr(runner.ai, "available", lambda: False)
    monkeypatch.setattr(runner, "log", lambda *_: None)

    def corrida(*ofertas):
        monkeypatch.setattr(runner, "ALL_SOURCES", {"f": fuente("f", [{**o, "extra": {}} for o in ofertas])})
        runner.run_search("prueba", fuentes=["f"])

    return corrida


def marca(uid):
    fila = db.get_by_uid(uid)  # None: no quedó guardada aparte (se unió a otra)
    return json.loads(fila["extra"] or "{}").get(scoring.REPUBLICADA) if fila else None


def puntaje_limpio(dias):
    """El puntaje del mismo aviso con esa antigüedad si nunca se hubiera publicado antes."""
    return scoring.evaluate(aviso("x", dias), load_config())["score"]


class TestMarca:
    def test_en_la_misma_ciudad_se_marca_la_guardada_y_no_gana_puntos(self, buscar):
        buscar(aviso("1", 35))
        antes = db.get_by_uid("1")["rule_score"]
        buscar(aviso("2", 0))
        assert db.get_by_uid("2") is None  # sigue siendo la misma oferta, con otro link
        assert marca("1") == {"primera": hace(35), "ultima": hace(0)}
        assert db.get_by_uid("1")["rule_score"] == antes

    def test_en_otra_ciudad_es_otra_oferta_pero_no_suma_por_aviso_fresco(self, buscar):
        buscar(aviso("1", 35, "CABA"), aviso("2", 0, "Lanús, Buenos Aires"))
        nueva = db.get_by_uid("2")
        assert marca("2") == {"primera": hace(35), "ultima": hace(0)} and marca("1") is None
        assert not any("temprano" in m["t"] for m in json.loads(nueva["rule_reasons"]))
        assert any(m["t"].startswith("Republicado") for m in json.loads(nueva["rule_reasons"]))

    def test_no_importa_en_que_orden_lleguen(self, buscar):
        buscar(aviso("nueva", 0, "Lanús, Buenos Aires"), aviso("vieja", 35, "CABA"))
        assert marca("nueva") == {"primera": hace(35), "ultima": hace(0)} and marca("vieja") is None
        assert not any("temprano" in m["t"] for m in json.loads(db.get_by_uid("nueva")["rule_reasons"]))

    def test_si_la_vieja_llega_despues_en_la_misma_ciudad_la_guardada_pierde_los_puntos(self, buscar):
        buscar(aviso("nueva", 0))
        assert db.get_by_uid("nueva")["rule_score"] == puntaje_limpio(0)
        buscar(aviso("vieja", 20))
        assert marca("nueva") == {"primera": hace(20), "ultima": hace(0)}
        assert db.get_by_uid("nueva")["rule_score"] == puntaje_limpio(20)

    def test_publicado_ayer_y_hoy_sigue_siendo_fresco(self, buscar):
        buscar(aviso("1", 1, "CABA"), aviso("2", 0, "Lanús, Buenos Aires"))
        assert marca("2") and any("temprano" in m["t"] for m in json.loads(db.get_by_uid("2")["rule_reasons"]))

    @pytest.mark.parametrize("otra", [
        aviso("2", 35, "Lanús, Buenos Aires"),  # la misma fecha: el mismo día en dos zonas
        aviso("2", 0, "Lanús, Buenos Aires", portal="Zonajobs"),  # otro portal
        aviso("2", 0, "Lanús, Buenos Aires", empresa="Initech"),
        aviso("2", None, "Lanús, Buenos Aires"),  # sin fecha no se sabe
    ])
    def test_esto_no_es_una_republicacion(self, buscar, otra):
        buscar(aviso("1", 35), otra)
        assert marca("1") is None and marca("2") is None

    def test_despues_de_90_dias_es_una_busqueda_nueva(self, buscar):
        buscar(aviso("1", 120), aviso("2", 0, "Lanús, Buenos Aires"), aviso("3", 1, "Quilmes, Buenos Aires"))
        assert marca("2") == {"primera": hace(1), "ultima": hace(0)}  # por la 3, no por la 1

    def test_la_marca_no_se_pierde_al_completar_el_aviso(self, base, monkeypatch):
        monkeypatch.setattr(runner.ai, "available", lambda: False)
        monkeypatch.setattr(runner, "log", lambda *_: None)
        monkeypatch.setattr(runner, "pause", lambda cfg: None)
        ofertas = [aviso("nueva", 0) | {"description": ""}, aviso("vieja", 20) | {"description": ""}]
        monkeypatch.setattr(runner, "ALL_SOURCES", {"f": fuente("f", ofertas, necesita_detalle=True)})
        runner.run_search("prueba", fuentes=["f"])
        assert marca("nueva") == {"primera": hace(20), "ultima": hace(0)}


def test_las_guardadas_de_antes_se_marcan_una_sola_vez(base):
    for o in (aviso("1", 35), aviso("2", 5), aviso("3", 0)):
        db.insert_job(o, CORTA)
    with db.connect() as conn:
        conn.execute("DELETE FROM meta WHERE key = ?", (db.MIGRACION_REPUBLICADAS,))
    db.init_db()
    assert marca("1") is None
    assert marca("2") == {"primera": hace(35), "ultima": hace(5)}
    assert marca("3") == {"primera": hace(35), "ultima": hace(0)}


class TestDondeSeVe:
    @pytest.fixture
    def republicada(self, panel):
        job = aviso("1", 0) | {"extra": {scoring.REPUBLICADA: {"primera": "2026-11-17", "ultima": hace(0)}}}
        return db.insert_job(job, CORTA)

    @pytest.mark.parametrize("ruta", ["/", "/hoy", "/oferta/{id}"])
    def test_en_el_panel(self, panel, republicada, ruta):
        cliente = panel[0]
        html = cliente.get(ruta.format(id=republicada), follow_redirects=True).get_data(as_text=True)
        assert ">republicado</span>" in html and "Publicado el 17/11/2026 y de nuevo el" in html

    def test_en_el_mail_no_va_en_verde_como_recien_publicada(self, republicada):
        job = db.get_job(republicada)
        assert "republicado" in _job_html(job) and "republicado" in _job_text(job)
        assert not formato.es_reciente(job)

    def test_una_comun_no_lleva_la_marca(self, panel):
        job = db.get_job(db.insert_job(aviso("2", 0), CORTA))
        assert formato.republicado(job) == "" and formato.es_reciente(job)
        assert "republicado" not in _job_html(job)
