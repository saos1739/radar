"""Duplicados: la misma búsqueda republicada en el mismo portal, «Jr»/«Junior» y los sufijos de la empresa.

Casos ficticios; el de la referencia reproduce el patrón de dos avisos reales de una consultora (mismo «Ref.», título
cortado en uno de los dos) sin copiar ningún dato.
"""

import pytest

from radar import db, estado_ci, runner
from radar.util import empresa_sin_nombre, fingerprint, huella_anterior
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

    @pytest.mark.parametrize("empresa", ["Empresa líder del sector", "Empresa líder en retail", "Empresa del rubro",
                                         "Empresa de la zona sur", "Empresa multinacional", "Empresa",
                                         "Reconocida empresa de tecnología", "Prestigiosa consultora"])
    def test_las_descripciones_sin_nombre_tampoco_alcanzan(self, empresa):
        assert empresa_sin_nombre(empresa)
        assert fingerprint("Desarrollador Python", empresa).endswith("|")

    @pytest.mark.parametrize("empresa", ["Empresa Distribuidora Sur S.A.", "Empresas Polar", "Grupo Gestión",
                                         "Globex", "Consultora Uno - Recursos Humanos"])
    def test_una_empresa_con_nombre_sigue_contando(self, empresa):
        assert not empresa_sin_nombre(empresa)
        assert not fingerprint("Desarrollador Python", empresa).endswith("|")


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

    def test_dos_avisos_de_empresa_lider_quedan_separados(self, base, monkeypatch):
        r = _corrida(monkeypatch, [oferta("1", "Desarrollador Jr", "Empresa líder del sector"),
                                   oferta("2", "Desarrollador Jr", "Empresa líder en retail")])
        assert r["new"] == 2


class TestUnaDescartadaNoTapa:
    """El mismo puesto en la misma empresa: presencial en Córdoba (la descarta la zona) y en CABA (pasa el filtro)."""

    TITULO = "Desarrollador Full Stack Jr"

    def aviso(self, uid, portal, lugar):
        return oferta(uid, self.TITULO, "Globex") | {"source": portal, "location": lugar, "modality": "Presencial"}

    @pytest.fixture
    def cordoba(self):
        return self.aviso("computrabajo:1", "Computrabajo", "Córdoba, Córdoba")

    @pytest.fixture
    def caba(self):
        return self.aviso("bumeran:1", "Bumeran", "CABA")

    def visibles(self):
        return [f["uid"] for f in db.all_jobs() if not f["excluded"]]

    def test_la_de_caba_se_ve_aunque_antes_haya_llegado_la_de_cordoba(self, base, monkeypatch, cordoba, caba):
        _corrida(monkeypatch, [cordoba, caba])
        assert db.get_by_uid(cordoba["uid"])["excluded"] and self.visibles() == [caba["uid"]]
        assert caba["url"] not in (db.get_by_uid(cordoba["uid"])["alt_urls"] or "")

    def test_al_reves_queda_una_sola_a_la_vista(self, base, monkeypatch, cordoba, caba):
        _corrida(monkeypatch, [caba, cordoba])
        assert self.visibles() == [caba["uid"]]

    def test_una_que_ya_estaba_tapada_aparece_en_la_busqueda_siguiente(self, base, monkeypatch, cordoba, caba):
        _corrida(monkeypatch, [cordoba])
        db.add_alt_url(db.get_by_uid(cordoba["uid"])["id"], caba["source"], caba["url"])  # como se guardaba antes
        _corrida(monkeypatch, [cordoba, caba])
        assert self.visibles() == [caba["uid"]]

    def test_otro_portal_con_la_de_caba_se_une_a_la_que_se_ve(self, base, monkeypatch, cordoba, caba):
        zonajobs = self.aviso("zonajobs:1", "ZonaJobs", "Capital Federal")
        _corrida(monkeypatch, [cordoba, caba, zonajobs])
        assert self.visibles() == [caba["uid"]] and zonajobs["url"] in db.get_by_uid(caba["uid"])["alt_urls"]

    def test_la_que_descartaste_vos_sigue_tapando(self, base, monkeypatch, cordoba, caba):
        _corrida(monkeypatch, [cordoba])
        db.set_status(db.get_by_uid(cordoba["uid"])["id"], "descartada")
        _corrida(monkeypatch, [caba])
        assert db.get_by_uid(caba["uid"]) is None

    def test_dos_que_no_pasan_el_filtro_se_siguen_uniendo(self, base, monkeypatch, cordoba):
        mendoza = self.aviso("bumeran:2", "Bumeran", "Mendoza, Mendoza")
        assert _corrida(monkeypatch, [cordoba, mendoza])["new"] == 1


class TestMigracion:
    def test_la_base_recalcula_las_huellas_guardadas(self, base):
        job = oferta("1", "Desarrollador Full Stack Junior", "Globex S.A.")
        job["fingerprint"] = huella_anterior(job["title"], job["company"])  # como se guardaba antes
        db.insert_job(job, {"score": 50, "reasons": [], "excluded": False, "exclude_reason": None})
        with db.connect() as conn:
            conn.execute("DELETE FROM meta WHERE key = ?", (db.MIGRACION_HUELLA,))
        db.init_db()
        assert db.get_by_uid("1")["fingerprint"] == fingerprint("Desarrollador Full Stack Jr", "Globex")


    def test_la_migracion_le_pone_huella_a_las_cargadas_a_mano(self, base):
        # Antes se guardaban sin huella y la búsqueda las duplicaba cuando encontraba el mismo aviso en un portal.
        job = oferta("manual:1", "Desarrollador Python Jr", "Globex") | {"fingerprint": None, "extra": {"manual": True}}
        db.insert_job(job, {"score": 50, "reasons": [], "excluded": False, "exclude_reason": None})
        with db.connect() as conn:
            conn.execute("DELETE FROM meta WHERE key = ?", (db.MIGRACION_HUELLA,))
        db.init_db()
        assert db.get_by_uid("manual:1")["fingerprint"] == fingerprint("Desarrollador Python Jr", "Globex")

    def test_una_oferta_sin_huella_que_no_es_manual_sigue_sin_huella(self, base):
        job = oferta("1", "Desarrollador Python Jr", "Globex") | {"fingerprint": None}
        db.insert_job(job, {"score": 50, "reasons": [], "excluded": False, "exclude_reason": None})
        with db.connect() as conn:
            conn.execute("DELETE FROM meta WHERE key = ?", (db.MIGRACION_HUELLA,))
        db.init_db()
        assert db.get_by_uid("1")["fingerprint"] is None


class TestEstadoDeLaNube:
    def test_lo_avisado_con_la_huella_anterior_sigue_contando_como_avisado(self):
        job = oferta("1", "Desarrollador Full Stack Junior", "Globex S.A.")
        viejo = dict(job, fingerprint=huella_anterior(job["title"], job["company"]))
        estado = estado_ci.Estado()
        estado.registrar([viejo])  # lo que guardó la nube antes del cambio de huella
        assert estado.ya_avisada(job)

    def test_una_confidencial_nueva_no_se_toma_por_otra_avisada_con_la_huella_anterior(self):
        avisada = oferta("1", "Desarrollador Junior", "Confidencial")
        nueva = oferta("2", "Desarrollador Junior", "Confidencial")
        estado = estado_ci.Estado()
        estado.registrar([dict(avisada, fingerprint=huella_anterior(avisada["title"], avisada["company"]))])
        assert not estado.ya_avisada(nueva)

    def test_dos_confidenciales_con_el_mismo_titulo_se_avisan_por_separado(self, base, monkeypatch):
        from datetime import date
        estado = estado_ci.Estado()
        antes = oferta("0", "Desarrollador Junior", "Confidencial")  # avisada por la nube antes del 22/12
        estado.registrar([dict(antes, fingerprint=huella_anterior(antes["title"], antes["company"]))])

        class Fuente:
            name, label, needs_detail = "falsa", "Falsa", False

            def __init__(self, cfg, log):
                pass

            def search(self):
                yield from [oferta("1", "Desarrollador Junior", "Confidencial"),
                            oferta("2", "Desarrollador Junior", "Confidencial")]

        monkeypatch.setattr(runner, "ALL_SOURCES", {"f": Fuente})
        monkeypatch.setattr(runner.ai, "available", lambda: False)
        monkeypatch.setattr(runner, "log", lambda *_: None)
        r = runner.run_search("prueba", fuentes=["f"], ya_avisada=lambda job: estado.ya_avisada(job, date.today()),
                              en_ci=True)
        assert r["new"] == 2
        assert [f["notified_at"] for f in (db.get_by_uid("1"), db.get_by_uid("2"))] == [None, None]
