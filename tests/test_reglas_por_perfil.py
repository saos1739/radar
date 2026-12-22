"""radar/reglas/: cada perfil expone las mismas reglas y radar.scoring sigue ofreciendo todo lo de antes."""

import inspect

import pytest

from radar import scoring
from radar.config import load_config
from radar.reglas import desarrollo, funcional, soporte, texto

PERFILES = (desarrollo, funcional, soporte)
GANCHOS = ("habilidades", "excluye_titulo", "excluye_titulo_ajeno", "nivel_de_entrada", "puntos_por_habilidades",
           "ajenos_en_desc")
CONSTANTES_DEL_PERFIL = ("COMPLEMENTARIAS", "EXCLUYENTES_DESC")  # cada perfil tiene las suyas: no se reexportan


@pytest.mark.parametrize("perfil", PERFILES, ids=lambda m: m.__name__.rsplit(".", 1)[1])
def test_cada_perfil_expone_las_mismas_reglas(perfil):
    firmas = {nombre: list(inspect.signature(getattr(desarrollo, nombre)).parameters) for nombre in GANCHOS}
    for nombre in GANCHOS:
        assert list(inspect.signature(getattr(perfil, nombre)).parameters) == firmas[nombre], nombre
    assert isinstance(perfil.COMPLEMENTARIAS, bool) and perfil.EXCLUYENTES_DESC


@pytest.mark.parametrize("modulo", (texto, *PERFILES), ids=lambda m: m.__name__.rsplit(".", 1)[1])
def test_scoring_reexporta_todo_lo_de_reglas(modulo):
    for nombre, valor in vars(modulo).items():
        if getattr(valor, "__module__", modulo.__name__) == modulo.__name__ and not nombre.startswith("__") and (
                nombre.isupper() or inspect.isfunction(valor)) and nombre not in (*GANCHOS, *CONSTANTES_DEL_PERFIL):
            assert getattr(scoring, nombre) is valor, nombre
            assert nombre in scoring.__all__, nombre


def test_los_nombres_que_usa_el_resto_del_codigo_siguen_en_scoring():
    for nombre in ("evaluate", "firma_reglas", "perfil_de_oferta", "es_puesto_objetivo", "palabras_clave_perfiles",
                   "find_term", "find_all", "_rx", "norm", "years_required", "years_deseables", "exigencia_ingles",
                   "modalidad", "dias_desde", "stack_core", "STACK_COMPLEMENTARIO", "TITULO_STACK_AJENO",
                   "funcional_habilitado", "habilidades_funcional", "palabras_clave_funcional", "soporte_habilitado",
                   "habilidades_soporte", "palabras_clave_soporte", "DESC_PARCIAL", "DESC_INCOMPLETA",
                   "empresas_excluidas", "empresa_excluida"):
        assert hasattr(scoring, nombre), nombre


def test_separar_no_cambio_la_firma_de_las_reglas():
    # Misma versión: separar el archivo no cambió ningún resultado (comparado sobre las 1.264 ofertas de la base), así
    # que las ofertas guardadas no se recalculan.
    assert scoring.VERSION_REGLAS == "2026-12-22.4"
    assert len(scoring.firma_reglas(load_config())) == 16


@pytest.mark.parametrize("titulo, descripcion, perfil_esperado", [
    ("Analista Funcional Jr", "Relevamiento de requerimientos, prototipos en Figma y Scrum.", "funcional"),
    ("Técnico de Soporte IT Nivel 1", "Mesa de ayuda, redes y Windows.", "soporte"),
    ("Desarrollador Full Stack Jr", "React, Node.js y SQL.", "desarrollo"),
])
def test_evaluate_usa_las_reglas_del_perfil(titulo, descripcion, perfil_esperado):
    cfg = load_config()
    for clave in ("funcional", "soporte"):
        cfg["perfil"].setdefault(clave, {})["habilitado"] = True
    job = {"uid": "x", "source": "Prueba", "title": titulo, "company": "ACME", "location": "CABA",
           "modality": "Remoto", "url": "https://example.com/x", "description": descripcion, "extra": {}}
    r = scoring.evaluate(job, cfg)
    assert r["perfil"] == perfil_esperado
    inicio = {"funcional": "Coincide con lo que tu CV aporta a un puesto funcional",
              "soporte": "Coincide con lo que sabés de soporte y hardware",
              "desarrollo": "Coincide con tu stack principal"}[perfil_esperado]
    assert any(m["t"].startswith(inicio) for m in r["reasons"]), r["reasons"]
