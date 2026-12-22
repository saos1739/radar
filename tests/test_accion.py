"""Lo que convierte un aviso en una postulación: antigüedad, mensaje al recruiter, link para encontrarlo y la vista «Hoy»."""

import json
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from radar import ai, config, db, web
from radar.config import load_config
from radar.notifiers import email as canal_email
from radar.notifiers import formato
from tests.helpers import oferta

PUNTAJE = {"score": 80, "reasons": [{"p": 20, "t": "Coincide con tu stack principal: React, Node.js"},
                                    {"p": 25, "t": "Junior / Trainee / Pasante en el título"}],
           "excluded": False, "exclude_reason": None, "etiqueta": "encaja"}


def hace(dias: int) -> str:
    return (date.today() - timedelta(days=dias)).isoformat()


def guardar(uid, empresa="ACME", publicada=None, puntaje=None, estado=None, status_hace=None, ia=None, titulo=None):
    """Inserta una oferta con los datos que importan para cada test y devuelve su fila."""
    job = {**oferta(uid), "company": empresa, "published_at": publicada}
    if titulo:
        job["title"] = titulo
    job_id = db.insert_job(job, {**PUNTAJE, **(puntaje or {})})
    if estado:
        db.set_status(job_id, estado)
    with sqlite3.connect(config.db_path()) as conn:
        if status_hace is not None:
            conn.execute("UPDATE jobs SET status_at = ? WHERE id = ?",
                         ((datetime.now() - timedelta(days=status_hace)).isoformat(timespec="seconds"), job_id))
        if ia is not None:
            conn.execute("UPDATE jobs SET ai_json = ? WHERE id = ?", (json.dumps(ia), job_id))
    return db.get_job(job_id)


class TestAntiguedad:
    @pytest.mark.parametrize("dias, texto", [(0, "publicada hoy"), (1, "publicada ayer"), (5, "publicada hace 5 días")])
    def test_dice_hace_cuanto_se_publico(self, base, dias, texto):
        assert formato.antiguedad(guardar("a", publicada=hace(dias))) == texto

    def test_sin_fecha_del_portal_no_inventa_antiguedad(self, base):
        assert formato.antiguedad(guardar("a")) == ""

    def test_solo_hoy_y_ayer_son_recientes(self, base):
        assert formato.es_reciente(guardar("a", publicada=hace(1)))
        assert not formato.es_reciente(guardar("b", publicada=hace(2)))
        assert not formato.es_reciente(guardar("c"))


class TestMotivosYAntiguedad:
    def test_los_motivos_de_antiguedad_no_se_repiten_en_el_aviso(self, base):
        reasons = [{"p": 8, "t": "Publicada hoy o ayer: postularte temprano mejora tus chances"},
                   {"p": -10, "t": "Publicada hace 40 días: puede estar cubierta o abierta sin urgencia"},
                   {"p": 20, "t": "Coincide con tu stack principal: React"}]
        fila = guardar("a", puntaje={"reasons": reasons})
        assert formato.motivos(fila) == ["Coincide con tu stack principal: React"]


class TestBuscarRecruiter:
    def test_arma_la_busqueda_de_linkedin_con_el_nombre_de_la_empresa(self, base):
        url = formato.url_buscar_recruiter(guardar("a", empresa="Banco Galicia & Cía"))
        assert url.startswith("https://www.linkedin.com/search/results/people/?keywords=")
        assert "recruiter%20Banco%20Galicia%20%26%20C" in url

    @pytest.mark.parametrize("empresa", ["Confidencial", "Importante empresa del sector", "Empresa líder en retail", "", None])
    def test_si_la_empresa_es_anonima_no_hay_link(self, base, empresa):
        assert formato.url_buscar_recruiter(guardar("a", empresa=empresa)) == ""


class TestMensajeAlRecruiter:
    def test_con_analisis_de_ia_usa_su_mensaje(self, base):
        fila = guardar("a", ia={"mensaje_recruiter": " Hola Ana, me postulé a Dev Jr. "})
        assert formato.mensaje_recruiter(fila) == "Hola Ana, me postulé a Dev Jr."

    def test_sin_ia_usa_la_plantilla_con_el_stack_en_comun(self, base):
        msg = formato.mensaje_recruiter(guardar("a", empresa="ACME"))
        assert "Desarrollador Full Stack Jr" in msg and "ACME" in msg
        assert "React" in msg and "Node.js" in msg
        assert len(msg) <= 300

    def test_con_ia_sin_mensaje_cae_a_la_plantilla(self, base):
        assert "Me postulé a" in formato.mensaje_recruiter(guardar("a", ia={"consejo": "x"}))

    def test_la_plantilla_no_nombra_empresas_confidenciales(self, base):
        assert " en Confidencial" not in formato.mensaje_recruiter(guardar("a", empresa="Confidencial"))

    def test_analizar_pide_y_recorta_el_mensaje_a_300_caracteres(self, monkeypatch):
        monkeypatch.setattr(ai, "_generate", lambda prompt, temperature=0.4: {"puntaje": 70, "mensaje_recruiter": "x" * 400})
        job = {"title": "Dev", "company": "ACME", "location": "", "modality": "", "source": "P", "description": "d"}
        assert len(ai.analyze(job)["mensaje_recruiter"]) == 300

    def test_el_prompt_de_analisis_pide_el_mensaje_sin_inventar(self, monkeypatch):
        enviados = []
        monkeypatch.setattr(ai, "_generate", lambda prompt, temperature=0.4: enviados.append(prompt) or {"puntaje": 1})
        ai.analyze({"title": "Dev", "company": "ACME", "location": "", "modality": "", "source": "P", "description": "d"})
        assert '"mensaje_recruiter"' in enviados[0] and "280 caracteres" in enviados[0]
        assert "sin inventar nada" in enviados[0]


class TestConsejoYFaltantes:
    def test_el_consejo_de_la_ia_gana_sobre_el_generico(self, base):
        assert formato.consejo(guardar("a", ia={"consejo": "Destacá Django."})) == "Destacá Django."

    def test_sin_ia_el_consejo_nombra_el_stack_en_comun(self, base):
        assert formato.consejo(guardar("a")) == "Destacá tus proyectos con React, Node.js."

    def test_faltantes_vienen_de_la_ia_y_se_limitan(self, base):
        fila = guardar("a", ia={"requisitos_faltantes": ["Docker", "Kubernetes", "Java", "Go"]})
        assert formato.faltantes(fila) == ["Docker", "Kubernetes", "Java"]
        assert formato.faltantes(guardar("b")) == []

    def test_un_ai_json_roto_no_rompe_el_aviso(self, base):
        fila = guardar("a")
        with sqlite3.connect(base) as conn:
            conn.execute("UPDATE jobs SET ai_json = 'no es json' WHERE id = ?", (fila["id"],))
        roto = db.get_job(fila["id"])
        assert formato.analisis_ia(roto) == {}
        assert formato.consejo(roto)


class TestMailConKit:
    def test_cada_oferta_trae_mensaje_listo_link_al_recruiter_y_antiguedad(self, base):
        fila = guardar("a", empresa="ACME", publicada=hace(0), ia={"resumen": "Backend en Node.", "consejo": "Mostrá tu API.",
                                                                  "requisitos_faltantes": ["Docker"]})
        html, texto = canal_email._job_html(fila), canal_email._job_text(fila)
        for contenido in (html, texto):
            assert "publicada hoy" in contenido
            assert "Mostrá tu API." in contenido
            assert "Docker" in contenido
            assert "Mensaje para el recruiter" in contenido
            assert "linkedin.com/search/results/people" in contenido
        assert "Backend en Node." in html

    def test_sin_empresa_conocida_no_ofrece_buscar_recruiter_pero_si_el_mensaje(self, base):
        fila = guardar("a", empresa="Confidencial")
        html = canal_email._job_html(fila)
        assert "linkedin.com/search" not in html
        assert "Mensaje para el recruiter" in html

    def test_escapa_el_html_de_los_datos_del_aviso(self, base):
        fila = guardar("a", empresa="<b>Mala</b> & Cía", ia={"consejo": "<script>alert(1)</script>"})
        html = canal_email._job_html(fila)
        assert "<script>" not in html and "<b>Mala</b>" not in html

    def test_la_etiqueta_revisa_el_nivel_sale_en_color_de_advertencia(self, base):
        fila = guardar("a", puntaje={"etiqueta": "revisá el nivel"})
        assert "background:#fef3c7" in canal_email._etiqueta_html(fila)


class TestVistaHoy:
    def test_para_postular_trae_frescas_con_buen_puntaje_y_primero_las_que_interesan(self, base):
        guardar("vieja", publicada=hace(30))
        guardar("floja", publicada=hace(0), puntaje={"score": 40})
        guardar("hecha", publicada=hace(0), estado="postulada")
        guardar("excluida", publicada=hace(0), puntaje={"excluded": True})
        guardar("buena", publicada=hace(1), puntaje={"score": 90}, titulo="Buena")
        guardar("interesa", publicada=hace(2), puntaje={"score": 65}, estado="interesa", titulo="Interesa")
        titulos = [j["title"] for j in db.para_postular()]
        assert titulos == ["Interesa", "Buena"]

    def test_soporte_va_despues_de_los_otros_perfiles_aunque_tenga_mejor_puntaje(self, base):
        guardar("s1", puntaje={"score": 95, "perfil": "soporte"}, titulo="Soporte")
        guardar("s2", puntaje={"score": 70, "perfil": "soporte"}, estado="interesa", titulo="Soporte que me interesa")
        guardar("f", puntaje={"score": 62, "perfil": "funcional"}, titulo="Funcional")
        guardar("d", puntaje={"score": 64, "perfil": "datos"}, titulo="Datos")
        guardar("w", puntaje={"score": 61, "perfil": "desarrollo"}, estado="interesa", titulo="Desarrollo que me interesa")
        assert [j["title"] for j in db.para_postular()] == [
            "Desarrollo que me interesa", "Datos", "Funcional", "Soporte que me interesa", "Soporte"]

    def test_soporte_no_le_saca_lugar_a_los_otros_perfiles(self, base):
        for i in range(3):
            guardar(f"s{i}", puntaje={"score": 95, "perfil": "soporte"}, empresa=f"Empresa {i}")
        guardar("d", puntaje={"score": 61, "perfil": "desarrollo"}, titulo="Desarrollo")
        lista = db.para_postular(limit=2)
        assert lista[0]["title"] == "Desarrollo" and len(lista) == 2

    def test_una_vieja_no_va_en_hoy_aunque_tenga_buen_puntaje_y_no_se_borra(self, base):
        guardar("vieja", publicada=hace(22), puntaje={"score": 100}, titulo="Vieja")
        guardar("justa", publicada=hace(21), titulo="Justa")
        assert [j["title"] for j in db.para_postular(dias=21)] == ["Justa"]
        assert db.get_by_uid("vieja")["status"] == "nueva"

    def test_el_limite_de_dias_sale_de_la_configuracion(self):
        assert db.dias_para_postular({"objetivo": {"dias_maximos": 10}}) == 10
        for cfg in ({}, {"objetivo": {"dias_maximos": "muchos"}}, {"objetivo": {"dias_maximos": 0}}):
            assert db.dias_para_postular(cfg) == db.DIAS_PARA_POSTULAR == 21

    def test_el_panel_usa_ese_limite_y_lo_dice(self, panel, monkeypatch):
        cliente, *_ = panel
        monkeypatch.setattr(web, "load_config", lambda: {**load_config(), "objetivo": {"dias_maximos": 10}})
        guardar("vieja", publicada=hace(11), titulo="Aviso de hace once")
        guardar("nueva", publicada=hace(9), titulo="Aviso de hace nueve")
        pagina = cliente.get("/hoy").get_data(as_text=True)
        assert "Aviso de hace nueve" in pagina and "Aviso de hace once" not in pagina
        assert "últimos 10 días" in pagina

    def test_sin_fecha_del_portal_usa_la_de_hallazgo(self, base):
        guardar("sin-fecha")
        assert len(db.para_postular()) == 1

    def test_seguimiento_solo_postuladas_con_una_semana_o_mas_sin_cambios(self, base):
        guardar("reciente", estado="postulada", status_hace=2)
        guardar("vencida", estado="postulada", status_hace=8, titulo="Vencida")
        guardar("entrevista", estado="entrevista", status_hace=20)
        assert [j["title"] for j in db.sin_novedades(7)] == ["Vencida"]

    def test_embudo_cuenta_postulaciones_y_tasa_de_entrevista(self, base):
        for i in range(3):
            guardar(f"p{i}", estado="postulada")
        guardar("e", estado="entrevista")
        e = db.embudo()
        assert (e["postuladas"], e["entrevistas"], e["tasa"]) == (4, 1, 25)

    def test_embudo_sin_postulaciones_no_divide_por_cero(self, base):
        assert db.embudo()["tasa"] is None

    def test_la_pagina_hoy_se_ve_y_lista_cada_seccion(self, panel):
        client, _, _ = panel
        guardar("fresca", publicada=hace(0), titulo="Dev fresca", empresa="ACME")
        guardar("vencida", estado="postulada", status_hace=9, titulo="Dev vencida", empresa="Globex")
        html = client.get("/hoy").get_data(as_text=True)
        assert "Qué hacer hoy" in html
        assert "Dev fresca" in html and "Dev vencida" in html
        assert "publicada hoy" in html
        assert "Buscar recruiters de Globex" in html

    def test_la_pagina_hoy_vacia_no_falla(self, panel):
        client, _, _ = panel
        r = client.get("/hoy")
        assert r.status_code == 200
        assert "No hay ofertas frescas" in r.get_data(as_text=True)

    def test_el_menu_tiene_el_link_a_hoy(self, panel):
        client, _, _ = panel
        assert 'href="/hoy"' in client.get("/").get_data(as_text=True)

    def test_el_detalle_de_la_oferta_ofrece_buscar_al_recruiter(self, panel):
        client, _, _ = panel
        fila = guardar("a", empresa="Globex")
        html = client.get(f"/oferta/{fila['id']}").get_data(as_text=True)
        assert "Buscar recruiters de Globex" in html
