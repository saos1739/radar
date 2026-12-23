"""Seguimiento de postulaciones: estado «Rechazada», registro del CV que mandaste y lista negra de empresas."""

import json

import pytest

from radar import ai, config, cv_pdf, db, runner, scoring, web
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
        job_id, _ = db.cargar_aviso({"titulo": "Data Analyst Jr", "empresa": "Globex", "portal": "LinkedIn"},
                                    "postulada")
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
        sin_clave = load_config()
        sin_clave["filtros"] = {k: v for k, v in sin_clave["filtros"].items() if k != "empresas_excluidas"}
        assert scoring.evaluate(job, self._cfg()) == scoring.evaluate(job, sin_clave)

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


# ---------- arreglos de la revisión del bloque 6 ----------

def _fechar(job_id: int, dias: int) -> None:
    from datetime import datetime, timedelta
    hace = (datetime.now() - timedelta(days=dias)).isoformat(timespec="seconds")
    with db.connect() as conn:
        conn.execute("UPDATE jobs SET found_at = ? WHERE id = ?", (hace, job_id))


class TestEntrevistaYDespuesRechazo:
    def test_la_entrevista_sigue_contando_despues_del_rechazo(self, base):
        job_id = guardar(uid="e1")
        for estado in ("postulada", "entrevista", "rechazada"):
            db.set_status(job_id, estado)
        assert db.embudo()["entrevistas"] == 1 and db.embudo()["tasa"] == 100
        fila = db.efectividad()["portal"][0]
        assert fila["entrevistas"] == 1 and fila["rechazadas"] == 1 and fila["tasa"] == 100
        historial = db.historial_postulaciones()
        assert historial["postulaciones"][0]["resultado"] == "llegó a entrevista; después la rechazaron"
        assert historial["por_perfil"]["desarrollo"] == {"postuladas": 1, "entrevistas": 1, "rechazadas": 1}

    def test_la_migracion_toma_las_entrevistas_guardadas(self, base):
        job_id = guardar(uid="e2")
        db.set_status(job_id, "postulada")
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET status = 'entrevista', status_at = '2026-12-01T10:00:00' WHERE id = ?",
                         (job_id,))
            conn.execute("ALTER TABLE jobs DROP COLUMN entrevista_at")
        db.init_db()
        assert db.get_job(job_id)["entrevista_at"] == "2026-12-01T10:00:00"


class TestLaListaNegraNoOcultaPostulaciones:
    def test_lo_que_ya_postulaste_queda_a_la_vista_con_el_motivo(self, panel):
        cliente, cfg_tmp, _ = panel
        cfg = load_config()
        en_curso = db.insert_job(_con_empresa("p1", "Globex"), scoring.evaluate(_con_empresa("p1", "Globex"), cfg))
        rechazada = db.insert_job(_con_empresa("p2", "Globex S.A."),
                                  scoring.evaluate(_con_empresa("p2", "Globex S.A."), cfg))
        nueva = db.insert_job(_con_empresa("p3", "GLOBEX"), scoring.evaluate(_con_empresa("p3", "GLOBEX"), cfg))
        for job_id, estados in ((en_curso, ("postulada", "entrevista")), (rechazada, ("postulada", "rechazada"))):
            for estado in estados:
                db.set_status(job_id, estado)
        runner.recalcular_si_cambiaron_reglas()
        cliente.post(f"/oferta/{rechazada}/excluir-empresa")
        assert db.get_job(nueva)["excluded"]
        for job_id in (en_curso, rechazada):
            job = db.get_job(job_id)
            assert not job["excluded"] and "lista negra" in job["rule_reasons"]
        assert [j["id"] for j in db.list_jobs(status="entrevista")] == [en_curso]

    def test_una_postulacion_manual_no_se_oculta_al_recalcular(self, base):
        job_id, _ = db.cargar_aviso({"titulo": "Contador Senior", "empresa": "Globex", "portal": "LinkedIn"},
                                    "postulada")
        runner.rescore_all()
        job = db.get_job(job_id)
        assert not job["excluded"] and job["rule_score"] >= 35
        assert "Aviso cargado a mano (LinkedIn)" in job["rule_reasons"]


class TestListaNegraConTiposRaros:
    @pytest.mark.parametrize("valor, esperado", [
        ("Globex", ["Globex"]), (7, []), (True, []), (None, []), ({"a": 1}, []), (["Globex", 3, None, " "], ["Globex"]),
    ])
    def test_se_normaliza(self, valor, esperado):
        assert scoring.empresas_excluidas({"filtros": {"empresas_excluidas": valor}}) == esperado

    def test_un_numero_no_rompe_la_busqueda_ni_el_panel(self, panel):
        cliente, cfg_tmp, _ = panel
        cfg = json.loads(cfg_tmp.read_text(encoding="utf-8"))
        cfg["filtros"]["empresas_excluidas"] = 7
        cfg_tmp.write_text(json.dumps(cfg), encoding="utf-8")
        scoring.evaluate(_con_empresa("t1", "Globex"), load_config())
        job_id = guardar(uid="t2")
        assert cliente.get(f"/oferta/{job_id}").status_code == 200
        assert cliente.get("/config").status_code == 200

    def test_un_texto_suelto_no_se_recorre_letra_por_letra(self, panel):
        cliente, cfg_tmp, _ = panel
        cfg = json.loads(cfg_tmp.read_text(encoding="utf-8"))
        cfg["filtros"]["empresas_excluidas"] = "Globex"
        cfg_tmp.write_text(json.dumps(cfg), encoding="utf-8")
        assert scoring.evaluate(_con_empresa("t3", "Globex"), load_config())["excluded"]
        assert not (scoring.evaluate(_con_empresa("t4", "X"), load_config())["exclude_reason"] or "").startswith(
            "Empresa de tu lista negra")
        job_id = db.insert_job(_con_empresa("t5", "Initech"), scoring.evaluate(_con_empresa("t5", "Initech"),
                                                                               load_config()))
        cliente.post(f"/oferta/{job_id}/excluir-empresa")
        assert json.loads(cfg_tmp.read_text(encoding="utf-8"))["filtros"]["empresas_excluidas"] == ["Globex", "Initech"]


class TestSacarUnaEmpresaNoLlenaElResumen:
    def test_las_viejas_que_vuelven_quedan_como_avisadas(self, panel):
        from radar import notifiers
        cliente, cfg_tmp, _ = panel
        cfg = json.loads(cfg_tmp.read_text(encoding="utf-8"))
        cfg["filtros"]["empresas_excluidas"] = ["Globex"]
        cfg_tmp.write_text(json.dumps(cfg), encoding="utf-8")
        job_id = db.insert_job(_con_empresa("v1", "Globex"), scoring.evaluate(_con_empresa("v1", "Globex"),
                                                                              load_config()))
        _fechar(job_id, 40)
        assert db.get_job(job_id)["excluded"]
        form = {"accion": "busqueda", "palabras": "desarrollador", "fuentes": "getonbrd", "intervalo": "6",
                "paginas": "1", "minimo": "35", "excluir": "senior", "empresas": ""}
        cliente.post("/config", data=form)
        job = db.get_job(job_id)
        assert not job["excluded"] and job["notified_at"]
        assert job_id not in [j["id"] for j in notifiers.pending_jobs(0)]


class TestCorregirNoPisaLaVersion:
    @pytest.fixture
    def cv(self, tmp_path, monkeypatch):
        ruta = tmp_path / "cv.md"
        ruta.write_text("# CV v1\n", encoding="utf-8")
        monkeypatch.setattr(config, "CV_PATH", ruta)
        return ruta

    def test_con_el_mismo_tipo_conserva_huella_y_fecha(self, base, cv):
        job_id = guardar(uid="h1")
        db.set_status(job_id, "postulada")
        original = db.cv_enviado(db.get_job(job_id))
        cv.write_text("# CV v2\n", encoding="utf-8")
        db.set_cv_enviado(job_id, "base")
        assert db.cv_enviado(db.get_job(job_id)) == original

    def test_con_otro_tipo_queda_sin_huella(self, base, cv):
        job_id = guardar(uid="h2")
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET cv_adaptado = ? WHERE id = ?",
                         (json.dumps({"generado": "2026-12-20T14:05:00"}), job_id))
        db.set_status(job_id, "postulada")
        db.set_cv_enviado(job_id, "base")
        registro = db.cv_enviado(db.get_job(job_id))
        assert registro["tipo"] == "base" and registro["huella"] == ""
        db.set_cv_enviado(job_id, "adaptado")
        registro = db.cv_enviado(db.get_job(job_id))
        assert registro["detalle"] == "CV adaptado del 2026-12-20 14:05" and registro["huella"] == ""


class TestLaDemoNoLeeTuCv:
    def test_postular_en_la_demo_usa_el_cv_ficticio(self, tmp_path, monkeypatch):
        from radar import demo

        def prohibido(*args):
            raise AssertionError("la demo leyó tu CV")
        monkeypatch.setenv("RADAR_DB", str(tmp_path / "real.db"))
        monkeypatch.setattr(demo, "RUTA_BASE", tmp_path / "demo" / "demo.db")
        demo.preparar()
        monkeypatch.setattr(db, "load_cv", prohibido)
        monkeypatch.setattr(cv_pdf, "para", prohibido)
        monkeypatch.setitem(web.app.config, "DEMO", True)
        web.app.config["TESTING"] = True
        cliente = web.app.test_client()
        nueva = db.list_jobs(status="nueva")[0]["id"]
        cliente.post(f"/oferta/{nueva}/estado", data={"estado": "postulada"})
        assert db.cv_enviado(db.get_job(nueva))["detalle"] == f"CV principal ({demo.CV_PRINCIPAL.name})"
        cliente.post(f"/oferta/{nueva}/cv-enviado", data={"tipo": "otro", "detalle": "PDF de prueba"})
        cliente.post("/avisos/cargar", data={"titulo": "Data Analyst Jr", "portal": "LinkedIn", "estado": "postulada"})

    def test_las_postulaciones_de_la_demo_tienen_su_registro(self, tmp_path, monkeypatch):
        from radar import demo
        monkeypatch.setenv("RADAR_DB", str(tmp_path / "real.db"))
        monkeypatch.setattr(demo, "RUTA_BASE", tmp_path / "demo" / "demo.db")
        demo.preparar()
        postuladas = db.list_jobs(status="postulada")
        assert postuladas and all(db.cv_enviado(j)["tipo"] in ("base", "adaptado") for j in postuladas)
        assert db.embudo()["entrevistas"] >= 1


class TestRegistrarElLinkDeUnaRechazada:
    def test_no_la_vuelve_a_postule(self, base):
        job_id = guardar(uid="m1")
        db.set_status(job_id, "postulada")
        db.set_status(job_id, "rechazada")
        mismo, nueva = db.cargar_aviso({"titulo": "x", "url": "https://example.com/m1", "portal": "LinkedIn"},
                                       "postulada")
        assert (mismo, nueva) == (job_id, False) and db.get_job(job_id)["status"] == "rechazada"


class TestElEmbudoCuentaLoQuePaso:
    """Fase 22: el embudo cuenta por dónde pasó cada oferta, no sólo su estado de hoy."""

    def _diez_postulaciones(self):
        ids = [guardar(uid=f"p{i}", titulo=f"Desarrollador React Jr {i}") for i in range(10)]
        for job_id in ids:
            db.set_status(job_id, "postulada")
        db.set_status(ids[0], "entrevista")
        for job_id in ids[1:]:
            db.set_status(job_id, "descartada")  # rechazos marcados como «Descartada», como antes de «Rechazada»
        return ids

    def test_diez_postulaciones_una_entrevista_y_nueve_descartadas_dan_diez_por_ciento(self, base):
        self._diez_postulaciones()
        e = db.embudo()
        assert (e["postuladas"], e["entrevistas"], e["tasa"]) == (10, 1, 10)

    @pytest.mark.parametrize("estado", ["nueva", "interesa"])
    def test_volver_antes_de_postular_la_descuenta(self, base, estado):
        ids = self._diez_postulaciones()
        db.set_status(ids[0], estado)  # la entrevista también
        db.set_status(ids[1], estado)
        e = db.embudo()
        assert (e["postuladas"], e["entrevistas"], e["tasa"]) == (8, 0, 0)
        assert sum(f["postuladas"] for f in db.efectividad()["portal"]) == 8
        assert db.progreso_meta(5)["hoy"] == 8
        assert len(db.historial_postulaciones()["postulaciones"]) == 0  # las 8 que quedan están descartadas
        job = db.get_job(ids[0])
        assert job["postulada_at"] is None and job["entrevista_at"] is None and job["cv_enviado"] is None

    def test_rechazada_y_descartada_siguen_contando(self, base):
        job_id = guardar(uid="r")
        db.set_status(job_id, "postulada")
        for estado in ("rechazada", "descartada"):
            db.set_status(job_id, estado)
            assert db.embudo()["postuladas"] == 1

    def test_volver_a_postular_toma_la_fecha_y_el_cv_de_ese_momento(self, base):
        job_id = guardar(uid="v")
        db.set_status(job_id, "postulada")
        db.set_status(job_id, "interesa")
        db.set_status(job_id, "postulada")
        job = db.get_job(job_id)
        assert job["postulada_at"] and json.loads(job["cv_enviado"])["tipo"] == "base"
        assert db.embudo()["postuladas"] == 1
