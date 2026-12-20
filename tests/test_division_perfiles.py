"""La división Desarrollo / Datos: el perfil se guarda con cada oferta y el panel permite filtrar por él."""

import html
import re
import sqlite3
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlparse

from radar import db, scoring
from radar.config import load_config
from tests.helpers import oferta

PUNTAJE = {"score": 80, "reasons": [], "excluded": False, "exclude_reason": None, "etiqueta": "encaja"}
DEV = "Desarrollador Full Stack Jr"
DATOS = "Analista de Datos Jr"


def guardar(uid, titulo=DEV, perfil=None, estado=None, publicada=None, puntaje=None):
    """Guarda una oferta; sin `perfil` en el puntaje, la base lo detecta con el título."""
    score = {**PUNTAJE, **(puntaje or {})}
    if perfil:
        score["perfil"] = perfil
    job_id = db.insert_job({**oferta(uid, titulo=titulo), "published_at": publicada}, score)
    if estado:
        db.set_status(job_id, estado)
    return job_id


def titulos(filas):
    return sorted(f["title"] for f in filas)


class TestPerfilGuardado:
    def test_el_puntaje_por_reglas_trae_el_perfil(self):
        cfg = load_config()
        assert scoring.evaluate(oferta("a", "Python, Pandas y SQL.", DATOS), cfg)["perfil"] == "datos"
        assert scoring.evaluate(oferta("b", "React y Node.js.", DEV), cfg)["perfil"] == "desarrollo"

    def test_la_oferta_se_guarda_con_el_perfil_del_puntaje(self, base):
        assert db.get_job(guardar("a", DEV, perfil="datos"))["perfil"] == "datos"

    def test_si_el_puntaje_no_trae_perfil_se_detecta_por_el_titulo(self, base):
        assert db.get_job(guardar("a", DATOS))["perfil"] == "datos"
        assert db.get_job(guardar("b", DEV))["perfil"] == "desarrollo"

    def test_recalcular_actualiza_el_perfil_pero_un_puntaje_sin_perfil_no_lo_borra(self, base):
        job_id = guardar("a", DEV)
        db.update_rule_score(job_id, {**PUNTAJE, "perfil": "datos"})
        assert db.get_job(job_id)["perfil"] == "datos"
        db.update_rule_score(job_id, PUNTAJE)
        assert db.get_job(job_id)["perfil"] == "datos"


class TestMigracion:
    def test_una_base_vieja_gana_la_columna_y_clasifica_lo_ya_guardado(self, tmp_path, monkeypatch):
        ruta = tmp_path / "vieja.db"
        monkeypatch.setenv("RADAR_DB", str(ruta))
        vieja = db.SCHEMA.replace("    perfil          TEXT,\n", "")
        assert vieja != db.SCHEMA  # el esquema viejo es el actual sin la columna
        ts = "2026-12-01T10:00:00"
        with sqlite3.connect(ruta) as con:
            con.executescript(vieja)
            for uid, titulo in (("d", DATOS), ("x", DEV)):
                con.execute("INSERT INTO jobs (uid, source, title, found_at, last_seen_at) VALUES (?,?,?,?,?)",
                            (uid, "Prueba", titulo, ts, ts))

        db.init_db()

        with db.connect() as con:
            assert {r["uid"]: r["perfil"] for r in con.execute("SELECT uid, perfil FROM jobs")} == {
                "d": "datos", "x": "desarrollo"}

    def test_migrar_dos_veces_no_pisa_lo_que_ya_estaba_clasificado(self, base):
        job_id = guardar("a", DEV, perfil="datos")
        db.init_db()
        assert db.get_job(job_id)["perfil"] == "datos"


class TestFiltrosDeLaBase:
    def test_listar_por_perfil(self, base):
        guardar("a", DEV)
        guardar("b", DATOS)
        assert titulos(db.list_jobs(status="nueva", perfil="datos")) == [DATOS]
        assert titulos(db.list_jobs(status="nueva", perfil="desarrollo")) == [DEV]
        assert titulos(db.list_jobs(status="nueva")) == [DATOS, DEV]

    def test_un_perfil_desconocido_no_filtra(self, base):
        guardar("a", DEV)
        guardar("b", DATOS)
        assert len(db.list_jobs(status="nueva", perfil="otro")) == 2

    def test_las_filtradas_tambien_se_separan_por_perfil(self, base):
        guardar("a", DEV, puntaje={"excluded": True})
        guardar("b", DATOS, puntaje={"excluded": True})
        assert titulos(db.list_jobs(show_excluded=True, perfil="datos")) == [DATOS]

    def test_los_conteos_siguen_al_perfil_menos_el_total_guardado(self, base):
        guardar("a", DEV)
        guardar("b", DATOS)
        guardar("c", DATOS, puntaje={"excluded": True})
        c = db.counts(0, "datos")
        assert (c["nueva"], c["_excluidas"], c["_total"]) == (1, 1, 3)
        assert db.counts(0)["nueva"] == 2

    def test_por_perfil_cuenta_la_vista_actual(self, base):
        guardar("a", DEV)
        guardar("b", DEV)
        guardar("c", DATOS)
        guardar("d", DATOS, estado="postulada")
        guardar("e", DATOS, puntaje={"excluded": True})
        assert db.por_perfil("nueva", 0) == {"desarrollo": 2, "datos": 1, "funcional": 0, "soporte": 0}
        assert db.por_perfil("postulada", 0) == {"desarrollo": 0, "datos": 1, "funcional": 0, "soporte": 0}
        assert db.por_perfil("filtradas", 0) == {"desarrollo": 0, "datos": 1, "funcional": 0, "soporte": 0}

    def test_para_postular_y_seguimiento_se_separan_por_perfil(self, base):
        hoy = date.today().isoformat()
        guardar("a", DEV, publicada=hoy)
        guardar("b", DATOS, publicada=hoy)
        assert titulos(db.para_postular(perfil="datos")) == [DATOS]
        assert len(db.para_postular()) == 2

        viejo = (datetime.now() - timedelta(days=9)).isoformat(timespec="seconds")
        for uid, titulo in (("c", DEV), ("d", DATOS)):
            guardar(uid, titulo, estado="postulada")
        with sqlite3.connect(base) as con:
            con.execute("UPDATE jobs SET status_at = ? WHERE status = 'postulada'", (viejo,))
        assert titulos(db.sin_novedades(7, perfil="desarrollo")) == [DEV]
        assert len(db.sin_novedades(7)) == 2


def enlaces(pagina):
    """Los href internos de la página como (ruta, parámetros)."""
    out = []
    for href in re.findall(r'href="(/[^"]*)"', pagina):
        partes = urlparse(html.unescape(href))
        out.append((partes.path, parse_qs(partes.query)))
    return out


class TestPanel:
    def test_ofertas_filtra_por_perfil_y_ignora_valores_raros(self, panel):
        client, _, _ = panel
        guardar("a", DEV)
        guardar("b", DATOS)
        todas = client.get("/").get_data(as_text=True)
        assert DEV in todas and DATOS in todas
        solo_datos = client.get("/?perfil=datos").get_data(as_text=True)
        assert DATOS in solo_datos and DEV not in solo_datos
        solo_dev = client.get("/?perfil=desarrollo").get_data(as_text=True)
        assert DEV in solo_dev and DATOS not in solo_dev
        raro = client.get("/?perfil=cualquiera").get_data(as_text=True)
        assert DEV in raro and DATOS in raro

    def test_el_selector_muestra_cuantas_ofertas_hay_de_cada_perfil(self, panel):
        client, _, _ = panel
        guardar("a", DEV)
        guardar("b", DEV)
        guardar("c", DATOS)
        pagina = client.get("/").get_data(as_text=True)
        assert re.search(r"Todas\s*<span class=\"count\">3</span>", pagina)
        assert re.search(r"Desarrollo\s*<span class=\"count\">2</span>", pagina)
        assert re.search(r"Datos\s*<span class=\"count\">1</span>", pagina)

    def test_cambiar_de_perfil_conserva_los_demas_filtros(self, panel):
        client, _, _ = panel
        pagina = client.get("/?estado=interesa&fuente=Prueba&min=40&orden=fecha&q=react").get_data(as_text=True)
        a_datos = [p for ruta, p in enlaces(pagina) if ruta == "/" and p.get("perfil") == ["datos"]]
        assert a_datos, "no hay link al perfil Datos"
        assert a_datos[0]["estado"] == ["interesa"] and a_datos[0]["fuente"] == ["Prueba"]
        assert a_datos[0]["min"] == ["40"] and a_datos[0]["orden"] == ["fecha"] and a_datos[0]["q"] == ["react"]

    def test_las_pestanas_y_el_formulario_conservan_el_perfil(self, panel):
        client, _, _ = panel
        pagina = client.get("/?perfil=datos").get_data(as_text=True)
        bloque = pagina.split('<div class="tabs">', 1)[1].split("</div>", 1)[0]  # sólo las pestañas de estado
        pestanas = [p for _, p in enlaces(bloque)]
        assert len(pestanas) == 6  # cinco estados y «filtradas automáticamente»
        assert all(p.get("perfil") == ["datos"] for p in pestanas)
        assert '<input type="hidden" name="perfil" value="datos">' in pagina

    def test_cada_oferta_dice_su_perfil_solo_cuando_se_ven_todas(self, panel):
        client, _, _ = panel
        guardar("b", DATOS)
        assert '<span class="chip">Datos</span>' in client.get("/").get_data(as_text=True)
        assert '<span class="chip">Datos</span>' not in client.get("/?perfil=datos").get_data(as_text=True)

    def test_la_pagina_hoy_filtra_por_perfil(self, panel):
        client, _, _ = panel
        hoy = date.today().isoformat()
        guardar("a", DEV, publicada=hoy)
        guardar("b", DATOS, publicada=hoy)
        pagina = client.get("/hoy?perfil=datos").get_data(as_text=True)
        assert DATOS in pagina and DEV not in pagina
        assert "perfil=datos" in pagina  # los links a cada oferta vuelven a la misma vista
        assert re.search(r"Datos\s*<span class=\"count\">1</span>", pagina)
        assert DEV in client.get("/hoy").get_data(as_text=True)

    def test_el_selector_de_hoy_no_inventa_un_total(self, panel):
        client, _, _ = panel
        pagina = client.get("/hoy").get_data(as_text=True)
        assert not re.search(r"Todas\s*<span", pagina)
