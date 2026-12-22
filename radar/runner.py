"""Orquestador de búsquedas: recorre fuentes, filtra, puntúa, guarda y lanza el análisis con IA."""

import json
import sys
import threading
import time
import traceback
from collections import deque
from datetime import datetime

from . import ai, db, preparacion, repetidas, scoring
from .config import load_config
from .sources import ALL_SOURCES
from .util import dice_cubierta, pause, sin_links

_lock = threading.Lock()
MAX_COMPLETAR = 40  # avisos completos que se piden por búsqueda (ofertas nuevas y guardadas con solo el título)
MAX_COMPLETAR_CI = 40  # en la nube hay una sola búsqueda por día: entran unos 14 avisos diarios, con picos de casi 40
MAX_CIERRES = 30  # ofertas por búsqueda a las que se les pregunta al portal si siguen abiertas
STATE = {
    "running": False,
    "started_at": None,
    "source": None,
    "found": 0,
    "new": 0,
    "relevant": 0,
    "log": deque(maxlen=200),
}


def log(msg: str) -> None:
    """Suma una línea con la hora al registro que muestra el panel y la imprime en la consola, sin links."""
    line = f"[{datetime.now():%H:%M:%S}] {sin_links(msg)}"
    STATE["log"].append(line)
    try:
        print(line, flush=True)
    except Exception:
        try:
            enc = getattr(sys.stdout, "encoding", None) or "ascii"
            print(line.encode(enc, errors="replace").decode(enc), flush=True)
        except Exception:
            pass


def is_running() -> bool:
    """True si hay una búsqueda en curso."""
    return STATE["running"]


def start_background(trigger: str = "manual") -> bool:
    """Lanza una búsqueda en un hilo. Devuelve False si ya había una corriendo."""
    if STATE["running"]:
        return False
    threading.Thread(target=run_search, args=(trigger,), daemon=True).start()
    return True


def _falta_detalle(source, job: dict) -> bool:
    """Si conviene pedir el aviso completo: la fuente lo necesita, la oferta no tiene descripción o tiene solo el
    fragmento del listado, y no se intentó ya sin éxito (marca de «descripción incompleta»)."""
    extra = job.get("extra") or {}
    if not source.needs_detail or extra.get(scoring.DESC_INCOMPLETA):
        return False
    return not (job.get("description") or "").strip() or bool(extra.get(scoring.DESC_PARCIAL))


def _oferta(fila) -> dict:
    """Una fila de la base como la oferta que evalúa el scoring (con `extra` ya leído)."""
    return {**dict(fila), "extra": json.loads(fila["extra"] or "{}")}


def _con_marca(oferta: dict, otra: dict) -> dict:
    """El `extra` de una oferta con la marca de republicada: la primera y la última fecha entre las suyas y las de la
    otra publicación."""
    fechas = [f for o in (oferta, otra)
              for f in (o["published_at"][:10], *(o["extra"].get(scoring.REPUBLICADA) or {}).values())]
    return {**oferta["extra"], scoring.REPUBLICADA: {"primera": min(fechas), "ultima": max(fechas)}}


def _marcar_republicada(fila, otra: dict, cfg: dict, en_cola: dict) -> None:
    """Marca una oferta guardada como republicada y la recalcula (la frescura se cuenta desde la primera vez)."""
    guardada = _oferta(fila)
    extra = _con_marca(guardada, otra)
    if extra == guardada["extra"]:
        return
    db.set_extra(guardada["id"], extra)
    db.update_rule_score(guardada["id"], scoring.evaluate({**guardada, "extra": extra}, cfg))
    if guardada["id"] in en_cola:  # todavía falta bajar su aviso completo: que no pise la marca
        en_cola[guardada["id"]]["job"]["extra"] = extra


def _revisar_republicaciones(job: dict, cfg: dict, en_cola: dict) -> None:
    """Si el mismo portal ya había publicado este aviso con otro id y otra fecha, marca la publicación más nueva: la que
    llega o, si el listado las trajo al revés, la guardada."""
    for fila in db.republicaciones(job):
        if fila["published_at"][:10] < job["published_at"][:10]:
            job["extra"] = _con_marca(job, _oferta(fila))
        else:
            _marcar_republicada(fila, job, cfg, en_cola)


def _candidata_guardada(source, fila, cfg: dict) -> dict | None:
    """La oferta guardada como dict si conviene pedirle el aviso: le falta y su título y su zona pasan el filtro
    (aunque hoy esté descartada). Si no, None."""
    job = _oferta(fila)
    if not _falta_detalle(source, job):
        return None
    if scoring.evaluate(job, cfg)["excluded"]:  # sin aviso, el filtro mira solo el título y la zona
        return None
    return job


def _prioridad(job: dict, cfg: dict) -> tuple:
    """Orden para pedir avisos: primero los de mejor puntaje con sólo el título y la zona; a igual puntaje, los más
    nuevos; y el mismo día, los de tus puestos objetivo."""
    dias = scoring.dias_desde(job.get("published_at") or job.get("found_at"))
    return (-scoring.evaluate(job, cfg)["score"], dias if dias is not None else 0,
            0 if scoring.es_puesto_objetivo(job.get("title"), cfg) else 1)


def _completar(source, job_id: int, job: dict, cfg: dict, era_descartada: bool) -> dict:
    """Pide el aviso completo de una oferta ya guardada, lo guarda y la recalcula; devuelve el puntaje nuevo.

    Si no se consigue (error o aviso vacío) queda marcada «descripción incompleta» y no se vuelve a pedir. Si estaba
    descartada y pasa a visible siendo vieja, no llena el próximo resumen.
    """
    try:
        job = source.fetch_detail(job)
    except Exception as e:  # el detalle es opcional
        log(f"   detalle no disponible: {e}")
        job["extra"] = {**(job.get("extra") or {}), scoring.DESC_INCOMPLETA: True}
    pause(cfg)
    if getattr(source, "blocked", False) and not (job.get("description") or "").strip():
        return scoring.evaluate(job, cfg)  # el portal frenó los pedidos (429): queda para la búsqueda siguiente
    extra = dict(job.get("extra") or {})
    if not (job.get("description") or "").strip():
        extra[scoring.DESC_INCOMPLETA] = True
    if extra.get(scoring.DESC_INCOMPLETA):
        extra.pop(scoring.DESC_PARCIAL, None)
    job["extra"] = extra
    resultado = scoring.evaluate(job, cfg)
    db.guardar_detalle(job_id, job.get("description"), job.get("modality"), extra, job.get("location"))
    db.update_rule_score(job_id, resultado)
    if era_descartada:
        db.marcar_avisadas_viejas([job_id])
    return resultado


def _links(job) -> list:
    """(portal, link) de cada lugar donde se publicó la oferta: el principal y «También en…»."""
    return [(job["source"], job["url"]), *((a["source"], a["url"]) for a in json.loads(job["alt_urls"] or "[]"))]


def _cerro_en_todos(job, portales: dict, cfg: dict) -> bool | None:
    """Si el aviso cerró en todos los portales donde se publicó. None si no se sabe (o si un portal frenó los pedidos)."""
    respuestas = []
    for label, url in _links(job):
        portal = portales.get(label)
        if portal is None or portal.blocked:
            respuestas.append(None)
            continue
        respuestas.append(portal.cerrado(url))
        pause(cfg)
        if respuestas[-1] is False:
            return False
    return True if all(respuestas) else None


def _revisar_cierres(cfg: dict, min_visible: int, desde: str) -> None:
    """Pregunta si siguen abiertas las ofertas que no aparecieron en esta búsqueda y marca las que cerraron."""
    ofertas = db.para_revisar_cierre(min_visible, desde)
    usados = {label for job in ofertas for label, _ in _links(job)}
    portales = {cls.label: cls(cfg, log) for cls in ALL_SOURCES.values()
                if cls.label in usados and getattr(cls, "consulta_cierre", False)}
    consultadas = cerradas = 0
    for job in ofertas:
        portal = portales.get(job["source"])
        if portal is None or portal.blocked:
            continue
        if consultadas == MAX_CIERRES:
            break
        consultadas += 1
        cerrada = _cerro_en_todos(job, portales, cfg)
        if portal.blocked:  # frenó los pedidos: ésta y las demás de ese portal quedan para la próxima
            continue
        db.anotar_cierre(job["id"], cerrada)
        cerradas += cerrada is True
    if consultadas:
        log(f"Avisos que no volvieron a aparecer: {consultadas} consultados, {cerradas} cerrados.")


def run_search(trigger: str = "manual", fuentes: list | None = None, ya_avisada=None, en_ci: bool = False,
               ya_leida=None) -> dict:
    """Recorre las fuentes y guarda las ofertas nuevas.

    `fuentes` pisa `busqueda.fuentes_activas` (CI usa `fuentes_ci`). `ya_avisada(job) -> bool` dice si una oferta
    ya se avisó en una corrida anterior: se guarda como avisada y no se le pide el detalle. `ya_leida(job) -> bool` dice
    si el aviso completo ya se leyó en otra corrida y no servía: se saltea sin guardarlo, así no tapa al mismo puesto en
    otro portal. Con `en_ci` no se analiza con IA y el tope de avisos completos es más alto.
    Una fuente que falla se registra y se saltea; el resultado trae `fuentes_fallidas` con sus nombres y `leidas` con
    los ids de las ofertas cuyo aviso completo se pidió.
    """
    if not _lock.acquire(blocking=False):
        log("Ya hay una búsqueda en curso.")
        return {}
    try:
        STATE.update(running=True, started_at=datetime.now().isoformat(timespec="seconds"),
                     found=0, new=0, relevant=0, source=None)
        STATE["log"].clear()
        db.init_db()
        cfg = load_config()
        recalcular_si_cambiaron_reglas(cfg)
        min_visible = cfg["filtros"].get("puntaje_minimo_visible", 35)
        run_id = db.start_run(trigger)
        errors = []
        fuentes_fallidas = []
        # Avisos completos por pedir (ofertas nuevas y guardadas con solo el título): se piden al final, los de mejor
        # puntaje por título primero, hasta el tope de la búsqueda.
        tope = MAX_COMPLETAR_CI if en_ci else MAX_COMPLETAR
        en_cola = {}  # por id: una oferta repetida en el listado se pide una sola vez
        leidas = []
        avisadas_antes = set()  # ids guardados en esta corrida que ya se habían avisado (nube): no se les pide el aviso
        log(f"Búsqueda iniciada ({trigger}).")

        for name in fuentes if fuentes is not None else cfg["busqueda"]["fuentes_activas"]:
            cls = ALL_SOURCES.get(name)
            if not cls:
                continue
            label = getattr(cls, "label", name)
            found = new = 0
            try:
                source = cls(cfg, log)
                STATE["source"] = source.label
                log(f"→ {source.label}: buscando…")
                for job in source.search():
                    if not job or not job.get("title"):
                        continue
                    found += 1
                    STATE["found"] += 1
                    guardada = db.get_by_uid(job["uid"])
                    if guardada:
                        db.touch(job["uid"], dice_cubierta(job["title"]))
                        if guardada["id"] in en_cola or guardada["id"] in avisadas_antes:
                            continue
                        candidata = _candidata_guardada(source, guardada, cfg)
                        if candidata:
                            en_cola[guardada["id"]] = {
                                "source": source, "id": guardada["id"], "job": candidata,
                                "era_descartada": bool(guardada["excluded"]), "nueva": False}
                        continue
                    if ya_leida and ya_leida(job):
                        continue
                    _revisar_republicaciones(job, cfg, en_cola)
                    # Sin descripción, o con solo el fragmento del listado (marca de parcial), el filtro decide con
                    # el título y la zona.
                    pre = scoring.evaluate(job, cfg)
                    dup = db.find_duplicate(job["fingerprint"], job["uid"], job["source"], job.get("location"),
                                            pasa_el_filtro=not pre["excluded"])
                    if dup:
                        db.add_alt_url(dup["id"], job["source"], job["url"])
                        if dup["source"] == job["source"] and job["extra"].get(scoring.REPUBLICADA):
                            _marcar_republicada(dup, job, cfg, en_cola)
                        continue
                    if ya_avisada and ya_avisada(job):
                        # ya llegó antes: sin detalle, sin IA, sin aviso
                        avisadas_antes.add(db.insert_job(job, pre, ya_avisada=True))
                        continue
                    # Sólo se pide el aviso de las que pasan el filtro por título/zona (ahorra pedidos).
                    job_id = db.insert_job(job, pre)
                    new += 1
                    STATE["new"] += 1
                    if _falta_detalle(source, job) and not pre["excluded"]:
                        en_cola[job_id] = {"source": source, "id": job_id, "job": job, "era_descartada": False,
                                           "nueva": True, "pre": pre}
                    elif not pre["excluded"] and pre["score"] >= min_visible:
                        STATE["relevant"] += 1
                log(f"   {source.label}: {found} vistas, {new} nuevas.")
                if not found:  # sin excepción pero sin nada: típico de un portal que bloquea la IP
                    fuentes_fallidas.append(f"{label} (sin resultados)")
            except Exception as e:
                msg = f"{label}: {e}"
                errors.append(msg)
                fuentes_fallidas.append(label)
                log(f"   ⚠ {msg}")
                print(sin_links(traceback.format_exc()), file=sys.stderr)

        if en_cola:
            STATE["source"] = "avisos completos"
            # sorted es estable: a igual prioridad, el orden en que se vieron
            pendientes = sorted(en_cola.values(), key=lambda p: _prioridad(p["job"], cfg))
            pedidos = 0
            for p in pendientes:
                if pedidos == tope:
                    break
                if getattr(p["source"], "blocked", False):  # el portal frenó: su lugar lo usan los demás
                    continue
                pedidos += 1
                try:
                    p["pre"] = _completar(p["source"], p["id"], p["job"], cfg, p["era_descartada"])
                    if not getattr(p["source"], "blocked", False):
                        leidas.append(p["id"])
                except Exception as e:  # un aviso que no se pudo guardar no corta la búsqueda
                    msg = f"{p['source'].label}: no se pudo guardar el aviso de la oferta {p['id']}: {e}"
                    errors.append(msg)
                    log(f"   ⚠ {msg}")
            for p in pendientes:
                if p["nueva"] and not p["pre"]["excluded"] and p["pre"]["score"] >= min_visible:
                    STATE["relevant"] += 1
            log(f"Avisos completos pedidos: {pedidos} de {len(pendientes)} "
                f"(tope {tope} por búsqueda; los demás siguen en la próxima).")

        if not en_ci:
            STATE["source"] = "avisos cerrados"
            _revisar_cierres(cfg, min_visible, STATE["started_at"])
        repetidas.marcar()
        # En la nube no se analiza con IA: el CV no está en el repo (ni se carga como secret) y sin él el análisis no
        # tiene contra qué comparar.
        if not en_ci:
            STATE["source"] = "IA"
            _auto_analyze(cfg, errors)
        db.finish_run(run_id, STATE["found"], STATE["new"], STATE["relevant"], errors)
        log(f"Listo: {STATE['new']} ofertas nuevas, {STATE['relevant']} relevantes para vos.")
        return {"found": STATE["found"], "new": STATE["new"], "relevant": STATE["relevant"], "errors": errors,
                "fuentes_fallidas": fuentes_fallidas, "leidas": leidas}
    finally:
        STATE.update(running=False, source=None)
        _lock.release()


def _auto_analyze(cfg: dict, errors: list) -> None:
    ia = cfg.get("ia", {})
    if not (ia.get("analizar_automaticamente") and ai.available()):
        return
    pending = db.pending_ai(ia.get("puntaje_minimo_para_ia", 50), ia.get("max_analisis_por_busqueda", 12))
    if not pending:
        return
    log(f"IA: analizando {len(pending)} ofertas prometedoras…")
    for job in pending:
        try:
            db.set_ai(job["id"], ai.analyze(job))
            time.sleep(4)  # respeta el límite gratuito por minuto
        except ai.AIRateLimit as e:
            log(f"   IA pausada: {e}")
            break
        except Exception as e:
            errors.append(f"IA: {e}")
            log(f"   ⚠ IA: {e}")
            break


def rescore_all(cfg: dict | None = None) -> int:
    """Recalcula el puntaje por reglas de todas las ofertas (tras cambiar filtros) y guarda la firma de las reglas."""
    cfg = cfg or load_config()
    n = 0
    for row in db.all_jobs():
        db.update_rule_score(row["id"], scoring.evaluate(_oferta(row), cfg))
        n += 1
    repetidas.marcar()
    db.set_meta("firma_reglas", scoring.firma_reglas(cfg))
    return n


def recalcular_si_cambiaron_reglas(cfg: dict | None = None) -> int:
    """Si las reglas cambiaron desde el último cálculo (otra versión del código, o config.json editado a mano),
    recalcula todas las ofertas guardadas. Las que pasan de descartadas a visibles y tienen más de una semana quedan
    como avisadas, para que el próximo resumen no se llene de ofertas viejas. Devuelve cuántas recalculó."""
    cfg = cfg or load_config()
    if db.get_meta("firma_reglas") == scoring.firma_reglas(cfg):
        return 0
    descartadas = [r["id"] for r in db.all_jobs() if r["excluded"]]
    n = rescore_all(cfg)
    db.marcar_avisadas_viejas(descartadas)
    if n:
        log(f"Las reglas cambiaron: se recalcularon {n} ofertas guardadas.")
    return n


def preparacion_pendiente(cfg: dict) -> bool:
    """Si hoy no corrió la preparación automática y ya pasó su hora, la lanza en segundo plano.

    Cubre los días en que la PC se prende después de la hora de n8n. Espera a que termine la búsqueda en curso, así
    prepara con las ofertas recién encontradas.
    """
    if STATE["running"] or not preparacion.toca_hoy(cfg):
        return False
    log("Preparación del día pendiente: CV y speech de las mejores ofertas nuevas.")
    threading.Thread(target=preparacion.preparar, kwargs={"log": log}, daemon=True).start()
    return True


def scheduler_loop() -> None:
    """Corre en segundo plano mientras el panel está abierto."""
    cfg = load_config()
    if cfg["busqueda"].get("buscar_al_iniciar", True):
        last = db.last_run()
        hours = cfg["busqueda"].get("intervalo_horas", 6)
        if not last or _hours_since(last["finished_at"]) >= min(hours, 2):
            start_background("al iniciar")
    while True:
        time.sleep(60)
        try:
            cfg = load_config()
            # Resumen diario por correo (si el panel está abierto a la hora configurada)
            from . import notifiers
            if not STATE["running"] and notifiers.digest_due(cfg):
                try:
                    notifiers.send_digest(log=log)
                except Exception as e:
                    log(f"⚠ Correo: {e}")
            preparacion_pendiente(cfg)
            hours = float(cfg["busqueda"].get("intervalo_horas", 6))
            if hours <= 0 or STATE["running"]:
                continue
            last = db.last_run()
            if not last or _hours_since(last["finished_at"]) >= hours:
                start_background("automática")
        except Exception as e:
            log(f"Programador: {e}")


def _hours_since(iso: str) -> float:
    try:
        return (datetime.now() - datetime.fromisoformat(iso)).total_seconds() / 3600
    except (TypeError, ValueError):
        return 1e9
