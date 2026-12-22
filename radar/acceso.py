"""Lo que hace el acceso directo «Postularme»: abrir el panel real en la vista «Hoy», sin consola.

Lo llama `scripts/postularme.pyw` (la copia que `scripts/crear_acceso_directo.ps1 --postularme` deja en la PC). Si el
panel está apagado lo prende con `scripts/iniciar_radar.ps1`, el mismo del arranque automático; si está abierto usa ese;
y si corre código viejo, reinicia sólo ese proceso. Usa nada más que la biblioteca estándar.
"""

import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from . import version

APP = "radar-de-empleo"  # lo que contesta /api/version, para no confundir el panel con otro programa
PUERTO = 5050
URL = f"http://127.0.0.1:{PUERTO}"
ESPERA_SEG = 180  # la primera vez, o si cambiaron las dependencias, el lanzador instala antes de prender
TITULO = "Postularme"


class Falla(Exception):
    """Algo que impide abrir el panel, con el texto para mostrar."""


def registro() -> Path:
    """Dónde queda la salida del panel que prende el acceso."""
    return Path(os.environ.get("LOCALAPPDATA") or version.BASE_DIR) / "RadarEmpleo" / "postularme.log"


def avisar(texto: str, error: bool = True) -> None:
    """Muestra un cuadro de mensaje de Windows (no hay consola donde escribir)."""
    if sys.platform != "win32":
        print(texto)
        return
    import ctypes
    icono = 0x10 if error else 0x40
    ctypes.windll.user32.MessageBoxW(None, texto, TITULO, icono | 0x10000 | 0x40000)  # al frente y encima de todo


def ya_hay_otro() -> bool:
    """True si otro doble clic todavía está abriendo el panel (Windows suelta la marca cuando ese proceso termina)."""
    if sys.platform != "win32":
        return False
    import ctypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW(None, False, "RadarDeEmpleoPostularme")
    return ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS


def consultar() -> dict | None:
    """Qué versión corre en el puerto del panel: None si nadie responde y {} si responde sin decirla (código viejo)."""
    try:
        with urllib.request.urlopen(f"{URL}/api/version", timeout=5) as r:
            datos = json.load(r)
    except urllib.error.HTTPError:
        return {}
    except (OSError, ValueError) as e:
        return {} if isinstance(e, ValueError) else None
    return datos if isinstance(datos, dict) and datos.get("app") == APP else {}


def escucha_alguien(puerto: int) -> bool:
    """True si algún programa atiende ese puerto en esta PC."""
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", puerto)) == 0


def es_panel(comando: str | None) -> bool:
    """True si la línea de comandos es la del panel real: `python -m radar [panel]`, nunca la demo."""
    return bool(re.search(r"-m\s+radar(\s+panel\b|\s*$)", comando or "")) and "--demo" not in comando


def quien_escucha() -> dict | None:
    """El proceso que usa el puerto del panel (`pid`, `nombre`, `comando`), o None si está libre."""
    consulta = (
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
        f"$c = Get-NetTCPConnection -LocalPort {PUERTO} -State Listen -ErrorAction SilentlyContinue | "
        "Select-Object -First 1; if ($c) { $p = Get-CimInstance Win32_Process -Filter "
        "\"ProcessId=$($c.OwningProcess)\"; @{pid = $c.OwningProcess; nombre = $p.Name; comando = $p.CommandLine} | "
        "ConvertTo-Json -Compress }")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", consulta], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"pid": None, "nombre": "otro programa", "comando": None} if escucha_alguien(PUERTO) else None


def cerrar(pid: int) -> None:
    """Termina ese proceso y espera a que suelte el puerto."""
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    except OSError as e:
        raise Falla(f"El panel abierto corre código viejo y no lo pude cerrar ({e}). Reiniciá la PC y volvé a "
                    "probar.") from e
    for _ in range(20):
        if not escucha_alguien(PUERTO):
            return
        time.sleep(0.25)


def encender() -> subprocess.Popen:
    """Prende el panel sin ventana, con el lanzador de siempre (que también instala lo que falte)."""
    registro().parent.mkdir(parents=True, exist_ok=True)
    with open(registro(), "w", encoding="utf-8") as salida:
        return subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
             str(version.BASE_DIR / "scripts" / "iniciar_radar.ps1")],
            cwd=version.BASE_DIR, env={**os.environ, "RADAR_SIN_NAVEGADOR": "1"}, stdin=subprocess.DEVNULL,
            stdout=salida, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _final_del_registro() -> str:
    try:
        lineas = registro().read_text(encoding="utf-8", errors="replace").split("\n")
    except OSError:
        return ""
    return "\n".join([linea.strip() for linea in lineas if linea.strip()][-4:])


def esperar(lanzador: subprocess.Popen) -> None:
    """Espera a que el panel responda; si no lo logra, explica por qué."""
    limite = time.monotonic() + ESPERA_SEG
    while consultar() is None:
        if lanzador.poll() is not None:
            if consultar() is not None:  # lo prendió el arranque automático al mismo tiempo
                return
            raise Falla(f"El panel no pudo arrancar:\n\n{_final_del_registro()}\n\nEl detalle está en {registro()}")
        if time.monotonic() >= limite:
            raise Falla(f"El panel no respondió después de {ESPERA_SEG} segundos.\n\nEl detalle está en {registro()}")
        time.sleep(0.5)


def _liberar_puerto(estado: dict | None) -> bool:
    """Cierra el panel viejo que usa el puerto. False si conviene dejarlo; Falla si el puerto es de otro programa."""
    for _ in range(3):
        proceso = quien_escucha()
        if not proceso:
            return True
        if not es_panel(proceso["comando"]):
            raise Falla(f"El puerto {PUERTO} lo está usando otro programa: {proceso['nombre']} "
                        f"(PID {proceso['pid'] or 'desconocido'}).\n\nCerralo y volvé a hacer doble clic.")
        if (estado or {}).get("preparando"):
            avisar("El panel está armando los CV del día y corre una versión anterior del código, así que lo abro como "
                   "está. Cuando termine, volvé a hacer doble clic para actualizarlo.", error=False)
            return False
        cerrar(proceso["pid"])
    raise Falla(f"No pude liberar el puerto {PUERTO}. Reiniciá la PC y volvé a probar.")


def abrir() -> None:
    """Deja andando el panel con el código actual y lo abre en «Hoy»."""
    estado = consultar()
    if not estado or estado.get("huella") != version.huella_codigo():
        if _liberar_puerto(estado):
            esperar(encender())
    webbrowser.open(f"{URL}/hoy")


def main() -> int:
    """Lo que corre el acceso directo. Devuelve 1 si no pudo abrir el panel (y muestra por qué)."""
    if ya_hay_otro():
        return 0
    try:
        abrir()
    except Falla as e:
        avisar(str(e))
        return 1
    return 0
