"""Modo oscuro: el botón está en el panel y la hoja de estilos define los mismos colores en todos los temas."""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CSS = (RAIZ / "radar" / "static" / "style.css").read_text(encoding="utf-8")
JS = (RAIZ / "radar" / "static" / "app.js").read_text(encoding="utf-8")


def _variables(bloque: str) -> set:
    return set(re.findall(r"(--[\w-]+)\s*:", bloque))


def _bloque(selector: str) -> str:
    """El contenido de la regla que empieza con `selector {` (sin reglas anidadas)."""
    inicio = CSS.index(selector + " {") + len(selector) + 2
    return CSS[inicio:CSS.index("}", inicio)]


def test_el_panel_trae_el_boton_y_aplica_el_tema_antes_de_pintar(panel):
    cliente, _, _ = panel

    html = cliente.get("/").get_data(as_text=True)

    assert 'id="themeToggle"' in html
    assert html.index("radar-tema") < html.index("style.css")  # el tema se fija antes de cargar los estilos
    assert "get(\"tema\")" in html  # ?tema=dark|light


def test_el_boton_recuerda_la_eleccion_y_sigue_al_sistema_si_no_hay_ninguna():
    assert 'localStorage.setItem("radar-tema"' in JS
    assert "prefers-color-scheme: dark" in JS


def test_el_tema_oscuro_redefine_todos_los_colores_del_claro():
    claro = _variables(_bloque(":root"))
    oscuro = _variables(_bloque(':root[data-theme="dark"]'))

    sin_redefinir = {v for v in claro - oscuro if v != "--radius"}
    # Los que no cambian de un tema al otro son a propósito (botón primario y sombras de estructura).
    assert sin_redefinir <= {"--primary-bg", "--primary-bg-hover"}


def test_el_modo_automatico_define_lo_mismo_que_el_oscuro_manual():
    manual = _variables(_bloque(':root[data-theme="dark"]'))
    inicio = CSS.index('@media (prefers-color-scheme: dark)')
    automatico = _variables(CSS[inicio:CSS.index("* { box-sizing", inicio)])

    assert automatico == manual


def test_todas_las_variables_usadas_estan_definidas():
    usadas = set(re.findall(r"var\((--[\w-]+)\)", CSS))
    definidas = _variables(_bloque(":root"))

    assert usadas <= definidas


def test_no_quedan_fondos_blancos_fijos_fuera_de_la_barra_superior():
    # Un `#fff` suelto como fondo se vería blanco en el tema oscuro; el texto blanco sobre botones de color está bien.
    fondos = re.findall(r"background:\s*#(?:fff|ffffff)\b", CSS, flags=re.IGNORECASE)

    assert fondos == []
