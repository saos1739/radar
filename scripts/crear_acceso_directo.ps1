# Crea en el escritorio el acceso directo "Radar de Empleo" (doble clic y se abre el panel).
#   powershell -ExecutionPolicy Bypass -File scripts\crear_acceso_directo.ps1          acceso al panel real
#   powershell -ExecutionPolicy Bypass -File scripts\crear_acceso_directo.ps1 --demo   acceso al panel con ofertas ficticias
# Para tenerlo tambien en la barra de tareas o en Inicio: clic derecho sobre el acceso > Anclar.
# Solo ASCII: Windows PowerShell 5.1 lee mal los acentos de un .ps1 sin BOM.

$demo = $args -contains "--demo"
$raiz = Split-Path -Parent $PSScriptRoot
# GetFolderPath resuelve el escritorio real aunque este redirigido a OneDrive.
$escritorio = [Environment]::GetFolderPath("Desktop")
$nombre = if ($demo) { "Radar de Empleo (demo).lnk" } else { "Radar de Empleo.lnk" }

$shell = New-Object -ComObject WScript.Shell
$acceso = $shell.CreateShortcut((Join-Path $escritorio $nombre))
$acceso.TargetPath = Join-Path $raiz "iniciar_radar.bat"
$acceso.Arguments = if ($demo) { "--demo" } else { "" }
$acceso.WorkingDirectory = $raiz
$acceso.IconLocation = (Join-Path $PSScriptRoot "radar.ico") + ",0"
$acceso.Description = if ($demo) { "Radar de Empleo con ofertas ficticias" } else { "Abre el panel de Radar de Empleo" }
$acceso.Save()

Write-Host "Acceso directo creado: $(Join-Path $escritorio $nombre)"
