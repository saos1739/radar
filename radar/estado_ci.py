"""Estado entre corridas de GitHub Actions: qué ofertas ya se avisaron y qué avisos completos ya se leyeron.

Cada corrida de Actions arranca sin base de datos, así que sin esto se reenviaría todo cada día y se pedirían siempre
los mismos avisos completos. El estado es un `notificados.json` con sólo hashes y la fecha en que se vieron por última
vez (ni títulos, ni empresas, ni links, ni el estado de tus postulaciones). El workflow lo guarda en la rama huérfana
`radar-state`. Tiene dos listas:

- `notificados`: ofertas que ya te llegaron. El hash es por puesto y empresa, así no llega dos veces por dos portales.
- `leidos`: avisos completos que se leyeron y no hubo que avisar. El hash es por aviso del portal: leer el de Córdoba
  no es haber leído el de CABA.

Una entrada se olvida a los 45 días de no aparecer. Mientras el aviso siga publicado, se renueva la fecha de vez en
cuando para que no se vuelva a avisar (o a leer) sólo porque pasó el tiempo.
"""

import hashlib
import json
import os
from collections.abc import Iterable
from datetime import date, timedelta
from pathlib import Path

from .config import BASE_DIR
from .util import empresa_sin_nombre, huella_anterior

VERSION = 1
DIAS_DE_VIDA = 45
DIAS_PARA_RENOVAR = 15  # evita reescribir el archivo todos los días por una fecha


def ruta_estado() -> Path:
    """RADAR_ESTADO, o `.estado/notificados.json` dentro del repo (carpeta ignorada por git)."""
    return Path(os.environ.get("RADAR_ESTADO") or BASE_DIR / ".estado" / "notificados.json")


def hash_oferta(job) -> str:
    """Identifica una oferta entre corridas y entre portales (título + empresa).

    Si la empresa es confidencial no alcanza el título, así que se usa el identificador del portal.
    Acepta un dict o una fila de la base.
    """
    return _hash(job["fingerprint"] or "", job)


def hash_aviso(job) -> str:
    """Identifica un aviso de un portal (fuente + id), aunque el mismo puesto esté publicado en otro lado."""
    return _hash("", job)


def _hash(fp: str, job) -> str:
    clave = f"fp:{fp}" if fp and not fp.endswith("|") else f"uid:{job['source']}:{job['uid']}"
    return hashlib.sha256(clave.encode("utf-8")).hexdigest()[:16]


def _hash_anterior(job) -> str | None:
    """El hash con la huella de antes del 22/12/2026: lo que la nube ya avisó se sigue reconociendo.

    None si la empresa no tiene nombre: la huella anterior incluía «confidencial», así que dos avisos confidenciales con
    el mismo título daban el mismo hash y el segundo se tomaba como avisado. Las confidenciales ya avisadas pueden
    llegar una vez más.
    """
    if empresa_sin_nombre(job["company"]):
        return None
    return _hash(huella_anterior(job["title"] or "", job["company"] or ""), job)


class Estado:
    """Qué ofertas ya se avisaron y qué avisos ya se leyeron desde GitHub Actions (hash → fecha); sabe si cambió desde
    que se cargó."""

    def __init__(self, notificados: dict[str, str] | None = None, leidos: dict[str, str] | None = None):
        self.notificados: dict[str, str] = dict(notificados or {})
        self.leidos: dict[str, str] = dict(leidos or {})
        self._original = self._copia()

    def _copia(self) -> tuple:
        return dict(self.notificados), dict(self.leidos)

    @classmethod
    def cargar(cls, ruta: Path | None = None) -> "Estado":
        """Estado guardado, o uno vacío si todavía no hay (primera corrida). Un archivo roto es un error."""
        ruta = ruta or ruta_estado()
        if not ruta.exists():
            return cls()
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            notificados = datos["notificados"]
            leidos = datos.get("leidos", {})  # los estados anteriores al 22/12/2026 no lo tienen
            if not isinstance(notificados, dict) or not isinstance(leidos, dict):
                raise TypeError("notificados o leidos no es un objeto")
        except (ValueError, KeyError, TypeError) as e:
            raise ValueError(f"El archivo de estado {ruta} está dañado ({e}); revisalo antes de seguir "
                             "para no reenviar todas las ofertas.") from None
        return cls(notificados, leidos)

    def ya_avisada(self, job, hoy: date | None = None) -> bool:
        """True si la oferta ya se avisó. Si todavía está publicada, renueva su fecha cuando se está por vencer."""
        hoy = hoy or date.today()
        h = hash_oferta(job)
        visto = self.notificados.get(h)
        if visto is None:
            anterior = _hash_anterior(job)
            visto = self.notificados.get(anterior) if anterior else None
            if visto is None:
                return False
            self.notificados[h] = visto  # pasa a la huella nueva; la anterior se poda sola a los 45 días
        if (hoy - date.fromisoformat(visto)).days >= DIAS_PARA_RENOVAR:
            self.notificados[h] = hoy.isoformat()
        return True

    def ya_leida(self, job, hoy: date | None = None) -> bool:
        """True si el aviso completo ya se leyó y no hubo que avisar. Si sigue publicado, renueva su fecha."""
        hoy = hoy or date.today()
        h = hash_aviso(job)
        visto = self.leidos.get(h)
        if visto is None:
            return False
        if (hoy - date.fromisoformat(visto)).days >= DIAS_PARA_RENOVAR:
            self.leidos[h] = hoy.isoformat()
        return True

    def registrar_leidos(self, jobs: Iterable, hoy: date | None = None) -> None:
        """Anota como leídos estos avisos (dicts o filas de la base)."""
        fecha = (hoy or date.today()).isoformat()
        for job in jobs:
            self.leidos[hash_aviso(job)] = fecha

    def registrar(self, jobs: Iterable, hoy: date | None = None) -> None:
        """Anota como avisadas estas ofertas (dicts o filas de la base)."""
        fecha = (hoy or date.today()).isoformat()
        for job in jobs:
            self.notificados[hash_oferta(job)] = fecha

    def podar(self, hoy: date | None = None) -> int:
        """Borra las entradas de más de 45 días. Devuelve cuántas borró."""
        limite = ((hoy or date.today()) - timedelta(days=DIAS_DE_VIDA)).isoformat()
        borradas = 0
        for entradas in (self.notificados, self.leidos):
            vencidas = [h for h, visto in entradas.items() if visto < limite]
            for h in vencidas:
                del entradas[h]
            borradas += len(vencidas)
        return borradas

    def guardar(self, ruta: Path | None = None) -> bool:
        """Escribe el archivo sólo si hubo cambios (así el workflow no hace commits vacíos)."""
        if self._copia() == self._original:
            return False
        ruta = ruta or ruta_estado()
        ruta.parent.mkdir(parents=True, exist_ok=True)
        contenido = {"version": VERSION, "notificados": dict(sorted(self.notificados.items())),
                     "leidos": dict(sorted(self.leidos.items()))}
        temporal = ruta.with_suffix(".tmp")
        temporal.write_text(json.dumps(contenido, indent=1) + "\n", encoding="utf-8")
        temporal.replace(ruta)
        self._original = self._copia()
        return True
