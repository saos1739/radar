# Enciende el panel de Radar de Empleo con un doble clic (lo llama iniciar_radar.bat).
#   iniciar_radar.bat                  abre el panel (puerto 5050)
#   iniciar_radar.bat --demo           abre el panel con ofertas ficticias (puerto 5051)
#   iniciar_radar.bat --solo-preparar  solo crea el entorno e instala las dependencias
# Variable opcional: RADAR_SIN_NAVEGADOR=1 evita abrir el navegador.
# Solo ASCII: Windows PowerShell 5.1 lee mal los acentos de un .ps1 sin BOM.

$ErrorActionPreference = "Continue"
$demo = $args -contains "--demo"
$soloPreparar = $args -contains "--solo-preparar"
$sinNavegador = [bool]$env:RADAR_SIN_NAVEGADOR

$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

$puerto = if ($demo) { 5051 } else { 5050 }
$url = "http://127.0.0.1:$puerto"
# El entorno vive fuera de la carpeta del proyecto (que puede estar sincronizada con Google Drive u OneDrive).
$carpeta = Join-Path $env:LOCALAPPDATA "RadarEmpleo"
$venv = Join-Path $carpeta "venv"
$py = Join-Path $venv "Scripts\python.exe"

function Fallar($mensaje) {
    Write-Host ""
    Write-Host "ERROR: $mensaje" -ForegroundColor Red
    exit 1
}

function Panel-Abierto {
    try { Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 2 | Out-Null; return $true } catch { return $false }
}

function Buscar-Python {
    # Devuelve el comando de un Python 3.12 o mas nuevo (programa y argumentos), o $null si no hay.
    foreach ($candidato in @(@("py", "-3.12"), @("py", "-3"), @("python"))) {
        $cmd = Get-Command $candidato[0] -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        $extra = @($candidato | Select-Object -Skip 1)
        & $cmd.Source @extra -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { return , (@($cmd.Source) + $extra) }
    }
    return $null
}

# 1. Si el panel ya esta corriendo, solo se abre el navegador.
if (-not $soloPreparar -and (Panel-Abierto)) {
    Write-Host "El panel ya esta corriendo en $url."
    if (-not $sinNavegador) { Start-Process $url }
    exit 0
}

# 2. Primera vez: crear el entorno virtual.
if (-not (Test-Path $py)) {
    $python = Buscar-Python
    if (-not $python) {
        Fallar "No encontre Python 3.12 o mas nuevo. Instalalo con:  winget install Python.Python.3.12  y volve a abrir este acceso."
    }
    Write-Host "Primera vez: preparando el entorno (tarda un par de minutos)..."
    New-Item -ItemType Directory -Force $carpeta | Out-Null
    $extra = @($python | Select-Object -Skip 1)
    & $python[0] @extra -m venv $venv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $py)) { Fallar "No se pudo crear el entorno virtual en $venv." }
}

# 3. Instalar las dependencias la primera vez y cada vez que cambia requirements.txt.
$requisitos = Join-Path $raiz "requirements.txt"
$marca = Join-Path $venv "requirements.sha256"
$huella = (Get-FileHash $requisitos -Algorithm SHA256).Hash
if (-not (Test-Path $marca) -or (Get-Content $marca -Raw).Trim() -ne $huella) {
    Write-Host "Instalando dependencias..."
    & $py -m pip install --quiet --disable-pip-version-check -r $requisitos
    if ($LASTEXITCODE -ne 0) { Fallar "No se pudieron instalar las dependencias (revisa tu conexion a internet)." }
    Set-Content -Path $marca -Value $huella
}

if ($soloPreparar) {
    Write-Host "Entorno listo."
    exit 0
}

# 4. Encender el panel (abre el navegador solo). Cerrar esta ventana lo apaga.
$argumentos = @("-m", "radar", "panel")
if ($demo) { $argumentos += "--demo" }
if ($sinNavegador) { $argumentos += "--no-browser" }
& $py @argumentos
exit $LASTEXITCODE
