"""Respuestas cortas para las preguntas de pre-filtro de los formularios de postulación (sin IA).

Programas como HiringRoom descartan solos según esas preguntas, así que conviene contestarlas igual cada vez, rápido
y sin inventar. Todo sale de `candidato.*` en config.json; la pretensión salarial, de CANDIDATO_PRETENSION (.env),
porque el config.json se versiona y el repo es público.
"""

import os

SIN_PRETENSION = ("Mi expectativa es acorde a la banda de un puesto junior en el mercado. Me gustaría conocer la banda "
                  "prevista para la posición.")


def pretension() -> str:
    """La pretensión salarial del .env (CANDIDATO_PRETENSION), o vacío si no está."""
    return os.environ.get("CANDIDATO_PRETENSION", "").strip()


def respuestas(cfg: dict, pretension_salarial: str | None = None) -> list[dict]:
    """Preguntas frecuentes con su respuesta y, si hace falta, una nota para vos (que no se copia).

    Las preguntas cuyo dato no está en el config se omiten: mejor ninguna respuesta que una inventada.
    """
    c = cfg.get("candidato") or {}
    plata = pretension() if pretension_salarial is None else pretension_salarial.strip()
    items = [
        ("¿Dónde vivís? / ¿Podés trasladarte a la oficina?", c.get("zona"), ""),
        ("¿Cuándo podrías empezar?", c.get("disponibilidad"), ""),
        ("¿Qué modalidad aceptás?", c.get("modalidades_aceptadas"), ""),
        ("¿Qué jornada buscás?", c.get("jornada"), ""),
        ("¿Cuál es tu nivel de inglés?", c.get("ingles"),
         "Si el formulario tiene una escala, elegí el nivel que corresponde a esto y no uno más alto: lo suelen evaluar "
         "en la entrevista."),
        ("¿Cuál es tu formación?", c.get("formacion"), ""),
        ("¿Cuántos años de experiencia tenés?", c.get("experiencia"),
         "Si el campo es numérico, poné 0 y contá los proyectos en el campo de texto. Inflarlo puede pasar el filtro, "
         "pero se cae en la entrevista."),
        ("¿Cuál es tu pretensión salarial?", plata or SIN_PRETENSION,
         "" if plata else "Cargá CANDIDATO_PRETENSION en el .env para responder con un número. Como referencia sirven "
                          "las encuestas públicas de sueldos IT (por ejemplo, la de Sysarmy) para puestos junior."),
    ]
    return [{"pregunta": p, "respuesta": r.strip().rstrip(".") + ".", "nota": n}
            for p, r, n in items if isinstance(r, str) and r.strip()]
