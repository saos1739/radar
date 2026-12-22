"""El runner pide el aviso completo en todas las fuentes que lo necesitan, con tope por búsqueda y prioridad.

Fuentes y ofertas ficticias; ningún pedido sale a internet.
"""

import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from radar import db, runner, scoring
from radar.config import load_config
from radar.sources import computrabajo, empleosit, talent
from tests.fuentes_falsas import fuente_con_avisos, sin_texto

AVISO = "Buscamos Desarrollador/a Full Stack Jr. Sin experiencia previa: JavaScript, React y Node.js."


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


def test_primero_las_de_mejor_puntaje_por_titulo_y_a_igual_puntaje_las_mas_nuevas(entorno, monkeypatch):
    monkeypatch.setattr(runner, "MAX_COMPLETAR", 3)
    hace = lambda dias: (date.today() - timedelta(days=dias)).isoformat()  # noqa: E731
    ofertas = [
        sin_texto("floja", "Desarrollador Web", publicada=hace(0)),
        sin_texto("buena-vieja", "Desarrollador Full Stack Jr", publicada=hace(6)),
        sin_texto("buena-nueva", "Desarrollador Full Stack Jr", publicada=hace(5)),
        sin_texto("mejor", "Desarrollador Full Stack Jr", publicada=hace(0)),
    ]
    puntaje = {o["uid"]: scoring.evaluate(o, load_config())["score"] for o in ofertas}
    assert puntaje["mejor"] > puntaje["buena-nueva"] == puntaje["buena-vieja"] > puntaje["floja"]
    clase = entorno["f"] = fuente_con_avisos(ofertas, {o["uid"]: AVISO for o in ofertas})
    runner.run_search("prueba", fuentes=["f"])
    assert clase.pedidos == ["mejor", "buena-nueva", "buena-vieja"]


def test_con_el_mismo_puntaje_y_la_misma_fecha_primero_tus_puestos_objetivo(entorno):
    hoy = date.today().isoformat()
    ofertas = [sin_texto("otro", "Analista de Calidad Jr", publicada=hoy),
               sin_texto("objetivo", "Desarrollador Backend Jr", publicada=hoy)]
    clase = entorno["f"] = fuente_con_avisos(ofertas, {o["uid"]: AVISO for o in ofertas})
    runner.run_search("prueba", fuentes=["f"])
    assert clase.pedidos == ["objetivo", "otro"]


def test_en_la_nube_el_tope_es_mas_alto_que_en_la_pc(entorno):
    ofertas = [sin_texto(f"n{i}") for i in range(runner.MAX_COMPLETAR_CI + 5)]
    clase = entorno["f"] = fuente_con_avisos(ofertas, {o["uid"]: AVISO for o in ofertas})
    runner.run_search("ci", fuentes=["f"], en_ci=True)
    assert len(clase.pedidos) == runner.MAX_COMPLETAR_CI == 40


def test_si_un_portal_frena_los_pedidos_no_se_le_pide_mas_y_siguen_los_otros(entorno, monkeypatch):
    monkeypatch.setattr(runner, "MAX_COMPLETAR", 3)
    frenado = entorno["f"] = fuente_con_avisos([sin_texto(f"f{i}") for i in range(3)], {})
    otras = [sin_texto(f"o{i}") for i in range(3)]
    otro = entorno["o"] = fuente_con_avisos(otras, {o["uid"]: AVISO for o in otras})

    def frena(self, job):
        frenado.pedidos.append(job["uid"])
        self.blocked = True
        return job

    frenado.fetch_detail = frena
    r = runner.run_search("prueba", fuentes=["f", "o"])
    assert frenado.pedidos == ["f0"]  # los otros dos no se piden ni ocupan lugar en el tope
    assert otro.pedidos == ["o0", "o1"]
    assert r["leidas"] == [db.get_by_uid(u)["id"] for u in ("o0", "o1")]


def test_un_fragmento_de_un_portal_frenado_queda_para_la_proxima(entorno):
    job = sin_texto("1") | {"description": "Fragmento…", "extra": {scoring.DESC_PARCIAL: True}}
    clase = entorno["f"] = fuente_con_avisos([job], {})

    def frena(self, job):
        self.blocked = True
        return job

    clase.fetch_detail = frena
    runner.run_search("prueba", fuentes=["f"])
    assert fila("1")[1] == {scoring.DESC_PARCIAL: True}


@pytest.mark.parametrize("codigo", [403, 429])
@pytest.mark.parametrize("modulo, clase", [(computrabajo, computrabajo.Computrabajo), (talent, talent.Talent),
                                           (empleosit, empleosit.EmpleosIT)])
def test_las_fuentes_avisan_cuando_el_portal_frena(modulo, clase, codigo, monkeypatch):
    monkeypatch.setattr(modulo, "http_get", lambda url, **k: SimpleNamespace(status_code=codigo, text=""))
    fuente = clase(load_config(), lambda *_: None)
    job = fuente.make_job("1", "Desarrollador Jr", url="https://example.com/1", extra={"marca": True})
    assert not fuente.blocked
    assert fuente.fetch_detail(dict(job)) == job  # sin tocar: ni «incompleta» ni descripción
    assert fuente.blocked


def test_un_aviso_vencido_no_frena_la_fuente(monkeypatch):
    monkeypatch.setattr(computrabajo, "http_get", lambda url, **k: SimpleNamespace(status_code=404, text=""))
    fuente = computrabajo.Computrabajo(load_config(), lambda *_: None)
    fuente.fetch_detail(fuente.make_job("1", "Desarrollador Jr", url="https://example.com/1"))
    assert not fuente.blocked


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
