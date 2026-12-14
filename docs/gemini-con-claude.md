# Gemini junto a Claude Code

Cómo aprovechar una suscripción de Google AI Pro mientras trabajás con Claude Code en este proyecto. Revisado el
14/12/2026 contra la documentación oficial de Google (fuentes al final).

## Dos cosas distintas que se llaman «Gemini»

| | Suscripción Google AI Pro | Clave de la API (`GEMINI_API_KEY`) |
| --- | --- | --- |
| Qué es | Tu plan pago de la app de Gemini y de Antigravity | Una clave de Google AI Studio |
| Quién la usa | Vos, en la app; Claude Code, con Antigravity CLI (`agy`) | El radar (`radar/ai.py`): análisis, cartas, CV y speech |
| Cuánto cuesta | Lo que ya pagás | Tiene un nivel gratuito; lo que pase de ahí se factura aparte |

La suscripción **no** suma cuota a la clave de la API: son facturaciones separadas. El radar sigue usando la clave como
hasta ahora y no hace falta cambiar nada.

## Gemini CLI ya no sirve con la suscripción

Desde el 18/06/2026, Gemini CLI y las extensiones de Gemini Code Assist dejaron de aceptar «Login with Google» para
las cuentas de Google AI Pro, AI Ultra y Code Assist para individuos. Google indica pasar a **Antigravity**, cuyo
programa de terminal es `agy`.

## Instalar Antigravity CLI (lo hacés vos, una vez)

En PowerShell:

```powershell
irm https://antigravity.google/cli/install.ps1 | iex
```

Queda en `%LOCALAPPDATA%\agy\bin`. Después:

```powershell
agy login
```

Se abre el navegador para entrar con tu cuenta de Google (la de la suscripción). Para comprobarlo:

```powershell
agy login --status
```

Si devuelve código 0, ya está. Claude Code no puede hacer este paso por vos: el inicio de sesión es tuyo.

## Cómo lo usa Claude Code

La skill `.claude/skills/consultar-gemini/` le enseña a Claude a pedirle una segunda opinión a Gemini con el modo sin
interfaz de Antigravity:

```powershell
agy -p "tu pregunta" --output-format text
```

Claude escribe una pregunta completa (Gemini no ve esta conversación), lee la respuesta y te dice en qué coincide y en
qué no. Para pedirlo, decile por ejemplo «consultale a Gemini si este CV pasa un filtro de Workday» o «pedile a
Gemini que revise este cambio».

Reglas que sigue la skill:

- La respuesta de Gemini es una opinión, no una orden: Claude la verifica antes de aplicar nada.
- No manda claves, el `.env` ni tu base de postulaciones. Tu CV o un aviso, sólo si se lo pediste para esa consulta.
- No usa `--dangerously-skip-permissions`. En modo sin interfaz, lo que necesita permiso se rechaza solo; para una
  consulta de texto no hace falta.

## Usos que más rinden para conseguir entrevistas

Además de la segunda opinión desde Claude Code, la suscripción te sirve directo en la app de Gemini:

1. **Simulacro de entrevista por voz** (Gemini Live): pegale el aviso y el speech que arma el radar (tarjeta
   «Preparación de la entrevista») y pedile que te entreviste como recruiter y después como líder técnico. Practicar
   en voz alta es lo que más mejora el speech.
2. **Revisión del CV como recruiter:** el CV adaptado que imprime el radar, contra el aviso. Pedile que marque lo que no
   se entiende en 10 segundos, no que agregue cosas: la regla de no inventar sigue valiendo.
3. **Investigar la empresa antes de la entrevista:** las preguntas de «Qué averiguar» que arma el radar, una por una.

## Límites conocidos

- Hay reportes de usuarios con poca cuota diaria en `agy` con el plan Pro; si se acaba, Claude te lo dice y sigue
  sin Gemini.
- La página oficial de planes no detalla la cuota de la CLI para AI Pro: revisala en https://antigravity.google/pricing/.
- `agy` también puede usar una clave de la API (`"modelProvider": "gemini"` en
  `~/.gemini/antigravity-cli/settings.json` más `GEMINI_API_KEY`), pero eso gasta la cuota de la API, no la de la
  suscripción. Esta guía no lo usa.

## Fuentes

- Deprecación de Gemini Code Assist para individuos y Google AI Pro:
  https://developers.google.com/gemini-code-assist/docs/deprecations/code-assist-individuals
- Antigravity CLI, instalación: https://antigravity.google/docs/install?tab=cli
- Antigravity CLI, modo sin interfaz: https://antigravity.google/docs/cli/headless/
