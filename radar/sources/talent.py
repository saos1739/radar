"""Talent.com Argentina (https://ar.talent.com): agregador masivo de vacantes."""

import re

from bs4 import BeautifulSoup

from ..scoring import DESC_INCOMPLETA, DESC_PARCIAL
from ..util import clean, http_get, norm, pause, relative_date
from .base import Source

BASE_URL = "https://ar.talent.com"
SELECTOR_DESCRIPCION = "div[class*='styles_jobDescriptionContainer'], div[class*='job__description']"

# «Remoto» que habla de la tarea y no de la modalidad («brindar soporte remoto», «acceso remoto a servidores»): se borra
# antes de buscar la modalidad en el comienzo del aviso.
REMOTO_DE_LA_TAREA = re.compile(
    r"\b(?:soporte|asistencia|acceso|accesos|conexion|conexiones|escritorio|control|monitoreo|administracion)"
    r"\s+(?:tecnico\s+)?remot[oa]s?\b")


def modalidad_del_aviso(texto: str) -> str:
    """La modalidad que el aviso nombra en sus primeros 300 caracteres («Remoto», «Híbrido», «Presencial»), o ""."""
    comienzo = REMOTO_DE_LA_TAREA.sub(" ", norm(texto))[:300]
    for mod, nombre in (("remoto", "Remoto"), ("hibrido", "Híbrido"), ("presencial", "Presencial")):
        if mod in comienzo:
            return nombre
    return ""


class Talent(Source):
    """Listado HTML de Talent.com Argentina; la descripción sale de la página del aviso.

    La tarjeta del listado trae solo un fragmento del aviso: la oferta queda marcada como «descripción parcial» (el
    filtro decide con el título y la zona) hasta que `fetch_detail` baja el aviso completo.
    """
    name = "talent"
    label = "Talent.com"
    needs_detail = True

    def search(self):
        """Recorre las páginas de resultados de cada palabra clave en Talent."""
        seen_ids = set()
        for kw in self.keywords:
            for page in range(1, self.pages + 1):
                params = {
                    "k": kw,
                    "l": "Buenos Aires, Argentina",
                }
                if page > 1:
                    params["p"] = page

                try:
                    r = http_get(f"{BASE_URL}/jobs", params=params)
                    if r.status_code != 200:
                        break
                    soup = BeautifulSoup(r.text, "html.parser")
                    cards = soup.select("[class*='JobCard_card__']")
                    if not cards:
                        break

                    found_on_page = 0
                    for card in cards:
                        job = self._parse_card(card)
                        if job and job["uid"] not in seen_ids:
                            seen_ids.add(job["uid"])
                            found_on_page += 1
                            yield job

                    pause(self.cfg)
                    if found_on_page == 0 or len(cards) < 10:
                        break
                except Exception as e:
                    self.log(f"Talent.com ('{kw}'): {e}")
                    break

    def _parse_card(self, card) -> dict | None:
        title_el = card.select_one("[class*='JobCard_title__']")
        link_el = card.select_one("a[href*='/view?id=']")
        if not title_el or not link_el:
            return None

        href = link_el.get("href", "")
        url = BASE_URL + href if href.startswith("/") else href

        m_id = re.search(r"id=([a-zA-Z0-9]+)", url)
        ext_id = m_id.group(1) if m_id else url

        comp_el = card.select_one("[class*='JobCard_company__']")
        loc_el = card.select_one("[class*='JobCard_location__']")
        date_el = card.select_one("[class*='JobCard_timeText__']")
        snip_el = card.select_one("[class*='JobCard_snippet__']")

        date_text = date_el.get_text(strip=True) if date_el else ""
        date_text = re.sub(r"^.*?actualizaci[oó]n:\s*", "", date_text, flags=re.IGNORECASE)

        return self.make_job(
            external_id=ext_id,
            title=clean(title_el.get_text()),
            company=clean(comp_el.get_text()) if comp_el else "",
            location=clean(loc_el.get_text()) if loc_el else "Buenos Aires, Argentina",
            url=url,
            description=clean(snip_el.get_text(" ", strip=True)) if snip_el else "",
            published_at=relative_date(date_text),
            extra={DESC_PARCIAL: True},
        )

    def _pagina_cerrada(self, respuesta) -> bool:
        """Talent.com responde 404 cuando el aviso no acepta más postulaciones: si la página está, sigue abierto."""
        return False

    def fetch_detail(self, job: dict) -> dict:
        """Completa la descripción con la página pública del aviso.

        Si no se consigue (aviso vencido, error, página sin la descripción), queda el fragmento del listado y la oferta
        se marca «descripción incompleta»: el filtro no la descarta por lo que falta del aviso.
        """
        texto = ""
        try:
            r = http_get(job["url"])
            if self.frenada(r):
                return job
            if r.status_code == 200:
                desc_el = BeautifulSoup(r.text, "html.parser").select_one(SELECTOR_DESCRIPCION)
                if desc_el:
                    for tag in desc_el.select("script, style"):
                        tag.decompose()
                    texto = clean(desc_el.get_text("\n", strip=True))
        except Exception as e:
            self.log(f"Talent.com detalle ({job.get('url')}): {e}")

        extra = {k: v for k, v in (job.get("extra") or {}).items() if k not in (DESC_PARCIAL, DESC_INCOMPLETA)}
        if texto:
            job["description"] = texto
            job["modality"] = modalidad_del_aviso(texto) or job.get("modality", "")
        else:
            extra[DESC_INCOMPLETA] = True
        job["extra"] = extra
        return job
