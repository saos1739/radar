"""Modo demo: ofertas ficticias, base aparte y panel sin acciones que salgan a internet o muestren datos reales."""

import re
import sqlite3
from datetime import date, timedelta

import pytest

from radar import ai, db, demo, runner, web


@pytest.fixture
def demo_listo(tmp_path, monkeypatch):
    """Prepara la demo en una base temporal; RADAR_DB queda apuntando a una base «real» que no debe tocarse."""
    real = tmp_path / "real.db"
    monkeypatch.setenv("RADAR_DB", str(real))
    monkeypatch.setattr(demo, "RUTA_BASE", tmp_path / "demo" / "demo.db")
    ruta = demo.preparar()
    return real, ruta


@pytest.fixture
def panel_demo(demo_listo, monkeypatch):
    monkeypatch.setitem(web.app.config, "DEMO", True)
    web.app.config["TESTING"] = True
    return web.app.test_client()


def _filas(ruta) -> list:
    conn = sqlite3.connect(ruta)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute("SELECT * FROM jobs").fetchall()
    finally:
        conn.close()


class TestBaseDeDemo:
    def test_no_toca_la_base_real(self, demo_listo):
        real, ruta = demo_listo
        assert not real.exists()
        assert ruta.exists() and ruta != real

    def test_carga_las_ofertas(self, demo_listo):
        _, ruta = demo_listo
        assert len(_filas(ruta)) == len(demo.OFERTAS) >= 20

    def test_se_puede_preparar_dos_veces(self, demo_listo):
        _, ruta = demo_listo
        demo.preparar()
        assert len(_filas(ruta)) == len(demo.OFERTAS)

    def test_cubre_los_estados_perfiles_y_etiquetas(self, demo_listo):
        _, ruta = demo_listo
        filas = _filas(ruta)
        assert {f["status"] for f in filas} == set(db.ESTADOS)
        assert {f["perfil"] for f in filas} == set(db.PERFILES)
        assert {f["etiqueta"] for f in filas if f["etiqueta"]} == {"encaja", "aplicá igual", "revisá el nivel"}
        assert any(f["excluded"] for f in filas)
        assert any(f["ai_json"] for f in filas) and any(f["cover_letter"] for f in filas)
        assert any(f["cv_adaptado"] for f in filas)

    def test_las_fechas_son_recientes(self, demo_listo):
        _, ruta = demo_listo
        limite = (date.today() - timedelta(days=30)).isoformat()
        assert all(f["published_at"] >= limite for f in _filas(ruta))

    def test_alimenta_la_vista_hoy(self, demo_listo):
        assert len(db.para_postular()) >= 3
        assert len(db.sin_novedades(7)) >= 2

    def test_los_ids_son_unicos(self):
        uids = [o["uid"] for o in demo.OFERTAS]
        assert len(uids) == len(set(uids))


class TestDatosFicticios:
    def _texto(self, ruta) -> str:
        return "\n".join(" ".join(str(v) for v in fila) for fila in _filas(ruta))

    def test_los_links_son_de_example_com(self, demo_listo):
        _, ruta = demo_listo
        assert all(f["url"].startswith("https://example.com/") for f in _filas(ruta))

    def test_no_hay_datos_personales(self, demo_listo):
        _, ruta = demo_listo
        texto = self._texto(ruta)
        for real in ("santiago", "rojas", "saos1739", "rojasantiagoa", "gmail"):
            assert real not in texto.lower()
        for mail in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", texto):
            assert mail.endswith("@example.com")
        for telefono in re.findall(r"\+54 ?9 ?\d+ ?[\d -]+", texto):
            assert "5555" in telefono


class TestPanelEnDemo:
    @pytest.mark.parametrize("ruta", ["/", "/hoy", "/oferta/1", "/?estado=filtradas", "/?estado=postulada&perfil=datos"])
    def test_las_vistas_cargan(self, panel_demo, ruta):
        assert panel_demo.get(ruta).status_code == 200

    def test_muestra_el_cartel_y_oculta_la_configuracion(self, panel_demo):
        html = panel_demo.get("/").get_data(as_text=True)
        assert "Modo demo" in html
        assert "Configuración" not in html and "Buscar ahora" not in html

    def test_la_configuracion_redirige_sin_mostrar_el_cv(self, panel_demo):
        r = panel_demo.get("/config")
        assert r.status_code == 302 and r.headers["Location"].endswith("/")
        assert panel_demo.post("/config", data={"accion": "cv", "cv": "x"}).status_code == 302

    def test_buscar_no_lanza_ninguna_busqueda(self, panel_demo, monkeypatch):
        monkeypatch.setattr(runner, "start_background", lambda *a, **k: pytest.fail("no debe buscar en el demo"))
        assert panel_demo.post("/buscar").status_code == 302

    def test_la_ia_y_las_cartas_estan_bloqueadas(self, panel_demo, monkeypatch):
        def prohibido(*a, **k):
            pytest.fail("no debe usar la IA ni las plantillas con tus datos")
        monkeypatch.setattr(ai, "analyze", prohibido)
        monkeypatch.setattr(ai, "write_letter", prohibido)
        monkeypatch.setattr(ai, "template_letter", prohibido)
        monkeypatch.setattr(ai, "tailor_cv", prohibido)
        assert panel_demo.post("/oferta/1/analizar").status_code == 302
        assert panel_demo.post("/oferta/1/carta", data={"modo": "plantilla"}).status_code == 302
        assert panel_demo.post("/oferta/1/cv").status_code == 302

    def test_muestra_el_cv_de_ejemplo_con_datos_ficticios(self, panel_demo, demo_listo, monkeypatch):
        monkeypatch.setattr(web, "load_cv", lambda: pytest.fail("la demo no debe leer tu CV"))
        _, ruta = demo_listo
        job_id = next(f["id"] for f in _filas(ruta) if f["cv_adaptado"])
        assert "Ver e imprimir el CV" in panel_demo.get(f"/oferta/{job_id}").get_data(as_text=True)
        html = panel_demo.get(f"/oferta/{job_id}/cv").get_data(as_text=True)
        assert demo.CANDIDATA in html and "ana.demo@example.com" in html
        assert demo.CV_DEMO["titulo"] in html

    def test_el_cv_de_ejemplo_muestra_programa_cobertura_y_una_foto_ficticia(self, panel_demo, demo_listo, monkeypatch):
        monkeypatch.setattr(web, "load_cv", lambda: pytest.fail("la demo no debe leer tu CV"))
        monkeypatch.setattr(web, "foto_path", lambda: pytest.fail("la demo no debe leer tu foto"))
        _, ruta = demo_listo
        job_id = next(f["id"] for f in _filas(ruta) if f["cv_adaptado"])
        html = panel_demo.get(f"/oferta/{job_id}/cv").get_data(as_text=True)
        assert "Programa de selección:</b> HiringRoom" in html
        assert "Ya están:" in html and "TypeScript" in html and "Next.js" in html
        assert 'id="con-foto"' in html and 'class="foto"' in html
        foto = panel_demo.get("/cv/foto")
        assert foto.mimetype == "image/svg+xml" and b"FOTO FICTICIA" in foto.data
        assert "Palabras clave del aviso" in panel_demo.get(f"/oferta/{job_id}").get_data(as_text=True)

    def test_muestra_la_preparacion_de_entrevista_de_ejemplo(self, panel_demo, demo_listo):
        _, ruta = demo_listo
        job_id = next(f["id"] for f in _filas(ruta) if f["entrevista"])
        html = panel_demo.get(f"/oferta/{job_id}").get_data(as_text=True)
        assert demo.ENTREVISTA_DEMO["preguntas_para_hacer"][0] in html and "Qué averiguar de" in html

    def test_el_speech_de_ejemplo_dura_de_45_a_60_segundos(self):
        assert 110 <= len(demo.ENTREVISTA_DEMO["speech"].split()) <= 150

    def test_cambiar_el_estado_sigue_andando(self, panel_demo, demo_listo):
        _, ruta = demo_listo
        assert panel_demo.post("/oferta/1/estado", data={"estado": "interesa"}).status_code == 302
        assert next(f for f in _filas(ruta) if f["id"] == 1)["status"] == "interesa"

    def test_las_respuestas_son_de_la_candidata_ficticia(self, panel_demo):
        from radar.config import load_candidato
        pagina = panel_demo.get("/respuestas").get_data(as_text=True)
        assert demo.CANDIDATO_DEMO["zona"] in pagina
        assert load_candidato()["candidato"]["formacion"] not in pagina

    def test_fuera_de_la_demo_la_configuracion_sigue_disponible(self, panel):
        cliente, _, _ = panel
        assert cliente.get("/config").status_code == 200


def test_la_demo_muestra_un_aviso_republicado(base):
    from radar.notifiers import formato
    demo.sembrar()
    textos = [formato.republicado(j) for j in db.all_jobs() if formato.republicado(j)]
    assert len(textos) == 1 and textos[0].startswith("Publicado el ")
