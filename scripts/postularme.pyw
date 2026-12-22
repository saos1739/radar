"""El acceso directo «Postularme» (lo crea crear_acceso_directo.ps1 --postularme).

Se copia fuera de la carpeta del proyecto: si está en Google Drive y Drive no está montado, así puede avisarlo. Lo demás
lo hace radar/acceso.py. Recibe la carpeta del proyecto como argumento.
"""

import sys
import traceback
from pathlib import Path


def cuadro(texto: str, reintentar: bool = False) -> bool:
    """Un cuadro de mensaje de Windows, al frente. Con `reintentar`, devuelve True si se eligió Reintentar."""
    import ctypes
    botones = 0x5 if reintentar else 0x0
    return ctypes.windll.user32.MessageBoxW(None, texto, "Postularme", botones | 0x10 | 0x10000 | 0x40000) == 4


def main(preguntar=lambda texto: cuadro(texto, reintentar=True)) -> int:
    """Espera a tener la carpeta del proyecto y le pasa la posta."""
    raiz = Path(sys.argv[1])
    while not (raiz / "radar" / "acceso.py").is_file():
        if not preguntar(f"No encuentro la carpeta del Radar:\n{raiz}\n\nSeguramente Google Drive no está abierto o "
                         "todavía no terminó de montar la unidad. Abrilo, esperá a ver la unidad en el Explorador y "
                         "elegí Reintentar."):
            return 1
    sys.path.insert(0, str(raiz))
    from radar import acceso
    return acceso.main()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # sin consola, un error inesperado se perdería
        cuadro("No pude abrir el panel por un error inesperado:\n\n" + traceback.format_exc()[-900:])
        sys.exit(1)
