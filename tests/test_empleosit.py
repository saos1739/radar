"""Empleos IT: busca palabras sueltas, porque su buscador no encuentra nada con frases. Páginas ficticias, sin internet."""

import pytest

from radar.config import load_config
from radar.sources import empleosit


def tarjeta(jid, titulo):
    return (f'<div class="listingsection"><div class="listing-title"><a href="/display-job/{jid}/aviso.html">{titulo}</a>'
            f'</div><span class="company-ico">Quebracho Systems</span><span class="posted-ico">20/12/2026</span></div>')


@pytest.fixture
def buscar(monkeypatch):
    """Corre la búsqueda contra un buscador falso: `avisos` es {palabra: [tarjetas]}. Devuelve títulos y palabras."""
    monkeypatch.setattr(empleosit, "pause", lambda cfg: None)

    def _buscar(avisos, cfg=None):
        pedidas = []

        def http_get(url, params=None):
            pedidas.append(params["keywords[like]"])

            class Respuesta:
                status_code = 200
                text = "".join(avisos.get(params["keywords[like]"], []))

            return Respuesta()

        monkeypatch.setattr(empleosit, "http_get", http_get)
        return [o["title"] for o in empleosit.EmpleosIT(cfg or load_config(), print).search()], pedidas

    return _buscar


@pytest.mark.parametrize("palabra, titulo", [
    ("junior", "Operador de Mesa de Ayuda Jr."),
    ("desarrollador", "Fullstack Developer"),
    ("datos", "Analista de Datos"),
    ("funcional", "Analista Funcional"),
    ("salesforce", "Salesforce Admin Jr"),
    ("soporte", "Analista de Soporte IT"),
])
def test_encuentra_avisos_de_todos_los_perfiles_con_palabras_sueltas(buscar, palabra, titulo):
    titulos, _ = buscar({palabra: [tarjeta(1, titulo)]})
    assert titulos == [titulo]


def test_no_busca_frases_aunque_esten_en_la_configuracion(buscar):
    cfg = load_config()
    cfg["busqueda"]["palabras_clave"] = ["desarrollador full stack junior"]
    _, pedidas = buscar({}, cfg)
    assert pedidas and not [p for p in pedidas if " " in p]


def test_un_aviso_que_sale_con_dos_palabras_llega_una_sola_vez(buscar):
    titulos, _ = buscar({"junior": [tarjeta(1, "Desarrollador Junior")], "desarrollador": [tarjeta(1, "Desarrollador Junior")]})
    assert titulos == ["Desarrollador Junior"]
