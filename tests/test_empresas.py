"""Fuente `empresas`: avisos de Greenhouse, Lever y Ashby con las respuestas HTTP simuladas."""

import pytest

from radar.config import load_config
from radar.scoring import evaluate
from radar.sources import ALL_SOURCES
from radar.sources import empresas as modulo
from radar.sources.empresas import Empresas, ubicacion_valida

GREENHOUSE = {
    "jobs": [
        {"id": 11, "title": "Desarrollador Full Stack Jr", "company_name": "Santex",
         "location": {"name": "Argentina / Perú"},
         "absolute_url": "https://job-boards.greenhouse.io/santex/jobs/11",
         "first_published": "2026-11-01T09:00:00-03:00",
         "content": "&lt;p&gt;Buscamos perfil junior con &lt;strong&gt;React&lt;/strong&gt; y Node.js&lt;/p&gt;"},
        {"id": 12, "title": "Backend Engineer", "company_name": "Santex",
         "location": {"name": "Mexico City"}, "absolute_url": "https://x", "content": ""},
    ]
}
LEVER = [
    {"id": "abc", "text": "Analista de Datos Trainee", "country": "AR", "workplaceType": "hybrid",
     "categories": {"location": "Ciudad Autónoma de Buenos Aires", "commitment": "Full time"},
     "hostedUrl": "https://jobs.lever.co/despegar/abc", "createdAt": 1793988142758,
     "descriptionPlain": "Sumate al equipo de datos.",
     "lists": [{"text": "Requisitos", "content": "<li>Python</li><li>SQL</li>"}],
     "additionalPlain": "Beneficios varios."},
    {"id": "def", "text": "Data Engineer", "country": "BR", "workplaceType": "remote",
     "categories": {"location": "São Paulo"}, "hostedUrl": "https://x"},
]
ASHBY = {
    "apiVersion": "1",
    "jobs": [
        {"id": "u1", "title": "Frontend Developer Jr", "location": "LatAm", "secondaryLocations": [],
         "isListed": True, "workplaceType": "Remote", "employmentType": "FullTime",
         "publishedAt": "2026-10-20T10:00:00.000+00:00", "jobUrl": "https://jobs.ashbyhq.com/truelogic/u1",
         "descriptionPlain": "React y TypeScript."},
        {"id": "u2", "title": "QA Analyst", "location": "São Paulo",
         "secondaryLocations": [{"location": "Buenos Aires"}], "isListed": True,
         "workplaceType": "OnSite", "jobUrl": "https://x", "descriptionPlain": ""},
        {"id": "u3", "title": "No listado", "location": "Argentina", "isListed": False, "jobUrl": "https://x"},
        {"id": "u4", "title": "Account Executive", "location": "New York", "jobUrl": "https://x"},
    ],
}
RESPUESTAS = {
    "boards-api.greenhouse.io": GREENHOUSE,
    "api.lever.co": LEVER,
    "api.ashbyhq.com": ASHBY,
}


class Respuesta:
    def __init__(self, data, status=200):
        self.data, self.status_code = data, status

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def configuracion(empresas):
    cfg = load_config()
    cfg["busqueda"]["empresas"] = empresas
    cfg["busqueda"]["pausa_entre_pedidos_seg"] = 0
    return cfg


@pytest.fixture
def http(monkeypatch):
    """Simula las tres APIs y anota cada pedido; `caidas` lista los dominios que responden 500."""
    estado = {"pedidos": [], "caidas": set()}

    def falso_get(url, params=None, **kwargs):
        estado["pedidos"].append((url, params))
        dominio = url.split("/")[2]
        if dominio in estado["caidas"]:
            return Respuesta({}, 500)
        return Respuesta(RESPUESTAS[dominio])

    monkeypatch.setattr(modulo, "http_get", falso_get)
    return estado


def buscar(empresas, log=None):
    return list(Empresas(configuracion(empresas), log or (lambda m: None)).search())


def test_la_fuente_esta_registrada():
    assert ALL_SOURCES["empresas"] is Empresas


@pytest.mark.parametrize("texto, valida", [
    ("Argentina / Perú", True),
    ("Ciudad Autónoma de Buenos Aires", True),
    ("LatAm", True),
    ("Remote - Anywhere", True),
    ("São Paulo", False),
    ("Remote", False),  # remoto sin país: no se sabe si acepta Argentina
])
def test_ubicacion_valida(texto, valida):
    assert ubicacion_valida(texto) is valida


def test_greenhouse_desescapa_el_html_y_filtra_por_ubicacion(http):
    ofertas = buscar([{"nombre": "Santex", "ats": "greenhouse", "slug": "santex"}])

    assert [o["title"] for o in ofertas] == ["Desarrollador Full Stack Jr"]
    o = ofertas[0]
    assert o["uid"] == "empresas-greenhouse:santex:11"
    assert o["description"] == "Buscamos perfil junior con React y Node.js"
    assert o["published_at"] == "2026-11-01"
    assert o["source"] == Empresas.label
    assert http["pedidos"][0] == ("https://boards-api.greenhouse.io/v1/boards/santex/jobs", {"content": "true"})


def test_lever_arma_la_descripcion_con_las_listas_y_usa_el_pais(http):
    ofertas = buscar([{"nombre": "Despegar", "ats": "lever", "slug": "despegar"}])

    assert len(ofertas) == 1
    o = ofertas[0]
    assert o["uid"] == "empresas-lever:despegar:abc"
    assert o["company"] == "Despegar"
    assert o["location"] == "Ciudad Autónoma de Buenos Aires, Argentina"
    assert o["modality"] == "Híbrido"
    assert "Requisitos\n• Python\n• SQL" in o["description"]
    assert o["description"].endswith("Beneficios varios.")
    assert o["published_at"] is not None
    assert http["pedidos"][0] == ("https://api.lever.co/v0/postings/despegar", {"mode": "json"})


def test_ashby_usa_ubicaciones_secundarias_y_saltea_los_no_listados(http):
    ofertas = buscar([{"nombre": "Truelogic", "ats": "ashby", "slug": "truelogic"}])

    assert [o["title"] for o in ofertas] == ["Frontend Developer Jr", "QA Analyst"]
    primera, segunda = ofertas
    assert primera["modality"] == "Remoto"
    assert primera["description"].startswith("Jornada: Full time")
    assert primera["published_at"] == "2026-10-20"
    assert segunda["location"] == "São Paulo / Buenos Aires"
    assert segunda["modality"] == "Presencial"


def test_una_empresa_caida_no_corta_las_demas(http):
    http["caidas"].add("api.lever.co")
    mensajes = []
    ofertas = buscar([
        {"nombre": "Despegar", "ats": "lever", "slug": "despegar"},
        {"nombre": "Truelogic", "ats": "ashby", "slug": "truelogic"},
    ], log=mensajes.append)

    assert {o["company"] for o in ofertas} == {"Truelogic"}
    assert any("Despegar" in m and "500" in m for m in mensajes)


def test_si_fallan_todas_la_fuente_falla(http):
    http["caidas"].update(RESPUESTAS)
    with pytest.raises(RuntimeError, match="ninguna de las empresas"):
        buscar([{"nombre": "Santex", "ats": "greenhouse", "slug": "santex"}])


def test_un_ats_desconocido_se_avisa_y_se_saltea(http):
    mensajes = []
    ofertas = buscar([
        {"nombre": "Rara", "ats": "workday", "slug": "rara"},
        {"nombre": "Santex", "ats": "greenhouse", "slug": "santex"},
    ], log=mensajes.append)

    assert len(ofertas) == 1
    assert any("workday" in m for m in mensajes)


def test_sin_empresas_configuradas_no_pide_nada(http):
    assert buscar([]) == []
    assert http["pedidos"] == []


def test_un_aviso_junior_de_empresa_pasa_el_scoring(http):
    oferta = buscar([{"nombre": "Santex", "ats": "greenhouse", "slug": "santex"}])[0]
    resultado = evaluate(oferta, load_config())

    assert not resultado["excluded"], resultado


def test_las_empresas_configuradas_tienen_ats_conocido_y_slug_unico():
    empresas = load_config()["busqueda"]["empresas"]
    assert len(empresas) >= 20
    assert all(e["ats"] in ("greenhouse", "lever", "ashby") and e["slug"] and e["nombre"] for e in empresas)
    claves = [(e["ats"], e["slug"].lower()) for e in empresas]
    assert len(claves) == len(set(claves))
