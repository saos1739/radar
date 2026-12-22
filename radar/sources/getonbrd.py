"""Get on Board: API pública oficial (https://www.getonbrd.com/api/v0)."""

import json
from datetime import datetime

from ..util import html_to_text, http_get, pause
from .base import Source

API = "https://www.getonbrd.com/api/v0"
MODALIDAD = {
    "fully_remote": "Remoto",
    "remote_local": "Remoto (local)",
    "hybrid": "Híbrido",
    "no_remote": "Presencial",
}
SENIORITY = {1: "Sin experiencia", 2: "Junior", 3: "Semi Senior", 4: "Senior", 5: "Expert"}

# Los remotos vienen con `countries: ["Remote"]`: los países que aceptan están en `location_tenants` y las regiones en
# `location_regions` (sólo ids si no se piden con `expand`; verificado contra la API el 20/12/2026).
EXPAND = json.dumps(["company", "location_regions", "location_tenants", "location_cities"])
REGIONES_CON_ARGENTINA = {"south_america"}
MODALIDADES_REMOTAS = {"fully_remote", "remote_local"}


class GetOnBoard(Source):
    """API pública de Get on Board: búsqueda por términos junior/trainee fijos (no usa `busqueda.palabras_clave`) y por
    las categorías de `busqueda.getonbrd_categorias`. Toma los avisos de Argentina y los remotos que la aceptan."""
    name = "getonbrd"
    label = "Get on Board"

    def search(self):
        """Busca por términos junior/trainee y después recorre las categorías configuradas, sin repetir avisos."""
        b = self.cfg["busqueda"]
        seen_ids = set()

        # 1. Búsqueda específica con términos Junior / Trainee
        search_terms = ["junior", "trainee", "developer junior", "desarrollador junior"]
        for term in search_terms:
            for page in range(1, 3):
                try:
                    r = http_get(f"{API}/search/jobs",
                                 params={"query": term, "per_page": 50, "page": page,
                                         "expand": EXPAND})
                    if r.status_code != 200:
                        self.log(f"Get on Board search '{term}': respondió {r.status_code}")
                        break
                    data = r.json()
                    for item in data.get("data", []):
                        jid = item.get("id")
                        if jid and jid not in seen_ids:
                            seen_ids.add(jid)
                            job = self._parse(item)
                            if job:
                                yield job
                    if page >= data.get("meta", {}).get("total_pages", 1):
                        break
                    pause(self.cfg)
                except Exception as e:
                    self.log(f"Get on Board search '{term}': {e}")
                    break

        # 2. Categorías de config.json (programación, datos, DevOps y soporte); `_parse` deja afuera los Semi Senior o más
        for cat in b.get("getonbrd_categorias", ["programming"]):
            for page in range(1, int(b.get("getonbrd_paginas", 2)) + 1):
                try:
                    r = http_get(f"{API}/categories/{cat}/jobs",
                                 params={"per_page": 50, "page": page,
                                         "expand": EXPAND})
                    if r.status_code != 200:
                        self.log(f"Get on Board category '{cat}': respondió {r.status_code} (¿la categoría existe?)")
                        break
                    data = r.json()
                    for item in data.get("data", []):
                        jid = item.get("id")
                        if jid and jid not in seen_ids:
                            seen_ids.add(jid)
                            job = self._parse(item)
                            if job:
                                yield job
                    if page >= data.get("meta", {}).get("total_pages", 1):
                        break
                    pause(self.cfg)
                except Exception as e:
                    self.log(f"Get on Board category '{cat}': {e}")
                    break

    def _parse(self, item: dict):
        a = item.get("attributes", {})
        sen_id = int(a.get("seniority", {}).get("data", {}).get("id") or 0) or None
        # Descartar de antemano si el portal lo categoriza como Semi Senior, Senior o Expert
        if sen_id in (3, 4, 5):
            return None

        rm = a.get("remote_modality")
        lugar = _lugar(a)
        if lugar is None:
            return None
        location, countries = lugar

        try:
            company = a["company"]["data"]["attributes"]["name"]
        except (KeyError, TypeError):
            company = ""
        parts = [
            a.get("description_headline") and f"{a['description_headline']}",
            html_to_text(a.get("description")),
            a.get("functions_headline") and f"\n{a['functions_headline']}",
            html_to_text(a.get("functions")),
            a.get("desirable_headline") and f"\n{a['desirable_headline']}",
            html_to_text(a.get("desirable")),
            a.get("benefits_headline") and f"\n{a['benefits_headline']}",
            html_to_text(a.get("benefits")),
        ]
        salary = None
        if a.get("min_salary") or a.get("max_salary"):
            salary = f"USD {a.get('min_salary') or '?'} – {a.get('max_salary') or '?'} / mes"
        published = None
        if a.get("published_at"):
            published = datetime.fromtimestamp(a["published_at"]).date().isoformat()
        return self.make_job(
            external_id=item["id"],
            title=a.get("title"),
            company=company,
            location=location,
            modality=MODALIDAD.get(rm, rm or ""),
            url=item.get("links", {}).get("public_url", ""),
            description="\n".join(p for p in parts if p),
            published_at=published,
            salary=salary,
            extra={
                "seniority_id": sen_id,
                "nivel": SENIORITY.get(sen_id),
                "countries": countries,
                "remote_modality": rm,
                "paises_aceptados": _nombres(a.get("location_tenants")),
                "regiones": _nombres(a.get("location_regions")),
                "postulantes": a.get("applications_count"),
            },
        )


def _items(campo) -> list:
    """Los elementos de una relación expandida (`{"data": [...]}`) o de una lista suelta."""
    datos = campo.get("data") if isinstance(campo, dict) else campo
    return [d for d in datos or [] if isinstance(d, dict)]


def _nombres(campo) -> list:
    """Nombres de una relación expandida (países o regiones), estén en `attributes` o sueltos."""
    return [n for n in ((d.get("attributes") or d).get("name") for d in _items(campo)) if n]


def _lugar(a: dict) -> tuple | None:
    """(ubicación legible, países para el scoring) si el aviso se puede tomar desde Argentina; None si no.

    Entra lo presencial o híbrido en Argentina y lo remoto que acepta Argentina (entre los países o con la región
    Sudamérica) o que no pone restricción de país. Para los remotos, `countries` lleva Argentina: así el scoring no
    lo toma como «remoto desde el exterior sin aclarar que acepta Argentina».
    """
    countries = a.get("countries") or []
    if "Argentina" in countries:
        return ", ".join(c for c in countries if c != "Remote") or "Argentina", countries
    if a.get("remote_modality") not in MODALIDADES_REMOTAS and "Remote" not in countries:
        return None
    paises = _nombres(a.get("location_tenants"))
    regiones = {d.get("id") for d in _items(a.get("location_regions"))}
    if "Argentina" in paises:
        resto = [p for p in paises if p != "Argentina"]
        mas = f" y {len(resto) - 3} más" if len(resto) > 3 else ""
        return "Remoto: " + ", ".join(["Argentina", *resto[:3]]) + mas, paises
    if regiones & REGIONES_CON_ARGENTINA:
        return "Remoto: Sudamérica", ["Argentina"]
    if not paises and not regiones and not _items(a.get("location_cities")):
        return "Remoto (cualquier país)", ["Argentina"]
    return None
