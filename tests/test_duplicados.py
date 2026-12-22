"""Duplicados: la misma búsqueda republicada en el mismo portal, «Jr»/«Junior» y los sufijos de la empresa.

Casos ficticios; el de la referencia reproduce el patrón de dos avisos reales de una consultora (mismo «Ref.», título
cortado en uno de los dos) sin copiar ningún dato.
"""

import pytest

from radar import db, estado_ci, runner
from radar.util import fingerprint, huella_anterior
from tests.fuentes_falsas import oferta


class TestHuella:
    @pytest.mark.parametrize("a, b", [
        (("Desarrollador Full Stack Jr", "ACME"), ("Desarrollador Full Stack Junior", "ACME")),
        (("Analista de Datos Jr.", "ACME"), ("Analista de Datos (Junior)", "ACME")),
        (("Desarrollador Python", "Globex S.A."), ("Desarrollador Python", "Globex")),
        (("Desarrollador Python", "Globex SRL"), ("Desarrollador Python", "Globex S.R.L.")),
        (("Desarrollador Python", "Viajes.com"), ("Desarrollador Python", "Viajes")),
        (("Desarrollador Python", "Initech Argentina S.A.U."), ("Desarrollador Python", "Initech")),
        (("Desarrollador Python", "Hooli de Argentina S.A. (antes Hooli SA)"), ("Desarrollador Python", "Hooli")),
        (("Ref. 12345: Soporte Técnico / Olivos Prov. Bs As", "Consultora Uno - Recursos Humanos"),
         ("Ref. 12345: Soporte Tecnico", "Consultora Uno - Recursos Humanos")),
    ])
    def test_la_misma_busqueda_tiene_la_misma_huella(self, a, b):
        assert fingerprint(*a) == fingerprint(*b)

    @pytest.mark.parametrize("a, b", [
        (("Desarrollador Full Stack Jr", "ACME"), ("Analista de Datos Jr", "ACME")),
        (("Desarrollador Jr", "ACME"), ("Desarrollador Senior", "ACME")),
        (("Ref. 12345: Soporte Técnico", "Consultora Uno"), ("Ref. 12346: Soporte Técnico", "Consultora Uno")),
        (("Desarrollador Python", "Globex"), ("Desarrollador Python", "Globex Digital")),
    ])
    def test_puestos_o_empresas_distintos_no_se_unen(self, a, b):
        assert fingerprint(*a) != fingerprint(*b)

    @pytest.mark.parametrize("a, b", [
        ("Desarrollador C#", "Desarrollador C++"),
        ("Desarrollador .NET", "Desarrollador C"),
    ])
    def test_los_simbolos_de_un_lenguaje_cuentan(self, a, b):
        assert fingerprint(a, "Globex") != fingerprint(b, "Globex")

    def test_la_referencia_con_numero_se_reconoce(self):
        assert fingerprint("Ref. Nº 12345: Soporte Técnico / Olivos", "Consultora Uno") == \
            fingerprint("Ref 12345 Soporte Tecnico", "Consultora Uno")

    def test_un_titulo_vacio_no_da_huella(self):
        assert fingerprint("", "Globex") == ""
        assert fingerprint("de la", "Globex") == ""

    @pytest.mark.parametrize("empresa", ["Confidencial", "Importante empresa del sector",
                                         "Importante empresa de servicios de IT", "", "S.A.", "Confidencial.",
                                         "Empresa Confidencial - IT", "Importante consultora", None])
    def test_una_empresa_sin_nombre_no_alcanza_para_unir(self, empresa):
        assert fingerprint("Desarrollador Python", empresa).endswith("|")


def _corrida(monkeypatch, ofertas):
    class Fuente:
        name, label, needs_detail = "falsa", "Falsa", False

        def __init__(self, cfg, log):
            pass

        def search(self):
            yield from ofertas

    monkeypatch.setattr(runner, "ALL_SOURCES", {"f": Fuente})
    monkeypatch.setattr(runner.ai, "available", lambda: False)
    monkeypatch.setattr(runner, "log", lambda *_: None)
    return runner.run_search("prueba", fuentes=["f"])


class TestRunner:
    def test_una_republicacion_en_el_mismo_portal_suma_el_link(self, base, monkeypatch):
        vieja = oferta("1", "Ref. 12345: Soporte Técnico / Olivos", "Consultora Uno")
        nueva = oferta("2", "Ref. 12345: Soporte Tecnico", "Consultora Uno")
        r = _corrida(monkeypatch, [vieja, nueva])
        assert r["new"] == 1
        guardada = db.get_by_uid("1")
        assert nueva["url"] in guardada["alt_urls"]
        assert db.get_by_uid("2") is None

    def test_dos_puestos_de_la_misma_empresa_quedan_separados(self, base, monkeypatch):
        r = _corrida(monkeypatch, [oferta("1", "Desarrollador Full Stack Jr"), oferta("2", "Analista de Datos Jr")])
        assert r["new"] == 2

    def test_el_mismo_titulo_en_otra_ciudad_del_mismo_portal_es_otro_puesto(self, base, monkeypatch):
        rosario = oferta("1", "Técnico de soporte", "Globex") | {"location": "Rosario, Santa Fe"}
        caba = oferta("2", "Técnico de soporte", "Globex") | {"location": "Recoleta, Capital Federal"}
        r = _corrida(monkeypatch, [rosario, caba])
        assert r["new"] == 2

    def test_el_mismo_aviso_en_otro_portal_se_une_aunque_escriba_distinto_la_zona(self, base, monkeypatch):
        uno = oferta("1", "Desarrollador Python Jr", "Globex S.A.") | {"location": "CABA"}
        otro = oferta("2", "Desarrollador Python Junior", "Globex") | {"location": "Buenos Aires", "source": "otro"}
        r = _corrida(monkeypatch, [uno, otro])
        assert r["new"] == 1

    def test_dos_avisos_de_una_empresa_confidencial_quedan_separados(self, base, monkeypatch):
        r = _corrida(monkeypatch, [oferta("1", "Desarrollador Jr", "Confidencial"),
                                   oferta("2", "Desarrollador Jr", "Confidencial")])
        assert r["new"] == 2


class TestMigracion:
    def test_la_base_recalcula_las_huellas_guardadas(self, base):
        job = oferta("1", "Desarrollador Full Stack Junior", "Globex S.A.")
        job["fingerprint"] = huella_anterior(job["title"], job["company"])  # como se guardaba antes
        db.insert_job(job, {"score": 50, "reasons": [], "excluded": False, "exclude_reason": None})
        with db.connect() as conn:
            conn.execute("DELETE FROM meta WHERE key = 'huella_v2'")
        db.init_db()
        assert db.get_by_uid("1")["fingerprint"] == fingerprint("Desarrollador Full Stack Jr", "Globex")


    def test_la_migracion_no_le_pone_huella_a_las_postulaciones_manuales(self, base):
        job = oferta("manual:1", "Desarrollador Python Jr", "Globex") | {"fingerprint": None}
        db.insert_job(job, {"score": 50, "reasons": [], "excluded": False, "exclude_reason": None})
        with db.connect() as conn:
            conn.execute("DELETE FROM meta WHERE key = 'huella_v2'")
        db.init_db()
        assert db.get_by_uid("manual:1")["fingerprint"] is None


class TestEstadoDeLaNube:
    def test_lo_avisado_con_la_huella_anterior_sigue_contando_como_avisado(self):
        job = oferta("1", "Desarrollador Full Stack Junior", "Globex S.A.")
        viejo = dict(job, fingerprint=huella_anterior(job["title"], job["company"]))
        estado = estado_ci.Estado()
        estado.registrar([viejo])  # lo que guardó la nube antes del cambio de huella
        assert estado.ya_avisada(job)
