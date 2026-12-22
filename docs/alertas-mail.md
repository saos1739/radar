# Alertas por mail (base, apagada)

Muchos portales mandan alertas por mail («10 empleos nuevos de Analista de Datos»). La fuente `alertas_mail`
(`radar/sources/alertas_mail.py`) las lee por IMAP desde **una sola etiqueta de Gmail** y las pasa al radar como
cualquier otra oferta. Hoy es solo la base: lee y cuenta, pero todavía no hay un lector para el formato de ningún
portal. Faltan ejemplos reales (ver abajo).

## Qué garantiza

- **Solo lectura.** Abre la etiqueta con EXAMINE (`select(..., readonly=True)`) y baja cada mail con `BODY.PEEK[]`,
  que no lo marca como leído. Nunca mueve, borra, etiqueta ni envía nada. Los tests usan un IMAP falso que falla ante
  cualquier comando que modifique el buzón.
- **Una sola etiqueta** (`alertas_mail.etiqueta`, por defecto `Radar/Alertas`). No abre la bandeja de entrada ni
  ninguna otra carpeta.
- **Nada del contenido en los logs.** El registro de la búsqueda sólo dice cuántos mensajes leyó, cuántos eran de
  portales conocidos y cuántas ofertas salieron. Los errores de IMAP se traducen a mensajes propios.
- **Nunca en la nube.** No corre en GitHub Actions, aunque la corrida de la nube tenga la cuenta de Gmail para mandar
  el resumen (`ci.SOLO_EN_TU_PC`).
- Usa la misma cuenta y la misma contraseña de aplicación del resumen por mail (`GMAIL_USER` y `GMAIL_APP_PASSWORD`
  en el `.env`).

## Cómo se prende (cuando haya lectores)

1. En Gmail: *Configuración → Ver todos los ajustes → Reenvío y correo POP/IMAP → Habilitar IMAP*.
2. Creá la etiqueta `Radar/Alertas` y un filtro que la aplique a las alertas de cada portal (por remitente). Si
   usás otro nombre, ponelo en `alertas_mail.etiqueta` de `config.json`.
3. Probá la lectura: `python -m radar probar-alertas`. En solo lectura, muestra cuántos mails hay en la etiqueta y de
   qué dominios, sin asuntos ni textos, y cuáles tienen lector.
4. Tildá «Alertas por mail» en *Configuración → Búsqueda* (o sumá `alertas_mail` a `busqueda.fuentes_activas`).

En `config.json`, `alertas_mail.dias` (3) es cuántos días hacia atrás mira y `alertas_mail.max_mensajes` (50), el
tope de mails por búsqueda (los más nuevos). Una oferta que llega por alerta y también por el portal se une con la
huella de duplicados, como cualquier otra.

## Qué ejemplos hacen falta

El formato de cada alerta no está documentado y cambia según el portal, así que no se inventa: cada lector se escribe
con mails reales. Por cada portal del que recibís alertas (por ejemplo LinkedIn, Bumeran, Zonajobs, Computrabajo,
Get on Board o Indeed):

- **Dos o tres alertas recientes** en formato `.eml` (en Gmail: abrí el mail → ⋮ → *Descargar mensaje*). Si se puede,
  una con varias ofertas y otra con una sola.
- Guardalas en una carpeta ignorada por git (por ejemplo `scratch/alertas/`). Tienen tu dirección y enlaces con datos
  de tu cuenta (para darte de baja o seguir el clic), así que nunca se versionan: los tests usan copias ficticias
  escritas a mano con la misma estructura.
- Para cada una, confirmá qué tiene que salir: puesto, empresa, zona y el link de cada oferta. Anotá si los links
  pasan por un redireccionador del portal (por ejemplo `.../comm/jobs/view/...` o `click.portal.com/...`): el lector
  no los sigue, así que la oferta queda con ese link.

Con eso, cada lector es una función en `LECTORES` (clave: el dominio del remitente) que recibe el mail decodificado
(`MensajeAlerta`: remitente, asunto, fecha, texto, HTML y enlaces http(s)) y devuelve ofertas con `make_job`, más un
test con la copia ficticia.
