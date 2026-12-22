"""Avisos con solo el fragmento del listado (Talent.com): el filtro no usa el fragmento, el aviso completo se baja
después (también el de las ofertas ya guardadas, con tope por búsqueda) y, si no se consigue, la oferta queda
«descripción incompleta» y no se descarta por lo que falta. Datos ficticios y respuestas HTTP simuladas."""

import json
from datetime import datetime, timedelta

import pytest
from bs4 import BeautifulSoup

from radar import db, runner, scoring
from radar.config import load_config
from radar.sources import talent as modulo
from radar.sources.talent import Talent, modalidad_del_aviso
from tests.fuentes_falsas import oferta

PARCIAL = {scoring.DESC_PARCIAL: True}
INCOMPLETA = {scoring.DESC_INCOMPLETA: True}
FRAGMENTO_SENIOR = "Buscamos perfil senior con 5 años de experiencia en React. Mostrar más"
AVISO_JUNIOR = "Buscamos Desarrollador/a Full Stack Jr. Sin experiencia previa: JavaScript, React y Node.js."


def evaluar(titulo, descripcion, extra=None, lugar="CABA", modalidad="Híbrido"):
    job = {"title": titulo, "description": descripcion, "location": lugar, "modality": modalidad,
           "extra": dict(extra or {})}
    return scoring.evaluate(job, load_config())


def motivos(resultado):
    return [m["t"] for m in resultado["reasons"]]


class TestFiltroConFragmento:
    def test_el_fragmento_no_cuenta_decide_el_titulo_y_la_zona(self):
        assert evaluar("Desarrollador Full Stack Jr", FRAGMENTO_SENIOR)["excluded"]  # sin la marca, lo usaría
        r = evaluar("Desarrollador Full Stack Jr", FRAGMENTO_SENIOR, PARCIAL)
        assert not r["excluded"], r["exclude_reason"]
        assert any(m.startswith("Solo se evaluaron el título y la zona") for m in motivos(r))

    def test_el_titulo_y_la_zona_siguen_descartando(self):
        assert evaluar("Desarrollador Senior", "Mostrar más", PARCIAL)["excluded"]
        r = evaluar("Desarrollador Full Stack Jr", "Mostrar más", PARCIAL, lugar="Madrid, España")
        assert "fuera de Argentina" in r["exclude_reason"]

    def test_el_perfil_tampoco_sale_del_fragmento(self):
        r = evaluar("Analista Jr", "Python, Pandas, SQL y Power BI. Mostrar más", PARCIAL)
        assert r["perfil"] != "datos"


class TestDescripcionIncompleta:
    def test_sin_senal_junior_no_se_descarta_ni_queda_oculta(self):
        texto = "Sumate a nuestro equipo de tecnología."
        assert evaluar("Desarrollador Web", texto)["excluded"]
        r = evaluar("Desarrollador Web", texto, INCOMPLETA)
        assert not r["excluded"] and r["etiqueta"] == "revisá el nivel"
        assert r["score"] >= load_config()["filtros"].get("puntaje_minimo_visible", 35)
        assert any(m.startswith("No se sabe el nivel") for m in motivos(r))

    def test_remoto_del_exterior_sin_aclarar_no_se_descarta(self):
        texto = "Startup en crecimiento busca talento."
        lugar = {"lugar": "Miami, Estados Unidos", "modalidad": "Remoto"}
        assert "sin aclarar" in evaluar("Desarrollador Python Jr", texto, **lugar)["exclude_reason"]
        assert not evaluar("Desarrollador Python Jr", texto, INCOMPLETA, **lugar)["excluded"]

    def test_un_fragmento_en_ingles_no_dice_que_todo_el_aviso_lo_este(self):
        # Sin ubicación en Argentina: un aviso entero en inglés que no dice que acepte Argentina se descarta.
        texto = ("We are looking for a junior developer to join our team and build web applications for our "
                 "clients in the United States. Show more")
        assert "inglés" in evaluar("Desarrollador Jr", texto, lugar="", modalidad="")["exclude_reason"]
        assert not evaluar("Desarrollador Jr", texto, INCOMPLETA, lugar="", modalidad="")["excluded"]

    def test_sin_tecnologias_de_tu_stack_no_se_descarta_por_portfolio(self):
        texto = "Perfil junior. Relevamiento de software interno."
        assert "No menciona tecnologías" in evaluar("Analista de Procesos Jr", texto)["exclude_reason"]
        assert not evaluar("Analista de Procesos Jr", texto, INCOMPLETA)["excluded"]

    def test_lo_que_si_dice_el_texto_sigue_descartando(self):
        r = evaluar("Desarrollador Full Stack Jr", "Requisito excluyente: 5 años de experiencia.", INCOMPLETA)
        assert r["excluded"] and "5+ años" in r["exclude_reason"]

    def test_queda_anotado_en_los_motivos(self):
        r = evaluar("Programador Trainee", "Sumate a nuestro equipo.", INCOMPLETA)
        assert any(m.startswith("Descripción incompleta") for m in motivos(r))


class Respuesta:
    def __init__(self, text="", status=200):
        self.text, self.status_code = text, status


TARJETA = """<div class="JobCard_card__a1">
  <a href="/view?id=abc123"><h2 class="JobCard_title__b2">Desarrollador Full Stack Jr</h2></a>
  <div class="JobCard_company__c3">ACME</div><div class="JobCard_location__d4">Buenos Aires</div>
  <div class="JobCard_snippet__e5">Buscamos perfil senior… Mostrar más</div>
</div>"""
PAGINA = ('<html><body><div class="styles_jobDescriptionContainer__f6"><p>Modalidad: 100% remoto.</p>'
          f'<p>{AVISO_JUNIOR}</p><script>no()</script></div></body></html>')


@pytest.fixture
def talent(monkeypatch):
    """Una fuente Talent con `http_get` simulado: la respuesta se elige en cada test."""
    estado = {"respuesta": Respuesta(PAGINA)}

    def falso_get(url, **kwargs):
        if isinstance(estado["respuesta"], Exception):
            raise estado["respuesta"]
        return estado["respuesta"]

    monkeypatch.setattr(modulo, "http_get", falso_get)
    fuente = Talent(load_config(), lambda *_: None)
    tarjeta = BeautifulSoup(TARJETA, "html.parser").select_one("[class*='JobCard_card__']")
    return fuente, fuente._parse_card(tarjeta), estado


class TestTalent:
    def test_la_tarjeta_trae_el_fragmento_marcado_como_parcial(self, talent):
        _, job, _ = talent
        assert job["description"].endswith("Mostrar más")
        assert job["extra"] == PARCIAL

    def test_con_el_aviso_completo_se_borra_la_marca(self, talent):
        fuente, job, _ = talent
        job = fuente.fetch_detail(job)
        assert AVISO_JUNIOR in job["description"] and "no()" not in job["description"]
        assert job["extra"] == {}
        assert job["modality"] == "Remoto"

    @pytest.mark.parametrize("respuesta", [
        Respuesta("Not found", 404),
        Respuesta("<html><body><p>Esta oferta ya no está disponible</p></body></html>"),
        ConnectionError("sin conexión"),
    ], ids=["vencido", "sin descripcion", "error de red"])
    def test_si_no_se_consigue_queda_el_fragmento_marcado_incompleto(self, talent, respuesta):
        fuente, job, estado = talent
        estado["respuesta"] = respuesta
        job = fuente.fetch_detail(job)
        assert job["description"].endswith("Mostrar más")
        assert job["extra"] == INCOMPLETA


class TestModalidad:
    @pytest.mark.parametrize("texto, modalidad", [
        ("Trabajo 100% remoto desde tu casa.", "Remoto"),
        ("Brindar soporte remoto a usuarios. Modalidad presencial en Lanús.", "Presencial"),
        ("Soporte técnico remoto y acceso remoto a servidores. Modalidad híbrido en CABA.", "Híbrido"),
        ("Tareas: soporte remoto, escritorio remoto y control remoto de equipos.", ""),
    ])
    def test_soporte_remoto_no_es_la_modalidad(self, texto, modalidad):
        assert modalidad_del_aviso(texto) == modalidad

    def test_solo_mira_el_comienzo_del_aviso(self):
        assert modalidad_del_aviso("x" * 400 + " remoto") == ""


# ---------- runner ----------

def oferta_parcial(uid, titulo="Desarrollador Full Stack Jr", fragmento=FRAGMENTO_SENIOR):
    return oferta(uid, titulo) | {"description": fragmento, "extra": dict(PARCIAL)}


def fuente_con_fragmentos(ofertas, avisos):
    """Fuente falsa con fragmentos en el listado. `avisos` es {uid: texto completo}; sin el uid, el aviso venció."""

    class Fragmentos:
        name, label, needs_detail = "fragmentos", "Fragmentos", True
        pedidos = []

        def __init__(self, cfg, log):
            pass

        def search(self):
            for o in ofertas:
                yield {**o, "extra": dict(o["extra"])}

        def fetch_detail(self, job):
            Fragmentos.pedidos.append(job["uid"])
            extra = {k: v for k, v in job["extra"].items() if k not in (scoring.DESC_PARCIAL, scoring.DESC_INCOMPLETA)}
            if job["uid"] in avisos:
                job["description"] = avisos[job["uid"]]
            else:
                extra[scoring.DESC_INCOMPLETA] = True
            job["extra"] = extra
            return job

    return Fragmentos


@pytest.fixture
def entorno(base, monkeypatch):
    monkeypatch.setattr(runner.ai, "available", lambda: False)
    monkeypatch.setattr(runner, "pause", lambda cfg: None)
    monkeypatch.setattr(runner, "log", lambda *_: None)
    registro = {}
    monkeypatch.setattr(runner, "ALL_SOURCES", registro)
    return registro


def fila(uid):
    f = db.get_by_uid(uid)
    return f, json.loads(f["extra"] or "{}")


def guardar_vieja(job, dias=0):
    """Una oferta guardada por el código de antes: evaluada con el fragmento (sin la marca), marcada después."""
    sin_marca = {**job, "extra": {}}
    job_id = db.insert_job(job, scoring.evaluate(sin_marca, load_config()))
    if dias:
        with db.connect() as conn:
            hace = (datetime.now() - timedelta(days=dias)).isoformat(timespec="seconds")
            conn.execute("UPDATE jobs SET found_at = ? WHERE id = ?", (hace, job_id))
    return job_id


class TestRunnerOfertasNuevas:
    def test_la_evaluacion_previa_no_usa_el_fragmento(self, entorno):
        clase = entorno["f"] = fuente_con_fragmentos([oferta_parcial("1")], {"1": AVISO_JUNIOR})
        runner.run_search("prueba", fuentes=["f"])
        assert clase.pedidos == ["1"]
        guardada, extra = fila("1")
        assert not guardada["excluded"] and guardada["description"] == AVISO_JUNIOR and extra == {}

    def test_si_el_titulo_no_pasa_no_se_pide_el_aviso(self, entorno):
        clase = entorno["f"] = fuente_con_fragmentos([oferta_parcial("1", "Desarrollador Senior")], {})
        runner.run_search("prueba", fuentes=["f"])
        assert clase.pedidos == []
        guardada, extra = fila("1")
        assert guardada["excluded"] and extra == PARCIAL

    def test_si_no_se_consigue_queda_incompleta_y_visible(self, entorno):
        listado = [oferta_parcial("1", fragmento="Sumate a nuestro equipo de desarrollo. Mostrar más")]
        entorno["f"] = fuente_con_fragmentos(listado, {})
        runner.run_search("prueba", fuentes=["f"])
        guardada, extra = fila("1")
        assert extra == INCOMPLETA and not guardada["excluded"]


class TestRunnerCompletaLasGuardadas:
    def test_completa_una_descartada_por_el_fragmento_si_el_titulo_pasa(self, entorno):
        job = oferta_parcial("1")
        guardar_vieja(job)
        assert fila("1")[0]["excluded"]  # el código de antes la descartó por el fragmento
        clase = entorno["f"] = fuente_con_fragmentos([job], {"1": AVISO_JUNIOR})
        runner.run_search("prueba", fuentes=["f"])
        assert clase.pedidos == ["1"]
        guardada, extra = fila("1")
        assert not guardada["excluded"] and guardada["description"] == AVISO_JUNIOR and extra == {}

    def test_no_pide_el_aviso_si_el_titulo_no_pasa(self, entorno):
        job = oferta_parcial("1", "Desarrollador Senior")
        guardar_vieja(job)
        clase = entorno["f"] = fuente_con_fragmentos([job], {"1": AVISO_JUNIOR})
        runner.run_search("prueba", fuentes=["f"])
        assert clase.pedidos == []

    def test_completa_hasta_el_tope_por_busqueda(self, entorno):
        ofertas = [oferta_parcial(f"t{i}") for i in range(runner.MAX_COMPLETAR + 5)]
        for job in ofertas:
            guardar_vieja(job)
        clase = entorno["f"] = fuente_con_fragmentos(ofertas, {o["uid"]: AVISO_JUNIOR for o in ofertas})
        runner.run_search("prueba", fuentes=["f"])
        assert len(clase.pedidos) == runner.MAX_COMPLETAR == 40
        runner.run_search("prueba", fuentes=["f"])  # la búsqueda siguiente sigue con las que faltaban
        assert len(clase.pedidos) == runner.MAX_COMPLETAR + 5

    def test_la_que_no_se_consigue_queda_incompleta_y_no_se_vuelve_a_pedir(self, entorno):
        job = oferta_parcial("1")
        guardar_vieja(job)
        clase = entorno["f"] = fuente_con_fragmentos([job], {})
        runner.run_search("prueba", fuentes=["f"])
        runner.run_search("prueba", fuentes=["f"])
        assert clase.pedidos == ["1"]
        assert fila("1")[1] == INCOMPLETA

    def test_si_pasa_a_visible_y_es_vieja_no_llena_el_resumen(self, entorno):
        job = oferta_parcial("1")
        guardar_vieja(job, dias=30)
        entorno["f"] = fuente_con_fragmentos([job], {"1": AVISO_JUNIOR})
        runner.run_search("prueba", fuentes=["f"])
        guardada, _ = fila("1")
        assert not guardada["excluded"] and guardada["notified_at"] is not None


class TestMigracion:
    def guardar(self, uid, fuente, descripcion):
        job = oferta(uid) | {"source": fuente, "description": descripcion}
        return db.insert_job(job, scoring.evaluate(job, load_config()))

    def test_marca_las_de_talent_que_tienen_solo_el_fragmento(self, base):
        vieja = self.guardar("t1", "Talent.com", "Buscamos perfil junior con React… Mostrar más")
        completa = self.guardar("t2", "Talent.com", AVISO_JUNIOR)
        otra = self.guardar("c1", "Computrabajo", "Texto que termina en Mostrar más")
        with db.connect() as conn:
            conn.execute("DELETE FROM meta WHERE key = 'migracion_talent_parcial'")
        db.init_db()
        extras = {i: json.loads(db.get_job(i)["extra"]) for i in (vieja, completa, otra)}
        assert extras == {vieja: PARCIAL, completa: {}, otra: {}}

    def test_corre_una_sola_vez(self, base):
        db.init_db()  # la base nueva ya quedó migrada
        vieja = self.guardar("t1", "Talent.com", "Fragmento. Mostrar más")
        db.init_db()
        assert json.loads(db.get_job(vieja)["extra"]) == {}


class TestPanel:
    @pytest.mark.parametrize("extra, texto", [
        (INCOMPLETA, "Descripción incompleta: no se pudo bajar el aviso completo"),
        (PARCIAL, "Por ahora solo se ve el fragmento del listado"),
    ])
    def test_la_oferta_avisa_que_falta_el_aviso_completo(self, panel, extra, texto):
        cliente, _, _ = panel
        job = oferta("1") | {"description": "Sumate a nuestro equipo de desarrollo. Mostrar más", "extra": extra}
        job_id = db.insert_job(job, scoring.evaluate(job, load_config()))
        assert texto in cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
