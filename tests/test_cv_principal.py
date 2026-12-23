"""Fase 25: tu CV principal (un PDF) a mano en el panel, y anotado cuando te postulás con él."""

import json

import pytest

from radar import config, db, demo, web
from tests.helpers import guardar


@pytest.fixture
def pdf(tmp_path, monkeypatch):
    """Un CV de mentira, configurado como el principal."""
    ruta = tmp_path / "Mis CV" / "Ana_Prueba_CV.pdf"
    ruta.parent.mkdir()
    ruta.write_bytes(b"%PDF-1.4 primera version")
    monkeypatch.setenv("CANDIDATO_CV_PDF", str(ruta))
    return ruta


def con_cv_adaptado(uid="a") -> int:
    job_id = guardar(uid=uid)
    with db.connect() as conn:
        conn.execute("UPDATE jobs SET cv_adaptado = ? WHERE id = ?",
                     (json.dumps({"titulo": "Dev Jr", "generado": "2026-12-20T14:05:00"}), job_id))
    return job_id


class TestDondeEsta:
    def test_sale_del_env(self, pdf):
        assert config.cv_principal() == pdf

    def test_sin_configurar_no_hay(self):
        assert config.cv_principal() is None

    def test_si_el_archivo_no_esta_tampoco(self, pdf):
        """Por ejemplo, con Google Drive sin conectar."""
        pdf.unlink()
        assert config.cv_principal() is None

    def test_una_carpeta_no_es_un_cv(self, pdf, monkeypatch):
        monkeypatch.setenv("CANDIDATO_CV_PDF", str(pdf.parent))
        assert config.cv_principal() is None


class TestVerlo:
    def test_el_panel_lo_abre_en_el_navegador(self, panel, pdf):
        r = panel[0].get("/cv/principal")
        assert r.status_code == 200 and r.mimetype == "application/pdf" and r.data == pdf.read_bytes()
        assert "attachment" not in r.headers.get("Content-Disposition", "")

    def test_sin_configurar_dice_como_hacerlo(self, panel):
        r = panel[0].get("/cv/principal")
        assert r.status_code == 404 and "CANDIDATO_CV_PDF" in r.get_data(as_text=True)

    def test_la_demo_muestra_uno_ficticio(self, panel, pdf, monkeypatch):
        monkeypatch.setitem(web.app.config, "DEMO", True)
        monkeypatch.setattr(web, "cv_principal", lambda: pytest.fail("la demo no lee tu CV"))
        r = panel[0].get("/cv/principal")
        assert r.mimetype == "image/svg+xml" and demo.CANDIDATA in r.get_data(as_text=True)


class TestQuedaAnotado:
    def test_al_postularte_con_el_principal_queda_su_nombre_y_su_version(self, base, pdf):
        job_id = guardar(uid="a")
        db.set_status(job_id, "postulada", principal=pdf)
        registro = db.cv_enviado(db.get_job(job_id))
        assert registro["tipo"] == "principal" and "Ana_Prueba_CV.pdf" in registro["detalle"]
        assert str(pdf.parent) not in registro["detalle"]  # el nombre alcanza: la carpeta es de tu PC
        pdf.write_bytes(b"%PDF-1.4 segunda version")
        otra = guardar(uid="b")
        db.set_status(otra, "postulada", principal=pdf)
        assert len(registro["huella"]) == 10 and db.cv_enviado(db.get_job(otra))["huella"] != registro["huella"]

    def test_vale_aunque_haya_uno_adaptado(self, base, pdf):
        job_id = con_cv_adaptado()
        db.set_status(job_id, "postulada", principal=pdf)
        assert db.cv_enviado(db.get_job(job_id))["tipo"] == "principal"

    def test_si_el_archivo_desaparece_justo_ahi_se_anota_sin_version(self, base, pdf):
        job_id = guardar(uid="a")
        pdf.unlink()
        db.set_status(job_id, "postulada", principal=pdf)
        registro = db.cv_enviado(db.get_job(job_id))
        assert registro["tipo"] == "principal" and registro["huella"] == ""

    def test_desde_la_pagina_de_la_oferta(self, panel, pdf):
        """Ahí el adaptado, si lo generaste, es el que tenés a mano; si no, el principal."""
        comun, adaptada = guardar(uid="a"), con_cv_adaptado("b")
        for job_id in (comun, adaptada):
            panel[0].post(f"/oferta/{job_id}/estado", data={"estado": "postulada"})
        assert db.cv_enviado(db.get_job(comun))["tipo"] == "principal"
        assert db.cv_enviado(db.get_job(adaptada))["tipo"] == "adaptado"

    def test_al_cargar_un_aviso_ya_postulado(self, panel, pdf):
        panel[0].post("/avisos/cargar", data={"titulo": "Data Analyst Jr", "portal": "LinkedIn", "estado": "postulada"})
        assert db.cv_enviado(db.list_jobs(status="postulada")[0])["tipo"] == "principal"

    def test_la_demo_anota_el_ficticio(self, panel, pdf, monkeypatch):
        monkeypatch.setitem(web.app.config, "DEMO", True)
        job_id = guardar(uid="a")
        panel[0].post(f"/oferta/{job_id}/estado", data={"estado": "postulada"})
        assert demo.CV_PRINCIPAL.name in db.cv_enviado(db.get_job(job_id))["detalle"]


class TestCorregirlo:
    def opciones(self, cliente, job_id) -> str:
        return cliente.get(f"/oferta/{job_id}").get_data(as_text=True).split('id="cv-tipo"')[1].split("</select>")[0]

    def test_se_puede_elegir_si_lo_configuraste(self, panel, pdf):
        job_id = con_cv_adaptado()
        panel[0].post(f"/oferta/{job_id}/estado", data={"estado": "postulada"})
        assert 'value="principal"' in self.opciones(panel[0], job_id)
        panel[0].post(f"/oferta/{job_id}/cv-enviado", data={"tipo": "principal"})
        registro = db.cv_enviado(db.get_job(job_id))
        assert registro["tipo"] == "principal" and registro["huella"] == ""  # no se sabe con qué versión

    def test_sin_configurarlo_no_se_ofrece(self, panel):
        job_id = guardar(uid="a")
        db.set_status(job_id, "postulada")
        opciones = self.opciones(panel[0], job_id)
        assert 'value="principal"' not in opciones and 'value="base"' in opciones

    def test_si_ya_estaba_anotado_se_sigue_viendo(self, panel, pdf, monkeypatch):
        job_id = guardar(uid="a")
        db.set_status(job_id, "postulada", principal=pdf)
        monkeypatch.delenv("CANDIDATO_CV_PDF")
        assert 'value="principal"' in self.opciones(panel[0], job_id)
