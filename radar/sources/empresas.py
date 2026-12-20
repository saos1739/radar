"""Empresas: avisos publicados directamente por cada empresa en Greenhouse, Lever o Ashby.

Los tres sistemas tienen una API pública y oficial de avisos (JSON, sin login):
- Greenhouse: https://developers.greenhouse.io/job-board.html
- Lever: https://github.com/lever/postings-api
- Ashby: https://developers.ashbyhq.com/docs/public-job-posting-api

La lista de empresas sale de `busqueda.empresas` en config.json: [{"nombre", "ats", "slug"}].
"""

import html
from datetime import datetime

from ..util import html_to_text, http_get, norm, pause
from .base import Source

# Solo se guardan avisos cuya ubicación admite Argentina; el resto lo decide el scoring.
UBICACIONES_VALIDAS = [
    "argentina", "buenos aires", "caba", "latam", "latin america", "latinoamerica",
    "america latina", "south america", "sudamerica", "anywhere", "worldwide",
]
MODALIDAD = {
    "remote": "Remoto", "hybrid": "Híbrido", "on-site": "Presencial", "onsite": "Presencial",
}
JORNADA_ASHBY = {
    "FullTime": "Full time", "PartTime": "Part time", "Contract": "Contrato", "Intern": "Pasantía",
    "Temporary": "Temporal",
}


def ubicacion_valida(*textos: str) -> bool:
    """True si alguno de los textos menciona Argentina, Buenos Aires/CABA, LATAM o remoto global."""
    texto = norm(" ".join(t for t in textos if t))
    return any(clave in texto for clave in UBICACIONES_VALIDAS)


class Empresas(Source):
    """Avisos de las empresas de `busqueda.empresas` por las APIs públicas de Greenhouse, Lever y Ashby."""
    name = "empresas"
    label = "Empresas (Greenhouse · Lever · Ashby)"

    def search(self):
        """Lee los avisos de cada empresa configurada; una que falla se saltea y si fallan todas, la fuente falla."""
        empresas = self.cfg["busqueda"].get("empresas", [])
        lectores = {"greenhouse": self._greenhouse, "lever": self._lever, "ashby": self._ashby}
        fallidas = 0
        for i, empresa in enumerate(empresas):
            if i:
                pause(self.cfg)
            nombre = empresa.get("nombre") or empresa.get("slug", "")
            leer = lectores.get(empresa.get("ats", ""))
            try:
                if not leer:
                    raise ValueError(f"ATS desconocido «{empresa.get('ats')}»")
                yield from leer(empresa["slug"], nombre)
            except Exception as e:  # una empresa caída no corta la búsqueda
                fallidas += 1
                self.log(f"   {nombre}: {e}")
        if empresas and fallidas == len(empresas):
            raise RuntimeError("no respondió ninguna de las empresas configuradas")

    def _json(self, url: str, **params):
        r = http_get(url, params=params or None)
        r.raise_for_status()
        return r.json()

    def _greenhouse(self, slug: str, nombre: str):
        data = self._json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", content="true")
        for item in data.get("jobs", []):
            lugar = (item.get("location") or {}).get("name", "")
            if not ubicacion_valida(lugar):
                continue
            yield self.make_job(
                external_id=f"{slug}:{item['id']}",
                uid_prefix="empresas-greenhouse",
                title=item.get("title"),
                company=item.get("company_name") or nombre,
                location=lugar,
                url=item.get("absolute_url", ""),
                # Greenhouse manda el HTML escapado dos veces (&lt;p&gt;).
                description=html_to_text(html.unescape(item.get("content") or "")),
                published_at=(item.get("first_published") or item.get("updated_at") or "")[:10] or None,
                extra={"ats": "greenhouse"},
            )

    def _lever(self, slug: str, nombre: str):
        for item in self._json(f"https://api.lever.co/v0/postings/{slug}", mode="json"):
            cat = item.get("categories") or {}
            lugar = cat.get("location", "")
            pais = "Argentina" if item.get("country") == "AR" else ""
            if not ubicacion_valida(lugar, " ".join(cat.get("allLocations") or []), pais):
                continue
            partes = [item.get("descriptionPlain") or item.get("descriptionBodyPlain") or ""]
            for lista in item.get("lists") or []:
                partes.append(f"{lista.get('text', '')}\n{html_to_text(lista.get('content', ''))}")
            partes.append(item.get("additionalPlain") or "")
            creado = item.get("createdAt")
            yield self.make_job(
                external_id=f"{slug}:{item['id']}",
                uid_prefix="empresas-lever",
                title=item.get("text"),
                company=nombre,
                location=f"{lugar}, {pais}" if pais and "argentin" not in norm(lugar) else lugar,
                url=item.get("hostedUrl", ""),
                description="\n\n".join(p.strip() for p in partes if p and p.strip()),
                modality=MODALIDAD.get(item.get("workplaceType", ""), ""),
                published_at=datetime.fromtimestamp(int(creado) / 1000).date().isoformat() if creado else None,
                salary=item.get("salaryDescriptionPlain") or None,
                extra={"ats": "lever", "jornada": cat.get("commitment")},
            )

    def _ashby(self, slug: str, nombre: str):
        data = self._json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
        for item in data.get("jobs", []):
            if item.get("isListed") is False:
                continue
            lugares = [item.get("location", "")] + [s.get("location", "") for s in item.get("secondaryLocations") or []]
            pais = ((item.get("address") or {}).get("postalAddress") or {}).get("addressCountry", "")
            if not ubicacion_valida(*lugares, pais if pais == "Argentina" else ""):
                continue
            jornada = JORNADA_ASHBY.get(item.get("employmentType", ""), item.get("employmentType"))
            descripcion = item.get("descriptionPlain") or html_to_text(item.get("descriptionHtml", ""))
            yield self.make_job(
                external_id=f"{slug}:{item['id']}",
                uid_prefix="empresas-ashby",
                title=item.get("title"),
                company=nombre,
                location=" / ".join(lugar for lugar in lugares if lugar),
                url=item.get("jobUrl", ""),
                description=f"Jornada: {jornada}\n\n{descripcion}" if jornada else descripcion,
                modality=MODALIDAD.get(norm(item.get("workplaceType", "")), ""),
                published_at=(item.get("publishedAt") or "")[:10] or None,
                extra={"ats": "ashby", "jornada": jornada},
            )
