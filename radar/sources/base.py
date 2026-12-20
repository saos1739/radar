"""Clase base para las fuentes."""

from ..scoring import palabras_clave_perfiles
from ..util import fingerprint


class Source:
    """Una fuente de ofertas: `search` las lista y, si `needs_detail`, `fetch_detail` completa cada una."""
    name = "base"
    label = "Base"
    needs_detail = False  # True si el listado no trae la descripción completa

    def __init__(self, cfg: dict, log):
        self.cfg = cfg
        self.log = log
        # Las búsquedas de los perfiles «funcional» y «soporte» se suman solas cuando están habilitados.
        self.keywords = list(dict.fromkeys(cfg["busqueda"]["palabras_clave"] + palabras_clave_perfiles(cfg)))
        self.pages = max(1, int(cfg["busqueda"].get("paginas_por_palabra", 1)))

    def search(self):
        """Generador de ofertas (dict)."""
        raise NotImplementedError

    def fetch_detail(self, job: dict) -> dict:
        """Completa descripción/extra de una oferta. Devuelve el job actualizado."""
        return job

    def make_job(self, external_id, title, company="", location="", url="", description="",
                 modality="", published_at=None, salary=None, extra=None, uid_prefix=None) -> dict:
        """Arma la oferta en el formato común que guardan la base y el scoring."""
        company = company or ""
        return {
            "uid": f"{uid_prefix or self.name}:{external_id}",
            "source": self.label,
            "title": (title or "").strip(),
            "company": company.strip(),
            "location": (location or "").strip(),
            "url": url,
            "description": description or "",
            "modality": modality or "",
            "published_at": published_at,
            "salary": salary,
            "extra": extra or {},
            "fingerprint": fingerprint(title or "", company),
        }
