"""Los dos README (español e inglés) se enlazan entre sí y no se desfasan en lo verificable."""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
README_ES = (RAIZ / "README.md").read_text(encoding="utf-8")
README_EN = (RAIZ / "README.en.md").read_text(encoding="utf-8")


def _comandos(texto: str) -> set[str]:
    return set(re.findall(r"python -m radar [a-z-]+", texto))


def _imagenes(texto: str) -> list[str]:
    return re.findall(r"!\[[^\]]*\]\(([^)]+)\)", texto)


def test_cada_readme_enlaza_al_otro():
    assert "(README.en.md)" in README_ES
    assert "(README.md)" in README_EN


def test_el_readme_en_ingles_trae_los_mismos_comandos():
    assert _comandos(README_EN) == _comandos(README_ES)


def test_los_dos_readme_muestran_las_mismas_capturas_y_existen():
    assert _imagenes(README_EN) == _imagenes(README_ES)
    for ruta in _imagenes(README_EN):
        if not ruta.startswith(("http://", "https://")):  # el badge de los tests es remoto
            assert (RAIZ / ruta).is_file(), ruta


def test_los_links_relativos_del_readme_en_ingles_existen():
    for destino in re.findall(r"\]\(([^)#]+)\)", README_EN):
        if destino.startswith(("http://", "https://")):
            continue
        assert (RAIZ / destino).exists(), destino


def test_los_dos_readme_dicen_que_el_resumen_llega_por_mail_y_whatsapp_es_opcional():
    assert "resumen diario por **mail**; WhatsApp es un canal opcional" in README_ES
    assert "daily summary by **email**; WhatsApp is an optional channel" in README_EN
    assert "### Avisos por WhatsApp (opcional)" in README_ES
    assert "### WhatsApp notifications (optional)" in README_EN
    assert "mail y WhatsApp**" not in README_ES and "email and WhatsApp" not in README_ES + README_EN
