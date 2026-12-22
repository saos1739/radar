"""«Qué estudiar»: los requisitos que más se repiten entre los que no están en tu CV, sin IA. Datos ficticios."""

import json

import pytest

from radar import db, demo, estudio, web
from radar.config import load_config
from tests.helpers import guardar

CV = "# Ana Prueba\nReact, Node.js, SQL y Linux.\n"


def analizada(uid, *faltantes, perfil="desarrollo", en_el_cv=None):
    """Una oferta con un análisis de IA cuyos requisitos faltantes son los que se pasan."""
    job_id = guardar(uid=uid)
    with db.connect() as conn:
        conn.execute("UPDATE jobs SET ai_json = ?, perfil = ?, cv_adaptado = ? WHERE id = ?",
                     (json.dumps({"veredicto": "postular", "requisitos_faltantes": list(faltantes)}), perfil,
                      json.dumps({"requisitos_faltantes": en_el_cv}) if en_el_cv else None, job_id))
    return job_id


def temas(cv=CV, perfil=None):
    r = estudio.que_estudiar(cv, load_config(), perfil)
    return {t["tema"]: t["ofertas"] for t in r["temas"]}, r["total"]


class TestQueEstudiar:
    def test_cuenta_ofertas_y_ordena_por_las_que_mas_se_repiten(self, base):
        analizada("1", "Docker", "Angular")
        analizada("2", "Experiencia con Docker (excluyente)", "Angular")
        analizada("3", "Contenedores con Docker")
        analizada("4")
        r = estudio.que_estudiar(CV, load_config())
        assert r == {"temas": [{"tema": "Docker", "ofertas": 3}, {"tema": "Angular", "ofertas": 2}], "total": 4}

    def test_cada_oferta_cuenta_una_sola_vez(self, base):
        analizada("1", "Docker", "Docker Compose", "Imágenes de Docker", en_el_cv=["Docker"])
        analizada("2", "Docker")
        assert temas() == ({"Docker": 2}, 2)

    @pytest.mark.parametrize("a, b, tema", [
        ("Administración de Office 365", "Microsoft 365 y Teams", "Microsoft 365"),
        ("Protocolos TCP/IP", "Conocimientos de DNS y DHCP", "TCP/IP, DNS y DHCP"),
        ("Herramientas de ticketing", "Manejo de Remedy o GLPI", "Mesa de ayuda (tickets)"),
        ("Kubernetes", "Orquestación con k8s", "Kubernetes"),
        ("Conocimientos de redes", "Configuración de switches", "Redes"),
    ])
    def test_agrupa_las_variantes(self, base, a, b, tema):
        analizada("1", a)
        analizada("2", b)
        assert temas()[0] == {tema: 2}

    def test_no_muestra_lo_que_ya_esta_en_tu_cv(self, base):
        for uid in ("1", "2"):
            analizada(uid, "Linux avanzado", "Active Directory")
        assert temas()[0] == {"Active Directory": 2}
        assert temas(cv=CV + "Active Directory")[0] == {}

    def test_lo_que_pide_una_sola_oferta_no_es_una_tendencia(self, base):
        analizada("1", "Docker")
        analizada("2", "Angular")
        assert temas() == ({}, 2)

    def test_las_redes_sociales_no_son_redes(self, base):
        for uid in ("1", "2"):
            analizada(uid, "Manejo de redes sociales")
        assert temas()[0] == {}

    def test_no_cuenta_las_descartadas(self, base):
        ids = [analizada(u, "Docker") for u in ("1", "2", "3", "4")]
        db.set_status(ids[0], "descartada")
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET excluded = 1 WHERE id = ?", (ids[1],))
        assert temas() == ({"Docker": 2}, 2)

    def test_se_puede_ver_por_perfil(self, base):
        for uid in ("1", "2"):
            analizada(uid, "Docker")
            analizada("s" + uid, "Active Directory", perfil="soporte")
        assert temas(perfil="soporte") == ({"Active Directory": 2}, 2)

    def test_un_analisis_roto_no_rompe_la_vista(self, base):
        analizada("1", "Docker")
        malo = analizada("2", "Docker")
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET ai_json = '{roto' WHERE id = ?", (malo,))
        assert temas() == ({}, 1)


class TestEnHoy:
    def test_se_ve_en_la_vista_hoy(self, panel):
        for uid in ("1", "2"):
            analizada(uid, "Docker")
        html = panel[0].get("/hoy").get_data(as_text=True)
        assert "Qué estudiar" in html and "Docker" in html and "2 de 2 ofertas" in html

    def test_sin_repeticiones_la_seccion_no_aparece(self, panel):
        assert "Qué estudiar" not in panel[0].get("/hoy").get_data(as_text=True)

    def test_la_demo_usa_el_cv_ficticio(self, base, monkeypatch):
        monkeypatch.setitem(web.app.config, "DEMO", True)
        monkeypatch.setattr(web, "load_cv", lambda: pytest.fail("la demo no lee tu CV"))
        demo.sembrar()
        html = web.app.test_client().get("/hoy").get_data(as_text=True)
        assert "Qué estudiar" in html and "Docker" in html
