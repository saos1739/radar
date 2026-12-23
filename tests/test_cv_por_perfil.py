"""El paso del CV en «Hoy»: a cada oferta va el PDF de su perfil y, si no está, el principal con un aviso claro."""

import re

import pytest
from bs4 import BeautifulSoup

from radar import config, cv_pdf, db, demo, web
from tests.helpers import guardar as guardar_con_reglas
from tests.test_hoy import guardar

VARIABLES = {"principal": "CANDIDATO_CV_PDF", "datos": "CANDIDATO_CV_PDF_DATOS",
             "funcional": "CANDIDATO_CV_PDF_FUNCIONAL", "soporte": "CANDIDATO_CV_PDF_SOPORTE"}


@pytest.fixture
def poner(tmp_path, monkeypatch):
    """`poner("datos", ...)`: crea esos CV de mentira, los configura y devuelve dónde quedó cada uno."""
    def _poner(*tipos) -> dict:
        rutas = {}
        for tipo in tipos:
            rutas[tipo] = tmp_path / "Mis CV" / f"CV {tipo} de prueba.pdf"
            rutas[tipo].parent.mkdir(exist_ok=True)
            rutas[tipo].write_bytes(f"%PDF-1.4 {tipo}".encode())
            monkeypatch.setenv(VARIABLES[tipo], str(rutas[tipo]))
        return rutas
    return _poner


class TestDondeEsta:
    def test_corregirlo_en_el_env_vale_sin_reiniciar_el_panel(self, tmp_path, monkeypatch):
        """El .env se carga al arrancar, pero si moviste el PDF alcanza con corregir la línea y recargar la página."""
        monkeypatch.setattr(config, "ENV_PATH", tmp_path / ".env")
        monkeypatch.setenv("CANDIDATO_CV_PDF_DATOS", "C:/Viejo/CV.pdf")  # lo que se cargó al arrancar
        config.ENV_PATH.write_text('CANDIDATO_CV_PDF_DATOS="C:/Nuevo/CV datos.pdf"\n', encoding="utf-8")
        assert config.cv_pdf_path("datos").as_posix() == "C:/Nuevo/CV datos.pdf"

    def test_sin_la_linea_en_el_env_vale_la_variable_de_entorno(self, poner):
        rutas = poner("soporte")
        assert config.cv_pdf_path("soporte") == rutas["soporte"]

    @pytest.mark.parametrize("tipo", VARIABLES)
    def test_sin_configurar_no_hay(self, tipo):
        assert config.cv_pdf_path(tipo) is None


class TestCualVa:
    @pytest.mark.parametrize("perfil, tipo", [("desarrollo", "principal"), ("datos", "datos"), ("funcional", "funcional"),
                                              ("soporte", "soporte"), (None, "principal")])
    def test_el_de_su_perfil_sin_avisos(self, poner, perfil, tipo):
        rutas = poner(*VARIABLES)
        assert cv_pdf.para(perfil) == cv_pdf.CvPdf(tipo, rutas[tipo], True)

    def test_a_cloud_le_toca_el_principal(self, base, poner):
        """El panel no tiene un perfil «cloud»: esos avisos son de desarrollo."""
        rutas = poner(*VARIABLES)
        job = db.get_job(guardar_con_reglas("Buscamos perfil junior con AWS y Google Cloud.", titulo="Cloud / DevOps Junior"))
        assert cv_pdf.para(job["perfil"]).ruta == rutas["principal"]

    def test_si_no_hay_uno_va_el_principal_y_avisa(self, poner):
        rutas = poner("principal", "datos")
        va = cv_pdf.para("funcional")
        assert (va.tipo, va.ruta, va.encontrado) == ("principal", rutas["principal"], True)
        assert va.aviso == "No tenés un CV funcional, así que va el principal."

    def test_si_se_movio_va_el_principal_y_dice_como_arreglarlo(self, poner):
        rutas = poner("principal", "datos")
        rutas["datos"].rename(rutas["datos"].with_name("Otro nombre.pdf"))
        va = cv_pdf.para("datos")
        assert va.ruta == rutas["principal"] and va.encontrado
        for dato in ("No encuentro tu CV de datos", str(rutas["datos"]), "va el principal", "CANDIDATO_CV_PDF_DATOS"):
            assert dato in va.aviso

    @pytest.mark.parametrize("perfil", ["desarrollo", "funcional"])
    def test_si_se_movio_el_principal_no_hay_ninguno_y_lo_dice(self, poner, perfil):
        poner("principal")["principal"].unlink()
        va = cv_pdf.para(perfil)
        assert va.tipo == "principal" and not va.encontrado
        assert "No encuentro tu CV principal" in va.aviso and "CANDIDATO_CV_PDF en" in va.aviso
        assert "va el principal" not in va.aviso

    def test_si_faltan_los_dos_avisa_del_de_su_perfil(self, poner):
        for ruta in poner("principal", "datos").values():
            ruta.unlink()
        va = cv_pdf.para("datos")
        assert va.tipo == "datos" and not va.encontrado and "CANDIDATO_CV_PDF_DATOS" in va.aviso
        assert "va el principal" not in va.aviso

    def test_una_carpeta_no_es_un_cv(self, poner, monkeypatch):
        monkeypatch.setenv("CANDIDATO_CV_PDF", str(poner("principal")["principal"].parent))
        assert not cv_pdf.para("desarrollo").encontrado

    def test_sin_configurar_ninguno_no_hay_ni_aviso(self):
        assert cv_pdf.para("soporte") == cv_pdf.CvPdf("principal", None, False)


class TestEnHoy:
    @pytest.fixture
    def paso(self, panel):
        """El paso del CV tal como se ve para una oferta de ese perfil."""
        def _paso(perfil):
            guardar(perfil, perfil=perfil)
            pagina = BeautifulSoup(panel[0].get(f"/hoy?perfil={perfil}").get_data(as_text=True), "html.parser")
            return pagina.select(".pasos > li")[1]
        return _paso

    @pytest.mark.parametrize("perfil, tipo, nombre", [
        ("desarrollo", "principal", "CV principal"), ("datos", "datos", "CV de datos"),
        ("funcional", "funcional", "CV funcional"), ("soporte", "soporte", "CV de soporte")])
    def test_abre_y_copia_el_de_su_perfil_y_dice_cual_es(self, paso, poner, perfil, tipo, nombre):
        rutas, li = poner(*VARIABLES), paso(perfil)
        assert li.find(id="mi-cv")["value"] == str(rutas[tipo]) and li.find("a", href=f"/cv/{tipo}")
        assert f"Va tu {nombre} ({rutas[tipo].name})" in li.get_text(" ", strip=True) and not li.select(".flash")

    def test_sin_uno_para_ese_perfil_abre_el_principal_y_avisa(self, paso, poner):
        rutas, li = poner("principal"), paso("funcional")
        assert li.find(id="mi-cv")["value"] == str(rutas["principal"]) and li.find("a", href="/cv/principal")
        assert "No tenés un CV funcional" in li.select_one(".flash").get_text()

    def test_si_se_movio_lo_dice_en_vez_de_fallar(self, paso, poner):
        poner("principal")["principal"].unlink()
        li = paso("desarrollo")
        assert "No encuentro tu CV principal" in li.select_one(".flash").get_text()
        assert not li.find(id="mi-cv") and not li.find("a", href=re.compile("^/cv/"))
        assert "Va tu CV" not in li.get_text()

    def test_la_demo_muestra_el_ficticio_en_todos(self, paso, poner, monkeypatch):
        poner(*VARIABLES)
        monkeypatch.setitem(web.app.config, "DEMO", True)
        monkeypatch.setattr(cv_pdf, "para", lambda perfil: pytest.fail("la demo no lee tus CV"))
        li = paso("soporte")
        assert li.find(id="mi-cv")["value"] == str(demo.CV_PRINCIPAL) and not li.select(".flash")


class TestVerlo:
    @pytest.mark.parametrize("tipo", VARIABLES)
    def test_abre_ese_pdf(self, panel, poner, tipo):
        poner(*VARIABLES)
        r = panel[0].get(f"/cv/{tipo}")
        assert r.status_code == 200 and r.mimetype == "application/pdf" and r.data == f"%PDF-1.4 {tipo}".encode()

    def test_si_se_movio_vuelve_a_hoy_con_el_aviso(self, panel, poner):
        """La página ya estaba abierta y moviste el archivo antes de tocar «Ver mi CV»."""
        poner("principal", "soporte")["soporte"].unlink()
        r = panel[0].get("/cv/soporte", follow_redirects=True)
        texto = BeautifulSoup(r.get_data(as_text=True), "html.parser").select_one(".flash.error").get_text()
        assert r.status_code == 200 and r.request.path == "/hoy"
        assert "No encuentro tu CV de soporte" in texto and "CANDIDATO_CV_PDF_SOPORTE" in texto

    def test_sin_configurar_dice_como_hacerlo(self, panel):
        r = panel[0].get("/cv/datos", follow_redirects=True)
        texto = BeautifulSoup(r.get_data(as_text=True), "html.parser").select_one(".flash.error").get_text()
        assert r.status_code == 200 and "CANDIDATO_CV_PDF_DATOS" in texto

    def test_uno_que_no_existe_no_abre_nada(self, panel):
        assert panel[0].get("/cv/cualquiera").status_code == 404


class TestQuedaAnotado:
    @pytest.mark.parametrize("perfil, tipo, nombre", [("desarrollo", "principal", "CV principal"),
                                                      ("datos", "datos", "CV de datos"), ("soporte", "soporte", "CV de soporte")])
    def test_desde_hoy_queda_el_que_mandaste(self, panel, poner, perfil, tipo, nombre):
        rutas, job_id = poner("principal", "datos", "soporte"), guardar("a", perfil=perfil)
        panel[0].post(f"/oferta/{job_id}/decidir", data={"decision": "postulada"})
        registro = db.cv_enviado(db.get_job(job_id))
        assert (registro["tipo"], registro["detalle"]) == (tipo, f"{nombre} ({rutas[tipo].name})")
        assert len(registro["huella"]) == 10

    def test_si_fue_el_principal_por_falta_del_otro_queda_el_principal(self, panel, poner):
        poner("principal")
        job_id = guardar("a", perfil="funcional")
        panel[0].post(f"/oferta/{job_id}/decidir", data={"decision": "postulada"})
        assert db.cv_enviado(db.get_job(job_id))["tipo"] == "principal"

    def test_desde_la_pagina_de_la_oferta(self, panel, poner):
        poner("principal", "datos")
        job_id = guardar("a", perfil="datos")
        panel[0].post(f"/oferta/{job_id}/estado", data={"estado": "postulada"})
        assert db.cv_enviado(db.get_job(job_id))["tipo"] == "datos"

    @pytest.mark.parametrize("ya_estaba", [False, True])
    def test_al_cargar_un_aviso_ya_postulado(self, panel, poner, ya_estaba):
        poner("principal", "datos")
        aviso = {"titulo": "Analista de Datos Jr", "empresa": "ACME", "portal": "LinkedIn"}
        for estado in (["interesa"] if ya_estaba else []) + ["postulada"]:
            panel[0].post("/avisos/cargar", data={**aviso, "estado": estado})
        job, = db.list_jobs(status="postulada")
        assert job["perfil"] == "datos" and db.cv_enviado(job)["tipo"] == "datos"

    def test_se_puede_corregir_y_solo_ofrece_los_que_tenes(self, panel, poner):
        poner("principal", "soporte")
        job_id = guardar("a", perfil="soporte")
        db.set_status(job_id, "postulada")
        opciones = BeautifulSoup(panel[0].get(f"/oferta/{job_id}").get_data(as_text=True), "html.parser").select("#cv-tipo option")
        assert [o["value"] for o in opciones] == ["principal", "soporte", "base", "otro"]
        panel[0].post(f"/oferta/{job_id}/cv-enviado", data={"tipo": "soporte"})
        assert db.cv_enviado(db.get_job(job_id))["detalle"] == "CV de soporte (PDF)"
