"""Fase 13: lo que empuja a postular más (meta diaria, seguimiento, postulaciones manuales y efectividad por portal)."""

import sqlite3
from datetime import date, datetime, timedelta

import pytest

from radar import config, db
from radar.notifiers import formato
from tests.helpers import oferta

PUNTAJE = {"score": 80, "reasons": [], "excluded": False, "exclude_reason": None, "etiqueta": "encaja"}


def guardar(uid, estado=None, postulada_hace=None, titulo="Desarrollador Full Stack Jr", empresa="ACME",
            fuente="Prueba", perfil=None):
    """Inserta una oferta; `postulada_hace` (días) fija la fecha de postulación a mano."""
    job = {**oferta(uid, titulo=titulo), "company": empresa, "source": fuente}
    job_id = db.insert_job(job, {**PUNTAJE, "perfil": perfil} if perfil else PUNTAJE)
    if estado:
        db.set_status(job_id, estado)
    if postulada_hace is not None:
        momento = (datetime.now() - timedelta(days=postulada_hace)).isoformat(timespec="seconds")
        with sqlite3.connect(config.db_path()) as conn:
            conn.execute("UPDATE jobs SET postulada_at = ?, status_at = ? WHERE id = ?", (momento, momento, job_id))
    return db.get_job(job_id)


class TestFechaDePostulacion:
    def test_se_guarda_al_marcar_postule(self, base):
        fila = guardar("a")
        assert fila["postulada_at"] is None
        db.set_status(fila["id"], "postulada")
        assert db.get_job(fila["id"])["postulada_at"][:10] == date.today().isoformat()

    def test_pasar_a_entrevista_no_pisa_la_fecha_de_postulacion(self, base):
        fila = guardar("a", estado="postulada", postulada_hace=5)
        antes = fila["postulada_at"]
        db.set_status(fila["id"], "entrevista")
        assert db.get_job(fila["id"])["postulada_at"] == antes

    def test_ir_directo_a_entrevista_tambien_cuenta_como_postulacion(self, base):
        fila = guardar("a", estado="entrevista")
        assert db.get_job(fila["id"])["postulada_at"] is not None

    def test_otros_estados_no_la_completan(self, base):
        fila = guardar("a", estado="interesa")
        db.set_status(fila["id"], "descartada")
        assert db.get_job(fila["id"])["postulada_at"] is None

    def test_la_migracion_completa_las_postulaciones_viejas_con_su_status_at(self, tmp_path, monkeypatch):
        ruta = tmp_path / "vieja.db"
        monkeypatch.setenv("RADAR_DB", str(ruta))
        with sqlite3.connect(ruta) as conn:  # una base de antes de la Fase 13, sin la columna
            conn.executescript(db.SCHEMA)
            for uid, estado in (("p", "postulada"), ("e", "entrevista"), ("n", "nueva")):
                conn.execute("INSERT INTO jobs (uid, source, title, found_at, last_seen_at, status, status_at, perfil) "
                             "VALUES (?, 'X', 'T', '2026-12-01', '2026-12-01', ?, '2026-12-03T10:00:00', 'desarrollo')",
                             (uid, estado))
        db.init_db()
        with db.connect() as conn:
            fechas = {r["uid"]: r["postulada_at"] for r in conn.execute("SELECT uid, postulada_at FROM jobs")}
        assert fechas == {"p": "2026-12-03T10:00:00", "e": "2026-12-03T10:00:00", "n": None}


class TestMetaDiaria:
    def test_cuenta_las_de_hoy_y_las_de_la_semana(self, base):
        guardar("a", "postulada", postulada_hace=0)
        guardar("b", "entrevista", postulada_hace=0)
        guardar("c", "postulada", postulada_hace=3)
        guardar("d", "postulada", postulada_hace=9)
        guardar("e", "interesa")
        m = db.progreso_meta(5)
        assert (m["meta"], m["hoy"], m["semana"], m["meta_semana"]) == (5, 2, 3, 35)

    def test_la_racha_cuenta_dias_seguidos_con_la_meta_cumplida(self, base):
        for dias in (1, 2, 4):  # ayer y anteayer cumplida; hace 3 días no
            for i in range(2):
                guardar(f"{dias}-{i}", "postulada", postulada_hace=dias)
        guardar("3-0", "postulada", postulada_hace=3)
        assert db.progreso_meta(2)["racha"] == 2

    def test_hoy_sin_cumplir_no_corta_la_racha_todavia(self, base):
        guardar("ayer", "postulada", postulada_hace=1)
        guardar("hoy", "postulada", postulada_hace=0)
        assert db.progreso_meta(2)["racha"] == 0
        assert db.progreso_meta(1)["racha"] == 2

    def test_sin_postulaciones_todo_en_cero(self, base):
        m = db.progreso_meta(5)
        assert (m["hoy"], m["semana"], m["racha"], m["cumplida"]) == (0, 0, 0, False)

    def test_meta_cero_la_apaga(self, base):
        assert db.progreso_meta(0) is None

    @pytest.mark.parametrize("valor, esperado", [(None, 5), (3, 3), (0, 0), ("x", 5), (-2, 0)])
    def test_lee_la_meta_del_config(self, valor, esperado):
        cfg = {} if valor is None else {"objetivo": {"postulaciones_por_dia": valor}}
        assert db.meta_diaria(cfg) == esperado

    def test_la_vista_hoy_muestra_la_meta(self, panel):
        client, _, _ = panel
        guardar("a", "postulada", postulada_hace=0)
        html = client.get("/hoy").get_data(as_text=True)
        assert 'id="meta"' in html
        assert "1 de 5" in html

    def test_la_vista_hoy_sin_meta_no_la_muestra(self, panel):
        client, cfg_tmp, _ = panel
        import json
        cfg = json.loads(cfg_tmp.read_text(encoding="utf-8"))
        cfg["objetivo"] = {"postulaciones_por_dia": 0}
        cfg_tmp.write_text(json.dumps(cfg), encoding="utf-8")
        assert 'id="meta"' not in client.get("/hoy").get_data(as_text=True)


class TestMensajeDeSeguimiento:
    def test_nombra_el_puesto_la_empresa_y_cuando_postulaste(self, base):
        fila = guardar("a", "postulada", postulada_hace=8, titulo="Dev Jr", empresa="Globex")
        msg = formato.mensaje_seguimiento(fila)
        assert "Dev Jr" in msg and "Globex" in msg
        assert "La semana pasada" in msg
        assert len(msg) <= 300

    def test_con_empresa_anonima_no_la_nombra(self, base):
        fila = guardar("a", "postulada", postulada_hace=8, empresa="Confidencial")
        assert "Confidencial" not in formato.mensaje_seguimiento(fila)

    def test_firma_con_el_nombre_del_env(self, base, monkeypatch):
        monkeypatch.setenv("CANDIDATO_NOMBRE", "Ana Prueba")
        fila = guardar("a", "postulada", postulada_hace=8)
        assert formato.mensaje_seguimiento(fila).rstrip().endswith("Ana Prueba")

    def test_un_titulo_larguisimo_no_pasa_los_300_caracteres(self, base):
        fila = guardar("a", "postulada", postulada_hace=8, titulo="Desarrollador " * 40, empresa="Empresa " * 10)
        assert len(formato.mensaje_seguimiento(fila)) <= 300

    def test_la_vista_hoy_trae_el_mensaje_para_copiar(self, panel):
        client, _, _ = panel
        guardar("a", "postulada", postulada_hace=9, titulo="Dev vencida", empresa="Globex")
        html = client.get("/hoy").get_data(as_text=True)
        assert 'id="seg-' in html and "js-copy" in html
        assert "quería saber si el proceso sigue abierto" in html

    def test_la_oferta_postulada_hace_una_semana_lo_muestra(self, panel):
        client, _, _ = panel
        fila = guardar("a", "postulada", postulada_hace=9)
        assert "Mensaje de seguimiento" in client.get(f"/oferta/{fila['id']}").get_data(as_text=True)

    def test_la_oferta_postulada_hace_poco_no_lo_muestra(self, panel):
        client, _, _ = panel
        fila = guardar("a", "postulada", postulada_hace=2)
        assert "Mensaje de seguimiento" not in client.get(f"/oferta/{fila['id']}").get_data(as_text=True)


class TestPostulacionManual:
    """Un aviso cargado a mano directamente como «Postulé» (Fase 13; desde la Fase 22, «Cargar un aviso»)."""

    DATOS = {"titulo": "Desarrollador React Jr", "empresa": "Initech", "url": "https://example.com/aviso/1",
             "portal": "LinkedIn", "descripcion": "Buscamos perfil junior con React y Node.js."}

    def test_queda_postulada_con_fecha_y_portal(self, base):
        job_id, nueva = db.cargar_aviso(self.DATOS, "postulada")
        fila = db.get_job(job_id)
        assert nueva
        assert (fila["status"], fila["source"], fila["company"]) == ("postulada", "LinkedIn", "Initech")
        assert fila["postulada_at"][:10] == date.today().isoformat()
        assert not fila["excluded"]
        assert '"manual": true' in fila["extra"]

    def test_cuenta_para_la_meta_y_el_embudo(self, base):
        db.cargar_aviso(self.DATOS, "postulada")
        assert db.progreso_meta(5)["hoy"] == 1
        assert db.embudo()["postuladas"] == 1

    def test_se_ve_aunque_el_filtro_la_hubiera_descartado(self, base):
        job_id, _ = db.cargar_aviso({**self.DATOS, "titulo": "Desarrollador Java Senior"}, "postulada")
        fila = db.get_job(job_id)
        assert not fila["excluded"]
        assert fila["rule_score"] >= 35

    def test_detecta_el_perfil(self, base):
        job_id, _ = db.cargar_aviso({**self.DATOS, "titulo": "Analista de Datos Jr", "descripcion": "Pandas"},
                                    "postulada")
        assert db.get_job(job_id)["perfil"] == "datos"

    def test_una_url_que_ya_esta_marca_esa_oferta_en_vez_de_duplicarla(self, base):
        existente = guardar("x")  # oferta del radar con url https://example.com/x
        job_id, nueva = db.cargar_aviso({**self.DATOS, "url": "https://example.com/x"}, "postulada")
        assert (job_id, nueva) == (existente["id"], False)
        assert db.get_job(job_id)["status"] == "postulada"
        with db.connect() as conn:
            assert conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 1

    def test_dos_sin_url_no_chocan(self, base):
        a, _ = db.cargar_aviso({**self.DATOS, "url": ""}, "postulada")
        b, _ = db.cargar_aviso({**self.DATOS, "url": "", "empresa": "Otra"}, "postulada")
        assert a != b

    @pytest.mark.parametrize("cambio, error", [({"titulo": "  "}, "puesto"),
                                               ({"url": "javascript:alert(1)"}, "link")])
    def test_valida_los_datos(self, base, cambio, error):
        with pytest.raises(ValueError, match=error):
            db.cargar_aviso({**self.DATOS, **cambio}, "postulada")

    def test_un_portal_desconocido_queda_como_otro(self, base):
        job_id, _ = db.cargar_aviso({**self.DATOS, "portal": "<script>"}, "postulada")
        assert db.get_job(job_id)["source"] == "Otro"

    def test_el_formulario_del_panel_la_registra(self, panel):
        client, _, _ = panel
        r = client.post("/avisos/cargar", data={**self.DATOS, "estado": "postulada"})
        assert r.status_code == 302 and "/oferta/" in r.headers["Location"]
        html = client.get("/hoy").get_data(as_text=True)
        assert "1 de 5" in html

    def test_el_formulario_con_error_avisa_sin_fallar(self, panel):
        client, _, _ = panel
        r = client.post("/avisos/cargar", data={**self.DATOS, "titulo": ""})
        assert r.headers["Location"] == "/hoy"  # sin ancla: el error se ve arriba de todo
        assert "puesto" in client.get("/hoy").get_data(as_text=True)

    def test_la_vista_hoy_tiene_el_formulario(self, panel):
        client, _, _ = panel
        html = client.get("/hoy").get_data(as_text=True)
        assert 'action="/avisos/cargar"' in html


class TestEfectividad:
    def test_agrupa_por_portal_y_por_perfil_con_su_tasa(self, base):
        guardar("a", "postulada", fuente="LinkedIn", perfil="desarrollo")
        guardar("b", "entrevista", fuente="LinkedIn", perfil="desarrollo")
        guardar("c", "postulada", fuente="Bumeran", perfil="datos")
        guardar("d", "nueva", fuente="Bumeran", perfil="datos")
        e = db.efectividad()
        assert e["portal"][0] == {"nombre": "LinkedIn", "postuladas": 2, "entrevistas": 1, "rechazadas": 0, "tasa": 50}
        assert {"nombre": "Bumeran", "postuladas": 1, "entrevistas": 0, "rechazadas": 0, "tasa": 0} in e["portal"]
        assert {"nombre": "datos", "postuladas": 1, "entrevistas": 0, "rechazadas": 0, "tasa": 0} in e["perfil"]

    def test_una_descartada_despues_de_postular_cuenta_como_postulacion(self, base):
        fila = guardar("a", "postulada", fuente="LinkedIn")
        db.set_status(fila["id"], "descartada")
        assert db.efectividad()["portal"] == [{"nombre": "LinkedIn", "postuladas": 1, "entrevistas": 0, "rechazadas": 0, "tasa": 0}]

    def test_sin_postulaciones_queda_vacia(self, base):
        guardar("a")
        assert db.efectividad() == {"portal": [], "perfil": []}

    def test_la_vista_hoy_muestra_la_tabla(self, panel):
        client, _, _ = panel
        guardar("a", "entrevista", fuente="Computrabajo")
        html = client.get("/hoy").get_data(as_text=True)
        assert 'id="efectividad"' in html and "Computrabajo" in html


class TestDemo:
    def test_la_demo_trae_fechas_de_postulacion_y_una_manual(self, tmp_path, monkeypatch):
        from radar import demo
        monkeypatch.setattr(demo, "RUTA_BASE", tmp_path / "demo" / "demo.db")
        demo.preparar()
        assert db.progreso_meta(5)["hoy"] >= 1
        assert db.efectividad()["portal"]
        with db.connect() as conn:
            sin_fecha = conn.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('postulada', 'entrevista') "
                                     "AND postulada_at IS NULL").fetchone()[0]
            manuales = conn.execute("SELECT COUNT(*) FROM jobs WHERE extra LIKE '%\"manual\": true%'").fetchone()[0]
        assert (sin_fecha, manuales) == (0, 1)


class TestRespuestasDePreFiltro:
    CFG = {"candidato": {"zona": "Zona Sur", "disponibilidad": "Inmediata", "ingles": "Intermedio (B2)",
                         "experiencia": "Sin experiencia formal"}}

    def test_arma_una_respuesta_por_dato_del_config(self):
        from radar import respuestas
        lista = respuestas.respuestas(self.CFG, pretension_salarial="")
        preguntas = [r["pregunta"] for r in lista]
        assert "¿Cuándo podrías empezar?" in preguntas
        assert next(r for r in lista if "inglés" in r["pregunta"])["respuesta"] == "Intermedio (B2)."

    def test_omite_lo_que_no_esta_en_el_config(self):
        from radar import respuestas
        preguntas = " ".join(r["pregunta"] for r in respuestas.respuestas(self.CFG, pretension_salarial=""))
        assert "jornada" not in preguntas and "formación" not in preguntas

    def test_la_experiencia_aconseja_no_inflarla(self):
        from radar import respuestas
        exp = next(r for r in respuestas.respuestas(self.CFG, "") if "experiencia" in r["pregunta"])
        assert "poné 0" in exp["nota"]

    def test_la_pretension_sale_del_env(self, monkeypatch):
        from radar import respuestas
        monkeypatch.setenv("CANDIDATO_PRETENSION", "$ 123 brutos")
        sal = next(r for r in respuestas.respuestas(self.CFG) if "salarial" in r["pregunta"])
        assert sal["respuesta"] == "$ 123 brutos." and sal["nota"] == ""

    def test_sin_pretension_propone_consultar_la_banda(self, monkeypatch):
        from radar import respuestas
        monkeypatch.delenv("CANDIDATO_PRETENSION", raising=False)
        sal = next(r for r in respuestas.respuestas(self.CFG) if "salarial" in r["pregunta"])
        assert "banda" in sal["respuesta"] and "CANDIDATO_PRETENSION" in sal["nota"]

    def test_el_config_del_repo_no_trae_la_pretension(self):
        import json
        cfg = json.loads(config.CONFIG_PATH.read_text(encoding="utf-8"))
        assert "pretension" not in json.dumps(cfg)

    def test_la_pagina_se_ve_con_botones_para_copiar(self, panel, monkeypatch):
        client, _, _ = panel
        monkeypatch.setenv("CANDIDATO_PRETENSION", "$ 999")
        html = client.get("/respuestas").get_data(as_text=True)
        assert "Respuestas para el pre-filtro" in html and "js-copy" in html and "$ 999" in html
        assert 'href="/respuestas"' in html

    def test_la_demo_no_muestra_tu_pretension(self, panel, monkeypatch):
        from radar import web
        client, _, _ = panel
        monkeypatch.setenv("CANDIDATO_PRETENSION", "$ 999")
        monkeypatch.setitem(web.app.config, "DEMO", True)
        html = client.get("/respuestas").get_data(as_text=True)
        assert "$ 999" not in html and "banda" in html


class TestDemoSinDatosReales:
    def test_el_seguimiento_de_la_demo_firma_la_candidata_ficticia(self, panel, monkeypatch):
        from radar import demo, web
        client, _, _ = panel
        monkeypatch.setenv("CANDIDATO_NOMBRE", "Nombre Real De Prueba")
        monkeypatch.setitem(web.app.config, "DEMO", True)
        fila = guardar("a", "postulada", postulada_hace=9)
        html_hoy = client.get("/hoy").get_data(as_text=True)
        html_oferta = client.get(f"/oferta/{fila['id']}").get_data(as_text=True)
        for html in (html_hoy, html_oferta):
            assert "Nombre Real De Prueba" not in html
            assert demo.CANDIDATA in html

    def test_fuera_de_la_demo_firma_con_tu_nombre(self, panel, monkeypatch):
        client, _, _ = panel
        monkeypatch.setenv("CANDIDATO_NOMBRE", "Nombre Real De Prueba")
        guardar("a", "postulada", postulada_hace=9)
        assert "Nombre Real De Prueba" in client.get("/hoy").get_data(as_text=True)
