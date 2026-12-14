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
