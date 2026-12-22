"""Ofertas repetidas: el mismo aviso guardado más de una vez se ve una sola vez en el panel y en el mail.

`db.find_duplicate` une lo que llega con la misma huella (puesto + empresa). Acá se agrupa lo que se le escapa: lo guardado
antes de ese control y los avisos que cambian un poco el título o el nombre de la empresa. No borra nada: las que sobran
llevan `repetida_de` con el id de la que se ve. Sin IA.
"""

import re
from difflib import SequenceMatcher
from itertools import combinations

from . import db
from .util import empresa_normalizada, misma_ciudad, norm

TEXTO_IGUAL = 0.9  # parte de las palabras que comparten dos avisos para tomarlos como el mismo texto
PALABRAS_MINIMAS = 30  # un texto más corto no alcanza para decir que dos avisos son el mismo
TITULO_PARECIDO = 0.6
EMPRESA_PARECIDA = 0.9
# Lugares que no nombran una ciudad: un remoto para «Argentina» y otro para «Latin America» pueden ser el mismo aviso.
SIN_CIUDAD = ("argentina", "latin america", "latam", "latinoamerica", "south america", "sudamerica", "remote", "remoto")


def _parecido(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def _ciudad(lugar: str | None) -> str:
    """El lugar, o vacío si no nombra una ciudad."""
    return "" if norm(lugar or "").startswith(SIN_CIUDAD) else lugar or ""


def _resumen(job) -> dict:
    """Lo que se compara de una oferta."""
    return {"id": job["id"], "portal": job["source"], "ciudad": _ciudad(job["location"]), "titulo": norm(job["title"]),
            "puesto": (job["fingerprint"] or "").rsplit("|", 1)[0], "empresa": empresa_normalizada(job["company"]),
            "palabras": set(re.findall(r"[a-z0-9]{4,}", norm(job["description"])))}


def _mismo_texto(a: dict, b: dict) -> bool:
    juntas = a["palabras"] | b["palabras"]
    return (min(len(a["palabras"]), len(b["palabras"])) >= PALABRAS_MINIMAS
            and len(a["palabras"] & b["palabras"]) / len(juntas) >= TEXTO_IGUAL
            and (a["titulo"] in b["titulo"] or b["titulo"] in a["titulo"]
                 or _parecido(a["titulo"], b["titulo"]) >= TITULO_PARECIDO))


def _es_la_misma(a: dict, b: dict) -> bool:
    """El mismo puesto en la misma empresa o, con otro título o sin nombre de empresa, el mismo texto. En el mismo portal
    tiene que ser además la misma ciudad."""
    if a["portal"] == b["portal"] and not misma_ciudad(a["ciudad"], b["ciudad"]):
        return False
    if not a["empresa"] or not b["empresa"]:
        return _mismo_texto(a, b)
    corta, larga = sorted((a["empresa"], b["empresa"]), key=len)
    if not (larga.startswith(corta) or _parecido(corta, larga) >= EMPRESA_PARECIDA):
        return False
    return bool(a["puesto"]) and a["puesto"] == b["puesto"] or _mismo_texto(a, b)


def _preferencia(job) -> tuple:
    """Cuál se ve: la que ya marcaste, si no una abierta, una con CV o carta y la publicada más tarde."""
    return (job["status"] != "nueva", not job["cerrada_at"], bool(job["cv_adaptado"] or job["cover_letter"]),
            (job["published_at"] or job["found_at"])[:10], job["rule_score"], -job["id"])


def marcar() -> int:
    """Agrupa las ofertas que pasan el filtro y marca las que sobran de cada grupo. Devuelve cuántas quedaron ocultas."""
    ofertas = {j["id"]: j for j in db.sin_descartar()}
    grupo = {i: i for i in ofertas}  # a qué grupo pertenece cada una
    for a, b in combinations([_resumen(j) for j in ofertas.values()], 2):
        if grupo[a["id"]] != grupo[b["id"]] and _es_la_misma(a, b):
            viejo, nuevo = grupo[b["id"]], grupo[a["id"]]
            grupo = {i: nuevo if g == viejo else g for i, g in grupo.items()}
    grupos = {}
    for i, g in grupo.items():
        grupos.setdefault(g, []).append(ofertas[i])
    ocultas = {}
    for iguales in grupos.values():
        principal = max(iguales, key=_preferencia)
        ocultas |= {j["id"]: principal["id"] for j in iguales if j is not principal and j["status"] == "nueva"}
    db.guardar_repetidas(ocultas)
    return len(ocultas)
