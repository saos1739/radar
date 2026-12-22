"""Get on Board: búsqueda por palabra clave y por categorías, con las respuestas HTTP simuladas."""

import pytest

from radar.config import load_config
from radar.sources import getonbrd as modulo
from radar.sources.getonbrd import GetOnBoard


def aviso(jid, titulo, paises=("Argentina",), seniority=2):
    return {"id": jid, "links": {"public_url": f"https://www.getonbrd.com/jobs/{jid}"},
            "attributes": {"title": titulo, "countries": list(paises), "remote_modality": "hybrid",
                           "seniority": {"data": {"id": seniority}}, "description": "<p>SQL y Python</p>",
                           "company": {"data": {"attributes": {"name": "ACME"}}}}}


class Respuesta:
    def __init__(self, data, status=200):
        self.data, self.status_code = data, status

    def json(self):
        return self.data


@pytest.fixture
def http(monkeypatch):
    """Simula la API: la búsqueda no trae nada y cada categoría trae un aviso propio (más uno repetido)."""
    pedidos = []

    def falso_get(url, params=None, **kwargs):
        pedidos.append(url)
        if "/search/jobs" in url:
            return Respuesta({"data": [], "meta": {"total_pages": 1}})
        categoria = url.split("/categories/")[1].split("/")[0]
        datos = [aviso(f"{categoria}-1", f"Junior en {categoria}"), aviso("repetido", "Aviso en varias categorías")]
        return Respuesta({"data": datos, "meta": {"total_pages": 1}})

    monkeypatch.setattr(modulo, "http_get", falso_get)
    monkeypatch.setattr(modulo, "pause", lambda cfg: None)
    return pedidos


def categorias_pedidas(pedidos):
    return [u.split("/categories/")[1].split("/")[0] for u in pedidos if "/categories/" in u]


class TestCategorias:
    def test_la_configuracion_suma_datos_devops_y_soporte(self):
        categorias = load_config()["busqueda"]["getonbrd_categorias"]
        assert categorias[0] == "programming"
        for nueva in ("data-science-analytics", "sysadmin-devops-qa", "technical-support"):
            assert nueva in categorias

    def test_consulta_cada_categoria_configurada(self, http):
        cfg = load_config()
        ofertas = list(GetOnBoard(cfg, print).search())
        assert categorias_pedidas(http) == cfg["busqueda"]["getonbrd_categorias"]  # una página cada una
        titulos = [o["title"] for o in ofertas]
        for categoria in cfg["busqueda"]["getonbrd_categorias"]:
            assert f"Junior en {categoria}" in titulos

    def test_un_aviso_en_varias_categorias_se_guarda_una_vez(self, http):
        ofertas = list(GetOnBoard(load_config(), print).search())
        assert [o["title"] for o in ofertas].count("Aviso en varias categorías") == 1

    def test_una_categoria_que_falla_no_corta_las_demas(self, http, monkeypatch):
        original = modulo.http_get

        def con_falla(url, params=None, **kwargs):
            if "sysadmin-devops-qa" in url:
                return Respuesta({}, status=404)
            return original(url, params=params, **kwargs)

        monkeypatch.setattr(modulo, "http_get", con_falla)
        titulos = [o["title"] for o in GetOnBoard(load_config(), print).search()]
        assert "Junior en sysadmin-devops-qa" not in titulos
        assert "Junior en technical-support" in titulos

    def test_sin_la_clave_consulta_solo_programacion(self, http):
        cfg = load_config()
        cfg["busqueda"].pop("getonbrd_categorias")
        list(GetOnBoard(cfg, print).search())
        assert categorias_pedidas(http) == ["programming"]

    def test_siguen_afuera_los_avisos_sin_argentina_y_los_senior(self, http, monkeypatch):
        def otros(url, params=None, **kwargs):
            if "/search/jobs" in url:
                return Respuesta({"data": [], "meta": {"total_pages": 1}})
            return Respuesta({"data": [aviso("cl", "Junior Chile", paises=("Chile",)),
                                       aviso("sr", "Senior", seniority=4)], "meta": {"total_pages": 1}})

        monkeypatch.setattr(modulo, "http_get", otros)
        assert list(GetOnBoard(load_config(), print).search()) == []


def remoto(jid, titulo, paises=(), regiones=(), modalidad="fully_remote"):
    item = aviso(jid, titulo, paises=("Remote",))
    item["attributes"].update({
        "remote_modality": modalidad,
        "location_tenants": {"data": [{"name": p} for p in paises]},
        "location_regions": {"data": [{"id": r, "attributes": {"name": r.title()}} for r in regiones]},
        "location_cities": {"data": []},
    })
    return item


def buscar_con(monkeypatch, *items):
    def falso_get(url, params=None, **kwargs):
        if "/search/jobs" in url:
            assert "location_tenants" in params["expand"]
            return Respuesta({"data": list(items), "meta": {"total_pages": 1}})
        return Respuesta({"data": [], "meta": {"total_pages": 1}})

    monkeypatch.setattr(modulo, "http_get", falso_get)
    monkeypatch.setattr(modulo, "pause", lambda cfg: None)
    return {o["title"]: o for o in GetOnBoard(load_config(), print).search()}


class TestRemotos:
    """Los remotos vienen con countries ["Remote"]: cuentan los países aceptados y la región."""

    def test_entran_los_que_aceptan_argentina_o_sudamerica_o_cualquier_pais(self, monkeypatch):
        ofertas = buscar_con(monkeypatch,
                             remoto("1", "SRE Jr", paises=("Chile", "Argentina", "Perú")),
                             remoto("2", "QA Jr", regiones=("south_america",)),
                             remoto("3", "Dev Jr"),
                             remoto("4", "Data Jr", paises=("Chile",)),
                             remoto("5", "Ops Jr", regiones=("europe",)))
        assert set(ofertas) == {"SRE Jr", "QA Jr", "Dev Jr"}
        assert ofertas["SRE Jr"]["location"] == "Remoto: Argentina, Chile, Perú"
        assert ofertas["QA Jr"]["location"] == "Remoto: Sudamérica"
        assert ofertas["Dev Jr"]["location"] == "Remoto (cualquier país)"
        assert all("Argentina" in o["extra"]["countries"] for o in ofertas.values())

    def test_muchos_paises_se_resumen(self, monkeypatch):
        paises = ("Argentina", "Chile", "Perú", "Uruguay", "México", "Colombia")
        oferta = buscar_con(monkeypatch, remoto("1", "SRE Jr", paises=paises))["SRE Jr"]
        assert oferta["location"] == "Remoto: Argentina, Chile, Perú, Uruguay y 2 más"

    def test_un_remoto_que_acepta_argentina_no_se_descarta_por_ubicacion(self, monkeypatch):
        from radar import scoring
        oferta = buscar_con(monkeypatch, remoto("1", "Desarrollador Python Jr", regiones=("south_america",)))[
            "Desarrollador Python Jr"]
        r = scoring.evaluate(oferta, load_config())
        assert not r["excluded"], r["exclude_reason"]

    def test_un_presencial_fuera_de_argentina_sigue_afuera(self, monkeypatch):
        item = aviso("cl", "Junior Chile", paises=("Chile",))
        item["attributes"]["location_tenants"] = {"data": [{"name": "Argentina"}]}
        assert buscar_con(monkeypatch, item) == {}


def test_una_categoria_que_no_responde_queda_en_el_registro(http, monkeypatch):
    original = modulo.http_get
    monkeypatch.setattr(modulo, "http_get", lambda url, params=None, **kw: (
        Respuesta({}, status=404) if "technical-support" in url else original(url, params=params, **kw)))
    registro = []
    list(GetOnBoard(load_config(), registro.append).search())
    assert any("technical-support" in linea and "404" in linea for linea in registro)
