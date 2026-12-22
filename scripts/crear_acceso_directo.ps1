# Crea en el escritorio el acceso directo "Radar de Empleo" (doble clic y se abre el panel).
#   powershell -ExecutionPolicy Bypass -File scripts\crear_acceso_directo.ps1               acceso al panel real
#   powershell -ExecutionPolicy Bypass -File scripts\crear_acceso_directo.ps1 --postularme  acceso "Postularme": el panel
#       real en "Hoy", sin consola; lo prende si esta apagado y lo reinicia si corre codigo viejo (radar/acceso.py)
#   powershell -ExecutionPolicy Bypass -File scripts\crear_acceso_directo.ps1 --demo        acceso al panel con ofertas ficticias
# Para tenerlo tambien en la barra de tareas o en Inicio: clic derecho sobre el acceso > Anclar.
# Solo ASCII: Windows PowerShell 5.1 lee mal los acentos de un .ps1 sin BOM.

$demo = $args -contains "--demo"
$postularme = $args -contains "--postularme"
$raiz = Split-Path -Parent $PSScriptRoot
# GetFolderPath resuelve el escritorio real aunque este redirigido a OneDrive.
$escritorio = [Environment]::GetFolderPath("Desktop")
$nombre = if ($demo) { "Radar de Empleo (demo).lnk" } elseif ($postularme) { "Postularme.lnk" } else { "Radar de Empleo.lnk" }

$shell = New-Object -ComObject WScript.Shell
$acceso = $shell.CreateShortcut((Join-Path $escritorio $nombre))
if ($postularme) {
    # Lo que abre el acceso queda en la PC: si el proyecto esta en Google Drive y Drive no esta montado, puede avisarlo.
    & (Join-Path $PSScriptRoot "iniciar_radar.ps1") --solo-preparar
    if ($LASTEXITCODE -ne 0) { exit 1 }
    $carpeta = Join-Path $env:LOCALAPPDATA "RadarEmpleo"
    Copy-Item (Join-Path $PSScriptRoot "postularme.pyw"), (Join-Path $PSScriptRoot "radar.ico") $carpeta -Force -ErrorAction Stop
    $acceso.TargetPath = Join-Path $carpeta "venv\Scripts\pythonw.exe"
    $acceso.Arguments = '"{0}" "{1}"' -f (Join-Path $carpeta "postularme.pyw"), $raiz
    $acceso.WorkingDirectory = $carpeta
    $acceso.IconLocation = (Join-Path $carpeta "radar.ico") + ",0"
    $acceso.Description = "Abre el panel de Radar de Empleo en Hoy"
} else {
    $acceso.TargetPath = Join-Path $raiz "iniciar_radar.bat"
    $acceso.Arguments = if ($demo) { "--demo" } else { "" }
    $acceso.WorkingDirectory = $raiz
    $acceso.IconLocation = (Join-Path $PSScriptRoot "radar.ico") + ",0"
    $acceso.Description = if ($demo) { "Radar de Empleo con ofertas ficticias" } else { "Abre el panel de Radar de Empleo" }
}
$acceso.Save()

Write-Host "Acceso directo creado: $(Join-Path $escritorio $nombre)"
