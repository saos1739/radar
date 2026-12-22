"""Bumeran y Zonajobs (grupo Navent): comparten la API interna que usa su propio sitio web."""

import re
from datetime import datetime

from ..util import clean, html_to_text, http_get, http_post, norm, pause
from .base import Source

# Consultas cortas para la API searchV2 de Bumeran / Zonajobs: las frases largas devuelven 0, y también «pasante sistemas»,
# «node» y «javascript» (medido el 22/12/2026). Cubren los cuatro perfiles: desarrollo, datos, funcional y soporte.
NAVENT_QUERIES = [
    "desarrollador",
    "programador",
    "junior",
    "trainee",
    "python",
    "react",
    "full stack",
    "datos",
    "qa",
    "salesforce",
    "analista funcional",
    "analista de sistemas",
    "soporte tecnico",
    "soporte it",
]


# El estado que devuelve la ficha del aviso, la misma que usa la página del portal (medido el 22/12/2026).
ESTADOS_DE_LA_FICHA = {"activo": False, "offline": True}


class _Navent(Source):
    site_id = ""
    base_url = ""

    def cerrado(self, url: str) -> bool | None:
        """El estado del aviso según su ficha: la página responde 200 aunque haya cerrado y se arma con JavaScript."""
        aviso = re.search(r"/empleos/(\d+)", url)
        if not aviso:
            return None
        try:
            r = http_get(f"{self.base_url}/api/candidates/fichaAvisoNormalizada/{aviso.group(1)}",
                         headers={"x-site-id": self.site_id, "Referer": url})
            if self.frenada(r):
                return None
            return ESTADOS_DE_LA_FICHA.get(r.json()["aviso"]["estado"])
        except Exception as e:
            self.log(f"{self.label}: no se pudo ver si el aviso sigue abierto: {e}")
            return None

    def search(self):
        """Consulta la API que usa el propio sitio del portal (Bumeran o ZonaJobs) con las consultas cortas de
        NAVENT_QUERIES: no usa `busqueda.palabras_clave` ni las de los perfiles, porque las frases largas devuelven 0."""
        headers = {
            "x-site-id": self.site_id,
            "Content-Type": "application/json",
            "Referer": self.base_url + "/",
            "Origin": self.base_url,
        }
        seen = set()
        for kw in NAVENT_QUERIES:
            for page in range(self.pages):
                try:
                    r = http_post(
                        f"{self.base_url}/api/avisos/searchV2",
                        params={"pageSize": 25, "page": page, "sort": "RECIENTES"},
                        json={"filtros": [], "query": kw},
                        headers=headers,
                    )
                    r.raise_for_status()
                    data = r.json()
                except Exception as e:
                    self.log(f"{self.label} ('{kw}'): {e}")
                    break
                for item in data.get("content", []):
                    jid = item.get("id")
                    if not jid or jid in seen:
                        continue
                    # Filtrar solo área Tecnología/Sistemas (idArea=19) o títulos claramente IT
                    t_norm = norm(item.get("titulo") or "")
                    if item.get("idArea") != 19 and not any(
                        w in t_norm for w in ("desarroll", "program", "software", "sistemas", "python", "react", "node", "web", "datos", "data", "it ", "informatic", "fullstack", "full stack")
                    ):
                        continue
                    seen.add(jid)
                    yield self._parse(item)
                pause(self.cfg)
                total = data.get("total", 0)
                if (page + 1) * 25 >= total:
                    break

    def _parse(self, item: dict) -> dict:
        published = None
        raw = item.get("fechaHoraPublicacion") or item.get("fechaPublicacion")
        for fmt in ("%d-%m-%Y %H:%M:%S", "%d-%m-%Y"):
            try:
                published = datetime.strptime(raw, fmt).date().isoformat()
                break
            except (TypeError, ValueError):
                continue
        company = "Confidencial" if item.get("confidencial") else clean(item.get("empresa"))
        portal = (item.get("portal") or "").lower()
        label = "Zonajobs" if portal == "zonajobs" else "Bumeran" if portal == "bumeran" else self.label
        job = self.make_job(
            # Mismo ID en ambos portales: el prefijo común evita duplicados.
            external_id=item["id"],
            uid_prefix="navent",
            title=clean(item.get("titulo")),
            company=company,
            location=clean(item.get("localizacion")),
            modality=clean(item.get("modalidadTrabajo")),
            url=f"{self.base_url}/empleos/{item['id']}.html",
            description=html_to_text(item.get("detalle")),
            published_at=published,
            extra={
                "tipo_trabajo": item.get("tipoTrabajo"),
                "vacantes": item.get("cantidadVacantes"),
                "postulacion_rapida": item.get("postulacionRapida"),
                "tiene_preguntas": item.get("tienePreguntas"),
            },
        )
        job["source"] = label
        return job


class Bumeran(_Navent):
    """Avisos de Bumeran por la API que usa su propio sitio."""
    name = "bumeran"
    label = "Bumeran"
    site_id = "BMAR"
    base_url = "https://www.bumeran.com.ar"


class Zonajobs(_Navent):
    """Avisos de Zonajobs por la API que usa su propio sitio."""
    name = "zonajobs"
    label = "Zonajobs"
    site_id = "ZJAR"
    base_url = "https://www.zonajobs.com.ar"
