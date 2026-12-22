"""Los lanzadores de Windows: sin rutas ni datos personales, y los scripts de PowerShell con sintaxis válida."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
LANZADORES = [*RAIZ.glob("*.bat"), *RAIZ.glob("scripts/*.ps1"), *RAIZ.glob("scripts/*.pyw")]


def test_hay_lanzadores():
    nombres = {a.name for a in LANZADORES}
    assert {"iniciar_radar.bat", "buscar_ofertas.bat", "resumen_diario.bat",
            "iniciar_radar.ps1", "crear_acceso_directo.ps1", "postularme.pyw"} <= nombres


@pytest.mark.parametrize("archivo", LANZADORES, ids=lambda a: a.name)
def test_sin_rutas_ni_datos_personales(archivo):
    texto = archivo.read_text(encoding="utf-8").lower()
    for prohibido in ("c:\\users\\", "santiago", "rojas", "gmail"):
        assert prohibido not in texto, f"{archivo.name} contiene «{prohibido}»"


@pytest.mark.parametrize("archivo", [a for a in LANZADORES if a.suffix == ".ps1"], ids=lambda a: a.name)
def test_los_ps1_son_ascii(archivo):
    """Windows PowerShell 5.1 lee mal los acentos de un .ps1 sin BOM."""
    archivo.read_bytes().decode("ascii")


@pytest.mark.skipif(sys.platform != "win32" or not shutil.which("powershell"), reason="solo en Windows")
@pytest.mark.parametrize("archivo", [a for a in LANZADORES if a.suffix == ".ps1"], ids=lambda a: a.name)
def test_los_ps1_tienen_sintaxis_valida(archivo):
    comando = ("$e = $null; [void][System.Management.Automation.Language.Parser]::ParseFile("
               f"'{archivo}', [ref]$null, [ref]$e); exit $e.Count")
    resultado = subprocess.run(["powershell", "-NoProfile", "-Command", comando], capture_output=True, text=True)
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr


def test_el_icono_existe_y_es_un_ico():
    cabecera = (RAIZ / "scripts" / "radar.ico").read_bytes()[:4]
    assert cabecera == b"\x00\x00\x01\x00"
