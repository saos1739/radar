"""Las ofertas de datos / BI se presentan con el perfil de Analista de Datos, no con el de desarrollador."""

import pytest

from radar import ai, db, scoring
from radar.config import load_config
from radar.notifiers import formato
from tests.helpers import guardar

DATOS = {"title": "Analista de Datos Jr", "company": "ACME", "location": "CABA", "modality": "Híbrido",
         "source": "Prueba", "description": "Trabajarás con Python, Pandas y SQL."}
DESARROLLO = {**DATOS, "title": "Desarrollador Full Stack Jr", "description": "React y Node.js."}


def perfil(titulo, descripcion=""):
    return scoring.perfil_de_oferta(titulo, descripcion, load_config())


class TestDetectarPerfil:
    @pytest.mark.parametrize("titulo", ["Analista de Datos Jr", "Data Analyst", "BI Analyst Trainee", "Analista BI"])
    def test_un_titulo_de_datos_es_de_datos(self, titulo):
        assert perfil(titulo) == "datos"

    @pytest.mark.parametrize("titulo", ["Desarrollador Full Stack Jr", "Frontend Developer", "Cloud Engineer", "DevOps Jr"])
    def test_un_titulo_de_otro_puesto_objetivo_es_de_desarrollo(self, titulo):
        assert perfil(titulo, "Python, Pandas y ETL.") == "desarrollo"

    def test_un_titulo_con_datos_y_desarrollo_cuenta_como_desarrollo(self):
        assert perfil("Data Analyst / Python Developer") == "desarrollo"

    def test_sin_pistas_en_el_titulo_decide_el_stack_del_aviso(self):
        assert perfil("Analyst Jr", "Buscamos alguien con Pandas y Power BI.") == "datos"
        assert perfil("Analyst Jr", "Sólo usamos Pandas.") == "desarrollo"

    def test_un_aviso_sin_descripcion_ni_titulo_claro_es_de_desarrollo(self):
        assert perfil("Junior", None) == "desarrollo"


class TestPromptsDeLaIA:
    @pytest.fixture
    def prompts(self, monkeypatch):
        enviados = []
        monkeypatch.setattr(ai, "_generate", lambda prompt, temperature=0.4: enviados.append(prompt) or {"puntaje": 70})
        return enviados

    def test_el_analisis_de_una_oferta_de_datos_pide_el_perfil_de_datos(self, prompts):
        ai.analyze(DATOS)
        assert "ENFOQUE PARA ESTE AVISO" in prompts[0]
        assert "Analista de Datos Jr, no" in prompts[0]
        assert "sólo si figura en el CV" in prompts[0]

    def test_la_carta_de_una_oferta_de_datos_tambien(self, prompts):
        ai.write_letter(DATOS)
        assert "ENFOQUE PARA ESTE AVISO" in prompts[0]

    def test_una_oferta_de_desarrollo_no_cambia_el_prompt(self, prompts):
        ai.analyze(DESARROLLO)
        ai.write_letter(DESARROLLO)
        assert all("ENFOQUE PARA ESTE AVISO" not in p for p in prompts)

    def test_la_regla_de_experiencia_cuenta_la_practica_de_candidato_json_como_no_empleo(self):
        assert "Laboratorio de Proyectos de Ejemplo" in ai.system()
        assert "Nunca lo presentes como si tuviera experiencia laboral" in ai.system()


class TestMensajeSinIA:
    def test_en_datos_se_presenta_como_analista_sin_nombrar_herramientas_ajenas(self):
        msg = ai.mensaje_recruiter_plantilla(DATOS, ["Python", "Datos/BI"])
        assert "Pandas" in msg and "análisis de datos" in msg
        assert "Full Stack" not in msg and "React" not in msg and "Datos/BI" not in msg

    def test_en_desarrollo_sigue_nombrando_el_stack_en_comun(self):
        msg = ai.mensaje_recruiter_plantilla(DESARROLLO, ["React", "Node.js"])
        assert "React, Node.js" in msg

    @pytest.mark.parametrize("oferta", [DATOS, DESARROLLO])
    def test_usa_la_presentacion_de_candidato_json_y_siempre_deja_el_github(self, oferta):
        msg = ai.mensaje_recruiter_plantilla(oferta, [])
        assert "Estoy terminando la Tecnicatura en Programación" in msg and "studiante" not in msg
        assert "github.com/ana-demo" in msg

    def test_con_titulo_y_empresa_largos_no_corta_el_link_de_github(self):
        largo = {**DATOS, "title": "Analista de Datos Semi Senior para el área de Inteligencia Comercial y Reportes", "company": "Banco Internacional de Inversiones y Servicios Financieros"}
        msg = ai.mensaje_recruiter_plantilla(largo, [])
        assert len(msg) <= 300
        assert "github.com/ana-demo" in msg
        assert largo["title"] in msg

    def test_el_mensaje_de_un_aviso_guardado_usa_el_perfil_de_datos(self, base):
        job = db.get_job(guardar("Pandas y SQL.", titulo="Analista de Datos Jr"))
        assert "Pandas" in formato.mensaje_recruiter(job)


class TestCartaSinIA:
    def test_la_carta_de_datos_cuenta_los_proyectos_de_datos_y_no_inventa_herramientas(self):
        carta = ai.template_letter(DATOS, ["Python", "Datos/BI"])["carta"]
        assert "analista de datos" in carta and "Pandas" in carta and "ventas" in carta
        assert "React" not in carta and "Power BI" not in carta and "Datos/BI" not in carta

    def test_la_carta_de_desarrollo_suma_los_proyectos_y_no_dice_estudiante_avanzado(self):
        carta = ai.template_letter(DESARROLLO, ["React"])["carta"]
        assert "API de turnos" in carta and "trabajé con React" in carta
        assert "estudiante avanzado" not in carta and "estoy cursando" not in carta
