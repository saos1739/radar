"""Persistencia en SQLite: ofertas, estados y registro de búsquedas."""

import hashlib
import json
import sqlite3
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import NamedTuple

from . import cv_pdf, scoring
from .config import db_path, load_config, load_cv
from .scoring import perfil_de_oferta
from .util import dice_cubierta, fingerprint, misma_ciudad, norm

# Las dos divisiones del panel: ofertas de desarrollo y ofertas de datos / BI.
PERFILES = ("desarrollo", "datos", "funcional", "soporte")

ESTADOS = {
    "nueva": "Nueva",
    "interesa": "Me interesa",
    "postulada": "Postulé",
    "entrevista": "Entrevista",
    "rechazada": "Rechazada",  # te respondieron que no (distinto de «Descartada», que es tu decisión)
    "descartada": "Descartada",
}

# Estados que cuentan como postulación hecha (para la meta diaria, el embudo y la efectividad).
POSTULADAS = ("postulada", "entrevista")
# Estados de antes de postular: volver a uno de ellos borra la postulación (fecha, entrevista y CV enviado). «Rechazada»
# y «Descartada» no: una postulación que no prosperó sigue contando.
SIN_POSTULAR = ("nueva", "interesa")

# Dónde pudiste postularte por tu cuenta (fuera del radar). Lo demás queda como «Otro».
PORTALES_MANUALES = ("LinkedIn", "Bumeran", "ZonaJobs", "Computrabajo", "Get on Board", "Web de la empresa",
                     "Referido", "Otro")

# Al cargar un aviso a mano: en qué estado se guarda y qué modalidades se ofrecen.
ESTADOS_AL_CARGAR = ("interesa", "postulada")
MODALIDADES_MANUALES = ("Presencial", "Híbrido", "Remoto")

META_POR_DEFECTO = 5  # postulaciones por día si config.json no dice otra cosa
DIAS_PARA_POSTULAR = 21  # antigüedad máxima en «Para postular hoy» (medido el 22/12/2026, ver docs/specs/radar-v2.md)

# Clave de `meta` de la última migración de huellas: cambiarla recalcula las huellas guardadas al abrir la base.
MIGRACION_HUELLA = "huella_v4"
MIGRACION_REPUBLICADAS = "republicadas"
DIAS_SEGUIMIENTO = 7  # días sin novedades hasta el primer mensaje al recruiter, y del primero al segundo
MAX_SEGUIMIENTOS = 2  # después del segundo no se insiste
DIAS_REPUBLICACION = 90  # el mismo aviso publicado de nuevo dentro de este plazo es una republicación

# Qué CV mandaste: uno de tus PDF, el adaptado a ese aviso, tu CV base (perfil/cv.md) u otro que describís vos.
TIPOS_CV_ENVIADO = {**{tipo: f"{nombre} (PDF)" for tipo, nombre in cv_pdf.NOMBRES.items()},
                    "adaptado": "CV adaptado a este aviso", "base": "CV base (perfil/cv.md)", "otro": "Otro"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    uid             TEXT UNIQUE NOT NULL,
    source          TEXT NOT NULL,
    title           TEXT NOT NULL,
    company         TEXT,
    location        TEXT,
    modality        TEXT,
    url             TEXT,
    alt_urls        TEXT DEFAULT '[]',
    description     TEXT,
    salary          TEXT,
    published_at    TEXT,
    fingerprint     TEXT,
    extra           TEXT DEFAULT '{}',
    found_at        TEXT NOT NULL,
    last_seen_at    TEXT NOT NULL,
    rule_score      INTEGER DEFAULT 0,
    rule_reasons    TEXT DEFAULT '[]',
    excluded        INTEGER DEFAULT 0,
    exclude_reason  TEXT,
    etiqueta        TEXT,
    perfil          TEXT,
    ai_score        INTEGER,
    ai_json         TEXT,
    ai_at           TEXT,
    cover_letter    TEXT,
    recruiter_msg   TEXT,
    letter_by_ai    INTEGER DEFAULT 0,
    questions       TEXT DEFAULT '[]',
    cv_adaptado     TEXT,
    entrevista      TEXT,
    status          TEXT DEFAULT 'nueva',
    status_at       TEXT,
    notes           TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_jobs_fp ON jobs(fingerprint);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);

CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    found       INTEGER DEFAULT 0,
    new         INTEGER DEFAULT 0,
    relevant    INTEGER DEFAULT 0,
    errors      TEXT DEFAULT '[]',
    trigger     TEXT
);
"""


def now() -> str:
    """Fecha y hora local en ISO, sin microsegundos (el formato de todas las fechas de la base)."""
    return datetime.now().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    """Conexión a la base SQLite con filas tipo dict; usada con `with` confirma o deshace la transacción."""
    conn = sqlite3.connect(db_path(), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Crea las tablas si faltan y aplica las migraciones de columnas nuevas sobre una base vieja."""
    with connect() as conn:
        conn.executescript(SCHEMA)
        conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(jobs)")}
        if "notified_at" not in cols:  # migración: aviso por correo
            conn.execute("ALTER TABLE jobs ADD COLUMN notified_at TEXT")
        if "etiqueta" not in cols:  # migración: etiqueta legible ("encaja" / "aplicá igual")
            conn.execute("ALTER TABLE jobs ADD COLUMN etiqueta TEXT")
        if "cv_adaptado" not in cols:  # migración: CV adaptado a cada aviso (JSON)
            conn.execute("ALTER TABLE jobs ADD COLUMN cv_adaptado TEXT")
        if "entrevista" not in cols:  # migración: speech y preparación de la entrevista (JSON)
            conn.execute("ALTER TABLE jobs ADD COLUMN entrevista TEXT")
        if "postulada_at" not in cols:  # migración: fecha de postulación (meta diaria); las viejas toman su status_at
            conn.execute("ALTER TABLE jobs ADD COLUMN postulada_at TEXT")
            conn.execute("UPDATE jobs SET postulada_at = status_at WHERE status IN ('postulada', 'entrevista')")
        if "cv_enviado" not in cols:  # migración: qué versión del CV mandaste (JSON)
            conn.execute("ALTER TABLE jobs ADD COLUMN cv_enviado TEXT")
        if "entrevista_at" not in cols:  # migración: llegó a entrevista (aunque después la rechacen)
            conn.execute("ALTER TABLE jobs ADD COLUMN entrevista_at TEXT")
            conn.execute("UPDATE jobs SET entrevista_at = status_at WHERE status = 'entrevista'")
        if "seguimientos" not in cols:  # migración: cuántos mensajes de seguimiento mandaste y cuándo fue el último
            conn.execute("ALTER TABLE jobs ADD COLUMN seguimientos INTEGER DEFAULT 0")
            conn.execute("ALTER TABLE jobs ADD COLUMN seguimiento_at TEXT")
        if "cerrada_at" not in cols:  # migración: cuándo se vio que el aviso cerró y cuándo se consultó por última vez
            conn.execute("ALTER TABLE jobs ADD COLUMN cerrada_at TEXT")
            conn.execute("ALTER TABLE jobs ADD COLUMN cierre_revisado_at TEXT")
            conn.executemany("UPDATE jobs SET cerrada_at = ? WHERE id = ?",
                             [(now(), r["id"]) for r in conn.execute("SELECT id, title FROM jobs").fetchall()
                              if dice_cubierta(r["title"])])
        if "repetida_de" not in cols:  # migración: id de la oferta que se ve en lugar de ésta (radar/repetidas.py)
            conn.execute("ALTER TABLE jobs ADD COLUMN repetida_de INTEGER")
        if "perfil" not in cols:  # migración: división desarrollo / datos; las ofertas ya guardadas se clasifican acá
            conn.execute("ALTER TABLE jobs ADD COLUMN perfil TEXT")
            cfg = load_config()
            conn.executemany(
                "UPDATE jobs SET perfil = ? WHERE id = ?",
                [(perfil_de_oferta(r["title"], r["description"], cfg), r["id"])
                 for r in conn.execute("SELECT id, title, description FROM jobs").fetchall()],
            )
        if not conn.execute("SELECT 1 FROM meta WHERE key = 'migracion_talent_parcial'").fetchone():
            _marcar_talent_parcial(conn)
            conn.execute("INSERT INTO meta (key, value) VALUES ('migracion_talent_parcial', ?)", (now(),))
        if not conn.execute("SELECT 1 FROM meta WHERE key = ?", (MIGRACION_HUELLA,)).fetchone():
            # Migración: huella nueva (v2: «Jr» = «Junior», sin sufijos de empresa, «Ref.» de consultora; v3: una sola
            # lista de empresas sin nombre; v4: también las cargadas a mano, que antes se guardaban sin huella). Las
            # ofertas ya guardadas no se unen entre sí (no se borra nada); las que lleguen se reconocen contra ellas.
            conn.executemany("UPDATE jobs SET fingerprint = ? WHERE id = ?",
                             [(fingerprint(r["title"] or "", r["company"] or ""), r["id"])
                              for r in conn.execute("""SELECT id, title, company FROM jobs
                                                       WHERE fingerprint IS NOT NULL
                                                          OR extra LIKE '%"manual": true%'""").fetchall()])
            conn.execute("INSERT INTO meta (key, value) VALUES (?, ?)", (MIGRACION_HUELLA, now()))
        if not conn.execute("SELECT 1 FROM meta WHERE key = ?", (MIGRACION_REPUBLICADAS,)).fetchone():
            _marcar_republicadas(conn)
            conn.execute("INSERT INTO meta (key, value) VALUES (?, ?)", (MIGRACION_REPUBLICADAS, now()))


def _marcar_republicadas(conn) -> None:
    """Migración: marca las ofertas ya guardadas que son otra publicación de un aviso anterior del mismo portal."""
    anterior = None
    for fila in conn.execute("""SELECT id, source, fingerprint, substr(published_at, 1, 10) fecha, extra FROM jobs
                                WHERE julianday(fecha) IS NOT NULL AND fingerprint IS NOT NULL AND fingerprint != ''
                                  AND fingerprint NOT LIKE '%|' ORDER BY source, fingerprint, fecha, id""").fetchall():
        aviso = (fila["source"], fila["fingerprint"])
        primera = fila["fecha"]
        if anterior and anterior["aviso"] == aviso:
            separadas = (date.fromisoformat(fila["fecha"]) - date.fromisoformat(anterior["fecha"])).days
            if separadas <= DIAS_REPUBLICACION:
                primera = anterior["primera"]
        if primera != fila["fecha"]:
            extra = {**_json(fila["extra"], {}), scoring.REPUBLICADA: {"primera": primera, "ultima": fila["fecha"]}}
            conn.execute("UPDATE jobs SET extra = ? WHERE id = ?", (json.dumps(extra, ensure_ascii=False), fila["id"]))
        anterior = {"aviso": aviso, "fecha": fila["fecha"], "primera": primera}


def _marcar_talent_parcial(conn) -> int:
    """Migración: las ofertas de Talent.com guardadas antes del 22/12/2026 tienen solo el fragmento del listado
    (termina en «Mostrar más»). Se marcan como descripción parcial para que el filtro no lo use y la búsqueda las
    complete de a poco."""
    filas = conn.execute("SELECT id, description, extra FROM jobs WHERE source = 'Talent.com'").fetchall()
    cambios = []
    for f in filas:
        extra = json.loads(f["extra"] or "{}")
        if norm(f["description"]).endswith("mostrar mas") and not (
                extra.get(scoring.DESC_PARCIAL) or extra.get(scoring.DESC_INCOMPLETA)):
            cambios.append((json.dumps({**extra, scoring.DESC_PARCIAL: True}, ensure_ascii=False), f["id"]))
    conn.executemany("UPDATE jobs SET extra = ? WHERE id = ?", cambios)
    return len(cambios)


def get_meta(key: str):
    """Valor guardado en la tabla `meta` para esa clave, o None."""
    with connect() as conn:
        row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None


def set_meta(key: str, value: str) -> None:
    """Guarda (o pisa) un valor en la tabla `meta`."""
    with connect() as conn:
        conn.execute("INSERT INTO meta (key, value) VALUES (?, ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))


# ---------- ofertas ----------

def get_by_uid(uid: str):
    """La oferta con ese uid (`fuente:id_externo`), o None."""
    with connect() as conn:
        return conn.execute("SELECT * FROM jobs WHERE uid = ?", (uid,)).fetchone()


def find_duplicate(fp: str, uid: str, source: str, location: str | None = None, pasa_el_filtro: bool = False):
    """Otra oferta guardada con la misma huella (puesto + empresa): la misma búsqueda en otro portal, o republicada en
    el mismo portal y la misma ciudad. None si no hay o si la huella no sirve (empresa sin nombre).

    Si la nueva `pasa_el_filtro`, una guardada que el filtro descartó no cuenta: la presencial en Córdoba no puede tapar
    a la de CABA. La que descartaste vos (o ya marcaste) sí.
    """
    if not fp or fp.endswith("|"):
        return None
    with connect() as conn:
        candidatas = conn.execute("SELECT * FROM jobs WHERE fingerprint = ? AND uid != ? ORDER BY id",
                                  (fp, uid)).fetchall()
    if pasa_el_filtro:
        candidatas = [c for c in candidatas if not c["excluded"] or c["status"] != "nueva"]
    return next((c for c in candidatas if c["source"] != source or misma_ciudad(c["location"], location)), None)


def republicaciones(job: dict) -> list:
    """Las ofertas guardadas que son otra publicación del mismo aviso: mismo portal y misma huella, con otro id y otra
    fecha a no más de 90 días, en la misma ciudad o en otra. Vacía si falta la fecha o la empresa no tiene nombre."""
    huella, fecha = job.get("fingerprint"), (job.get("published_at") or "")[:10]
    if not huella or huella.endswith("|") or not fecha:
        return []
    with connect() as conn:
        return conn.execute(
            """SELECT * FROM jobs WHERE fingerprint = ? AND source = ? AND uid != ?
                 AND substr(published_at, 1, 10) != ?
                 AND ABS(julianday(substr(published_at, 1, 10)) - julianday(?)) <= ? ORDER BY published_at""",
            (huella, job["source"], job["uid"], fecha, fecha, DIAS_REPUBLICACION)).fetchall()


def set_extra(job_id: int, extra: dict) -> None:
    """Guarda los datos sueltos de la oferta (`extra`)."""
    with connect() as conn:
        conn.execute("UPDATE jobs SET extra = ? WHERE id = ?", (json.dumps(extra, ensure_ascii=False), job_id))


def touch(uid: str, cubierta: bool = False) -> None:
    """Marca que la oferta volvió a aparecer en una búsqueda: si figuraba cerrada, ya no, salvo que el título diga que el
    puesto está `cubierto`."""
    with connect() as conn:
        conn.execute("""UPDATE jobs SET last_seen_at = ?, cerrada_at = CASE WHEN ? THEN COALESCE(cerrada_at, ?) END
                        WHERE uid = ?""", (now(), cubierta, now(), uid))


def para_revisar_cierre(min_score: int, vistas_antes_de: str, horas: int = 20) -> list:
    """Ofertas a las que conviene preguntarle al portal si siguen abiertas: visibles, sin postular, que no aparecieron
    en la última búsqueda y que no se consultaron en las últimas `horas`. Primero las de mejor puntaje."""
    limite = (datetime.now() - timedelta(hours=horas)).isoformat(timespec="seconds")
    with connect() as conn:
        return conn.execute(
            """SELECT * FROM jobs WHERE excluded = 0 AND cerrada_at IS NULL AND status IN ('nueva', 'interesa')
                 AND (status = 'interesa' OR COALESCE(ai_score, rule_score) >= ?)
                 AND last_seen_at < ? AND COALESCE(cierre_revisado_at, '') < ?
               ORDER BY COALESCE(ai_score, rule_score) DESC, id""", (min_score, vistas_antes_de, limite)).fetchall()


def anotar_cierre(job_id: int, cerrada: bool | None) -> None:
    """Guarda lo que respondió el portal: True marca la oferta como cerrada (no la borra ni le cambia el estado)."""
    with connect() as conn:
        conn.execute("UPDATE jobs SET cierre_revisado_at = ?, cerrada_at = ? WHERE id = ?",
                     (now(), now() if cerrada else None, job_id))


def add_alt_url(job_id: int, source: str, url: str) -> None:
    """Suma el link de otro portal donde se publicó la misma oferta (sin repetir)."""
    with connect() as conn:
        row = conn.execute("SELECT alt_urls FROM jobs WHERE id = ?", (job_id,)).fetchone()
        alts = json.loads(row["alt_urls"] or "[]")
        if url and all(a["url"] != url for a in alts):
            alts.append({"source": source, "url": url})
            conn.execute(
                "UPDATE jobs SET alt_urls = ?, last_seen_at = ? WHERE id = ?",
                (json.dumps(alts, ensure_ascii=False), now(), job_id),
            )


def insert_job(job: dict, score: dict, ya_avisada: bool = False) -> int:
    """Guarda una oferta. `ya_avisada` la marca como notificada (se usa en CI, donde el estado viene de afuera).

    El perfil (desarrollo / datos) sale del puntaje; si el puntaje no lo trae se detecta con el título y la descripción.
    """
    ts = now()
    perfil = score.get("perfil") or perfil_de_oferta(job["title"], job.get("description"), load_config())
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO jobs (uid, source, title, company, location, modality, url, description,
                   salary, published_at, fingerprint, extra, found_at, last_seen_at, rule_score,
                   rule_reasons, excluded, exclude_reason, etiqueta, perfil, status, status_at, notified_at,
                   cerrada_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                job["uid"], job["source"], job["title"], job.get("company"), job.get("location"),
                job.get("modality"), job.get("url"), job.get("description"), job.get("salary"),
                job.get("published_at"), job.get("fingerprint"),
                json.dumps(job.get("extra", {}), ensure_ascii=False), ts, ts, score["score"],
                json.dumps(score["reasons"], ensure_ascii=False), int(score["excluded"]),
                score.get("exclude_reason"), score.get("etiqueta"), perfil, "nueva", ts,
                ts if ya_avisada else None, ts if dice_cubierta(job["title"]) else None,
            ),
        )
        return cur.lastrowid


def update_rule_score(job_id: int, score: dict) -> None:
    """Guarda el resultado de `scoring.evaluate` (puntaje, motivos, descarte, etiqueta y perfil).

    Una oferta a la que ya te postulaste (o que cargaste a mano) nunca se oculta: si con las reglas de hoy el
    filtro la descartaría (otra regla, una empresa de tu lista negra), queda a la vista con ese motivo.
    """
    with connect() as conn:
        fila = conn.execute("SELECT postulada_at, extra, source FROM jobs WHERE id = ?", (job_id,)).fetchone()
        manual = bool(fila) and bool(_json(fila["extra"], {}).get("manual"))
        if fila and (fila["postulada_at"] or manual):
            score = _sin_ocultar(score, manual=manual, postulada=bool(fila["postulada_at"]), portal=fila["source"])
        conn.execute(
            """UPDATE jobs SET rule_score=?, rule_reasons=?, excluded=?, exclude_reason=?, etiqueta=?,
                   perfil=COALESCE(?, perfil) WHERE id=?""",
            (score["score"], json.dumps(score["reasons"], ensure_ascii=False),
             int(score["excluded"]), score.get("exclude_reason"), score.get("etiqueta"),
             score.get("perfil"), job_id),
        )


AVISO_DE_DESCARTE = "El filtro lo descartaría"


def _sin_ocultar(score: dict, manual: bool, postulada: bool, portal: str) -> dict:
    """El resultado del filtro para una postulación o un aviso cargado a mano: nunca descartado. Si el filtro lo
    descartaría, el motivo queda primero, como advertencia (en rojo en el panel)."""
    motivos = list(score["reasons"])
    if manual:  # a la vista aunque el puntaje sea bajo; el del filtro queda dicho
        minimo = load_config().get("filtros", {}).get("puntaje_minimo_visible", 35)
        bajo = f": el filtro le daba {score['score']}, se muestra igual" if score["score"] < minimo else ""
        motivos.insert(0, {"p": 0, "t": f"Aviso cargado a mano ({portal}){bajo}"})
    if score["excluded"]:
        sigue = "pero ya te postulaste" if postulada else "pero lo cargaste a mano: se ve igual"
        motivos.insert(0, {"p": None, "t": f"{AVISO_DE_DESCARTE} ({score.get('exclude_reason')}), {sigue}"})
    nuevo = {**score, "excluded": False, "exclude_reason": None, "reasons": motivos}
    if manual:
        nuevo["score"] = max(score["score"], minimo)
    return nuevo


def descarte_advertido(job) -> str | None:
    """El motivo por el que el filtro descartaría una postulación o un aviso cargado a mano (que igual se ven); None si
    no lo descartaría."""
    primero = next(iter(_json(job["rule_reasons"], [])), None) or {}
    texto = str(primero.get("t") or "")
    return texto if primero.get("p") is None and texto.startswith(AVISO_DE_DESCARTE) else None


def guardar_detalle(job_id: int, description: str | None, modality: str | None, extra: dict,
                    location: str | None = None) -> None:
    """Guarda el aviso completo que se bajó después de guardar la oferta (o la marca de que no se consiguió). La
    ubicación se pisa sólo si el aviso trajo una (Computrabajo la corrige desde la página del aviso)."""
    with connect() as conn:
        conn.execute("UPDATE jobs SET description = ?, modality = ?, extra = ?, location = COALESCE(?, location) "
                     "WHERE id = ?",
                     (description, modality, json.dumps(extra, ensure_ascii=False), location or None, job_id))


def get_job(job_id: int):
    """La oferta con ese id, o None."""
    with connect() as conn:
        return conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()


# Para las listas: de un aviso repetido se ve uno solo. Lo que ya marcaste vos se ve siempre.
SIN_REPETIDAS = " AND (repetida_de IS NULL OR status != 'nueva')"


def sin_descartar() -> list:
    """Las ofertas que pasan el filtro automático, repetidas incluidas."""
    with connect() as conn:
        return conn.execute("SELECT * FROM jobs WHERE excluded = 0 ORDER BY id").fetchall()


def guardar_repetidas(ocultas: dict) -> None:
    """Reemplaza las marcas de repetidas por `ocultas` ({id: id de la que se ve}). Si a una ya te la avisó, la que se ve
    queda como avisada."""
    with connect() as conn:
        conn.execute("UPDATE jobs SET repetida_de = NULL WHERE repetida_de IS NOT NULL")
        conn.executemany("UPDATE jobs SET repetida_de = ? WHERE id = ?", [(p, i) for i, p in ocultas.items()])
        conn.execute("""UPDATE jobs SET notified_at = (SELECT MIN(o.notified_at) FROM jobs o WHERE o.repetida_de = jobs.id)
                        WHERE notified_at IS NULL AND id IN (SELECT repetida_de FROM jobs WHERE repetida_de IS NOT NULL)""")


def otras_publicaciones(job) -> list:
    """Las repetidas de esta oferta, para enlazarlas desde su página."""
    with connect() as conn:
        return conn.execute("SELECT id, source, url FROM jobs WHERE repetida_de = ? AND cerrada_at IS NULL ORDER BY id",
                            (job["id"],)).fetchall()


def all_jobs():
    """Todas las ofertas guardadas (para recalcular puntajes)."""
    with connect() as conn:
        return conn.execute("SELECT * FROM jobs").fetchall()


def marcar_avisadas_viejas(ids, dias: int = 7) -> int:
    """Marca como avisadas las ofertas de `ids` que siguen visibles y sin avisar y se encontraron hace más de `dias`
    días: tras recalcular con reglas nuevas, las viejas que pasan a visibles no llenan el próximo resumen."""
    ids = list(ids)
    limite = (datetime.now() - timedelta(days=dias)).isoformat(timespec="seconds")
    marcadas = 0
    with connect() as conn:
        for i in range(0, len(ids), 500):
            tramo = ids[i:i + 500]
            marcadas += conn.execute(
                f"""UPDATE jobs SET notified_at = ? WHERE excluded = 0 AND notified_at IS NULL AND found_at < ?
                    AND id IN ({",".join("?" * len(tramo))})""", (now(), limite, *tramo)).rowcount
    return marcadas


# Filtro de perfil para las consultas: sin perfil (None) no filtra. Siempre lleva dos argumentos: (perfil, perfil).
FILTRO_PERFIL = " AND (? IS NULL OR perfil = ?)"


def _perfil(perfil) -> tuple:
    """Los dos argumentos de FILTRO_PERFIL. Un valor que no sea un perfil conocido no filtra."""
    valido = perfil if perfil in PERFILES else None
    return (valido, valido)


def list_jobs(status=None, source=None, min_score=0, q=None, show_excluded=False, order="score", perfil=None):
    """Ofertas para el panel según estado, portal, puntaje mínimo, texto, perfil y orden."""
    sql = "SELECT * FROM jobs WHERE 1=1" + FILTRO_PERFIL
    args = [*_perfil(perfil)]
    if show_excluded:
        sql += " AND excluded = 1"
    else:
        sql += " AND excluded = 0" + SIN_REPETIDAS
        if status:
            sql += " AND status = ?"
            args.append(status)
        sql += " AND COALESCE(ai_score, rule_score) >= ?"
        args.append(min_score)
    if source:
        sql += " AND source = ?"
        args.append(source)
    if q:
        sql += " AND (title LIKE ? OR company LIKE ? OR description LIKE ?)"
        args += [f"%{q}%"] * 3
    if order == "fecha":
        sql += " ORDER BY COALESCE(published_at, found_at) DESC, found_at DESC"
    else:
        sql += " ORDER BY COALESCE(ai_score, rule_score) DESC, COALESCE(published_at, found_at) DESC"
    sql += " LIMIT 500"
    with connect() as conn:
        return conn.execute(sql, args).fetchall()


def dias_para_postular(cfg: dict) -> int:
    """Hasta cuántos días de publicada una oferta va en «Para postular hoy» (`objetivo.dias_maximos`)."""
    valor = (cfg.get("objetivo") or {}).get("dias_maximos", DIAS_PARA_POSTULAR)
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor < 1:
        return DIAS_PARA_POSTULAR
    return int(valor)


def para_postular(dias: int = DIAS_PARA_POSTULAR, min_score: int = 60) -> list:
    """Ofertas publicadas en los últimos `dias` que todavía no postulaste: las que más rinde mandar hoy.

    Las más viejas no se borran ni cambian de puntaje: siguen en «Ofertas».

    Primero desarrollo, datos y funcional, y al final soporte (el plan B), aunque tenga mejor puntaje. En cada grupo,
    primero las que marcaste «me interesa» y después por puntaje. Sin fecha del portal se usa la de hallazgo.
    """
    desde = (date.today() - timedelta(days=dias)).isoformat()
    with connect() as conn:
        return conn.execute(
            f"""SELECT * FROM jobs
               WHERE excluded = 0 AND cerrada_at IS NULL AND status IN ('nueva', 'interesa') {SIN_REPETIDAS}
                 AND COALESCE(ai_score, rule_score) >= ?
                 AND COALESCE(substr(published_at, 1, 10), substr(found_at, 1, 10)) >= ?
               ORDER BY (perfil IS 'soporte'), (status = 'interesa') DESC, COALESCE(ai_score, rule_score) DESC""",
            (min_score, desde),
        ).fetchall()


def proximo_seguimiento(job, dias: int = DIAS_SEGUIMIENTO) -> datetime | None:
    """Cuándo toca escribirle al recruiter: `dias` después de postularte y, si ya escribiste, `dias` después de ese
    mensaje. None si no está en «Postulé» o si ya mandaste los dos."""
    hechos = job["seguimientos"] or 0
    if job["status"] != "postulada" or hechos >= MAX_SEGUIMIENTOS:
        return None
    try:
        return datetime.fromisoformat(job["seguimiento_at"] if hechos else job["status_at"]) + timedelta(days=dias)
    except (TypeError, ValueError):
        return None


def toca_seguimiento(job, dias: int = DIAS_SEGUIMIENTO) -> bool:
    """True si hoy corresponde mandarle un mensaje de seguimiento a esta postulación."""
    proximo = proximo_seguimiento(job, dias)
    return proximo is not None and proximo <= datetime.now()


def sin_novedades(dias: int = DIAS_SEGUIMIENTO, perfil=None) -> list:
    """Postulaciones sin novedades a las que hoy toca hacerles seguimiento, primero las más viejas."""
    with connect() as conn:
        postuladas = conn.execute(
            "SELECT * FROM jobs WHERE status = 'postulada' AND (? IS NULL OR perfil = ?) ORDER BY status_at",
            _perfil(perfil)).fetchall()
    return [job for job in postuladas if toca_seguimiento(job, dias)]


def anotar_seguimiento(job_id: int) -> bool:
    """Registra que ya le escribiste al recruiter. Devuelve False, sin anotar nada, si hoy no tocaba (un doble clic no
    cuenta dos veces)."""
    if not toca_seguimiento(get_job(job_id)):
        return False
    with connect() as conn:
        conn.execute("UPDATE jobs SET seguimientos = COALESCE(seguimientos, 0) + 1, seguimiento_at = ? WHERE id = ?",
                     (now(), job_id))
    return True


def embudo() -> dict:
    """Cuántas ofertas hay en cada estado y qué proporción de las postulaciones llegó a entrevista.

    Las postulaciones son las ofertas con fecha de postulación (`postulada_at`), incluidas las descartadas después.
    Las entrevistas, las que pasaron por «Entrevista» (`entrevista_at`), aunque después las rechazaran.
    """
    with connect() as conn:
        por_estado = {r["status"]: r["n"] for r in conn.execute("SELECT status, COUNT(*) n FROM jobs GROUP BY status")}
        # Toda oferta a la que te postulaste, también si después quedó «Descartada» (igual que en `efectividad`).
        postuladas = conn.execute("SELECT COUNT(*) FROM jobs WHERE postulada_at IS NOT NULL").fetchone()[0]
        entrevistas = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE postulada_at IS NOT NULL AND entrevista_at IS NOT NULL").fetchone()[0]
    return {"estados": por_estado, "postuladas": postuladas, "entrevistas": entrevistas,
            "tasa": round(100 * entrevistas / postuladas) if postuladas else None}


def efectividad() -> dict:
    """Postulaciones, entrevistas y tasa por portal y por perfil: dónde conviene insistir.

    Cuenta toda oferta con fecha de postulación, también las que después marcaste «Descartada» (fueron postulaciones
    que no prosperaron). Ordena por cantidad de postulaciones.
    """
    salida = {}
    for clave, columna in (("portal", "source"), ("perfil", "COALESCE(perfil, 'desarrollo')")):
        with connect() as conn:
            filas = conn.execute(
                f"""SELECT {columna} nombre, COUNT(*) postuladas, SUM(entrevista_at IS NOT NULL) entrevistas,
                           SUM(status = 'rechazada') rechazadas FROM jobs
                    WHERE postulada_at IS NOT NULL GROUP BY nombre ORDER BY postuladas DESC, nombre"""
            ).fetchall()
        salida[clave] = [{"nombre": f["nombre"], "postuladas": f["postuladas"], "entrevistas": f["entrevistas"],
                          "rechazadas": f["rechazadas"],
                          "tasa": round(100 * f["entrevistas"] / f["postuladas"])} for f in filas]
    return salida


def meta_diaria(cfg: dict) -> int:
    """Postulaciones por día que te proponés (`objetivo.postulaciones_por_dia`). 0 apaga la meta."""
    valor = (cfg.get("objetivo") or {}).get("postulaciones_por_dia", META_POR_DEFECTO)
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return META_POR_DEFECTO
    return max(0, int(valor))


def progreso_meta(meta: int) -> dict | None:
    """Cuántas postulaciones van hoy y en los últimos 7 días contra la meta, y la racha de días seguidos cumplida.

    Hoy todavía no corta la racha: si no llegaste a la meta, se cuenta desde ayer. Sin meta (0) devuelve None.
    """
    if meta <= 0:
        return None
    with connect() as conn:
        por_dia = {r["dia"]: r["n"] for r in conn.execute(
            "SELECT substr(postulada_at, 1, 10) dia, COUNT(*) n FROM jobs WHERE postulada_at IS NOT NULL GROUP BY dia")}
    hoy = date.today()
    de_hoy = por_dia.get(hoy.isoformat(), 0)
    semana = sum(por_dia.get((hoy - timedelta(days=d)).isoformat(), 0) for d in range(7))
    racha, dia = 0, hoy if de_hoy >= meta else hoy - timedelta(days=1)
    while por_dia.get(dia.isoformat(), 0) >= meta:
        racha += 1
        dia -= timedelta(days=1)
    return {"meta": meta, "hoy": de_hoy, "semana": semana, "meta_semana": meta * 7, "racha": racha,
            "cumplida": de_hoy >= meta, "porcentaje": min(100, round(100 * de_hoy / meta))}


def counts(min_score: int, perfil=None) -> dict:
    """Ofertas por estado (con el filtro de perfil, si lo hay). `_total` cuenta siempre todas las guardadas."""
    with connect() as conn:
        rows = conn.execute(
            f"""SELECT status, COUNT(*) n FROM jobs
               WHERE excluded = 0 {SIN_REPETIDAS} AND COALESCE(ai_score, rule_score) >= ? AND (? IS NULL OR perfil = ?)
               GROUP BY status""",
            (min_score, *_perfil(perfil)),
        ).fetchall()
        out = {r["status"]: r["n"] for r in rows}
        out["_excluidas"] = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE excluded = 1 AND (? IS NULL OR perfil = ?)", _perfil(perfil)
        ).fetchone()[0]
        out["_total"] = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        return out


def por_perfil(status: str, min_score: int) -> dict:
    """Cuántas ofertas de cada perfil hay en la vista actual: un estado, o «filtradas» (las que descartó el filtro)."""
    with connect() as conn:
        if status == "filtradas":
            filas = conn.execute("SELECT perfil, COUNT(*) n FROM jobs WHERE excluded = 1 GROUP BY perfil").fetchall()
        else:
            filas = conn.execute(
                f"""SELECT perfil, COUNT(*) n FROM jobs
                   WHERE excluded = 0 {SIN_REPETIDAS} AND status = ? AND COALESCE(ai_score, rule_score) >= ? GROUP BY perfil""",
                (status, min_score),
            ).fetchall()
    return {p: next((f["n"] for f in filas if f["perfil"] == p), 0) for p in PERFILES}


def sources() -> list:
    """Los portales que tienen al menos una oferta guardada, en orden alfabético."""
    with connect() as conn:
        return [r[0] for r in conn.execute("SELECT DISTINCT source FROM jobs ORDER BY source")]


def set_status(job_id: int, status: str, cv_base: str | None = None, pdf_para: Callable | None = None) -> None:
    """Cambia el estado de la oferta; la primera vez que pasa a postulada guarda `postulada_at` y qué CV mandaste.

    «Rechazada» no fecha una postulación: si nunca la marcaste «Postulé», no cuenta para la meta ni la efectividad.
    Volver a «Nueva» o «Me interesa» la borra (fecha de postulación, de entrevista y CV enviado): deja de contar.
    `pdf_para` da tu CV en PDF para el perfil de la oferta (`cv_pdf.para`), si te postulaste con ése. `cv_base` es el CV
    base contra el que se calcula la huella (la demo pasa el suyo); si falta, tu `perfil/cv.md`.
    """
    if status not in ESTADOS:
        raise ValueError(f"Estado inválido: {status}")
    ts = now()
    with connect() as conn:
        # Otro estado reinicia el reloj del seguimiento (y los mensajes que anotaste).
        conn.execute("UPDATE jobs SET seguimientos = 0, seguimiento_at = NULL WHERE id = ? AND status != ?",
                     (job_id, status))
        conn.execute("UPDATE jobs SET status = ?, status_at = ? WHERE id = ?", (status, ts, job_id))
        if status in POSTULADAS:  # la primera vez que se postula; pasar después a «Entrevista» no la pisa
            conn.execute("UPDATE jobs SET postulada_at = COALESCE(postulada_at, ?) WHERE id = ?", (ts, job_id))
            fila = conn.execute("SELECT perfil, cv_adaptado, cv_enviado FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if fila and not fila["cv_enviado"]:
                pdf = pdf_para(fila["perfil"]) if pdf_para else None
                registro = _cv_enviado_supuesto(fila["cv_adaptado"], ts, cv_base, pdf)
                conn.execute("UPDATE jobs SET cv_enviado = ? WHERE id = ?",
                             (json.dumps(registro, ensure_ascii=False), job_id))
        if status == "entrevista":  # queda aunque después la rechacen: cuenta en el embudo y la efectividad
            conn.execute("UPDATE jobs SET entrevista_at = COALESCE(entrevista_at, ?) WHERE id = ?", (ts, job_id))
        if status in SIN_POSTULAR:  # la marcaste por error o no llegaste a mandarla: deja de contar
            conn.execute("UPDATE jobs SET postulada_at = NULL, entrevista_at = NULL, cv_enviado = NULL WHERE id = ?",
                         (job_id,))


def _dia(ts: str) -> str:
    try:
        return datetime.fromisoformat(ts[:19]).strftime("%d/%m/%Y")
    except ValueError:
        return ts[:10]


def lo_que_borraria(job, status: str) -> list[str]:
    """Lo que se pierde si la oferta en la que te postulaste vuelve a «Nueva» o «Me interesa» (vacío si nada).

    El panel lo muestra para pedir confirmación: volver después a «Postulé» no lo recupera, toma la fecha de ese día.
    """
    if status not in SIN_POSTULAR or not job["postulada_at"]:
        return []
    partes = [f"la fecha de postulación ({_dia(job['postulada_at'])})"]
    if job["entrevista_at"]:
        partes.append(f"la de entrevista ({_dia(job['entrevista_at'])})")
    if job["cv_enviado"]:
        partes.append("el registro del CV que mandaste")
    if job["seguimientos"]:
        partes.append("los mensajes de seguimiento que anotaste")
    return partes


def _huella_texto(texto: str) -> str:
    return hashlib.sha1(texto.encode("utf-8")).hexdigest()[:10] if texto else ""


def _huella_archivo(ruta: Path) -> str:
    try:
        return hashlib.sha1(ruta.read_bytes()).hexdigest()[:10]
    except OSError:  # la demo muestra una ubicación que no existe, o Google Drive se desconectó
        return ""


def _cv_enviado_supuesto(cv_adaptado: str | None, ts: str, cv_base: str | None = None,
                         pdf: cv_pdf.CvPdf | None = None) -> dict:
    """Lo que se registra al postular: tu CV en PDF si te postulaste con ése; si no, el adaptado si lo generaste para este
    aviso y, si tampoco, tu CV base.

    La huella identifica la versión (cambia si cambiás el PDF, regenerás el adaptado o editás tu cv.md) sin guardar el
    texto.
    """
    if pdf and pdf.ruta:
        return {"tipo": pdf.tipo, "detalle": f"{pdf.nombre} ({pdf.ruta.name})", "huella": _huella_archivo(pdf.ruta),
                "registrado": ts}
    adaptado = _json(cv_adaptado, {})
    if adaptado:
        generado = str(adaptado.get("generado") or "")[:16].replace("T", " ")
        return {"tipo": "adaptado", "detalle": f"CV adaptado del {generado}" if generado else "CV adaptado",
                "huella": _huella_texto(cv_adaptado), "registrado": ts}
    base = load_cv() if cv_base is None else cv_base
    return {"tipo": "base", "detalle": TIPOS_CV_ENVIADO["base"], "huella": _huella_texto(base), "registrado": ts}


def set_cv_enviado(job_id: int, tipo: str, detalle: str = "") -> dict:
    """Corrige qué CV mandaste. «otro» necesita que digas cuál (por ejemplo, el nombre del PDF).

    Corregir no pisa la versión: con el mismo tipo, la huella y la fecha del registro quedan como estaban; con otro
    tipo, el radar no sabe qué versión mandaste, así que queda sin huella.
    """
    if tipo not in TIPOS_CV_ENVIADO:
        raise ValueError("Elegí qué CV mandaste.")
    detalle = (detalle or "").strip()[:200]
    job = get_job(job_id)
    if job is None:
        raise ValueError("No existe esa oferta.")
    ts = now()
    anterior = cv_enviado(job)
    if tipo == "otro":
        if not detalle:
            raise ValueError("Contá qué CV mandaste (por ejemplo, el nombre del archivo).")
        registro = {"tipo": "otro", "detalle": detalle, "huella": "", "registrado": ts}
    elif tipo == "adaptado" and not job["cv_adaptado"]:
        raise ValueError("Esta oferta no tiene un CV adaptado generado.")
    elif anterior.get("tipo") == tipo:
        return anterior
    elif tipo == "adaptado":
        generado = str(_json(job["cv_adaptado"], {}).get("generado") or "")[:16].replace("T", " ")
        registro = {"tipo": "adaptado", "detalle": f"CV adaptado del {generado}" if generado else "CV adaptado",
                    "huella": "", "registrado": ts}
    else:
        registro = {"tipo": tipo, "detalle": TIPOS_CV_ENVIADO[tipo], "huella": "", "registrado": ts}
    with connect() as conn:
        conn.execute("UPDATE jobs SET cv_enviado = ? WHERE id = ?", (json.dumps(registro, ensure_ascii=False), job_id))
    return registro


def cv_enviado(job) -> dict:
    """El registro del CV que mandaste a esa oferta, o {} si no hay."""
    try:
        return _json(job["cv_enviado"], {})
    except (KeyError, IndexError):
        return {}


def set_notes(job_id: int, notes: str) -> None:
    """Guarda las notas personales de la oferta."""
    with connect() as conn:
        conn.execute("UPDATE jobs SET notes = ? WHERE id = ?", (notes, job_id))


def set_ai(job_id: int, analysis: dict) -> None:
    """Guarda el análisis de la IA y su puntaje, que desde ahí pesa más que el de las reglas.

    Un análisis hecho sin tu CV (`con_cv` falso) se guarda, pero su puntaje no: sigue mandando el de las reglas. Los
    análisis viejos, sin la marca, cuentan como hechos con el CV.
    """
    score = analysis.get("puntaje") if analysis.get("con_cv", True) else None
    with connect() as conn:
        conn.execute(
            "UPDATE jobs SET ai_score = ?, ai_json = ?, ai_at = ? WHERE id = ?",
            (int(score) if isinstance(score, (int, float)) else None,
             json.dumps(analysis, ensure_ascii=False), now(), job_id),
        )


def set_letter(job_id: int, letter: str, recruiter_msg: str, by_ai: bool, questions=None, entrevista=None) -> None:
    """Guarda la carta y el mensaje. Al generarlos (`questions` no es None) también reemplaza las preguntas probables
    y la preparación de la entrevista (vacía si vino de la plantilla sin IA); al editarlos, éstas no se tocan."""
    with connect() as conn:
        if questions is None:
            conn.execute(
                "UPDATE jobs SET cover_letter = ?, recruiter_msg = ?, letter_by_ai = ? WHERE id = ?",
                (letter, recruiter_msg, int(by_ai), job_id),
            )
        else:
            conn.execute(
                """UPDATE jobs SET cover_letter = ?, recruiter_msg = ?, letter_by_ai = ?, questions = ?, entrevista = ?
                   WHERE id = ?""",
                (letter, recruiter_msg, int(by_ai), json.dumps(questions, ensure_ascii=False),
                 json.dumps(entrevista, ensure_ascii=False) if entrevista else None, job_id),
            )


def set_cv_adaptado(job_id: int, cv: dict) -> None:
    """Guarda el CV adaptado a la oferta (el JSON de `ai.tailor_cv`) con la fecha en que se generó."""
    with connect() as conn:
        conn.execute("UPDATE jobs SET cv_adaptado = ? WHERE id = ?",
                     (json.dumps({**cv, "generado": now()}, ensure_ascii=False), job_id))


def _json(valor, defecto):
    try:
        return json.loads(valor) if valor else defecto
    except (TypeError, ValueError):
        return defecto


def historial_postulaciones(excluir: int | None = None, limite: int = 15) -> dict:
    """Tu track record para la IA: a qué te postulaste y cómo resultó, sólo con datos de tu base local.

    Cuenta las ofertas en «Postulé» (sin respuesta, con los días desde que postulaste), en «Entrevista» y en
    «Rechazada» (si la habías marcado «Postulé»). Las descartadas no entran: la base no sabe si las descartaste vos
    antes de postular o después. No incluye la empresa ni tus notas: la IA sólo necesita el puesto, el perfil, el
    portal y el programa de selección.
    """
    with connect() as conn:
        filas = conn.execute(
            """SELECT id, title, perfil, source, status, status_at, cv_adaptado, entrevista_at FROM jobs
               WHERE (status IN ('postulada', 'entrevista') OR (status = 'rechazada' AND postulada_at IS NOT NULL))
                 AND id IS NOT ?
               ORDER BY status_at DESC""",
            (excluir,),
        ).fetchall()
    por_perfil, postulaciones = {}, []
    for fila in filas:
        perfil = fila["perfil"] or "desarrollo"
        totales = por_perfil.setdefault(perfil, {"postuladas": 0, "entrevistas": 0, "rechazadas": 0})
        totales["postuladas"] += 1
        if fila["status"] == "rechazada":
            totales["rechazadas"] += 1
            resultado = "llegó a entrevista; después la rechazaron" if fila["entrevista_at"] else "la rechazaron"
            if fila["entrevista_at"]:
                totales["entrevistas"] += 1
        elif fila["status"] == "entrevista" or fila["entrevista_at"]:
            totales["entrevistas"] += 1
            resultado = "llegó a entrevista"
        else:
            try:
                dias = (datetime.now() - datetime.fromisoformat(fila["status_at"])).days
                resultado = f"sin respuesta hace {dias} días" if dias > 0 else "postulada hoy, sin respuesta todavía"
            except (TypeError, ValueError):
                resultado = "sin respuesta"
        if len(postulaciones) < limite:
            programa = _json(fila["cv_adaptado"], {}).get("programa") or {}
            postulaciones.append({"titulo": fila["title"], "perfil": perfil, "portal": fila["source"],
                                  "programa": programa.get("nombre", ""), "resultado": resultado})
    return {"por_perfil": por_perfil, "postulaciones": postulaciones}


def requisitos_faltantes(perfil=None) -> list[list[str]]:
    """Por cada oferta analizada con IA (sin las filtradas ni las que descartaste), lo que pide y no está en tu CV: lo
    que anotaron el análisis y el CV adaptado."""
    with connect() as conn:
        filas = conn.execute(
            f"""SELECT ai_json, cv_adaptado FROM jobs WHERE excluded = 0 AND status != 'descartada'
                AND (ai_json IS NOT NULL OR cv_adaptado IS NOT NULL){FILTRO_PERFIL}""", _perfil(perfil)).fetchall()
    ofertas = []
    for fila in filas:
        analisis = [a for a in (_json(fila["ai_json"], None), _json(fila["cv_adaptado"], None)) if isinstance(a, dict)]
        if analisis:
            ofertas.append([str(r) for a in analisis for r in a.get("requisitos_faltantes") or []])
    return ofertas


def para_preparar(min_score: int, limit: int, dias: int = 7):
    """Las mejores ofertas recientes sin CV adaptado todavía: las que prepara la automatización (n8n).

    Primero las que marcaste «me interesa», después por puntaje. Sólo nuevas o «me interesa», no descartadas por el
    filtro y publicadas (o encontradas) en los últimos `dias`.
    """
    desde = (date.today() - timedelta(days=dias)).isoformat()
    with connect() as conn:
        return conn.execute(
            f"""SELECT * FROM jobs
               WHERE excluded = 0 AND cerrada_at IS NULL AND status IN ('nueva', 'interesa') AND cv_adaptado IS NULL
                 {SIN_REPETIDAS}
                 AND COALESCE(ai_score, rule_score) >= ?
                 AND COALESCE(substr(published_at, 1, 10), substr(found_at, 1, 10)) >= ?
               ORDER BY (status = 'interesa') DESC, COALESCE(ai_score, rule_score) DESC, found_at DESC LIMIT ?""",
            (min_score, desde, limit),
        ).fetchall()


def pending_ai(min_score: int, limit: int):
    """Ofertas a analizar con IA: visibles, sin análisis y con puntaje de reglas suficiente."""
    with connect() as conn:
        return conn.execute(
            f"""SELECT * FROM jobs WHERE excluded = 0 AND cerrada_at IS NULL AND ai_json IS NULL AND rule_score >= ?
               {SIN_REPETIDAS}
               AND status IN ('nueva', 'interesa')
               ORDER BY rule_score DESC, found_at DESC LIMIT ?""",
            (min_score, limit),
        ).fetchall()


class AvisoCargado(NamedTuple):
    """Lo que devuelve `cargar_aviso`: la oferta y si es nueva (False si el aviso ya estaba guardado)."""
    id: int
    nuevo: bool


def cargar_aviso(datos: dict, estado: str = "interesa", cv_base: str | None = None,
                 pdf_para: Callable | None = None) -> AvisoCargado:
    """Guarda un aviso que viste fuera del radar (LinkedIn, un referido, la web de una empresa) con lo que pegaste.

    No descarga la página del aviso. Pasa por el mismo puntaje que los demás y nunca se oculta: si el filtro lo
    descartaría, queda a la vista con el motivo como advertencia. Se guarda en «Me interesa» o directamente en «Postulé»
    (con la fecha de hoy, así cuenta para la meta, el embudo y el seguimiento). Si ya estaba guardado
    (`aviso_guardado`), no lo duplica: devuelve esa oferta, le suma el link si era otro y, si elegiste «Postulé», la
    marca. Lanza ValueError si faltan datos.
    """
    titulo = (datos.get("titulo") or "").strip()[:200]
    empresa = (datos.get("empresa") or "").strip()[:120]
    url = (datos.get("url") or "").strip()[:500]
    ubicacion = (datos.get("ubicacion") or "").strip()[:120]
    modalidad = (datos.get("modalidad") or "").strip()
    modalidad = modalidad if modalidad in MODALIDADES_MANUALES else None
    descripcion = (datos.get("descripcion") or "").strip()[:20000]
    portal = (datos.get("portal") or "").strip()
    portal = portal if portal in PORTALES_MANUALES else "Otro"
    if estado not in ESTADOS_AL_CARGAR:
        raise ValueError("Elegí si lo guardás como «Me interesa» o como «Postulé».")
    if not titulo:
        raise ValueError("Falta el puesto.")
    if url and not url.lower().startswith(("http://", "https://")):
        raise ValueError("El link tiene que empezar con http:// o https://.")
    existente = aviso_guardado(url, titulo, empresa, ubicacion)
    if existente:
        if url and existente["url"] != url:
            add_alt_url(existente["id"], portal, url)
        # Una entrevista o un rechazo no vuelven a «Postulé» sin avisar.
        if estado == "postulada" and existente["status"] not in (*POSTULADAS, "rechazada"):
            set_status(existente["id"], "postulada", cv_base, pdf_para)
        return AvisoCargado(existente["id"], False)
    ts = now()
    job = {"uid": "manual:" + hashlib.sha1(f"{titulo}|{empresa}|{url}|{ts}".encode()).hexdigest()[:16],
           "source": portal, "title": titulo, "company": empresa or None, "location": ubicacion or None,
           "modality": modalidad, "url": url or None, "description": descripcion, "published_at": None,
           "fingerprint": fingerprint(titulo, empresa), "extra": {"manual": True}}  # la búsqueda la reconoce
    puntaje = _sin_ocultar(scoring.evaluate(job, load_config()), manual=True, postulada=estado == "postulada",
                           portal=portal)
    job_id = insert_job(job, puntaje)
    set_status(job_id, estado, cv_base, pdf_para)
    return AvisoCargado(job_id, True)


def aviso_guardado(url: str, titulo: str, empresa: str, ubicacion: str | None = None):
    """La oferta guardada que es este aviso, o None.

    Es la misma si tiene el mismo link (o lo tiene entre los de otros portales donde se publicó), o el mismo puesto en
    la misma empresa con nombre y en la misma ciudad (o alguna de las dos sin ciudad), como al unir portales en una
    búsqueda. Una empresa sin nombre («Confidencial») sólo coincide por el link.
    """
    with connect() as conn:
        if url:
            fila = conn.execute("SELECT * FROM jobs WHERE url = ? ORDER BY id LIMIT 1", (url,)).fetchone()
            if fila:
                return fila
            for fila in conn.execute("SELECT * FROM jobs WHERE instr(alt_urls, ?) > 0 ORDER BY id", (url,)):
                if any(a.get("url") == url for a in _json(fila["alt_urls"], []) if isinstance(a, dict)):
                    return fila
        huella = fingerprint(titulo, empresa)
        if not huella or huella.endswith("|"):
            return None
        candidatas = conn.execute("SELECT * FROM jobs WHERE fingerprint = ? ORDER BY id", (huella,)).fetchall()
    return next((c for c in candidatas if misma_ciudad(c["location"], ubicacion)), None)


# ---------- búsquedas ----------

def start_run(trigger: str) -> int:
    """Registra el inicio de una búsqueda y devuelve su id."""
    with connect() as conn:
        return conn.execute(
            "INSERT INTO runs (started_at, trigger) VALUES (?, ?)", (now(), trigger)
        ).lastrowid


def finish_run(run_id: int, found: int, new: int, relevant: int, errors: list) -> None:
    """Cierra la búsqueda con sus totales y los errores de las fuentes."""
    with connect() as conn:
        conn.execute(
            "UPDATE runs SET finished_at=?, found=?, new=?, relevant=?, errors=? WHERE id=?",
            (now(), found, new, relevant, json.dumps(errors, ensure_ascii=False), run_id),
        )


def last_run():
    """La última búsqueda terminada, o None."""
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM runs WHERE finished_at IS NOT NULL ORDER BY id DESC LIMIT 1"
        ).fetchone()
