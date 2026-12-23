# Radar de Empleo 🎯

[![Tests](https://github.com/saos1739/radar/actions/workflows/tests.yml/badge.svg)](https://github.com/saos1739/radar/actions/workflows/tests.yml)

> 🇪🇸 **[Leer en español](README.md)** · This is the English translation of the README. The tool itself (dashboard, messages, config keys and commands) is in Spanish.

> 🌐 **[See the live demo](https://saos1739.github.io/radar/)** · Demo with fictitious data: made-up companies, job postings and people, read-only and with nothing to install.

> 🧪 A personal project I use every day to look for my first IT job, published as part of my portfolio. You can try it **without accounts or keys** in demo mode (`python -m radar panel --demo`): it uses fictitious job postings and makes no requests to the internet.

**Radar de Empleo** ("Job Radar") tracks junior IT job postings on Argentine job boards, filters and scores them against my profile, analyzes them with AI (Gemini) and sends me a daily summary by **email**; WhatsApp is an optional channel. It works as a local web dashboard and also runs on its own every day on **GitHub Actions**, even when my PC is off.

**Looking for:** a first IT job as a Full Stack / Frontend / Backend Developer (Jr or Trainee), Data / BI Analyst Jr or Cloud Jr; also Functional Analyst Jr / Trainee and, as a plan B, IT Support Jr / PC technician · Buenos Aires City / South Greater Buenos Aires (on-site or hybrid) or remote.

## 🖼️ What it looks like

*Screenshots of demo mode: every company, job posting and person is fictitious.*

| Job postings, split into Development / Data / Functional / Support | What to do today |
|---|---|
| ![List of job postings with score, label and reasons](docs/img/panel-ofertas.png) | ![Today view: one posting at a time, with the three steps to apply and the follow-ups](docs/img/panel-hoy.png) |

| Analysis of a posting | Application ready |
|---|---|
| ![AI analysis and rule-based score](docs/img/panel-analisis.png) | ![Cover letter, message to the recruiter and interview questions](docs/img/panel-postulacion.png) |

**A CV for each posting:** the AI writes a one-page CV aimed at the role, using only what your `perfil/cv.md` says, ready to save as PDF. First it detects which applicant tracking system the posting was published with (Workday, SAP SuccessFactors, HiringRoom…) and applies its guidelines; next to the CV it shows which of the posting's keywords the CV covers and whether a photo is a good idea. What the posting asks for and you don't have is kept aside and never printed.

![CV tailored to a posting, ready to print](docs/img/panel-cv.png)

**Dark mode:** follows the system setting and can be switched with the 🌙 / ☀️ button in the top bar (the choice is remembered).

![Dashboard in dark mode](docs/img/panel-oscuro.png)

---

## ⚡ Quick start

Requires Python 3.12 or newer.

```powershell
git clone https://github.com/saos1739/radar.git
cd radar
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python -m radar panel --demo                 # fictitious postings, no keys or accounts (http://127.0.0.1:5051)
```

To use it with your own data:

```powershell
copy .env.example .env                       # your keys and contact details (never versioned)
copy perfil\cv.example.md perfil\cv.md       # your CV: the AI's single source of truth
copy perfil\candidato.example.json perfil\candidato.json  # area, education and texts for the no-AI templates
copy perfil\respuestas.example.md perfil\respuestas.md  # optional: your own texts for the form questions

python -m radar panel
```

The dashboard opens at 👉 **http://127.0.0.1:5050**. From **Configuración** (Settings) you load your CV, the Gemini key, the email account and, if you want it, WhatsApp.

### 🖱️ Start it with a double click (Windows)

`iniciar_radar.bat` does everything: the first time it creates the environment (outside the project folder, in `%LOCALAPPDATA%\RadarEmpleo\venv`) and installs the dependencies; after that it just opens the dashboard. If it was already running, it only opens the browser. Closing the black window shuts it down.

To have it on your desktop:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\crear_acceso_directo.ps1          # «Radar de Empleo» shortcut
powershell -ExecutionPolicy Bypass -File scripts\crear_acceso_directo.ps1 --demo   # demo mode shortcut
```

Right-click the shortcut to pin it to the taskbar or to Start. If it can't find Python 3.12 or newer, it tells you how to install it (`winget install Python.Python.3.12`).

---

## 🧭 What does it do?

```mermaid
flowchart LR
    S["Job boards<br>Get on Board · Bumeran · Zonajobs<br>Computrabajo · Empleos IT · Talent<br>Companies (Greenhouse · Lever · Ashby)<br>LinkedIn (disabled)"] --> R["Runner<br>pauses between requests<br>a failing source doesn't stop the run"]
    R --> F["Rule-based filters and score<br>(config.json, with tests)"]
    F --> DB[("SQLite")]
    DB --> P["Local web dashboard<br>statuses, AI, letters and CV"]
    P --> AI["Gemini<br>only with data from your CV"]
    P -. "public page of the posting<br>(no login)" .-> ATS["ATS detection<br>Workday · SuccessFactors · HiringRoom…"]
    N8["n8n (optional)<br>every day at 10:30"] --> P
    DB --> N["Notifiers<br>email · WhatsApp (optional)"]
    N --> M["Email"]
    N --> W["WhatsApp, optional<br>(CallMeBot)"]
    GH["GitHub Actions<br>every day at 10:17"] --> R
    GH <--> ST["radar-state branch<br>only hashes of notified and read postings"]
```

1. **Multi-board tracking.** It goes through the sources one by one, pausing between requests (see [Sources and limits](#sources-and-limits)). LinkedIn is disabled.
2. **Rule-based filter and score** (`radar/scoring.py`): it drops Senior/Lead roles, non-technical roles, required advanced English, 3+ years of experience and postings outside the area; it adds points for my own stack, junior/trainee level and proximity. Each posting gets a label (**encaja** "fits" / **aplicá igual** "apply anyway" / **revisá el nivel** "check the level") with its reasons, and gets extra points if it was published recently.
3. **Human in the loop.** Statuses: Nueva (New), Me interesa (Interested), Postulé (Applied), Entrevista (Interview), Rechazada (Rejected: they said no), Descartada (Discarded: your call). When you apply, it records which CV you sent (the main one, the tailored one or the base one, with its version), and a button adds a company to your blocklist.
4. **AI (Gemini, optional).** It analyzes postings (on its own, up to 12 per search scoring 50 or more, or the ones you ask for) against the target roles (development, data and cloud, plus functional analyst and IT support), drafts proposals and builds a **CV aimed at each posting** using **only** what is in `perfil/cv.md`. A check without AI warns if the generated CV mentions something your CV doesn't back up.
5. **ATS-ready CV and interview preparation.** It detects the posting's applicant tracking system and adapts the CV to its public guidelines, counts which of the posting's keywords it covers, and prepares a 45-to-60-second pitch, what to find out about the company and questions for the interviewer, using your application history as context.
6. **Notifications** by email and, if you set it up, also by WhatsApp (an optional channel), from your PC or from the cloud, and (optionally) **n8n** prepares the CV and pitch for the best new postings on its own, with a daily cap.
7. **A push to apply.** The «Hoy» (Today) view shows **one posting at a time**, with why it fits, what to watch out for and three steps: read the posting, apply with your CV (the dashboard opens the PDF for that profile and copies its location so you can attach it) and say what you did. With «Ya me postulé» (I applied), «No me interesa» (Not interested) or «Más tarde» (Later) the next one shows up, and «Deshacer» (Undo) brings the last one back. It also keeps a **daily goal** of applications with its streak, a **follow-up message** ready to copy for applications with no news (after a week and again 7 days later, with an «Ya escribí» (Already wrote) button), a form to **add job posts you found elsewhere** (LinkedIn, referrals, a company's website), which go through the same scoring and are saved as «Me interesa» (Interested) or straight as «Postulé» (Applied), the **effectiveness by job board and by profile** and **what to study**: the topics the analyzed postings ask for most that are not in my CV. The «Respuestas» (Answers) page drafts honest answers to the screening questions of application forms and adds my own texts («tell us about yourself», salary expectations); postings that ask those questions carry a «trae preguntas» (has questions) tag.

### Filtering rules

My own stack, the stack I don't have and the target roles come from `config.json` (`perfil.stack_core`, `perfil.stack_ajeno`, `perfil.puestos_objetivo`), so updating the profile doesn't require touching code.

**«Funcional» profile (optional).** With `perfil.funcional.habilitado` set to `true`, Functional Analyst Jr / Trainee, Systems Analyst Jr and Business Analyst Jr postings are evaluated with their own rules: they score only for what the CV brings to the role (`perfil.funcional.habilidades`: SQL, Figma prototypes, Scrum/Kanban, REST APIs and Postman, Salesforce); ERP functional roles (SAP, Dynamics, Oracle EBS and others) and analysts from other fields (sales, pricing, credit) are dropped; location, English, experience and seniority follow the development rules. They have their own tab, label and place in the daily summary (after development and data, before support). Neither the AI nor the templates without AI make up experience as a functional analyst.

**«Soporte» profile (plan B, optional).** With `perfil.soporte.habilitado` set to `true`, IT support, help desk and PC technician postings are evaluated with their own rules instead of being dropped: they score for what I know about hardware and Windows (`perfil.soporte.habilidades`); postings that aren't IT (sales, administrative, call center), from other fields (SAP, electronics) or level 2 and above are dropped; and they show up in their own tab. The extra searches (`perfil.soporte.palabras_clave`) are added automatically, the daily summary puts them last and the AI always presents that experience as **informal**, without making anything up. With `habilitado: false` (or without the section) everything works as before.

| Situation | Result |
|---|---|
| 0–1 years of experience | normal |
| 2 years | kept as **aplicá igual** ("apply anyway"), with a penalty |
| 3 years or more | excluded |
| Remote from abroad, accepting Argentina / LATAM / "anywhere" | kept, slight penalty |
| On-site or hybrid outside Argentina, or requires living in another country | excluded |
| Intermediate / upper-intermediate English (B2) | good enough |
| Required advanced, fluent, bilingual, C1 or C2 English | excluded; internships and trainee roles lose points instead |
| Advanced English as a plus, or a posting in English that accepts Argentina | loses points |
| Posting entirely in English that doesn't say it accepts Argentina | excluded |
| Part time or freelance | loses points, not excluded |
| No technology from my stack and no target role | dropped, unless it is an entry-level IT search (junior, trainee, talent pool) that doesn't ask for a foreign stack |
| Only title and location (full posting not fetched yet) | only explicit exclusions drop it; if the level is missing, it loses points and the posting is fetched |
| Company on your blocklist (`filtros.empresas_excluidas`; «Globex» also covers «Globex S.A.») | excluded |

### Postings straight from companies

The `empresas` source reads the postings each company publishes on **Greenhouse, Lever or Ashby** through their official public APIs (JSON, no login). The list lives in `busqueda.empresas` in `config.json`; to add a company, add its `nombre` (name), its `ats` (`greenhouse`, `lever` or `ashby`) and its `slug`, which is the last part of the URL of its careers page (for example `jobs.lever.co/despegar` → `despegar`). Only postings located in Argentina, Buenos Aires or LATAM, or remote with no country ("anywhere", "worldwide"), are kept; scoring applies the rest of the rules as with any job board.

### Sources and limits

| Source | How it is read | In the cloud |
|---|---|---|
| Get on Board | official public API (JSON) | yes |
| Bumeran and Zonajobs | the **internal API** their own website uses (`POST /api/avisos/searchV2`): it is neither public nor documented, so it can change or stop working without notice | yes |
| Computrabajo, Empleos IT, Talent.com | public HTML pages (BeautifulSoup) | yes |
| Companies | public Greenhouse, Lever and Ashby APIs (21 companies in `busqueda.empresas`) | yes |
| Email alerts | **read-only** IMAP from a single Gmail label; a base with no readers yet ([`docs/alertas-mail.md`](docs/alertas-mail.md), in Spanish) | **off**, and never in the cloud |
| LinkedIn | public guest endpoints | **disabled**: the source is still in the code, but out of `fuentes_activas` and `fuentes_ci` |

**Frequency.** In the cloud, one run per day at 10:17 Argentina time (GitHub may delay it a few minutes). With the dashboard open, it searches when it starts (if the last search is 2 hours old or more) and then every 6 hours (`busqueda.intervalo_horas`). With `notificaciones.modo` set to `"local"`, `python -m radar resumen` (what `resumen_diario.bat` runs) searches before sending the summary. n8n (10:30, optional) doesn't search: it prepares the CV and the speech for the best postings already saved.

**Limits.** A 1.2 s pause between requests (`busqueda.pausa_entre_pedidos_seg`); one page per keyword (`paginas_por_palabra`) on Computrabajo and Talent.com; Get on Board searches four fixed terms (up to two pages each) and three pages of each of its four categories; Bumeran and Zonajobs search with fourteen fixed short terms (development, data, business analysis and support) and Empleos IT with seventeen single words, because long phrases return nothing. The full posting is fetched only for the postings that pass the first filter, up to 40 per search (most recent and target roles first; the rest, in the next one). If a request fails, the source moves on to the next term (Computrabajo, instead, stops until the next search, and LinkedIn at the first 429). It only sees what each board publishes without logging in. The AI runs only on your PC, never in the cloud: after each local search it analyzes up to 12 postings scoring 50 or more (`ia.analizar_automaticamente`), plus whatever you ask for in the dashboard and the capped daily preparation.

---

## 💼 Design decisions and responsible use

- **It never applies on its own.** No function submits an application. The tool sorts, scores and drafts; the decision and the submission are always human.
- **It never logs in to any job board.** It uses only public pages and endpoints; it doesn't use or risk personal accounts. To detect the applicant tracking system it downloads the posting's public page; if the board refuses or asks for a login, it carries on without it.
- **It pauses between requests** (`busqueda.pausa_entre_pedidos_seg`, 1.2 s by default) and asks for a posting's details only if it passed the first filter. In the cloud it doesn't reprocess what it already notified.
- **Personal data stays out of the repo.** The CV, phone number, email, education, applications and keys live in files ignored by git (`.env`, `perfil/cv.md`, `perfil/candidato.json`, …) or in GitHub Secrets; the code holds nobody's texts and `tests/test_candidato.py` watches it. The repo only ships example versions (`*.example.md`) with fictitious data, and the cloud state stores only hashes.
- **The AI doesn't make things up.** The prompt requires it to use only the CV; if something isn't there, it doesn't claim it. Adapting the CV to an ATS is about getting past the first filter, not about pretending: keywords you don't have stay out, and the pitch and questions are about reaching the interview knowing what the company does.
- **It respects the job boards.** It only reads public pages and APIs, with pauses, for personal use and at low frequency (one run per day in the cloud; with the dashboard open, one every 6 hours). Each board has its own terms of use: if you use it, review them and set the active sources (`busqueda.fuentes_activas`) to what they allow. LinkedIn is left out of the cloud run.
- **Keys don't leak.** WhatsApp errors are translated into custom messages because the `requests` exception includes the URL with the apikey, and in the Actions logs it would be exposed to anyone with access to the repo.

---

## 🖥️ Local use

| Command | What it does |
|---|---|
| `python -m radar panel` | opens the web dashboard |
| `python -m radar panel --demo` | opens the dashboard with fictitious postings (port 5051; no search, AI, notifications or settings) |
| `python -m radar buscar` | runs one search |
| `python -m radar resumen` | searches and sends the summary (`--forzar` to resend) |
| `python -m radar probar-mail` | test email |
| `python -m radar probar-whatsapp` | test WhatsApp message |
| `python -m radar probar-alertas` | reads the email-alerts label (read-only) and counts the messages per domain |
| `python -m radar recalcular` | recalculates scores after changing filters |
| `python -m radar preparar` | tailored CV and pitch for the best new postings (`--max N`; respects the daily cap) |
| `python -m radar exportar-demo` | exports demo mode as a static site in `_site/` |
| `python -m pytest` · `ruff check .` | tests and lint |

**Daily summary on Windows (local mode).** With `notificaciones.modo` set to `"local"`, you can create a Task Scheduler task that runs `resumen_diario.bat` every day at 08:00 (with "Run task as soon as possible after a scheduled start is missed", it runs when you turn the PC on); the repo doesn't create it. If the dashboard is open at that time, it sends it too. Each posting is notified only once. Log: `%LOCALAPPDATA%\RadarEmpleo\resumen.log`.

### Email notifications

Dashboard → **Configuración → Correo**: Gmail with an [app password](https://myaccount.google.com/apppasswords) (not your regular password), stored only in `.env`.

### WhatsApp notifications (optional)

The summary arrives by email; WhatsApp is an extra channel. Without its two values it is skipped and the email is sent anyway.

It uses [CallMeBot](https://www.callmebot.com/blog/free-api-whatsapp-messages/): free, for personal use, it only sends messages to you.

1. Activate CallMeBot from your WhatsApp following its guide; it gives you an **apikey**.
2. Put `WHATSAPP_PHONE` (with country code) and `CALLMEBOT_APIKEY` in `.env`, or set them from **Configuración → WhatsApp**.
3. Test it with `python -m radar probar-whatsapp`.

The message includes the date, the 5 best-scored postings (score, label, title, company, work mode and link) and "+N más en tu mail" ("+N more in your email"). If it goes over the maximum length it is split into several messages with a pause between them. Channels are chosen in `notificaciones.canales`; if one fails, it is logged and the other one continues, and a posting counts as notified if it arrived through at least one.

> CallMeBot doesn't publish its maximum length or sending limits, which is why `whatsapp_max_caracteres` (900) and `whatsapp_pausa_seg` (5) are configurable.

### Enabling the AI (optional)

1. Get a free key at [Google AI Studio](https://aistudio.google.com/apikey).
2. Paste it in **Configuración → Inteligencia artificial** (it is stored in your `.env`).

### ATS-ready CV and interview preparation

On each posting, **✨ Generar CV con IA** ("Generate CV with AI") does this:

1. **Applicant tracking system.** It downloads the posting's public page (without logging in) and looks for the marks of Workday (`myworkdayjobs.com`), SAP SuccessFactors (`successfactors`, `jobs.sap.com`), HiringRoom (`hiringroom.com`), Greenhouse, Lever or Ashby in the URL, the description and the HTML. If there is no mark, Gemini reads an excerpt of the page. If no known ATS shows up either, the "system" is the job board itself (Bumeran, Computrabajo, LinkedIn…). If the board doesn't let it read the page (LinkedIn usually answers 429 or asks for a login), it carries on with what was already stored.
2. **Guidelines.** It adds that system's guidelines to the prompt, taken from its public documentation (`radar/ats.py`, with the sources), plus the general ATS ones: the posting's exact terms, acronym and full name, standard job titles, dates in a single format, one column and selectable text. Workday, SAP SuccessFactors, HiringRoom and Computrabajo publish something for candidates. For the rest I found nothing specific, and only the general ones are used.
3. **History.** It gives the AI your previous applications and how they went (applied with no answer and interviews, from your local database; without the company or your notes), only to decide what to highlight.
4. **No lying.** The no-making-things-up rule and the check against your `cv.md` stay the same: nothing new can put into the CV something your CV doesn't back up.

On the CV page, a panel that isn't printed shows the system and its guidelines. It also shows the **posting's keywords**: the ones already in the CV, the ones you have in your `cv.md` that were left out (you can add them right there) and the ones you don't have (those are never added). Finally, it says whether **a photo is a good idea** and why. To add one, save your photo as `perfil/foto.jpg` (or `.png`), which git ignores: a «Con foto» ("With photo") switch appears.

**Interview preparation.** The AI cover letter now also brings your **first-impression pitch** (45 to 60 seconds), **what to find out about the company** before going, and **3 questions to ask the interviewer**. They show up in the «Preparación de la entrevista» ("Interview preparation") card of each posting. The template without AI doesn't generate them.

### Automating it with n8n (optional)

The radar already searches, filters, scores and notifies on its own. [n8n](https://n8n.io) adds the last step: every day it asks the dashboard to prepare the CV and pitch for the best new postings.

1. Turn it on in `config.json`: `ia.preparacion_automatica.habilitada: true`. `max_por_dia` (3 by default) is the daily cap: each posting uses 2 or 3 Gemini requests. Only postings without a CV, with `puntaje_minimo` (70) or more, from the last `dias` (7) are included.
2. Install [Node.js](https://nodejs.org) **24**: n8n 2.x requires Node 24, and its documentation supports up to 24.x, so a newer version may not work. Then run `npm install -g n8n`. Node 24's npm warns that it didn't run the install scripts of several packages: that's normal, n8n starts anyway because it ships the prebuilt binaries it uses. Start it with `n8n start` (in PowerShell with scripts disabled, which is the default on Windows, `n8n.cmd start`) and open http://localhost:5678.
3. Import [`n8n/radar-preparar.json`](n8n/radar-preparar.json) (*Import from File*) and publish the workflow. It can also be done from the terminal, without opening n8n: `n8n import:workflow --input=n8n/radar-preparar.json`, `n8n list:workflow` to see its id and `n8n publish:workflow --id=<id>`. It runs every day at 10:30, Argentina time.
4. Keep the dashboard open (`iniciar_radar.bat`): the workflow calls `POST http://127.0.0.1:5050/api/preparar`, which prepares in the background.

If the PC is turned on after 10:30, n8n doesn't recover the missed run: the dashboard does it when it starts, once the first search finishes. It runs only once per day, whoever triggers it. The time is changed with `ia.preparacion_automatica.hora` (`"10:30"` by default, the same as the workflow).

The workflow uses an HTTP Request node, not «Execute Command» (n8n 2.x blocks it for security and there's no need to enable it). The API requires the `X-Radar-Cliente` header, so no web page you visit can trigger it. To test it without n8n: `python -m radar preparar --max 1`.

Since v3, n8n considers its npm package deprecated: the 2.x line that `npm install -g n8n` installs only gets security patches, and n8n recommends installing it with Docker. For this workflow (a schedule and an HTTP request) 2.x is enough.

---

## ☁️ Cloud use (GitHub Actions)

To get notifications **even when your PC is off**, the [`radar-diario.yml`](.github/workflows/radar-diario.yml) workflow runs every day at **10:17 (Argentina time)** and can also be run by hand from *Actions → Radar diario → Run workflow*.

**How to enable it**

1. In the repo: *Settings → Secrets and variables → Actions* and add `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `RADAR_DESTINATARIO`, `WHATSAPP_PHONE` and `CALLMEBOT_APIKEY` (WhatsApp is optional). If you want the recruiter message in the summary to carry your introduction, also add `RADAR_CANDIDATO_JSON` with the contents of your `perfil/candidato.json` on a single line, so GitHub masks all of it in the logs (without it, the message is generic). The cloud run doesn't use Gemini: the CV isn't in the repo and without it the analysis has nothing to compare against, so the summary uses the rule-based score.
2. In `config.json`, `notificaciones.modo` must be `"ci"`: that's how the repo ships. If you switched it to `"local"` to get the notices from your PC, set it back to `"ci"` and push the change (without the key, the value is `"local"`).
3. Run the workflow by hand. A second run doesn't repeat postings.

**`notificaciones.modo`** avoids duplicate notifications if you use both options: only the environment that matches the mode sends notifications. With `"ci"`, the Windows task and the dashboard don't send the summary (it can be forced with `python -m radar resumen --forzar`); with `"local"`, GitHub Actions sends nothing.

**How it works**

- `python -m radar resumen --ci` runs without the dashboard or a browser, and the notifications don't include links to the local dashboard.
- Each GitHub run starts empty, so already-notified postings and full postings already read are remembered in `notificados.json`, on the orphan branch `radar-state`. It stores **only hashes** (no titles, no companies, no application status) and forgets those not seen for more than 45 days.
- It searches `busqueda.fuentes_ci`, separate from `fuentes_activas`. **LinkedIn is disabled there** because it tends to block server IPs. A failing source is logged and skipped, it never stops the run, and the summary says which ones failed. If a notification channel fails, the workflow ends in red (GitHub usually tells you by email, depending on your notification settings).

> ℹ️ **Public repo:** GitHub disables scheduled workflows when the repo has had no activity for 60 days. If that happens: *Actions → Radar diario* and the **Enable workflow** button (or a commit and a manual run with *Run workflow*). Runs in public repos don't use your plan's minutes. GitHub may delay scheduled jobs by a few minutes.
>
> 🔐 **Anyone can read the Actions logs of a public repo.** That's why keys, the phone number and email addresses go only in *Secrets*: GitHub replaces those values with `***` in the logs. WhatsApp errors are also translated into custom messages, because the URL with the encoded apikey wouldn't match the secret and would be visible. A fork doesn't get your secrets.

### Live demo (GitHub Pages)

The [`demo-pages.yml`](.github/workflows/demo-pages.yml) workflow exports demo mode as a static site (`python -m radar exportar-demo _site`) and publishes it at https://saos1739.github.io/radar/ on every change in `radar/` and once a week (so relative dates stay fresh). It uses no secrets and not the real database: only the fictitious postings in `radar/demo.py`, and a test fails if the site contains anything else.

- The `?perfil=` and `?estado=` filters are pregenerated pages (a script redirects if they arrive as parameters); `?tema=dark|light` is handled by the browser, as in the dashboard.
- Forms and status changes are disabled with a "read-only demo" notice; the «Copiar» (Copy) buttons still work.
- To enable it: *Settings → Pages → Source: GitHub Actions*. To see it on your PC: `python -m radar exportar-demo` and open `_site/index.html`.

### Gemini from Claude Code too

If you have Google AI Pro, you can use it as a second opinion while working with Claude Code: [`docs/gemini-con-claude.md`](docs/gemini-con-claude.md) (in Spanish) explains how (Antigravity CLI, `agy -p`) and how it differs from the API key the radar uses.

---

## 🔐 Environment variables

Read from the environment or from `.env` (copy `.env.example`). In the cloud, from GitHub Secrets.

| Variable | What for | Required |
|---|---|---|
| `GMAIL_USER` | Gmail account that sends the summary | for email |
| `GMAIL_APP_PASSWORD` | Google app password | for email |
| `RADAR_DESTINATARIO` | who receives the email (if missing, `GMAIL_USER`) | no |
| `WHATSAPP_PHONE` | your phone number with country code | optional, for WhatsApp |
| `CALLMEBOT_APIKEY` | CallMeBot apikey | optional, for WhatsApp |
| `GEMINI_API_KEY` | AI analysis, letters and tailored CV | no |
| `CANDIDATO_NOMBRE` | name that signs the letters and heads the tailored CV | no |
| `CANDIDATO_TELEFONO`, `CANDIDATO_EMAIL` | contact details for the letters and the tailored CV (if missing, taken from `perfil/cv.md`) | no |
| `CANDIDATO_PRETENSION` | salary expectation for the «Respuestas» page (if missing, it suggests asking about the range) | no |
| `CANDIDATO_CV_PDF` | path to your main CV in PDF, to open it and attach it from «Hoy» | no |
| `CANDIDATO_CV_PDF_DATOS`, `CANDIDATO_CV_PDF_FUNCIONAL`, `CANDIDATO_CV_PDF_SOPORTE` | your other CVs, one per profile (if missing, «Hoy» uses the main one and says so) | no |
| `RADAR_CANDIDATO_JSON` | contents of `perfil/candidato.json` for the cloud, where that file doesn't exist | no |
| `RADAR_PYTHON` | path to a `python.exe` for `buscar_ofertas.bat` and `resumen_diario.bat` (if missing, they use the launcher's environment or `python`) | no |
| `RADAR_DB` | path to the SQLite database (by default `%LOCALAPPDATA%\RadarEmpleo\radar.db`) | no |
| `RADAR_ESTADO` | path to `notificados.json` in the cloud (set by the workflow) | only in CI |

---

## 🛠️ Code structure

```plaintext
radar/
├── .github/workflows/
│   ├── radar-diario.yml            # daily search and notifications in the cloud
│   ├── demo-pages.yml              # publishes the static demo on GitHub Pages
│   └── tests.yml                   # ruff + pytest on every push and PR
├── radar/
│   ├── sources/                    # one class per job board (they inherit from base.py)
│   ├── notifiers/                  # notification channels with a common interface
│   │   ├── base.py                 #   Notificador interface and Resultado
│   │   ├── email.py                #   Gmail SMTP
│   │   ├── whatsapp.py             #   channel + provider (CallMeBot)
│   │   └── formato.py              #   data of each posting for the notifications
│   ├── scoring.py                  # rule-based filter and score (evaluate and the shared rules)
│   ├── reglas/                     # rules for each profile (development, functional, support) and text rules
│   ├── runner.py                   # orchestrates the sources
│   ├── ai.py                       # analysis, letters and tailored CV with Gemini
│   ├── cv_adaptado.py              # tailored CV format, check against cv.md, coverage and header
│   ├── ats.py                      # the posting's applicant tracking system (Workday, SuccessFactors, HiringRoom…) and its guidelines
│   ├── preparacion.py              # automatic CV and pitch for the best postings, with a daily cap (n8n)
│   ├── cv_pdf.py                   # which PDF CV goes to each profile and what to say if it moved (no AI)
│   ├── hoy.py                      # the «Hoy» queue: which posting comes next, what you did with the last one and undo (no AI)
│   ├── respuestas.py               # answers to the screening questions of application forms
│   ├── estudio.py                  # what to study: what postings ask for most and the CV lacks (no AI)
│   ├── ci.py, estado_ci.py         # daily cloud run and its state
│   ├── db.py, config.py, util.py   # SQLite, configuration, utilities
│   ├── demo.py                     # demo mode: fictitious postings in a separate database
│   ├── demo_estatica.py            # exports demo mode as a static site (live demo)
│   ├── web.py, templates/, static/ # Flask dashboard
├── scripts/
│   ├── gestor_postulaciones.py     # application log in Markdown
│   ├── iniciar_radar.ps1           # what the double click does: sets up the environment and opens the dashboard
│   └── crear_acceso_directo.ps1    # creates the desktop shortcut (with radar.ico)
├── n8n/radar-preparar.json         # n8n workflow to import (daily preparation)
├── docs/img/                       # demo mode screenshots
├── tests/                          # pytest, no real requests to the internet
├── docs/specs/radar-v2.md          # v2 specification
├── docs/arquitectura.md            # how it is built inside
├── perfil/cv.example.md            # CV template (the real one is perfil/cv.md, ignored)
├── perfil/candidato.example.json   # template for your answers and AI data (the real candidato.json is ignored)
├── perfil/respuestas.example.md    # template for your own form texts (the real respuestas.md is ignored)
├── config.json                     # keywords, filters, profile, AI and notifications
├── .env.example                    # environment variables, without values
├── requirements.txt, requirements-dev.txt, ruff.toml
└── *.bat                           # Windows shortcuts
```

The path of a search, the sources, the scoring, the AI, the notifications and the automation are explained, with diagrams, in [docs/arquitectura.md](docs/arquitectura.md) (in Spanish), together with the check of each use of Flask, requests, BeautifulSoup and the Gemini API against their current documentation.

---

## ✅ Tests and quality

```powershell
pip install -r requirements-dev.txt
ruff check .
python -m pytest
```

The tests cover the scoring rules (with sample postings), message formatting and splitting, the notifiers with mocked SMTP and HTTP, the state between runs and the workflows. **No test makes requests to the internet**: the suite blocks sockets, so a test that forgets its mock fails instead of hitting a job board. `tests.yml` runs `ruff` and `pytest` on every push and pull request.

---

## 🧩 Stack and what I learned

**Stack:** Python 3.12 · Flask + Jinja2 · SQLite · requests + BeautifulSoup · Gemini REST API · Gmail SMTP · CallMeBot · GitHub Actions · pytest + ruff.

- **Rules as data, with tests.** Moving the stack and the roles to `config.json` and writing one test per rule made adjusting the filters safe, and a profile change doesn't touch code.
- **Separating channel from provider.** Message formatting and splitting don't depend on CallMeBot, so replacing it with Twilio or the Meta Cloud API means adding one class.
- **Stateless processes.** An Actions run starts empty, so the "what did I already notify and read" state travels on a separate branch, with hashes only, with expiry and without repeating notifications.
- **Errors leak secrets too.** The URL with the apikey shows up in `requests` exceptions; the fix was to translate them and cover it with a test.
- **Tolerating partial failures.** A failing source or channel doesn't stop the run: it's reported and the run goes on, and only what actually arrived is marked as notified.

---

## 👤 Author

[GitHub](https://github.com/saos1739) · [LinkedIn](https://www.linkedin.com/in/rojasantiagoa)

## 📄 License

[MIT](LICENSE): you can use, copy and modify it. The companies and job postings in demo mode are fictitious; any resemblance to a real company is coincidental.
