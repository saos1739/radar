"""Seguimiento de postulaciones: estado «Rechazada», registro del CV que mandaste y lista negra de empresas."""

import json

import pytest

from radar import ai, config, db, runner, scoring, web
from radar.config import load_config
from tests.helpers import guardar, oferta


def _con_empresa(uid: str, empresa: str | None) -> dict:
    return {**oferta(uid, "Desarrollo con React y Node.js. Buscamos perfil junior."), "company": empresa}


class TestRechazada:
    def test_es_un_estado_distinto_de_descartada(self, base):
        job_id = guardar(uid="r1")
        db.set_status(job_id, "postulada")
        db.set_status(job_id, "rechazada")
        job = db.get_job(job_id)
        assert job["status"] == "rechazada" and job["postulada_at"]
        assert db.ESTADOS["rechazada"] == "Rechazada"

    def test_sin_haber_postulado_no_cuenta_como_postulacion(self, base):
        job_id = guardar(uid="r2")
        db.set_status(job_id, "rechazada")
        assert db.get_job(job_id)["postulada_at"] is None
        assert db.progreso_meta(5)["hoy"] == 0

    def test_la_efectividad_y_el_historial_cuentan_los_rechazos(self, base):
        rechazada, abierta = guardar(uid="r3"), guardar(uid="r4")
        for job_id in (rechazada, abierta):
            db.set_status(job_id, "postulada")
        db.set_status(rechazada, "rechazada")
        fila = db.efectividad()["portal"][0]
        assert fila["postuladas"] == 2 and fila["rechazadas"] == 1 and fila["entrevistas"] == 0
        historial = db.historial_postulaciones()
        assert historial["por_perfil"]["desarrollo"] == {"postuladas": 2, "entrevistas": 0, "rechazadas": 1}
        assert "la rechazaron" in [p["resultado"] for p in historial["postulaciones"]]
        assert "1 rechazadas" in ai._historial_context(historial)

    def test_una_rechazada_ya_no_pide_seguimiento(self, base):
        job_id = guardar(uid="r5")
        db.set_status(job_id, "postulada")
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET status_at = '2026-01-01T10:00:00' WHERE id = ?", (job_id,))
        assert len(db.sin_novedades(7)) == 1
        db.set_status(job_id, "rechazada")
        assert db.sin_novedades(7) == []

    def test_el_panel_tiene_su_pestana_y_su_boton(self, panel):
        cliente, _, _ = panel
        job_id = guardar(uid="r6")
        assert cliente.post(f"/oferta/{job_id}/estado", data={"estado": "rechazada"}).status_code == 302
        assert db.get_job(job_id)["status"] == "rechazada"
        assert "Rechazadas" in cliente.get("/").get_data(as_text=True)
        assert 'value="rechazada"' in cliente.get(f"/oferta/{job_id}").get_data(as_text=True)


class TestCvEnviado:
    @pytest.fixture
    def cv(self, tmp_path, monkeypatch):
        ruta = tmp_path / "cv.md"
        ruta.write_text("# CV de prueba\nReact y Node.js\n", encoding="utf-8")
        monkeypatch.setattr(config, "CV_PATH", ruta)
        return ruta

    def test_al_postular_sin_cv_adaptado_registra_el_cv_base_con_su_version(self, base, cv):
        job_id = guardar(uid="c1")
        db.set_status(job_id, "postulada")
        registro = db.cv_enviado(db.get_job(job_id))
        assert registro["tipo"] == "base" and len(registro["huella"]) == 10 and registro["registrado"]
        cv.write_text("# CV de prueba\nReact, Node.js y SQL\n", encoding="utf-8")
        otro = guardar(uid="c2")
        db.set_status(otro, "postulada")
        assert db.cv_enviado(db.get_job(otro))["huella"] != registro["huella"]  # editaste el cv.md: otra versión

    def test_con_cv_adaptado_registra_ese_y_pasar_a_entrevista_no_lo_pisa(self, base, cv):
        job_id = guardar(uid="c3")
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET cv_adaptado = ? WHERE id = ?",
                         (json.dumps({"titulo": "Dev Jr", "generado": "2026-12-20T14:05:00"}), job_id))
        db.set_status(job_id, "postulada")
        registro = db.cv_enviado(db.get_job(job_id))
        assert registro["tipo"] == "adaptado" and registro["detalle"] == "CV adaptado del 2026-12-20 14:05"
        db.set_status(job_id, "entrevista")
        assert db.cv_enviado(db.get_job(job_id)) == registro

    def test_lo_podes_corregir_desde_el_panel(self, panel):
        cliente, _, _ = panel
        job_id = guardar(uid="c4")
        db.set_status(job_id, "postulada")
        cliente.post(f"/oferta/{job_id}/cv-enviado", data={"tipo": "otro", "detalle": "CV Analista de Datos (PDF)"})
        assert db.cv_enviado(db.get_job(job_id))["detalle"] == "CV Analista de Datos (PDF)"
        pagina = cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
        assert "CV que mandaste" in pagina and "CV Analista de Datos (PDF)" in pagina

    @pytest.mark.parametrize("tipo, detalle, error", [
        ("otro", "", "Contá qué CV mandaste"),
        ("adaptado", "", "no tiene un CV adaptado"),
        ("cualquiera", "", "Elegí qué CV mandaste"),
    ])
    def test_rechaza_registros_incompletos(self, base, tipo, detalle, error):
        job_id = guardar(uid="c5")
        with pytest.raises(ValueError, match=error):
            db.set_cv_enviado(job_id, tipo, detalle)

    def test_una_postulacion_manual_tambien_queda_registrada(self, base, cv):
        job_id, _ = db.registrar_postulacion({"titulo": "Data Analyst Jr", "empresa": "Globex", "portal": "LinkedIn"})
        assert db.cv_enviado(db.get_job(job_id))["tipo"] == "base"

    def test_las_ofertas_sin_postular_no_muestran_el_registro(self, panel):
        cliente, _, _ = panel
        job_id = guardar(uid="c6")
        assert "CV que mandaste" not in cliente.get(f"/oferta/{job_id}").get_data(as_text=True)


class TestListaNegra:
    def _cfg(self, *empresas):
        cfg = load_config()
        cfg["filtros"] = {**cfg["filtros"], "empresas_excluidas": list(empresas)}
        return cfg

    def test_descarta_la_empresa_aunque_cambie_la_forma_societaria(self):
        cfg = self._cfg("Globex")
        for empresa in ("Globex", "GLOBEX S.A.", "Globex Argentina"):
            r = scoring.evaluate(_con_empresa("n1", empresa), cfg)
            assert r["excluded"] and r["exclude_reason"] == "Empresa de tu lista negra («Globex»)"

    @pytest.mark.parametrize("empresa", ["Globex Corp Industries", "Initech", "Confidencial", None, ""])
    def test_no_descarta_otras_empresas_ni_las_que_no_tienen_nombre(self, empresa):
        cfg = self._cfg("Globex", "Confidencial")
        r = scoring.evaluate(_con_empresa("n2", empresa), cfg)
        assert not (r["exclude_reason"] or "").startswith("Empresa de tu lista negra")

    def test_vacia_no_cambia_ningun_resultado(self):
        job = _con_empresa("n3", "Globex")
        assert scoring.evaluate(job, self._cfg()) == scoring.evaluate(job, {**load_config()})

    def test_cambiarla_cambia_la_firma_de_las_reglas(self):
        assert scoring.firma_reglas(self._cfg("Globex")) != scoring.firma_reglas(self._cfg())

    def test_el_boton_suma_la_empresa_y_recalcula(self, panel):
        cliente, cfg_tmp, _ = panel
        job_id = db.insert_job(_con_empresa("n4", "Globex S.A."), scoring.evaluate(_con_empresa("n4", "Globex S.A."),
                                                                                    load_config()))
        runner.recalcular_si_cambiaron_reglas()
        assert not db.get_job(job_id)["excluded"]
        assert "No quiero esta empresa" in cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
        cliente.post(f"/oferta/{job_id}/excluir-empresa")
        assert json.loads(cfg_tmp.read_text(encoding="utf-8"))["filtros"]["empresas_excluidas"] == ["Globex S.A."]
        job = db.get_job(job_id)
        assert job["excluded"] and "lista negra" in job["exclude_reason"]
        assert "No quiero esta empresa" not in cliente.get(f"/oferta/{job_id}").get_data(as_text=True)

    def test_sin_empresa_el_boton_no_aparece_ni_funciona(self, panel):
        cliente, cfg_tmp, _ = panel
        job_id = db.insert_job(_con_empresa("n5", "Confidencial"),
                               scoring.evaluate(_con_empresa("n5", "Confidencial"), load_config()))
        assert "No quiero esta empresa" not in cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
        cliente.post(f"/oferta/{job_id}/excluir-empresa")
        assert json.loads(cfg_tmp.read_text(encoding="utf-8"))["filtros"]["empresas_excluidas"] == []

    def test_se_edita_en_configuracion_y_puede_quedar_vacia(self, panel):
        cliente, cfg_tmp, _ = panel
        form = {"accion": "busqueda", "palabras": "desarrollador", "fuentes": "getonbrd", "intervalo": "6",
                "paginas": "1", "minimo": "35", "excluir": "senior", "empresas": "Globex\n\nInitech\n"}
        cliente.post("/config", data=form)
        assert json.loads(cfg_tmp.read_text(encoding="utf-8"))["filtros"]["empresas_excluidas"] == ["Globex", "Initech"]
        cliente.post("/config", data={**form, "empresas": ""})
        assert json.loads(cfg_tmp.read_text(encoding="utf-8"))["filtros"]["empresas_excluidas"] == []

    def test_en_la_demo_no_se_puede_tocar(self, tmp_path, monkeypatch):
        from radar import demo
        monkeypatch.setenv("RADAR_DB", str(tmp_path / "real.db"))
        monkeypatch.setattr(demo, "RUTA_BASE", tmp_path / "demo" / "demo.db")
        demo.preparar()
        monkeypatch.setitem(web.app.config, "DEMO", True)
        web.app.config["TESTING"] = True
        cliente = web.app.test_client()
        assert "No quiero esta empresa" not in cliente.get("/oferta/1").get_data(as_text=True)
        respuesta = cliente.post("/oferta/1/excluir-empresa")
        assert respuesta.status_code == 302 and "/oferta/" not in respuesta.headers["Location"]

    def test_el_nombre_de_la_empresa_no_entra_en_javascript(self, panel):
        # El nombre viene del portal: dentro de un onsubmit, el navegador decodifica &#39; antes de correr el JS.
        cliente, _, _ = panel
        empresa = "Globex');alert(1);//"
        job_id = db.insert_job(_con_empresa("n6", empresa), scoring.evaluate(_con_empresa("n6", empresa), load_config()))
        pagina = cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
        assert "No quiero esta empresa" in pagina
        handlers = [linea for linea in pagina.splitlines() if "onsubmit=" in linea]
        assert handlers and not any("Globex" in h for h in handlers)
