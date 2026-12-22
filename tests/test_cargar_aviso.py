"""Fase 22: cargar a mano un aviso que viste en otro lado (vista «Hoy»). Un test por cada regla. Datos ficticios."""

import json

import pytest

from radar import ai, ats, db, runner, scoring, web
from radar.config import load_config
from radar.util import fingerprint
from tests.fuentes_falsas import fuente, oferta

AVISO = {"url": "https://example.com/avisos/react-jr", "titulo": "Desarrollador React Jr", "empresa": "Initech",
         "ubicacion": "CABA", "modalidad": "Híbrido", "portal": "LinkedIn",
         "descripcion": "Buscamos perfil junior con React, JavaScript y Node.js para un equipo de producto."}


@pytest.fixture
def sin_ia(monkeypatch):
    monkeypatch.setattr(web.ai, "available", lambda: False)


class TestGuardaLoQuePegaste:
    def test_guarda_todos_los_campos_y_queda_en_me_interesa(self, base):
        cargado = db.cargar_aviso(AVISO)
        job = db.get_job(cargado.id)
        assert cargado.nuevo
        assert (job["url"], job["title"], job["company"], job["location"], job["modality"], job["source"]) == (
            AVISO["url"], AVISO["titulo"], AVISO["empresa"], "CABA", "Híbrido", "LinkedIn")
        assert job["description"] == AVISO["descripcion"]
        assert job["status"] == "interesa" and job["postulada_at"] is None
        assert json.loads(job["extra"])["manual"] is True

    def test_con_el_otro_boton_queda_en_postule_con_fecha(self, base):
        job = db.get_job(db.cargar_aviso(AVISO, "postulada").id)
        assert job["status"] == "postulada" and job["postulada_at"]
        assert db.embudo()["postuladas"] == 1

    def test_una_modalidad_que_no_es_de_la_lista_queda_sin_dato(self, base):
        job = db.get_job(db.cargar_aviso({**AVISO, "modalidad": "<b>Remoto</b>"}).id)
        assert job["modality"] is None

    @pytest.mark.parametrize("estado", ["nueva", "entrevista", "rechazada", ""])
    def test_solo_se_guarda_como_me_interesa_o_postule(self, base, estado):
        with pytest.raises(ValueError, match="Me interesa"):
            db.cargar_aviso(AVISO, estado)


class TestMismoPuntaje:
    def test_pasa_por_las_mismas_reglas_que_las_demas(self, base):
        job = db.get_job(db.cargar_aviso(AVISO).id)
        esperado = scoring.evaluate({"title": AVISO["titulo"], "company": AVISO["empresa"], "location": "CABA",
                                     "modality": "Híbrido", "description": AVISO["descripcion"], "extra": {}},
                                    load_config())
        assert job["rule_score"] == esperado["score"] and job["perfil"] == esperado["perfil"]
        motivos = [m["t"] for m in json.loads(job["rule_reasons"])]
        assert motivos == ["Aviso cargado a mano (LinkedIn)", *[m["t"] for m in esperado["reasons"]]]


class TestSiElFiltroLoDescartaria:
    SENIOR = {**AVISO, "titulo": "Desarrollador Java Senior", "descripcion": "Java y Spring. 5 años de experiencia."}

    def test_se_ve_igual_con_el_motivo_como_advertencia(self, base):
        cargado = db.cargar_aviso(self.SENIOR)
        job = db.get_job(cargado.id)
        assert not job["excluded"] and job["rule_score"] >= 35
        primero = json.loads(job["rule_reasons"])[0]
        assert primero["p"] is None and primero["t"].startswith("El filtro lo descartaría (")
        assert "pero lo cargaste a mano" in primero["t"]
        assert db.descarte_advertido(job) == primero["t"]

    def test_el_panel_lo_muestra_al_guardar_y_en_la_oferta(self, panel, sin_ia):
        cliente, _, _ = panel
        r = cliente.post("/avisos/cargar", data={**self.SENIOR, "estado": "interesa"}, follow_redirects=True)
        html = r.get_data(as_text=True)
        assert "El filtro lo descartaría (" in html
        assert "⚠ El filtro lo descartaría (" in html  # el recuadro de arriba de la oferta

    def test_sigue_a_la_vista_al_recalcular(self, base):
        job_id = db.cargar_aviso(self.SENIOR).id
        runner.rescore_all()
        job = db.get_job(job_id)
        assert not job["excluded"] and db.descarte_advertido(job)

    def test_un_aviso_que_pasa_el_filtro_no_trae_advertencia(self, base):
        assert db.descarte_advertido(db.get_job(db.cargar_aviso(AVISO).id)) is None


class TestNoDescargaNada:
    def test_ni_al_cargarlo_ni_al_detectar_el_programa_para_el_cv(self, panel, monkeypatch):
        pedidos = []
        monkeypatch.setattr(ats, "http_get", lambda url, **kw: pedidos.append(url))
        monkeypatch.setattr(web.ai, "available", lambda: False)
        cliente, _, _ = panel
        cliente.post("/avisos/cargar", data={**AVISO, "estado": "interesa"})
        job = db.list_jobs(status="interesa")[0]
        programa = ai.detectar_programa(job)
        assert pedidos == []
        assert programa["pagina"] == "aviso cargado a mano: se usa sólo lo que pegaste"
        assert programa["clave"] == "linkedin"  # el portal donde lo viste

    def test_un_aviso_del_radar_si_se_baja(self, base, monkeypatch):
        pedidos = []

        class Negada:
            status_code = 404

        monkeypatch.setattr(ats, "http_get", lambda url, **kw: pedidos.append(url) or Negada())
        assert ai.detectar_programa(oferta("r1"))["pagina"] == "el portal respondió 404"
        assert pedidos == ["https://example.com/r1"]


class TestSiYaEstabaGuardado:
    def _del_radar(self, uid="r1", titulo="Desarrollador React Jr", empresa="Initech", **cambios):
        job = {**oferta(uid, titulo, empresa), **cambios}
        return db.insert_job(job, {"score": 70, "reasons": [], "excluded": False, "exclude_reason": None})

    def test_el_mismo_link_lleva_a_esa_oferta(self, panel, sin_ia):
        cliente, _, _ = panel
        existente = self._del_radar(url=AVISO["url"])
        r = cliente.post("/avisos/cargar", data={**AVISO, "estado": "interesa"})
        assert r.headers["Location"].startswith(f"/oferta/{existente}")
        with db.connect() as conn:
            assert conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 1

    def test_el_link_de_otro_portal_de_la_misma_oferta_tambien(self, base):
        existente = self._del_radar(titulo="Otro título")
        db.add_alt_url(existente, "Bumeran", AVISO["url"])
        assert db.cargar_aviso(AVISO) == (existente, False)

    def test_el_mismo_puesto_en_la_misma_empresa_suma_el_link(self, base):
        existente = self._del_radar(url="https://example.com/en-otro-portal")
        assert db.cargar_aviso({**AVISO, "titulo": "Desarrollador React Junior", "empresa": "Initech S.A."}).id == existente
        assert AVISO["url"] in db.get_job(existente)["alt_urls"]

    def test_elegir_postule_marca_la_que_estaba(self, base):
        existente = self._del_radar(url=AVISO["url"])
        db.cargar_aviso(AVISO, "postulada")
        assert db.get_job(existente)["status"] == "postulada"

    def test_cargar_dos_veces_el_mismo_aviso_sin_link_no_lo_duplica(self, base):
        primero = db.cargar_aviso({**AVISO, "url": ""})
        segundo = db.cargar_aviso({**AVISO, "url": ""})
        assert (segundo.id, segundo.nuevo) == (primero.id, False)

    @pytest.mark.parametrize("cambio", [{"empresa": "Confidencial"}, {"ubicacion": "Rosario"},
                                        {"titulo": "Desarrollador Angular Jr"}, {"empresa": "Globex"}])
    def test_sin_el_mismo_link_hace_falta_el_mismo_puesto_empresa_con_nombre_y_ciudad(self, base, cambio):
        anonima = cambio.get("empresa") == "Confidencial"  # las dos confidenciales: igual no alcanza
        self._del_radar(url="https://example.com/en-otro-portal", empresa="Confidencial" if anonima else "Initech",
                        location="CABA")
        assert db.cargar_aviso({**AVISO, "url": "", **cambio}).nuevo


class TestAnalisis:
    def test_con_la_ia_configurada_se_analiza_al_guardar(self, panel, monkeypatch):
        monkeypatch.setattr(web.ai, "available", lambda: True)
        monkeypatch.setattr(web.ai, "analyze", lambda job: {"puntaje": 77, "veredicto": "postular", "con_cv": True})
        cliente, _, _ = panel
        cliente.post("/avisos/cargar", data={**AVISO, "estado": "interesa"})
        job = db.list_jobs(status="interesa")[0]
        assert job["ai_score"] == 77

    def test_si_la_ia_falla_el_aviso_queda_guardado(self, panel, monkeypatch):
        def falla(job):
            raise ai.AIError("Gemini no respondió")

        monkeypatch.setattr(web.ai, "available", lambda: True)
        monkeypatch.setattr(web.ai, "analyze", falla)
        cliente, _, _ = panel
        r = cliente.post("/avisos/cargar", data={**AVISO, "estado": "interesa"}, follow_redirects=True)
        assert "no se pudo analizar" in r.get_data(as_text=True)
        assert db.list_jobs(status="interesa")[0]["ai_json"] is None

    def test_sin_ia_no_se_llama(self, panel, monkeypatch):
        monkeypatch.setattr(web.ai, "available", lambda: False)
        monkeypatch.setattr(web.ai, "analyze", lambda job: pytest.fail("no tenía que analizar"))
        cliente, _, _ = panel
        assert cliente.post("/avisos/cargar", data={**AVISO, "estado": "interesa"}).status_code == 302


class TestFormulario:
    def test_la_vista_hoy_tiene_todos_los_campos_y_los_dos_botones(self, panel):
        cliente, _, _ = panel
        html = cliente.get("/hoy").get_data(as_text=True)
        assert 'action="/avisos/cargar"' in html
        for campo in ("url", "titulo", "empresa", "ubicacion", "modalidad", "portal", "descripcion"):
            assert f'name="{campo}"' in html
        assert 'name="estado" value="interesa"' in html and 'name="estado" value="postulada"' in html


def _buscar(monkeypatch, *ofertas):
    monkeypatch.setattr(runner, "ALL_SOURCES", {"f": fuente("falsa", ofertas)})
    monkeypatch.setattr(runner.ai, "available", lambda: False)
    monkeypatch.setattr(runner, "log", lambda *_: None)
    runner.run_search("prueba", fuentes=["f"])


def _ofertas_guardadas():
    with db.connect() as conn:
        return conn.execute("SELECT id, url, alt_urls FROM jobs ORDER BY id").fetchall()


class TestLaBusquedaLoEncuentraDespues:
    """Cargaste un aviso a mano, te postulaste y al otro día la búsqueda lo encuentra en un portal: se suma como link
    de la oferta que ya tenías, no como otra nueva (las mismas reglas que entre portales)."""

    def _del_portal(self, portal="falsa", ubicacion="CABA", titulo=AVISO["titulo"], empresa=AVISO["empresa"]):
        return {**oferta("falsa:1", titulo, empresa), "source": portal, "location": ubicacion,
                "url": "https://example.com/portal/react-jr"}

    def _postulada(self, **cambios):
        return db.cargar_aviso({**AVISO, **cambios}, "postulada").id

    def _sumado(self, job_id):
        filas = _ofertas_guardadas()
        assert [f["id"] for f in filas] == [job_id]
        assert "https://example.com/portal/react-jr" in [a["url"] for a in json.loads(filas[0]["alt_urls"])]

    def test_en_otro_portal_se_suma_como_link(self, base, monkeypatch):
        job_id = self._postulada()
        antes = db.get_job(job_id)
        _buscar(monkeypatch, self._del_portal(ubicacion="Rosario"))  # en otro portal no importa la ciudad
        self._sumado(job_id)
        despues = db.get_job(job_id)
        assert (despues["status"], despues["postulada_at"]) == ("postulada", antes["postulada_at"])
        assert db.embudo()["postuladas"] == 1

    def test_en_el_mismo_portal_y_la_misma_ciudad_tambien(self, base, monkeypatch):
        job_id = self._postulada()
        _buscar(monkeypatch, self._del_portal(portal="LinkedIn"))
        self._sumado(job_id)

    def test_sin_ubicacion_cargada_en_el_mismo_portal_tambien(self, base, monkeypatch):
        job_id = self._postulada(ubicacion="")
        _buscar(monkeypatch, self._del_portal(portal="LinkedIn"))
        self._sumado(job_id)

    def test_en_el_mismo_portal_y_otra_ciudad_es_otro_puesto(self, base, monkeypatch):
        self._postulada()
        _buscar(monkeypatch, self._del_portal(portal="LinkedIn", ubicacion="Córdoba"))
        assert len(_ofertas_guardadas()) == 2

    def test_una_empresa_sin_nombre_no_alcanza(self, base, monkeypatch):
        self._postulada(empresa="Confidencial")
        _buscar(monkeypatch, self._del_portal(empresa="Confidencial"))
        assert len(_ofertas_guardadas()) == 2

    def test_otro_puesto_de_la_misma_empresa_queda_aparte(self, base, monkeypatch):
        self._postulada()
        _buscar(monkeypatch, self._del_portal(titulo="Analista de Datos Jr"))
        assert len(_ofertas_guardadas()) == 2

    def test_una_cargada_antes_de_este_arreglo_tambien(self, base, monkeypatch):
        # Hasta el 22/12/2026 las cargadas a mano se guardaban sin huella: la migración se la calcula.
        job_id = self._postulada()
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET fingerprint = NULL WHERE id = ?", (job_id,))
            conn.execute("DELETE FROM meta WHERE key = ?", (db.MIGRACION_HUELLA,))
        db.init_db()
        assert db.get_job(job_id)["fingerprint"] == fingerprint(AVISO["titulo"], AVISO["empresa"])
        _buscar(monkeypatch, self._del_portal())
        self._sumado(job_id)
