"""Fuentes de ofertas de mentira para probar el runner y la corrida en CI sin tocar internet."""

from radar.util import fingerprint

DESC = "Perfil junior con JavaScript y React. "


def oferta(uid, titulo="Desarrollador Full Stack Jr", empresa="ACME"):
    return {"uid": uid, "source": "falsa", "title": titulo, "company": empresa, "location": "CABA",
            "modality": "Híbrido", "url": f"https://example.com/{uid}", "description": DESC, "salary": None,
            "published_at": None, "fingerprint": fingerprint(titulo, empresa), "extra": {}}


def fuente(nombre, ofertas=(), falla=None, necesita_detalle=False):
    """Clase de fuente de mentira. Anota en `Fuente.detalles` cuántas veces se pidió el detalle."""

    class Fuente:
        name = nombre
        label = nombre.capitalize()
        needs_detail = necesita_detalle
        detalles = 0

        def __init__(self, cfg, log):
            pass

        def search(self):
            if falla:
                raise RuntimeError(falla)
            yield from ofertas

        def fetch_detail(self, job):
            Fuente.detalles += 1
            return job

    return Fuente


def sin_texto(uid, titulo="Desarrollador Full Stack Jr", publicada=None):
    return oferta(uid, titulo, empresa=f"Empresa {uid}") | {"description": "", "published_at": publicada}


def fuente_con_avisos(ofertas, avisos, necesita=True, lugares=None):
    """Fuente falsa: el listado viene sin descripción y `avisos` {uid: texto} es lo que trae el aviso completo."""

    class Fuente:
        name, label, needs_detail = "falsa", "Falsa", necesita
        pedidos = []

        def __init__(self, cfg, log):
            pass

        def search(self):
            for o in ofertas:
                yield {**o, "extra": dict(o["extra"])}

        def fetch_detail(self, job):
            Fuente.pedidos.append(job["uid"])
            job["description"] = avisos.get(job["uid"], "")
            if lugares and job["uid"] in lugares:
                job["location"] = lugares[job["uid"]]
            return job

    return Fuente
