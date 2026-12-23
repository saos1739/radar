"""Demo en línea: el modo demo exportado como sitio estático para GitHub Pages.

Lo más importante: lo exportado sólo puede traer datos de `radar/demo.py`. Para probarlo, la exportación corre con una
base «real», un CV, un .env y datos de candidato con valores centinela: si alguno aparece en el sitio, falla.
"""

import json
import os
import re
import socket
from pathlib import Path

import pytest
import yaml
from bs4 import BeautifulSoup

from radar import config, db, demo, demo_estatica, scoring

CENTINELA = "CENTINELA-DATO-REAL"


def _con_centinela(valor, clave=""):
    """El candidato.json de ejemplo con cada texto reemplazado por el centinela (y su clave, para ubicarlo)."""
    if isinstance(valor, dict):
        return {k: _con_centinela(v, k) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_con_centinela(v, clave) for v in valor]
    return f"{CENTINELA} {clave}" if isinstance(valor, str) else valor
RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def sitio(tmp_path_factory):
    """Exporta una vez para todo el módulo, con datos «reales» centinela al alcance del panel."""
    tmp = tmp_path_factory.mktemp("demo_estatica")
    with pytest.MonkeyPatch.context() as mp:
        def bloqueado(*args, **kwargs):
            raise RuntimeError("La exportación no puede salir a internet.")

        mp.setattr(socket.socket, "connect", bloqueado)
        mp.setattr(socket, "getaddrinfo", bloqueado)
        # Una base «real» con una oferta que no es de la demo.
        real = tmp / "real.db"
        mp.setenv("RADAR_DB", str(real))
        db.init_db()
        job = {"uid": "real-1", "source": "Prueba", "title": f"Puesto {CENTINELA}", "company": CENTINELA,
               "location": "CABA", "modality": "Híbrido", "url": "https://example.org/real", "description": CENTINELA,
               "fingerprint": "real-1", "extra": {}}
        db.insert_job(job, scoring.evaluate(job, config.load_config()))
        # CV, .env y candidato del config.json con valores centinela.
        cv = tmp / "cv.md"
        cv.write_text(f"# {CENTINELA}\nTeléfono {CENTINELA}\n", encoding="utf-8")
        mp.setattr(config, "CV_PATH", cv)
        ejemplo = json.loads(config.CANDIDATO_EJEMPLO.read_text(encoding="utf-8"))
        candidato = tmp / "candidato.json"
        candidato.write_text(json.dumps(_con_centinela(ejemplo), ensure_ascii=False), encoding="utf-8")
        mp.setattr(config, "CANDIDATO_PATH", candidato)
        cv_pdf = tmp / f"{CENTINELA}.pdf"
        cv_pdf.write_bytes(b"%PDF-1.4")
        mp.setenv("CANDIDATO_CV_PDF", str(cv_pdf))
        for var in ("CANDIDATO_NOMBRE", "CANDIDATO_EMAIL", "CANDIDATO_TELEFONO", "CANDIDATO_PRETENSION",
                    "GMAIL_USER", "RADAR_DESTINATARIO", "WHATSAPP_PHONE"):
            mp.setenv(var, f"{CENTINELA}-{var}")
        mp.setattr(demo, "RUTA_BASE", tmp / "demo" / "demo.db")
        carpeta = tmp / "_site"
        paginas = demo_estatica.exportar(carpeta)
        yield carpeta, paginas


def _html(carpeta, archivo):
    return (carpeta / archivo).read_text(encoding="utf-8")


def _textos(carpeta):
    return {p.relative_to(carpeta).as_posix(): p.read_text(encoding="utf-8", errors="replace")
            for p in carpeta.rglob("*") if p.is_file() and p.suffix in (".html", ".svg", ".css", ".js")}


class TestSoloDatosDeLaDemo:
    def test_ningun_dato_real_llega_al_sitio(self, sitio):
        carpeta, _ = sitio
        for archivo, texto in _textos(carpeta).items():
            assert CENTINELA not in texto, f"{archivo} trae datos que no son de radar/demo.py"

    def test_las_ofertas_son_exactamente_las_de_la_demo(self, sitio):
        carpeta, paginas = sitio
        detalles = [p for p in paginas if re.fullmatch(r"oferta/\d+/index\.html", p)]
        assert len(detalles) == len(demo.OFERTAS)
        titulos_demo = {o["titulo"] for o in demo.OFERTAS}
        for archivo in detalles:
            titulo = BeautifulSoup(_html(carpeta, archivo), "html.parser").select_one("h1").get_text(strip=True)
            assert titulo in titulos_demo, f"{archivo}: «{titulo}» no es una oferta de radar/demo.py"
        for archivo in [p for p in paginas if p == "index.html" or p.startswith("ofertas/")]:
            for link in BeautifulSoup(_html(carpeta, archivo), "html.parser").select("a.job-title"):
                assert link.get_text(strip=True) in titulos_demo

    def test_sin_rutas_ni_contactos_personales(self, sitio):
        carpeta, _ = sitio
        for archivo, texto in _textos(carpeta).items():
            assert "C:\\Users" not in texto and "C:/Users" not in texto
            for mail in re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", texto):
                assert mail.endswith(("example.com", "example.org")), f"{archivo}: {mail}"

    def test_las_respuestas_son_las_de_la_candidata_ficticia(self, sitio):
        carpeta, _ = sitio
        texto = _html(carpeta, "respuestas/index.html")
        assert demo.CANDIDATO_DEMO["zona"] in texto


class TestSitioEstatico:
    def test_paginas_pregeneradas_por_estado_y_perfil(self, sitio):
        carpeta, _ = sitio
        for perfil in db.PERFILES:
            assert (carpeta / f"ofertas/nueva-{perfil}.html").exists()
            assert (carpeta / f"hoy/{perfil}.html").exists()
        assert (carpeta / "ofertas/filtradas-todas.html").exists()
        funcional = BeautifulSoup(_html(carpeta, "ofertas/nueva-funcional.html"), "html.parser")
        titulos = {a.get_text(strip=True) for a in funcional.select("a.job-title")}
        assert titulos and titulos <= {o["titulo"] for o in demo.OFERTAS if o["perfil"] == "funcional"}

    def test_los_links_internos_son_relativos_y_existen(self, sitio):
        carpeta, paginas = sitio
        for archivo in paginas:
            sopa = BeautifulSoup(_html(carpeta, archivo), "html.parser")
            for nodo in sopa.find_all(["a", "link", "script", "img"]):
                url = nodo.get("href") or nodo.get("src")
                if not url or url.startswith(("http://", "https://", "#", "mailto:")):
                    continue
                assert not url.startswith("/"), f"{archivo}: link absoluto {url}"
                destino = (carpeta / archivo).parent / url.split("#")[0].split("?")[0]
                assert destino.resolve().exists(), f"{archivo}: {url} no existe"

    def test_los_formularios_son_de_solo_lectura(self, sitio):
        carpeta, paginas = sitio
        formularios = 0
        for archivo in paginas:
            for form in BeautifulSoup(_html(carpeta, archivo), "html.parser").find_all("form"):
                formularios += 1
                assert form.get("onsubmit") == "return false"
                assert demo_estatica.AVISO_SOLO_LECTURA in form.get_text()
                for boton in form.find_all("button"):
                    assert boton.has_attr("disabled") or "js-copy" in (boton.get("class") or [])
        assert formularios > 0

    def test_los_cambios_de_estado_rapidos_estan_deshabilitados(self, sitio):
        carpeta, _ = sitio
        sopa = BeautifulSoup(_html(carpeta, "index.html"), "html.parser")
        assert sopa.select(".js-status") and all(b.has_attr("disabled") for b in sopa.select(".js-status"))
        assert sopa.find(id="runBox") is None  # sin servidor no hay estado de búsqueda que consultar

    def test_banner_de_datos_ficticios_con_link_al_repo(self, sitio):
        carpeta, _ = sitio
        for archivo in ("index.html", "hoy/index.html", "oferta/1/index.html"):
            banner = BeautifulSoup(_html(carpeta, archivo), "html.parser").select_one(".demo-banner")
            assert "Demo con datos ficticios" in banner.get_text()
            assert banner.find("a")["href"] == demo_estatica.REPO

    def test_redirige_los_parametros_de_perfil_y_estado(self, sitio):
        carpeta, _ = sitio
        html = _html(carpeta, "index.html")
        assert "URLSearchParams(location.search)" in html and "ofertas/nueva-funcional.html" in html
        assert "radar-tema" in html  # ?tema= lo sigue resolviendo el script del panel

    def test_las_ofertas_y_los_cv_no_llevan_la_redireccion(self, sitio):
        carpeta, paginas = sitio
        assert '"funcional"' in _html(carpeta, "index.html")  # valida el perfil antes de redirigir
        for archivo in paginas:
            if not demo_estatica.es_listado(archivo):
                assert "ofertas/nueva-funcional.html" not in _html(carpeta, archivo), archivo

    def test_sirve_en_github_pages(self, sitio):
        carpeta, _ = sitio
        assert (carpeta / ".nojekyll").exists()
        assert (carpeta / "static" / "style.css").exists() and (carpeta / "cv" / "foto.svg").exists()

    def test_el_cv_principal_que_se_abre_desde_hoy_es_el_ficticio(self, sitio):
        carpeta, _ = sitio
        assert BeautifulSoup(_html(carpeta, "hoy/index.html"), "html.parser").find("a", href="../cv/principal.svg")
        assert (carpeta / "cv" / "principal.svg").read_text(encoding="utf-8") == demo.CV_PRINCIPAL_SVG


class TestRutas:
    @pytest.mark.parametrize("url, archivo", [
        ("/", "index.html"),
        ("/?estado=nueva&min=35&orden=score", "index.html"),
        ("/?estado=postulada&perfil=datos", "ofertas/postulada-datos.html"),
        ("/?perfil=funcional", "ofertas/nueva-funcional.html"),
        ("/?perfil=otro", "index.html"),
        ("/hoy", "hoy/index.html"),
        ("/hoy?perfil=soporte", "hoy/soporte.html"),
        ("/oferta/7?back=/", "oferta/7/index.html"),
        ("/oferta/7/cv", "oferta/7/cv/index.html"),
        ("/static/style.css", "static/style.css"),
        ("/cv/foto", "cv/foto.svg"),
        ("/cv/principal", "cv/principal.svg"),
        ("/config", None),
        ("/oferta/7/estado", None),
    ])
    def test_cada_url_tiene_su_archivo(self, url, archivo):
        assert demo_estatica.archivo_de(url) == archivo


class TestCarpeta:
    def test_no_borra_una_carpeta_con_archivos_que_no_es_una_exportacion(self, tmp_path):
        carpeta = tmp_path / "docs"
        carpeta.mkdir()
        (carpeta / "spec.md").write_text("importante", encoding="utf-8")
        with pytest.raises(ValueError, match="no la borro"):
            demo_estatica.exportar(carpeta)
        assert (carpeta / "spec.md").read_text(encoding="utf-8") == "importante"

    def test_no_toca_un_archivo(self, tmp_path):
        archivo = tmp_path / "notas.txt"
        archivo.write_text("x", encoding="utf-8")
        with pytest.raises(ValueError):
            demo_estatica.exportar(archivo)
        assert archivo.read_text(encoding="utf-8") == "x"

    def test_reemplaza_una_exportacion_anterior_con_una_base_propia(self, tmp_path, monkeypatch):
        carpeta = tmp_path / "_site"
        carpeta.mkdir()
        (carpeta / ".nojekyll").write_text("", encoding="utf-8")
        (carpeta / "vieja.html").write_text("vieja", encoding="utf-8")
        monkeypatch.setenv("RADAR_DB", str(tmp_path / "real.db"))
        ruta_demo = demo.RUTA_BASE
        usadas = []
        monkeypatch.setattr(demo, "preparar", lambda: usadas.append(demo.RUTA_BASE))
        monkeypatch.setattr(demo_estatica, "_recorrer", lambda cliente, destino: [])
        demo_estatica.exportar(carpeta)
        assert not (carpeta / "vieja.html").exists() and (carpeta / ".nojekyll").exists()
        assert usadas and usadas[0] != ruta_demo  # no pisa la base de un `panel --demo` abierto
        assert demo.RUTA_BASE == ruta_demo and os.environ["RADAR_DB"] == str(tmp_path / "real.db")

    @pytest.mark.parametrize("argumento, salida", [("--help", None), ("-x", 2)])
    def test_una_opcion_muestra_el_uso_sin_crear_carpetas(self, argumento, salida, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        if salida is None:
            demo_estatica.main([argumento])
        else:
            with pytest.raises(SystemExit) as fin:
                demo_estatica.main([argumento])
            assert fin.value.code == salida
        assert "Uso: python -m radar exportar-demo" in capsys.readouterr().out
        assert list(tmp_path.iterdir()) == []


@pytest.fixture(scope="module")
def workflow():
    return yaml.safe_load((RAIZ / ".github" / "workflows" / "demo-pages.yml").read_text(encoding="utf-8"))


class TestWorkflow:
    def test_exporta_y_publica_en_pages(self, workflow):
        pasos = workflow["jobs"]["armar"]["steps"]
        assert any(p.get("run") == "python -m radar exportar-demo _site" for p in pasos)
        assert any(p.get("uses", "").startswith("actions/upload-pages-artifact@") for p in pasos)
        publicar = workflow["jobs"]["publicar"]
        assert publicar["needs"] == "armar" and publicar["environment"]["name"] == "github-pages"
        assert publicar["steps"][0]["uses"].startswith("actions/deploy-pages@")

    def test_permisos_minimos_y_sin_secrets(self, workflow):
        assert workflow["permissions"] == {"contents": "read", "pages": "write", "id-token": "write"}
        assert "secrets." not in (RAIZ / ".github" / "workflows" / "demo-pages.yml").read_text(encoding="utf-8")

    def test_se_publica_cuando_cambia_config_json(self, workflow):
        assert "config.json" in workflow[True]["push"]["paths"]

    def test_se_puede_correr_a_mano(self, workflow):
        assert "workflow_dispatch" in workflow[True]  # PyYAML lee la clave «on» como True
