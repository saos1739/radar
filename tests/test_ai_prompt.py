"""El prompt de análisis evalúa contra los 3 puestos objetivo y respeta la regla de «aplicá igual»."""

import pytest

from radar import ai, config

OFERTA = {"title": "Analista de Datos Jr", "company": "ACME", "location": "CABA", "modality": "Híbrido",
          "source": "Prueba", "description": "Python, Pandas y SQL. 2 años de experiencia."}


@pytest.fixture
def prompt(monkeypatch):
    """Captura el prompt que se enviaría a Gemini, sin hacer ningún pedido."""
    enviados = []

    def falso_generate(texto, temperature=0.4):
        enviados.append(texto)
        return {"puntaje": 70, "veredicto": "evaluar"}

    monkeypatch.setattr(ai, "_generate", falso_generate)
    ai.analyze(OFERTA)
    return enviados[0]


def test_evalua_contra_los_tres_puestos_objetivo(prompt):
    assert "Full Stack / Frontend / Backend" in prompt
    assert "Analista de Datos Jr / BI Jr" in prompt
    assert "Cloud Jr" in prompt
    assert '"puesto_objetivo"' in prompt


def test_respeta_la_regla_aplica_igual(prompt):
    assert "aplicá igual" in prompt
    assert "2 años: NO la descartes" in prompt
    assert "3 años o más" in prompt


def test_el_perfil_enviado_incluye_el_objetivo_de_candidato_json(prompt):
    assert config.load_candidato()["candidato"]["objetivo"] in prompt


def test_la_carta_de_plantilla_sale_de_candidato_json_y_no_suma_certificaciones():
    carta = ai.template_letter({"title": "Dev Jr", "company": None}, [])["carta"]
    assert "API de turnos" in carta  # proyectos de la candidata ficticia de candidato.example.json
    assert "Cloud Security" not in carta


@pytest.mark.parametrize("empresa", ["Confidencial", "Importante empresa del sector", "Empresa líder en retail"])
def test_la_carta_y_el_mensaje_de_plantilla_no_nombran_una_empresa_sin_nombre(empresa):
    oferta = {"title": "Dev Jr", "company": empresa}
    carta = ai.template_letter(oferta, [])["carta"]
    assert carta.startswith("Estimado equipo de selección:")
    assert empresa not in carta
    assert empresa not in ai.mensaje_recruiter_plantilla(oferta, [])


def test_la_carta_de_plantilla_saluda_a_la_empresa_con_nombre():
    carta = ai.template_letter({"title": "Dev Jr", "company": "Globex"}, [])["carta"]
    assert carta.startswith("Estimado equipo de selección de Globex:")


class TestCvSinInventar:
    """Casos reales de la prueba con Gemini: un período con «Actualidad» que el CV no tenía y actividades sumadas a
    proyectos (APIs y Git en un programa de práctica, «diagnóstico de fallas» en soporte, «joins» en SQL)."""

    @pytest.fixture
    def prompt_cv(self, monkeypatch):
        enviados = []

        def falso_generate(texto, temperature=0.4):
            enviados.append(texto)
            return {"resumen": "Dev junior.", "proyectos": [{"nombre": "App", "vinetas": ["Front."]}]}

        monkeypatch.setattr(ai, "_generate", falso_generate)
        monkeypatch.setattr(ai, "load_cv", lambda: "React")
        ai.tailor_cv(OFERTA)
        return enviados[0]

    def test_el_periodo_va_solo_si_figura_en_el_cv(self, prompt_cv):
        assert 'Inventar un "periodo"' in prompt_cv and "si no, queda\n  vacío" in prompt_cv
        assert '"Actualidad"' in prompt_cv

    def test_no_suma_actividades_que_el_cv_no_le_atribuye_a_ese_proyecto(self, prompt_cv):
        assert "que el CV no le atribuye a ESE\n  proyecto o experiencia" in prompt_cv
        assert "aunque aparezcan en otra parte del CV" in prompt_cv


def test_el_modelo_por_defecto_es_el_que_responde_con_la_clave():
    import json

    from radar.config import CONFIG_PATH
    assert json.loads(CONFIG_PATH.read_text(encoding="utf-8"))["ia"]["modelo"] == "gemini-3.8-flash"
