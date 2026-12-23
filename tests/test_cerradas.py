"""Avisos cerrados: cada portal lo dice a su manera. Se marcan, salen de «Hoy» y no se borran. Páginas ficticias."""

from datetime import date, datetime, timedelta

import pytest

from radar import db, runner, scoring
from radar.config import load_config
from radar.sources import base as fuente_base
from radar.sources import computrabajo, empleosit, linkedin, navent, talent
from tests.fuentes_falsas import fuente, oferta

PUNTAJE = {"score": 80, "reasons": [], "excluded": False, "exclude_reason": None, "etiqueta": "encaja",
           "perfil": "desarrollo"}
AVISO_CT = "https://ar.computrabajo.com/ofertas-de-trabajo/oferta-de-trabajo-de-dev-jr-AAA"


class Respuesta:
    def __init__(self, status=200, text="", url="", datos=None):
        self.status_code, self.text, self.url, self._datos = status, text, url, datos

    def json(self):
        if self._datos is None:
            raise ValueError("no es JSON")
        return self._datos


def ficha(estado):
    return Respuesta(datos={"aviso": {"estado": estado}})


class TestCadaPortal:
    @pytest.mark.parametrize("clase, respuesta, esperado", [
        (talent.Talent, Respuesta(404), True),
        (talent.Talent, Respuesta(200), False),
        (talent.Talent, Respuesta(500), None),
        (computrabajo.Computrabajo, Respuesta(url=AVISO_CT), False),
        (computrabajo.Computrabajo, Respuesta(url="https://ar.computrabajo.com/empleos-en-capital-federal#AAA"), True),
        (empleosit.EmpleosIT, Respuesta(text="<p>El trabajo que estás buscando ya no se encuentra activo.</p>"), True),
        (empleosit.EmpleosIT, Respuesta(text="<h2>Descripción del empleo:</h2><div>React</div>"), False),
        (empleosit.EmpleosIT, Respuesta(text="<p>Sitio en mantenimiento</p>"), None),
        (navent.Bumeran, ficha("offline"), True),
        (navent.Zonajobs, ficha("activo"), False),
        (navent.Bumeran, ficha("en revision"), None),
        (navent.Bumeran, Respuesta(text="<html>mantenimiento</html>"), None),
    ])
    def test_dice_si_el_aviso_cerro(self, monkeypatch, clase, respuesta, esperado):
        for modulo in (fuente_base, navent):
            monkeypatch.setattr(modulo, "http_get", lambda url, **kw: respuesta)
        assert clase(load_config(), print).cerrado("https://example.com/empleos/123.html") is esperado

    def test_si_el_portal_frena_no_se_sabe_y_no_se_insiste(self, monkeypatch):
        monkeypatch.setattr(navent, "http_get", lambda url, **kw: Respuesta(403))
        portal = navent.Bumeran(load_config(), lambda *_: None)
        assert portal.cerrado("https://example.com/empleos/123.html") is None and portal.blocked

    def test_linkedin_no_se_consulta(self):
        assert linkedin.LinkedIn(load_config(), print).cerrado("https://example.com/1") is None  # sin red: no pide nada

    @pytest.mark.parametrize("titulo, cubierta", [
        ("Desarrollador ETL Pentaho- POSICIÓN CUBIERTA", True), ("Analista Jr (búsqueda cerrada)", True),
        ("Desarrollador Jr", False), ("Analista de Cubiertas y Neumáticos", False),
    ])
    def test_hay_avisos_que_lo_dicen_en_el_titulo(self, titulo, cubierta):
        assert db.dice_cubierta(titulo) is cubierta


@pytest.fixture
def buscar(base, monkeypatch):
    """Una búsqueda con un portal falso. `cierres` es {url: True | False | None}; devuelve las url consultadas."""
    monkeypatch.setattr(runner.ai, "available", lambda: False)
    monkeypatch.setattr(runner, "pause", lambda cfg: None)
    db.set_meta("firma_reglas", scoring.firma_reglas(load_config()))  # que no recalcule los puntajes de cada test

    def _buscar(cierres=None, listado=(), frena_en=None, **kw):
        consultadas = []

        class Portal(fuente("falsa", list(listado) or [oferta("otra", "Otro puesto Jr", "Otra")])):
            blocked, consulta_cierre = False, True

            def cerrado(self, url):
                consultadas.append(url)
                if url == frena_en:
                    self.blocked = True
                    return None
                return (cierres or {}).get(url)

        Portal.label = "falsa"
        monkeypatch.setattr(runner, "ALL_SOURCES", {"falsa": Portal})
        runner.run_search("prueba", fuentes=["falsa"], **kw)
        return consultadas

    return _buscar


def guardar(uid, puntaje=None, vista_hace=1, estado=None, **campos):
    """Una oferta guardada que se vio por última vez hace `vista_hace` días."""
    job_id = db.insert_job({**oferta(uid, empresa=f"Empresa {uid}"), **campos}, {**PUNTAJE, **(puntaje or {})})
    if estado:
        db.set_status(job_id, estado)
    with db.connect() as conn:
        antes = (datetime.now() - timedelta(days=vista_hace)).isoformat(timespec="seconds")
        conn.execute("UPDATE jobs SET last_seen_at = ? WHERE id = ?", (antes, job_id))
    return job_id


def url(uid):
    return f"https://example.com/{uid}"


class TestLaBusquedaRevisaLasQueNoVolvieronAAparecer:
    def test_la_cerrada_se_marca_sale_de_hoy_y_no_se_borra(self, buscar):
        cerrada, abierta = guardar("a"), guardar("b")
        buscar({url("a"): True, url("b"): False})
        assert db.get_job(cerrada)["cerrada_at"][:10] == date.today().isoformat()
        assert db.get_job(cerrada)["status"] == "nueva" and not db.get_job(cerrada)["excluded"]
        en_hoy = [j["id"] for j in db.para_postular()]
        assert abierta in en_hoy and cerrada not in en_hoy

    def test_no_se_le_prepara_cv_ni_se_analiza(self, buscar):
        cerrada = guardar("a")
        buscar({url("a"): True})
        assert cerrada not in [j["id"] for j in db.para_preparar(0, 10)]
        assert cerrada not in [j["id"] for j in db.pending_ai(0, 10)]

    def test_si_vuelve_a_aparecer_en_el_listado_se_desmarca(self, buscar):
        job_id = guardar("a")
        buscar({url("a"): True})
        assert url("a") not in buscar(listado=[oferta("a", empresa="Empresa a")])  # apareció: no hace falta consultarla
        assert db.get_job(job_id)["cerrada_at"] is None

    def test_sin_respuesta_clara_no_se_marca(self, buscar):
        job_id = guardar("a")
        buscar({url("a"): None})
        assert db.get_job(job_id)["cerrada_at"] is None

    def test_si_sigue_abierta_en_otro_portal_no_esta_cerrada(self, buscar):
        job_id = guardar("a")
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET alt_urls = ? WHERE id = ?",
                         ('[{"source": "falsa", "url": "https://example.com/copia"}]', job_id))
        buscar({url("a"): True, url("copia"): False})
        assert db.get_job(job_id)["cerrada_at"] is None

    def test_no_consulta_las_postuladas_las_descartadas_ni_las_de_poco_puntaje(self, buscar):
        guardar("p", estado="postulada")
        guardar("x", {"excluded": True})
        guardar("f", {"score": 10})
        assert buscar() == []

    def test_cada_oferta_se_consulta_una_vez_por_dia(self, buscar):
        guardar("a")
        assert buscar({url("a"): False}) == [url("a")]
        assert buscar({url("a"): False}) == []

    def test_hay_un_tope_por_busqueda_y_van_primero_las_de_mejor_puntaje(self, buscar, monkeypatch):
        monkeypatch.setattr(runner, "MAX_CIERRES", 2)
        for uid, puntos in (("a", 50), ("b", 90), ("c", 70)):
            guardar(uid, {"score": puntos})
        assert buscar() == [url("b"), url("c")]

    def test_si_el_portal_frena_las_demas_quedan_para_la_proxima(self, buscar):
        guardar("a", {"score": 90})
        guardar("b", {"score": 70})
        assert buscar(frena_en=url("a")) == [url("a")]
        assert buscar({url("a"): True, url("b"): True}) == [url("a"), url("b")]

    def test_en_la_nube_no_se_consulta(self, buscar):
        guardar("a")
        assert buscar(en_ci=True) == []

    def test_la_que_dice_posicion_cubierta_queda_cerrada_aunque_siga_en_el_listado(self, buscar):
        cubierta = oferta("a", "Desarrollador React Jr - POSICIÓN CUBIERTA")
        for _ in range(2):
            buscar(listado=[cubierta])
            assert db.get_by_uid("a")["cerrada_at"]


def test_el_panel_la_marca_en_ofertas_y_en_su_pagina(panel):
    cliente, *_ = panel
    job_id = guardar("a")
    db.anotar_cierre(job_id, True)
    assert "chip neg\" title=\"El portal dice que ya no recibe postulaciones" in cliente.get("/").get_data(as_text=True)
    assert "Este aviso ya cerró" in cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
    db.anotar_cierre(job_id, False)
    assert "Este aviso ya cerró" not in cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
