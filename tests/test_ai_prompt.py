"""El prompt de análisis evalúa contra los puestos objetivo y respeta la regla de «aplicá igual»."""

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


class TestPuestosObjetivo:
    """Fase 22: Analista Funcional se evalúa como cuarto puesto cuando su perfil está encendido."""

    def _prompt(self, monkeypatch, habilitado):
        cfg = config.load_config()
        cfg["perfil"]["funcional"] = {**cfg["perfil"].get("funcional", {}), "habilitado": habilitado}
        monkeypatch.setattr(ai, "load_config", lambda: cfg)
        enviados = []
        monkeypatch.setattr(ai, "_generate", lambda texto, temperature=0.4: enviados.append(texto) or {"puntaje": 1})
        ai.analyze(OFERTA)
        return enviados[0]

    def test_con_el_perfil_funcional_encendido_son_cuatro(self, monkeypatch):
        prompt = self._prompt(monkeypatch, True)
        assert "contra sus 4 puestos objetivo" in prompt and "4. Analista Funcional Jr" in prompt
        assert "ninguno de los 4" in prompt

    def test_con_el_perfil_apagado_siguen_tres(self, monkeypatch):
        prompt = self._prompt(monkeypatch, False)
        assert "contra sus 3 puestos objetivo" in prompt and "Analista Funcional" not in prompt

    def test_no_va_en_los_puestos_objetivo_del_filtro(self):
        # Ahí un título «Analista Funcional» dejaría de contar como funcional y seguiría las reglas de desarrollo.
        puestos = config.load_config()["perfil"]["puestos_objetivo"]
        assert not any("funcional" in t for terminos in puestos.values() for t in terminos)


def test_invgate_esta_entre_las_empresas():
    empresas = config.load_config()["busqueda"]["empresas"]
    assert {"nombre": "InvGate", "ats": "greenhouse", "slug": "invgate"} in empresas
