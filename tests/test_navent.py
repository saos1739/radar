"""Bumeran y ZonaJobs: qué consultas hacen a la API del portal. Respuestas ficticias, sin internet."""

import pytest

from radar.config import load_config
from radar.sources import navent


class Api:
    """La API del portal: devuelve avisos según la consulta y anota las que se hicieron."""

    def __init__(self, avisos):
        self.avisos = avisos
        self.consultas = []

    def __call__(self, url, params=None, json=None, headers=None):
        self.consultas.append(json["query"])
        contenido = self.avisos.get(json["query"], [])

        class Respuesta:
            def raise_for_status(self):
                pass

            def json(self):
                return {"content": contenido, "total": len(contenido)}

        return Respuesta()


def aviso(jid, titulo):
    return {"id": jid, "titulo": titulo, "idArea": 19, "empresa": "Quebracho Systems", "localizacion": "Capital Federal",
            "detalle": "Buscamos un perfil junior.", "fechaPublicacion": "20-12-2026"}


@pytest.fixture
def buscar(monkeypatch):
    monkeypatch.setattr(navent, "pause", lambda cfg: None)

    def _buscar(avisos):
        api = Api(avisos)
        monkeypatch.setattr(navent, "http_post", api)
        return [o["title"] for o in navent.Bumeran(load_config(), print).search()], api.consultas

    return _buscar


@pytest.mark.parametrize("consulta, titulo", [
    ("soporte tecnico", "Técnico soporte"),
    ("soporte it", "Soporte IT y Redes"),
    ("datos", "Analista de Control y Datos Jr."),
    ("analista funcional", "Analista Funcional"),
    ("analista de sistemas", "Analista de Sistemas Jr"),
    ("qa", "QA Analyst"),
    ("salesforce", "Salesforce Admin Jr"),
])
def test_trae_avisos_de_todos_los_perfiles_y_no_solo_de_desarrollo(buscar, consulta, titulo):
    titulos, _ = buscar({consulta: [aviso(1, titulo)]})
    assert titulos == [titulo]


def test_no_gasta_pedidos_en_consultas_que_el_portal_responde_vacias(buscar):
    _, consultas = buscar({})
    assert not {"pasante sistemas", "node", "javascript"} & set(consultas)


def test_un_aviso_que_sale_en_dos_consultas_llega_una_sola_vez(buscar):
    repetido = aviso(1, "Desarrollador de datos Jr")
    titulos, _ = buscar({"desarrollador": [repetido], "datos": [repetido]})
    assert titulos == ["Desarrollador de datos Jr"]
