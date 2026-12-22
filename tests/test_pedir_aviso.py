"""El runner pide el aviso completo en todas las fuentes que lo necesitan, con tope por búsqueda y prioridad.

Fuentes y ofertas ficticias; ningún pedido sale a internet.
"""

import json
from datetime import date, timedelta

import pytest

from radar import db, runner, scoring
from radar.config import load_config
from tests.fuentes_falsas import oferta

AVISO = "Buscamos Desarrollador/a Full Stack Jr. Sin experiencia previa: JavaScript, React y Node.js."


def sin_texto(uid, titulo="Desarrollador Full Stack Jr", publicada=None):
    return oferta(uid, titulo, empresa=f"Empresa {uid}") | {"description": "", "published_at": publicada}


def fuente_con_avisos(ofertas, avisos, necesita=True, lugares=None):
    """Fuente falsa: el listado viene sin descripción y `avisos` {uid: texto} es lo que trae el aviso completo."""

    class Fuente:
        name, label, needs_detail = "falsa", "Falsa", necesita
        pedidos = []

        def __init__(self, cfg, log):
            pass

        def search(self):
            for o in ofertas:
                yield {**o, "extra": dict(o["extra"])}

        def fetch_detail(self, job):
            Fuente.pedidos.append(job["uid"])
            job["description"] = avisos.get(job["uid"], "")
            if lugares and job["uid"] in lugares:
                job["location"] = lugares[job["uid"]]
            return job

    return Fuente


@pytest.fixture
def entorno(base, monkeypatch):
    monkeypatch.setattr(runner.ai, "available", lambda: False)
    monkeypatch.setattr(runner, "pause", lambda cfg: None)
    monkeypatch.setattr(runner, "log", lambda *_: None)
    registro = {}
    monkeypatch.setattr(runner, "ALL_SOURCES", registro)
    return registro


def fila(uid):
    f = db.get_by_uid(uid)
    return f, json.loads(f["extra"] or "{}")


def test_una_guardada_sin_descripcion_de_cualquier_fuente_se_completa(entorno):
    job = sin_texto("1")
    db.insert_job(job, scoring.evaluate(job, load_config()))  # guardada antes, sin el aviso
    clase = entorno["f"] = fuente_con_avisos([job], {"1": AVISO})
    runner.run_search("prueba", fuentes=["f"])
    assert clase.pedidos == ["1"]
    guardada, _ = fila("1")
    assert guardada["description"] == AVISO and not guardada["excluded"]


def test_una_fuente_que_no_lo_necesita_no_pide_avisos(entorno):
    clase = entorno["f"] = fuente_con_avisos([sin_texto("1")], {"1": AVISO}, necesita=False)
    runner.run_search("prueba", fuentes=["f"])
    assert clase.pedidos == []


def test_el_tope_cuenta_nuevas_y_guardadas_y_sigue_en_la_proxima(entorno):
    ofertas = [sin_texto(f"n{i}") for i in range(runner.MAX_COMPLETAR + 5)]
    clase = entorno["f"] = fuente_con_avisos(ofertas, {o["uid"]: AVISO for o in ofertas})
    r = runner.run_search("prueba", fuentes=["f"])
    assert r["new"] == runner.MAX_COMPLETAR + 5
    assert len(clase.pedidos) == runner.MAX_COMPLETAR == 20
    runner.run_search("prueba", fuentes=["f"])  # las 5 que faltaban ya están guardadas: se piden ahora
    assert len(clase.pedidos) == runner.MAX_COMPLETAR + 5
    assert len(set(clase.pedidos)) == len(clase.pedidos)


def test_primero_las_mas_recientes_y_las_de_puestos_objetivo(entorno, monkeypatch):
    monkeypatch.setattr(runner, "MAX_COMPLETAR", 2)
    hoy, vieja = date.today().isoformat(), (date.today() - timedelta(days=20)).isoformat()
    ofertas = [
        sin_texto("vieja", "Desarrollador React Jr", publicada=vieja),
        sin_texto("otro", "Analista de Calidad Jr", publicada=hoy),
        sin_texto("objetivo", "Desarrollador Backend Jr", publicada=hoy),
    ]
    clase = entorno["f"] = fuente_con_avisos(ofertas, {o["uid"]: AVISO for o in ofertas})
    runner.run_search("prueba", fuentes=["f"])
    assert clase.pedidos == ["objetivo", "otro"]


def test_si_el_titulo_dice_senior_no_se_pide(entorno):
    clase = entorno["f"] = fuente_con_avisos([sin_texto("1", "Desarrollador Senior")], {"1": AVISO})
    runner.run_search("prueba", fuentes=["f"])
    assert clase.pedidos == []


def test_un_aviso_que_vuelve_vacio_queda_incompleto_y_no_se_vuelve_a_pedir(entorno):
    clase = entorno["f"] = fuente_con_avisos([sin_texto("1")], {})
    runner.run_search("prueba", fuentes=["f"])
    runner.run_search("prueba", fuentes=["f"])
    assert clase.pedidos == ["1"]
    assert fila("1")[1] == {scoring.DESC_INCOMPLETA: True}


def test_se_guarda_la_ubicacion_que_trae_el_aviso(entorno):
    entorno["f"] = fuente_con_avisos([sin_texto("1")], {"1": AVISO}, lugares={"1": "Palermo, CABA"})
    runner.run_search("prueba", fuentes=["f"])
    assert fila("1")[0]["location"] == "Palermo, CABA"


def test_las_relevantes_se_cuentan_con_el_aviso_completo(entorno):
    entorno["f"] = fuente_con_avisos([sin_texto("1", "Desarrollador Web")], {"1": AVISO})
    r = runner.run_search("prueba", fuentes=["f"])
    assert r["relevant"] == 1  # sin el aviso no se sabía el nivel; con el aviso es junior


def test_una_oferta_repetida_en_el_listado_se_pide_una_sola_vez(entorno):
    job = sin_texto("1")
    clase = entorno["f"] = fuente_con_avisos([job, job], {"1": AVISO})
    runner.run_search("prueba", fuentes=["f"])
    assert clase.pedidos == ["1"]


def test_si_la_fuente_queda_bloqueada_no_se_marca_incompleta(entorno):
    clase = entorno["f"] = fuente_con_avisos([sin_texto("1")], {})

    def bloqueada(self, job):
        clase.pedidos.append(job["uid"])
        self.blocked = True  # como LinkedIn tras un 429: devuelve el job sin el aviso
        return job

    clase.fetch_detail = bloqueada
    runner.run_search("prueba", fuentes=["f"])
    assert fila("1")[1] == {}  # queda para la búsqueda siguiente


def test_un_error_al_guardar_un_aviso_no_corta_la_busqueda(entorno, monkeypatch):
    entorno["f"] = fuente_con_avisos([sin_texto("1"), sin_texto("2")], {"1": AVISO, "2": AVISO})
    llamadas = []

    def falla_una_vez(job_id, *args, **kwargs):
        llamadas.append(job_id)
        if len(llamadas) == 1:
            raise RuntimeError("base ocupada")
        return guardar(job_id, *args, **kwargs)

    guardar = db.guardar_detalle
    monkeypatch.setattr(runner.db, "guardar_detalle", falla_una_vez)
    r = runner.run_search("prueba", fuentes=["f"])
    assert len(llamadas) == 2 and r["errors"]
    assert db.get_by_uid("2")["description"] == AVISO
