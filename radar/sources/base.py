"""Clase base para las fuentes."""

from ..scoring import palabras_clave_perfiles
from ..util import fingerprint, http_get


class Source:
    """Una fuente de ofertas: `search` las lista y, si `needs_detail`, `fetch_detail` completa cada una."""
    name = "base"
    label = "Base"
    needs_detail = False  # True si el listado no trae la descripción completa
    consulta_cierre = True  # False si no se le pregunta al portal si un aviso cerró
    blocked = False  # True si el portal frenó los pedidos: el runner no le pide más avisos en esta búsqueda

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

    def cerrado(self, url: str) -> bool | None:
        """True si el aviso ya no recibe postulaciones, False si sigue abierto y None si no se sabe.

        Mira la página pública del aviso, sin iniciar sesión. Que ya no exista (404 o 410) es la señal común; cada portal
        suma la suya en `_pagina_cerrada`.
        """
        try:
            r = http_get(url)
        except Exception as e:
            self.log(f"{self.label}: no se pudo ver si el aviso sigue abierto: {e}")
            return None
        if self.frenada(r):
            return None
        if r.status_code in (404, 410):
            return True
        return self._pagina_cerrada(r) if r.status_code == 200 else None

    def _pagina_cerrada(self, respuesta) -> bool | None:
        """Lo mismo que `cerrado`, con la página del aviso ya bajada."""
        return None

    def frenada(self, respuesta) -> bool:
        """True si el portal frenó los pedidos (403 o 429): conviene parar y seguir en la próxima búsqueda."""
        if respuesta.status_code in (403, 429):
            self.blocked = True
            self.log(f"{self.label} frenó los pedidos de avisos ({respuesta.status_code}): siguen en la próxima.")
        return self.blocked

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
