"""Reglas que suben las chances de entrevista: no tirar avisos buenos, no colar malos y priorizar los frescos.

Los avisos de ejemplo salen de casos reales que el filtro anterior descartaba mal (ver docs/specs/radar-v2.md, fase 8).
"""

import copy
import json
from datetime import date, timedelta

import pytest

from radar import scoring
from radar.config import CONFIG_PATH


@pytest.fixture
def cfg():
    return copy.deepcopy(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))


def aviso(titulo="Desarrollador Full Stack", descripcion="", ubicacion="CABA", publicada=None, **extra):
    return {"title": titulo, "description": descripcion, "location": ubicacion, "modality": "",
            "published_at": publicada, "extra": extra}


def hace(dias: int) -> str:
    return (date.today() - timedelta(days=dias)).isoformat()


STACK = "Trabajarás con JavaScript, React y Node.js en un equipo de producto. "


class TestAniosYFraseDeBienvenida:
    def test_una_frase_de_bienvenida_no_tapa_un_requisito_explicito_de_anios(self):
        desc = "valoramos proyectos personales. se requieren 5 anos de experiencia en desarrollo web."
        assert scoring.years_required(desc) == 5

    def test_una_cifra_pegada_a_la_frase_de_bienvenida_no_cuenta_como_requisito(self):
        desc = "3 anos de experiencia o proyectos personales equivalentes."
        assert scoring.years_required(desc) == 0

    def test_la_frase_de_bienvenida_sola_sigue_valiendo_cero(self):
        assert scoring.years_required("ideal para tu primer empleo. sin experiencia previa.") == 0

    def test_dos_anios_con_frase_de_bienvenida_no_excluye(self):
        assert scoring.years_required("proyectos personales suman. 2 anos de experiencia.") == 0

    def test_el_aviso_que_pide_cinco_anios_se_excluye_aunque_acepte_proyectos(self, cfg):
        desc = STACK + "Perfil junior. Valoramos proyectos personales. Requisito: 5 años de experiencia."
        r = scoring.evaluate(aviso(descripcion=desc), cfg)
        assert r["excluded"]
        assert "5+ años" in r["exclude_reason"]

    def test_sin_frase_de_bienvenida_todo_sigue_igual(self):
        assert scoring.years_required("2 anos de experiencia") == 2
        assert scoring.years_required("sin datos de experiencia") is None


class TestTituloConTecnologiaPropiaYAjena:
    @pytest.mark.parametrize("titulo", [
        "Programador/a Jr Frontend (React y/o Angular)",
        "Full stack developers / Java / React Jr",
        "Desarrollador Jr fullstack (Node.js / Angular)",
    ])
    def test_si_el_titulo_pide_tambien_tu_stack_se_conserva_con_penalizacion(self, cfg, titulo):
        r = scoring.evaluate(aviso(titulo=titulo, descripcion=STACK), cfg)
        assert not r["excluded"], r["exclude_reason"]
        assert r["etiqueta"] == "aplicá igual"
        assert any(m["p"] == -10 and "título pide también" in m["t"] for m in r["reasons"])

    @pytest.mark.parametrize("titulo", ["Desarrollador Java Jr", "Desarrollador Full Stack .NET Jr",
                                        "Desarrollador Frontend (Angular) Jr"])
    def test_si_el_titulo_solo_pide_tecnologia_ajena_se_excluye(self, cfg, titulo):
        r = scoring.evaluate(aviso(titulo=titulo, descripcion=STACK), cfg)
        assert r["excluded"]
        assert "centrado en" in r["exclude_reason"]

    def test_javascript_no_se_confunde_con_java(self, cfg):
        r = scoring.evaluate(aviso(titulo="Desarrollador JavaScript Jr", descripcion=STACK), cfg)
        assert not r["excluded"]
        assert r["etiqueta"] == "encaja"


class TestNivelNoDeclarado:
    def test_puesto_de_tu_stack_sin_decir_el_nivel_se_conserva_y_se_marca(self, cfg):
        r = scoring.evaluate(aviso(titulo="Desarrollador Full Stack", descripcion=STACK), cfg)
        assert not r["excluded"]
        assert r["etiqueta"] == "revisá el nivel"
        assert any(m["p"] == -15 for m in r["reasons"])

    def test_pesa_menos_que_el_mismo_aviso_con_nivel_junior(self, cfg):
        sin_nivel = scoring.evaluate(aviso(descripcion=STACK), cfg)
        con_nivel = scoring.evaluate(aviso(titulo="Desarrollador Full Stack Jr", descripcion=STACK), cfg)
        assert con_nivel["score"] > sin_nivel["score"]

    def test_un_aviso_generico_sin_tecnologias_de_tu_stack_se_descarta(self, cfg):
        desc = "Buscamos desarrollador territorial de franquicias con experiencia comercial. Manejo de Excel."
        r = scoring.evaluate(aviso(titulo="Desarrollador de Red de Posventa", descripcion=desc), cfg)
        assert r["excluded"]

    def test_sql_y_html_solos_no_alcanzan_para_admitir_un_aviso_sin_nivel(self, cfg):
        desc = "Se requiere conocimiento de SQL, HTML y CSS para mantener sistemas internos de la empresa. "
        r = scoring.evaluate(aviso(titulo="Programador", descripcion=desc), cfg)
        assert r["excluded"]

    def test_si_la_descripcion_pide_perfil_senior_se_descarta(self, cfg):
        desc = STACK + "Buscamos un perfil senior para liderar el desarrollo."
        r = scoring.evaluate(aviso(descripcion=desc), cfg)
        assert r["excluded"]
        assert "senior" in r["exclude_reason"]

    def test_pedir_hasta_un_anio_cuenta_como_nivel_inicial(self, cfg):
        r = scoring.evaluate(aviso(descripcion=STACK + "Se requiere 1 año de experiencia."), cfg)
        assert not r["excluded"]
        assert r["etiqueta"] == "encaja"

    def test_con_tres_anios_sigue_excluyendo(self, cfg):
        r = scoring.evaluate(aviso(descripcion=STACK + "Se requieren 3 años de experiencia."), cfg)
        assert r["excluded"]


class TestNivelInicialEnElTitulo:
    @pytest.mark.parametrize("titulo", ["Full Stack Software Engineer I", "Developer 1", "Desarrollador I"])
    def test_engineer_i_cuenta_como_nivel_de_entrada(self, cfg, titulo):
        r = scoring.evaluate(aviso(titulo=titulo, descripcion=STACK), cfg)
        assert not r["excluded"]
        assert r["etiqueta"] == "encaja"

    @pytest.mark.parametrize("titulo", ["Software Engineer II", "Developer III", "Desarrollador I+D"])
    def test_ii_iii_e_i_mas_d_no_son_nivel_de_entrada(self, cfg, titulo):
        r = scoring.evaluate(aviso(titulo=titulo, descripcion=STACK), cfg)
        assert r["etiqueta"] != "encaja"


class TestSenalesDeJunior:
    @pytest.mark.parametrize("texto", [
        "Trabajamos con sistemas internos de la empresa. ",
        "Empresa con clientes internacionales y presencia en internet. ",
    ])
    def test_intern_no_se_confunde_con_internos_ni_internacional(self, cfg, texto):
        r = scoring.evaluate(aviso(titulo="Desarrollador Full Stack", descripcion=STACK + texto), cfg)
        assert r["etiqueta"] == "revisá el nivel"
        assert not any("junior" in m["t"].lower() for m in r["reasons"] if (m["p"] or 0) > 0)

    def test_intern_como_palabra_entera_sigue_siendo_junior(self, cfg):
        r = scoring.evaluate(aviso(titulo="Software Developer Intern", descripcion=STACK), cfg)
        assert r["etiqueta"] == "encaja"

    def test_capacitacion_inicial_no_es_una_senal_de_nivel(self, cfg):
        r = scoring.evaluate(aviso(descripcion=STACK + "Ofrecemos capacitación inicial a cargo de la empresa."), cfg)
        assert r["etiqueta"] == "revisá el nivel"

    @pytest.mark.parametrize("frase", ["Buscamos un perfil inicial.", "Posición de nivel inicial."])
    def test_nivel_o_perfil_inicial_si_es_una_senal(self, cfg, frase):
        assert scoring.evaluate(aviso(descripcion=STACK + frase), cfg)["etiqueta"] == "encaja"

    def test_inicial_en_el_titulo_sigue_valiendo(self, cfg):
        r = scoring.evaluate(aviso(titulo="Programador nivel inicial", descripcion=STACK), cfg)
        assert r["etiqueta"] == "encaja"


class TestTitulosNoTecnicos:
    @pytest.mark.parametrize("titulo", [
        "SeedZ 2026 Management Trainee Program",
        "Junior Analyst, Business Development & Analytics",
        "Desarrollador Territorial de Franquicias (Eventual)",
    ])
    def test_no_se_cuelan_como_puestos_de_desarrollo(self, cfg, titulo):
        desc = "Programa para jóvenes profesionales. Se valora SQL, Power BI y análisis de datos. "
        assert scoring.evaluate(aviso(titulo=titulo, descripcion=desc), cfg)["excluded"]


class TestFrescura:
    def puntos(self, cfg, publicada):
        # Un solo stack y zona neutra: el puntaje base queda lejos del tope de 100.
        r = scoring.evaluate(aviso(titulo="Desarrollador Full Stack Jr", descripcion="Perfil con JavaScript. ",
                                   ubicacion="Buenos Aires", publicada=publicada), cfg)
        return r["score"], r

    def test_publicada_hoy_o_ayer_suma_ocho(self, cfg):
        base, _ = self.puntos(cfg, None)
        for dias in (0, 1):
            puntos, r = self.puntos(cfg, hace(dias))
            assert puntos == base + 8
            assert any("hoy o ayer" in m["t"] for m in r["reasons"])

    def test_de_dos_a_tres_dias_suma_cuatro(self, cfg):
        base, _ = self.puntos(cfg, None)
        assert self.puntos(cfg, hace(3))[0] == base + 4

    def test_de_cuatro_a_veintinueve_dias_no_cambia(self, cfg):
        base, _ = self.puntos(cfg, None)
        assert self.puntos(cfg, hace(4))[0] == base
        assert self.puntos(cfg, hace(29))[0] == base

    def test_un_aviso_de_un_mes_o_mas_resta_diez(self, cfg):
        base, _ = self.puntos(cfg, None)
        puntos, r = self.puntos(cfg, hace(30))
        assert puntos == base - 10
        assert any("puede estar cubierta" in m["t"] for m in r["reasons"])

    @pytest.mark.parametrize("valor", [None, "", "ayer", "no es una fecha"])
    def test_sin_fecha_entendible_no_cambia_nada(self, cfg, valor):
        base, _ = self.puntos(cfg, None)
        assert self.puntos(cfg, valor)[0] == base

    def test_acepta_fecha_con_hora_y_no_falla_con_fechas_futuras(self, cfg):
        assert scoring.dias_desde(f"{hace(2)}T10:30:00Z") == 2
        assert scoring.dias_desde((date.today() + timedelta(days=3)).isoformat()) == 0
