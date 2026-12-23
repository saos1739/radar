"""Panel web local (Flask) para revisar, decidir y preparar postulaciones."""

import json
import sys
import threading
import webbrowser
from datetime import date, datetime

from flask import Flask, Response, abort, flash, jsonify, redirect, render_template, request, send_file, url_for

from . import acceso, ai, ats, cv_adaptado, cv_pdf, db, estudio, hoy, preparacion, respuestas, runner, scoring, version
from .config import (
    CV_PATH,
    CV_PDF_ENV,
    RESPUESTAS_EJEMPLO,
    cv_pdf_path,
    destinatario,
    foto_path,
    gemini_key,
    load_candidato,
    load_config,
    load_cv,
    load_respuestas,
    save_config,
    save_env_value,
)
from .notifiers import formato
from .util import empresa_normalizada

app = Flask(__name__)
app.secret_key = "radar-empleo-local"
PORT = acceso.PUERTO

TABS = [
    ("nueva", "Nuevas"),
    ("interesa", "Me interesan"),
    ("postulada", "Postulé"),
    ("entrevista", "Entrevista"),
    ("rechazada", "Rechazadas"),
    ("descartada", "Descartadas"),
]


@app.template_filter("fromjson")
def fromjson(value):
    """Filtro de Jinja: lee una columna JSON de la base (None si está vacía o rota)."""
    try:
        return json.loads(value) if value else None
    except (TypeError, ValueError):
        return None


@app.template_filter("ago")
def ago(value):
    """Filtro de Jinja: «hoy», «ayer», «hace N días» o la fecha si pasó un mes o más."""
    if not value:
        return ""
    try:
        d = datetime.fromisoformat(value[:19]).date() if "T" in value else date.fromisoformat(value[:10])
    except ValueError:
        return value
    days = (date.today() - d).days
    if days <= 0:
        return "hoy"
    if days == 1:
        return "ayer"
    if days < 30:
        return f"hace {days} días"
    return d.strftime("%d/%m/%Y")


def score_of(job):
    """El puntaje que manda: el de la IA si existe, si no el de las reglas."""
    return job["ai_score"] if job["ai_score"] is not None else job["rule_score"]


NOMBRES_PERFIL = {"desarrollo": "Desarrollo", "datos": "Datos", "funcional": "Funcional", "soporte": "Soporte"}


def nombre_perfil(clave) -> str:
    """El nombre con que se muestra un perfil (en las pestañas y en la etiqueta de cada oferta)."""
    return NOMBRES_PERFIL.get(clave, "Desarrollo")


def perfiles_visibles() -> list:
    """Los perfiles que se ofrecen en las pestañas: «Funcional» y «Soporte» sólo si están habilitados (o en la demo)."""
    cfg = load_config()
    opcionales = {"funcional": scoring.funcional_habilitado(cfg), "soporte": scoring.soporte_habilitado(cfg)}
    return [(clave, nombre_perfil(clave)) for clave in db.PERFILES if en_demo() or opcionales.get(clave, True)]


def perfil_pedido():
    """El perfil elegido en la URL (`?perfil=`): «desarrollo», «datos», «funcional», «soporte» o None (todas)."""
    valor = request.args.get("perfil", "")
    return valor if valor in db.PERFILES else None


def mensaje_seguimiento(job) -> str:
    """El mensaje de seguimiento de la oferta. En la demo firma la candidata ficticia: nunca tu nombre del .env."""
    if en_demo():
        from . import demo
        return formato.mensaje_seguimiento(job, nombre=demo.CANDIDATA)
    return formato.mensaje_seguimiento(job)


def mensaje_recruiter(job) -> str:
    """El mensaje corto para el recruiter: el que guardaste con la carta o, si no hay, el que arma el radar. En la demo,
    uno ficticio: nunca tus textos."""
    if job["recruiter_msg"]:
        return job["recruiter_msg"]
    if en_demo():
        from . import demo
        return demo.MENSAJE.format(puesto=job["title"], empresa=job["company"] or "la empresa")
    return formato.mensaje_recruiter(job)


def trae_preguntas(job) -> bool:
    """True si el portal avisa que el formulario hace preguntas antes de postularte (Bumeran y ZonaJobs)."""
    return bool((fromjson(job["extra"]) or {}).get("tiene_preguntas"))


def _cv_pdf(perfil: str | None) -> cv_pdf.CvPdf:
    """Tu CV en PDF para una oferta de ese perfil. La demo usa uno ficticio para todas: nunca lee los tuyos."""
    if en_demo():
        from . import demo
        return cv_pdf.CvPdf("principal", demo.CV_PRINCIPAL, True)
    return cv_pdf.para(perfil)


def tipos_de_cv(job) -> dict:
    """Los CV que pudiste mandar a esta oferta: el adaptado sólo si lo generaste y los PDF sólo si los configuraste (o si
    es el que ya quedó anotado)."""
    hay = {tipo: tipo == "principal" if en_demo() else cv_pdf_path(tipo) for tipo in cv_pdf.NOMBRES}
    hay["adaptado"] = job["cv_adaptado"]
    anotado = db.cv_enviado(job).get("tipo")
    return {tipo: texto for tipo, texto in db.TIPOS_CV_ENVIADO.items() if hay.get(tipo, True) or tipo == anotado}


def empresa_excluible(job) -> bool:
    """True si la oferta tiene una empresa con nombre que todavía no está en tu lista negra."""
    return bool(empresa_normalizada(job["company"])) and not scoring.empresa_excluida(job["company"], load_config())


app.jinja_env.globals.update(toca_seguimiento=db.toca_seguimiento, proximo_seguimiento=db.proximo_seguimiento,
                             MAX_SEGUIMIENTOS=db.MAX_SEGUIMIENTOS)
app.jinja_env.globals.update(cv_enviado=db.cv_enviado, tipos_de_cv=tipos_de_cv,
                             empresa_excluible=empresa_excluible, trae_preguntas=trae_preguntas)
app.jinja_env.globals.update(score_of=score_of, ESTADOS=db.ESTADOS, recruiter_url=formato.url_buscar_recruiter,
                             antiguedad=formato.antiguedad, republicado=formato.republicado, perfiles_visibles=perfiles_visibles,
                             nombre_perfil=nombre_perfil, mensaje_seguimiento=mensaje_seguimiento,
                             mensaje_recruiter=mensaje_recruiter, te_sirve=formato.te_sirve, ojo=formato.ojo,
                             sin_leer=formato.sin_leer,
                             dias_desde_postulacion=formato.dias_desde_postulacion)


def en_demo() -> bool:
    """True si el panel corre en modo demo (ofertas ficticias)."""
    return bool(app.config.get("DEMO"))


# Lo que en el modo demo no se puede hacer: buscar, usar la IA, generar cartas o CVs y ver o tocar la configuración
# (que muestra el CV y las cuentas reales).
BLOQUEADAS_EN_DEMO = {"search_now", "job_analyze", "job_letter", "job_cv_generate", "config_view", "api_preparar",
                      "job_excluir_empresa"}


@app.before_request
def bloquear_en_demo():
    """En la demo, las rutas que buscan, usan la IA o muestran la configuración vuelven al inicio."""
    if en_demo() and request.endpoint in BLOQUEADAS_EN_DEMO:
        flash("Esto no está disponible en el modo demo: las ofertas son ficticias.", "info")
        return redirect(url_for("index"))


@app.before_request
def oferta_existente():
    """Toda ruta /oferta/<id> sobre una oferta que no existe vuelve a la lista con un aviso (nunca un error 500)."""
    job_id = (request.view_args or {}).get("job_id")
    if job_id is not None and not db.get_job(job_id):
        flash("La oferta no existe.", "error")
        return redirect(url_for("index"))


@app.context_processor
def inject_globals():
    """Variables de todas las plantillas: IA disponible, última búsqueda, búsqueda en curso y demo."""
    demo = en_demo()
    return {"ai_ready": ai.available() and not demo, "last_run": db.last_run(), "running": runner.is_running(),
            "demo": demo}


# ---------------- vistas ----------------

@app.route("/")
def index():
    """Lista de ofertas con pestañas por estado y filtros por portal, puntaje, texto y perfil."""
    cfg = load_config()
    min_default = cfg["filtros"].get("puntaje_minimo_visible", 35)
    status = request.args.get("estado", "nueva")
    show_excluded = status == "filtradas"
    source = request.args.get("fuente") or None
    q = request.args.get("q") or None
    order = request.args.get("orden", "score")
    try:
        min_score = int(request.args.get("min", min_default))
    except ValueError:
        min_score = min_default
    perfil = perfil_pedido()
    jobs = db.list_jobs(status=None if show_excluded else status, source=source, min_score=min_score,
                        q=q, show_excluded=show_excluded, order=order, perfil=perfil)
    return render_template(
        "index.html", jobs=jobs, tabs=TABS, status=status, counts=db.counts(min_score, perfil),
        sources=db.sources(), source=source, q=q or "", order=order, min_score=min_score,
        perfil=perfil, por_perfil=db.por_perfil(status, min_score),
    )


@app.route("/hoy", endpoint="hoy")
def hoy_view():
    """Una oferta por vez para postularte y, más abajo, el seguimiento, los números y qué estudiar."""
    cfg, perfil = load_config(), perfil_pedido()
    dias_maximos = db.dias_para_postular(cfg)
    todas = hoy.cola(dias_maximos)
    cola = [j for j in todas if perfil in (None, j["perfil"])]
    return render_template("hoy.html", oferta=cola[0] if cola else None, quedan=len(cola), ultima=hoy.ultima(),
                           mi_cv=_cv_pdf(cola[0]["perfil"]) if cola else None, dias_maximos=dias_maximos,
                           meta=db.progreso_meta(db.meta_diaria(cfg)), portales=db.PORTALES_MANUALES,
                           modalidades=db.MODALIDADES_MANUALES, efectividad=db.efectividad(),
                           seguimientos=db.sin_novedades(perfil=perfil), embudo=db.embudo(),
                           dias=db.DIAS_SEGUIMIENTO, perfil=perfil,
                           estudiar=estudio.que_estudiar(_cv_base(), cfg, perfil),
                           por_perfil={p: sum(j["perfil"] == p for j in todas) for p in db.PERFILES})


def _volver_a_hoy(ancla: str = ""):
    """Redirige a «Hoy» con el perfil que estabas mirando (viene en el formulario)."""
    perfil = request.form.get("perfil")
    return redirect(url_for("hoy", perfil=perfil if perfil in db.PERFILES else None) + ancla)


@app.post("/oferta/<int:job_id>/decidir")
def job_decidir(job_id):
    """Lo que hiciste en «Hoy» con la oferta a la vista: te postulaste, no te interesa o más tarde. Pasa a la siguiente."""
    try:
        hoy.decidir(job_id, request.form.get("decision", ""), cv_base=_cv_base(), pdf_para=_cv_pdf)
    except ValueError:
        flash("No entendí qué hiciste con la oferta: elegí uno de los botones.", "error")
    return _volver_a_hoy()


@app.post("/hoy/deshacer")
def hoy_deshacer():
    """Devuelve la última oferta que decidiste en «Hoy» a donde estaba."""
    if not hoy.deshacer():
        flash("No hay nada para deshacer.", "info")
    return _volver_a_hoy()


@app.post("/avisos/cargar")
def cargar_aviso():
    """Carga un aviso que viste fuera del radar con lo que pegaste y abre su oferta.

    No baja la página del aviso. Si la IA está configurada, lo analiza en el momento (como el botón «Analizar»); la carta
    y el CV quedan a pedido, como en cualquier oferta. Si ya estaba guardado, lleva a esa oferta.
    """
    try:
        cargado = db.cargar_aviso(request.form, request.form.get("estado", "interesa"), cv_base=_cv_base(),
                                  pdf_para=_cv_pdf)
    except ValueError as e:
        flash(str(e), "error")
        return redirect(url_for("hoy"))
    job = db.get_job(cargado.id)
    destino = url_for("job_detail", job_id=cargado.id, back=url_for("hoy"))
    if not cargado.nuevo:
        flash(f"Ese aviso ya estaba guardado: «{job['title']}» ({db.ESTADOS[job['status']]}).", "info")
        return redirect(destino)
    # Si el filtro lo descartaría, la oferta lo muestra arriba como advertencia.
    flash(f"Cargado en «{db.ESTADOS[job['status']]}»: {job['title']}.", "ok")
    if ai.available() and not en_demo():
        try:
            db.set_ai(cargado.id, ai.analyze(job))
            flash("Análisis con IA listo.", "ok")
        except ai.AIError as e:
            flash(f"El aviso quedó guardado, pero no se pudo analizar: {e}", "error")
    return redirect(destino)


@app.get("/respuestas")
def respuestas_view():
    """Tus textos y las respuestas cortas para los formularios, listos para copiar. La demo no muestra tus datos."""
    if en_demo():  # la candidata ficticia: nunca tus datos de perfil/candidato.json ni de perfil/respuestas.md
        from . import demo
        lista = respuestas.respuestas({"candidato": demo.CANDIDATO_DEMO}, pretension_salarial="")
        textos = RESPUESTAS_EJEMPLO.read_text(encoding="utf-8")
    else:
        lista = respuestas.respuestas(load_candidato())
        textos = load_respuestas()
    return render_template("respuestas.html", respuestas=lista, banco=respuestas.banco(textos))


def _cv_base() -> str:
    """El cv.md contra el que se compara el CV generado. La demo usa uno ficticio: nunca lee el tuyo."""
    if en_demo():
        from . import demo
        return demo.CV_BASE_DEMO
    return load_cv()


def _cobertura(job, cv: dict | None) -> dict | None:
    """Palabras clave del aviso que cubre el CV adaptado (sin IA); None si todavía no hay CV."""
    if not cv:
        return None
    aviso = f"{job['title'] or ''}\n{job['description'] or ''}"
    return cv_adaptado.cobertura(cv, _cv_base(), aviso, load_config())


def _foto_disponible() -> bool:
    return en_demo() or foto_path() is not None


@app.route("/oferta/<int:job_id>")
def job_detail(job_id):
    """Detalle de una oferta: motivos, IA, carta, CV adaptado, preparación de la entrevista y notas."""
    job = db.get_job(job_id)
    if not job:
        flash("La oferta no existe.", "error")
        return redirect(url_for("index"))
    pedido = request.args.get("confirmar", "")
    return render_template("job.html", job=job, otras=db.otras_publicaciones(job), back=request.args.get("back") or url_for("index"),
                           cobertura=_cobertura(job, fromjson(job["cv_adaptado"])), foto_disponible=_foto_disponible(),
                           descarte_advertido=db.descarte_advertido(job),
                           avisos_al_volver={e: _aviso_al_volver(job, e) for e in db.SIN_POSTULAR},
                           confirmar=pedido if _aviso_al_volver(job, pedido) else None)


def _aviso_al_volver(job, estado: str) -> str | None:
    """Qué se borra si la oferta en la que te postulaste vuelve a «Nueva» o «Me interesa», para pedir confirmación."""
    partes = db.lo_que_borraria(job, estado)
    if not partes:
        return None
    lista = f"{', '.join(partes[:-1])} y {partes[-1]}" if len(partes) > 1 else partes[0]
    return (f"Pasarla a «{db.ESTADOS[estado]}» borra {lista}: deja de contar como postulación en el embudo, la meta y "
            "la efectividad, y si después volvés a «Postulé» toma la fecha de ese día.")


@app.post("/oferta/<int:job_id>/estado")
def job_status(job_id):
    """Cambia el estado de la oferta; responde JSON si el pedido viene del panel por fetch.

    Volver a «Nueva» o «Me interesa» una oferta en la que te postulaste borra la postulación: sin `confirmar=1`, no
    cambia nada y pide confirmación (409 con el aviso por fetch; la oferta con el aviso y el botón para confirmar).
    """
    estado = request.form.get("estado", "")
    por_fetch = request.headers.get("X-Requested-With") == "fetch"
    if estado not in db.ESTADOS:
        if por_fetch:
            return jsonify(ok=False, motivo="Estado inválido."), 400
        flash("Estado inválido.", "error")
        return redirect(url_for("job_detail", job_id=job_id))
    job = db.get_job(job_id)  # que exista lo asegura `oferta_existente`
    aviso = _aviso_al_volver(job, estado)
    if aviso and request.form.get("confirmar") != "1":
        if por_fetch:
            return jsonify(ok=False, confirmar=f"{aviso} ¿Seguís?"), 409
        return redirect(url_for("job_detail", job_id=job_id, confirmar=estado))
    # En la página de la oferta, si generaste el CV adaptado es el que tenés a mano. La demo nunca lee tu cv.md.
    db.set_status(job_id, estado, cv_base=_cv_base(), pdf_para=None if job["cv_adaptado"] else _cv_pdf)
    if por_fetch:
        return jsonify(ok=True)
    return redirect(url_for("job_detail", job_id=job_id))


@app.post("/oferta/<int:job_id>/seguimiento")
def job_seguimiento(job_id):
    """Anota que ya le escribiste al recruiter y vuelve a la vista Hoy (`volver=hoy`) o a la oferta."""
    if db.anotar_seguimiento(job_id):
        proximo = db.proximo_seguimiento(db.get_job(job_id))
        flash(f"Seguimiento anotado: si no hay novedades, te lo recuerdo el {proximo:%d/%m/%Y}." if proximo
              else "Seguimiento anotado: fue el segundo, así que ya no te lo recuerdo.", "ok")
    else:
        flash("Hoy no le toca seguimiento a esta postulación: no se anotó nada.", "info")
    if request.form.get("volver") == "hoy":
        return _volver_a_hoy("#seguimiento")
    return redirect(url_for("job_detail", job_id=job_id) + "#seguimiento")


@app.post("/oferta/<int:job_id>/cv-enviado")
def job_cv_enviado(job_id):
    """Corrige qué CV mandaste a esta oferta (uno de tus PDF, el adaptado, el base u otro que nombrás vos)."""
    try:
        db.set_cv_enviado(job_id, request.form.get("tipo", ""), request.form.get("detalle", ""))
        flash("Listo: quedó registrado qué CV mandaste.", "ok")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("job_detail", job_id=job_id) + "#cv-enviado")


@app.post("/oferta/<int:job_id>/excluir-empresa")
def job_excluir_empresa(job_id):
    """Suma la empresa de la oferta a tu lista negra (`filtros.empresas_excluidas`) y recalcula las ofertas."""
    job = db.get_job(job_id)
    if job is None or not empresa_excluible(job):
        flash("Esta oferta no tiene una empresa que se pueda excluir.", "error")
        return redirect(url_for("job_detail", job_id=job_id))
    cfg = load_config()
    cfg["filtros"]["empresas_excluidas"] = [*scoring.empresas_excluidas(cfg), job["company"].strip()]
    save_config(cfg)
    n = runner.recalcular_si_cambiaron_reglas(cfg)
    flash(f"«{job['company']}» quedó en tu lista negra: sus ofertas se descartan ({n} recalculadas). "
          "La podés sacar en Configuración.", "ok")
    return redirect(url_for("job_detail", job_id=job_id))


@app.post("/oferta/<int:job_id>/notas")
def job_notes(job_id):
    """Guarda las notas de la oferta."""
    db.set_notes(job_id, request.form.get("notas", ""))
    flash("Notas guardadas.", "ok")
    return redirect(url_for("job_detail", job_id=job_id) + "#notas")


@app.post("/oferta/<int:job_id>/analizar")
def job_analyze(job_id):
    """Analiza la oferta con Gemini y vuelve a la sección de la IA."""
    job = db.get_job(job_id)
    try:
        db.set_ai(job_id, ai.analyze(job))
        flash("Análisis con IA listo.", "ok")
    except ai.AIError as e:
        flash(str(e), "error")
    return redirect(url_for("job_detail", job_id=job_id) + "#ia")


@app.post("/oferta/<int:job_id>/carta")
def job_letter(job_id):
    """Genera la carta, el mensaje al recruiter y el speech (con IA o con plantilla)."""
    job = db.get_job(job_id)
    use_ai = request.form.get("modo") != "plantilla" and ai.available()
    try:
        if use_ai:
            out = ai.write_letter(job, historial=db.historial_postulaciones(excluir=job_id))
        else:
            extra = json.loads(job["extra"] or "{}")
            matched = scoring.evaluate({**dict(job), "extra": extra}, load_config())["matched_stack"]
            out = ai.template_letter(job, matched)
        db.set_letter(job_id, out.get("carta", ""), out.get("mensaje_recruiter", ""), use_ai,
                      out.get("preguntas_probables", []), out.get("entrevista"))
        flash("Carta generada. Revisala y editala antes de enviarla.", "ok")
    except ai.AIError as e:
        flash(str(e), "error")
    return redirect(url_for("job_detail", job_id=job_id) + "#carta")


@app.post("/oferta/<int:job_id>/carta/guardar")
def job_letter_save(job_id):
    """Guarda la carta y el mensaje editados a mano."""
    job = db.get_job(job_id)
    db.set_letter(job_id, request.form.get("carta", ""), request.form.get("mensaje", ""),
                  bool(job["letter_by_ai"]))
    flash("Cambios guardados.", "ok")
    return redirect(url_for("job_detail", job_id=job_id) + "#carta")


@app.post("/oferta/<int:job_id>/cv")
def job_cv_generate(job_id):
    """Genera el CV adaptado al aviso con Gemini y abre la página para imprimir."""
    job = db.get_job(job_id)
    if not job:
        flash("La oferta no existe.", "error")
        return redirect(url_for("index"))
    if not ai.available():
        flash("Para generar el CV necesitás la clave de Gemini (pestaña Configuración).", "error")
        return redirect(url_for("job_detail", job_id=job_id) + "#cv")
    try:
        # Primero el programa de selección del aviso (baja la página pública, sin login) y tu historial.
        programa = ai.detectar_programa(job)
        historial = db.historial_postulaciones(excluir=job_id)
        db.set_cv_adaptado(job_id, ai.tailor_cv(job, programa=programa, historial=historial))
    except ai.AIError as e:
        flash(str(e), "error")
        return redirect(url_for("job_detail", job_id=job_id) + "#cv")
    return redirect(url_for("job_cv", job_id=job_id))


@app.get("/oferta/<int:job_id>/cv")
def job_cv(job_id):
    """Página del CV adaptado lista para imprimir o guardar como PDF (Ctrl+P)."""
    job = db.get_job(job_id)
    cv = fromjson(job["cv_adaptado"]) if job else None
    if not cv:
        flash("Todavía no generaste un CV para esta oferta.", "info")
        return redirect(url_for("job_detail", job_id=job_id) + "#cv" if job else url_for("index"))
    if en_demo():
        from . import demo  # la demo no lee tu CV ni tu .env: usa un encabezado ficticio
        cabecera = demo.ENCABEZADO_CV
    else:
        cabecera = cv_adaptado.encabezado(load_cv())
    programa = cv.get("programa")
    return render_template("cv.html", job=job, cv=cv, cabecera=cabecera, t=cv_adaptado.titulos(cv.get("idioma")),
                           cobertura=_cobertura(job, cv), foto_disponible=_foto_disponible(), programa=programa,
                           pautas=ats.pautas(programa), fuentes=ats.fuentes(programa),
                           pautas_generales=ats.PAUTAS_GENERALES, pautas_formato=ats.PAUTAS_DE_FORMATO)


@app.get("/cv/foto")
def cv_foto():
    """Tu foto local (perfil/foto.*) para el CV; en la demo, una silueta dibujada (nunca una foto real)."""
    if en_demo():
        from . import demo
        return Response(demo.FOTO_DEMO_SVG, mimetype="image/svg+xml")
    ruta = foto_path()
    if not ruta:
        return Response("No hay foto: guardala como perfil/foto.jpg.", status=404, mimetype="text/plain")
    return send_file(ruta, max_age=0)


@app.get("/cv/<tipo>")
def cv_pdf_view(tipo):
    """Uno de tus CV en PDF, para verlo antes de mandarlo; en la demo, una hoja dibujada. Si el archivo no está, vuelve a
    «Hoy» y lo dice."""
    if tipo not in cv_pdf.NOMBRES:
        abort(404)
    if en_demo():
        from . import demo
        return Response(demo.CV_PRINCIPAL_SVG, mimetype="image/svg+xml")
    cv = cv_pdf.buscar(tipo)
    if not cv.encontrado:
        flash(cv.aviso or f"Para ver tu {cv.nombre}, poné dónde está el PDF en {CV_PDF_ENV[tipo]} (archivo .env).", "error")
        return redirect(url_for("hoy"))
    return send_file(cv.ruta, max_age=0)


@app.post("/buscar")
def search_now():
    """Lanza una búsqueda en segundo plano desde el panel."""
    if runner.start_background("manual"):
        flash("Búsqueda iniciada. Podés seguir usando el panel.", "ok")
    else:
        flash("Ya hay una búsqueda en curso.", "info")
    return redirect(request.form.get("next") or url_for("index"))


@app.get("/api/estado")
def api_state():
    """Estado de la búsqueda en curso y de la última terminada (lo consulta el panel cada pocos segundos)."""
    s = runner.STATE
    last = db.last_run()
    return jsonify(
        running=s["running"], source=s["source"], found=s["found"], new=s["new"],
        relevant=s["relevant"], log=list(s["log"])[-12:],
        last_run=dict(last) if last else None,
    )


@app.get("/api/version")
def api_version():
    """Con qué código arrancó este panel: el acceso directo «Postularme» lo compara con el de la carpeta."""
    return jsonify(app=acceso.APP, huella=app.config.get("HUELLA"), preparando=preparacion.en_curso())


# Cabecera que tiene que mandar quien pide la preparación automática (n8n la manda). Un navegador no puede agregarla
# desde otra página sin permiso del panel (CORS), así ninguna web que visites puede gastar tu cuota de Gemini.
CABECERA_API = "X-Radar-Cliente"


@app.post("/api/preparar")
def api_preparar():
    """Lo llama n8n (n8n/radar-preparar.json): prepara en segundo plano el CV y el speech de las mejores ofertas
    nuevas, con el tope diario de `ia.preparacion_automatica`. Responde enseguida; el progreso queda en el registro."""
    if not request.headers.get(CABECERA_API):
        return jsonify(iniciada=False, motivo=f"Falta la cabecera {CABECERA_API}."), 403
    conf = preparacion.opciones(load_config())
    if not conf["habilitada"]:
        return jsonify(iniciada=False, motivo="La preparación automática está apagada "
                                              "(ia.preparacion_automatica.habilitada en config.json).")
    if preparacion.en_curso():
        return jsonify(iniciada=False, motivo="Ya hay una preparación en curso."), 409
    threading.Thread(target=preparacion.preparar, kwargs={"log": runner.log}, daemon=True).start()
    return jsonify(iniciada=True, tope=conf["max_por_dia"], hechas_hoy=preparacion.hechas_hoy()), 202


@app.route("/config", methods=["GET", "POST"])
def config_view():
    """Pestaña Configuración: palabras clave, filtros, IA, correo y WhatsApp."""
    cfg = load_config()
    if request.method == "POST":
        action = request.form.get("accion")
        if action == "busqueda":
            kws = [k.strip() for k in request.form.get("palabras", "").splitlines() if k.strip()]
            cfg["busqueda"]["palabras_clave"] = kws or cfg["busqueda"]["palabras_clave"]
            cfg["busqueda"]["fuentes_activas"] = request.form.getlist("fuentes")
            cfg["busqueda"]["intervalo_horas"] = float(request.form.get("intervalo", 6) or 0)
            cfg["busqueda"]["paginas_por_palabra"] = int(request.form.get("paginas", 1) or 1)
            cfg["filtros"]["puntaje_minimo_visible"] = int(request.form.get("minimo", 35) or 0)
            excl = [k.strip() for k in request.form.get("excluir", "").splitlines() if k.strip()]
            if excl:
                cfg["filtros"]["excluir_titulo"] = excl
            if "empresas" in request.form:  # la lista negra puede quedar vacía
                cfg["filtros"]["empresas_excluidas"] = [k.strip() for k in request.form["empresas"].splitlines()
                                                        if k.strip()]
            save_config(cfg)
            descartadas = [r["id"] for r in db.all_jobs() if r["excluded"]]
            n = runner.rescore_all()
            db.marcar_avisadas_viejas(descartadas)  # las viejas que vuelven a verse no llenan el próximo resumen
            flash(f"Configuración guardada. Se recalcularon {n} ofertas.", "ok")
        elif action == "ia":
            key = request.form.get("clave", "").strip()
            if key:
                save_env_value("GEMINI_API_KEY", key)
            elif request.form.get("borrar_clave"):
                save_env_value("GEMINI_API_KEY", "")
            cfg["ia"]["habilitada"] = bool(request.form.get("habilitada"))
            cfg["ia"]["analizar_automaticamente"] = bool(request.form.get("auto"))
            cfg["ia"]["max_analisis_por_busqueda"] = int(request.form.get("max_ia", 12) or 0)
            cfg["ia"]["puntaje_minimo_para_ia"] = int(request.form.get("min_ia", 50) or 0)
            save_config(cfg)
            flash("Configuración de IA guardada.", "ok")
        elif action == "cv":
            CV_PATH.parent.mkdir(parents=True, exist_ok=True)
            CV_PATH.write_text(request.form.get("cv", ""), encoding="utf-8")
            flash("CV actualizado. La IA usará esta versión.", "ok")
        elif action in ("correo", "correo_prueba", "correo_ahora"):
            from . import notifiers
            if action == "correo":
                user = request.form.get("gmail_user", "").strip()
                pwd = request.form.get("gmail_pass", "").replace(" ", "").strip()
                if user:
                    save_env_value("GMAIL_USER", user)
                if pwd:
                    save_env_value("GMAIL_APP_PASSWORD", pwd)
                n = cfg.setdefault("notificaciones", {})
                n["email_habilitado"] = bool(request.form.get("habilitado"))
                n.pop("destinatario", None)  # el destinatario vive en .env, no en el config versionado
                save_env_value("RADAR_DESTINATARIO", request.form.get("destinatario", "").strip())
                n["hora_resumen"] = int(request.form.get("hora", 8) or 8)
                n["puntaje_minimo_email"] = int(request.form.get("minimo_email", 60) or 0)
                n["enviar_si_no_hay_novedades"] = bool(request.form.get("vacio"))
                save_config(cfg)
                flash("Configuración de correo guardada.", "ok")
            try:
                if action == "correo_prueba":
                    notifiers.send_test("email")
                    flash("Correo de prueba enviado. Revisá tu bandeja (y Spam).", "ok")
                elif action == "correo_ahora":
                    r = notifiers.send_digest(force=True)
                    flash(f"Resumen enviado con {r['count']} ofertas." if r["sent"] else f"No se envió: {r['reason']}.", "ok" if r["sent"] else "info")
            except Exception as e:
                flash(f"Error al enviar el correo: {e}", "error")
            return redirect(url_for("config_view") + "#correo")
        elif action in ("whatsapp", "whatsapp_prueba"):
            from . import notifiers
            from .notifiers.whatsapp import WhatsAppError
            if action == "whatsapp":
                telefono = request.form.get("whatsapp_phone", "").strip()
                apikey = request.form.get("callmebot_apikey", "").strip()
                if telefono:
                    save_env_value("WHATSAPP_PHONE", telefono)
                if apikey:
                    save_env_value("CALLMEBOT_APIKEY", apikey)
                canales = [c for c in ("email", "whatsapp") if request.form.get(f"canal_{c}")]
                if canales:
                    cfg.setdefault("notificaciones", {})["canales"] = canales
                    save_config(cfg)
                    flash("Configuración de WhatsApp guardada.", "ok")
                else:
                    flash("Elegí al menos un canal de aviso (correo o WhatsApp).", "error")
            else:
                try:
                    notifiers.send_test("whatsapp")
                    flash("Mensaje de prueba enviado. Revisá tu WhatsApp.", "ok")
                except WhatsAppError as e:
                    flash(f"Error al enviar por WhatsApp: {e}", "error")
            return redirect(url_for("config_view") + "#whatsapp")
        return redirect(url_for("config_view"))
    from .notifiers import email as canal_email
    from .notifiers.whatsapp import CallMeBot, enmascarar
    from .sources import ALL_SOURCES
    return render_template("config.html", cfg=cfg, all_sources=ALL_SOURCES, cv=load_cv(),
                           empresas_excluidas=scoring.empresas_excluidas(cfg),
                           has_key=bool(gemini_key()), mail_ok=canal_email.configured(),
                           gmail_user=canal_email.gmail_user(), destinatario=destinatario(),
                           wa_ok=CallMeBot().configurado(), wa_phone=enmascarar(CallMeBot.telefono()),
                           last_digest=db.get_meta("ultimo_resumen"))


# ---------------- arranque ----------------

def serve(open_browser: bool = True, demo: bool = False) -> None:
    """Abre el panel en 127.0.0.1 (5050, o 5051 en la demo) y, fuera de la demo, el programador de búsquedas."""
    puerto = PORT
    app.config["HUELLA"] = version.huella_codigo()
    if demo:
        # Base descartable con ofertas ficticias; sin programador, así que no busca ni manda nada.
        from . import demo as modo_demo
        modo_demo.preparar()
        app.config["DEMO"] = True
        puerto = modo_demo.PUERTO
    else:
        db.init_db()
        runner.recalcular_si_cambiaron_reglas()
        if acceso.escucha_alguien(puerto):  # en Windows, dos paneles podrían quedar en el mismo puerto
            print(f"Ya hay un programa usando el puerto {puerto}: no abro otro panel.")
            sys.exit(1)
        threading.Thread(target=runner.scheduler_loop, daemon=True).start()
    url = f"http://127.0.0.1:{puerto}/hoy"
    try:
        modo = "MODO DEMO (ofertas ficticias) en" if demo else "corriendo en"
        print(f"\n  Radar de Empleo {modo} {url}  (cerrar esta ventana para detenerlo)\n", flush=True)
    except Exception:
        pass
    if open_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=puerto, debug=False, use_reloader=False)
