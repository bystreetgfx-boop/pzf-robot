# Carga las claves de Instagram, YouTube y el aviso al movil como SECRETOS del repositorio pzf-robot en GitHub.
# Lo ejecuta Pablo (no Claude): lee los archivos de claves del PC y se los pasa a GitHub sin ensenarlos en pantalla.
# Uso: doble clic en CARGAR_CLAVES.cmd
$ErrorActionPreference = "Continue"   # gh escribe sus avisos por stderr: no deben parar el script
$gh = "C:\Program Files\GitHub CLI\gh.exe"
$repo = "bystreetgfx-boop/pzf-robot"
$p = "F:\PZF_MEDIA\02_PROYECTOS\videos\pablo"
Start-Transcript -Path "F:\PZF_MEDIA\02_PROYECTOS\pzf-robot\cargar_claves.log" -Force | Out-Null  # solo mensajes, nunca los valores

function Poner($nombre, $valor) {
    $valor | & $gh secret set $nombre -R $repo 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) { Write-Host "  OK  $nombre" -ForegroundColor Green } else { Write-Host "  FALLO  $nombre" -ForegroundColor Red; $script:fallos++ }
}

$fallos = 0
& $gh auth status *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Primero hay que conectar GitHub en esta ventana (solo esta vez):" -ForegroundColor Yellow
    Write-Host " 1) Si pregunta 'Authenticate Git...', pulsa Enter." -ForegroundColor Yellow
    Write-Host " 2) Pulsa Enter otra vez: se abre el navegador. Pega el codigo (ya esta copiado) y pulsa Authorize." -ForegroundColor Yellow
    & $gh auth login --web -h github.com -p https -s workflow
    & $gh auth status *> $null
    if ($LASTEXITCODE -ne 0) { Write-Host "`nNo se pudo conectar con GitHub." -ForegroundColor Red; Read-Host "`nPulsa Enter para cerrar"; exit 1 }
}

$ig = Get-Content "$p\instagram.json" -Raw | ConvertFrom-Json
Poner "IG_TOKEN" $ig.token
Poner "IG_ID" "$($ig.ig_id)"
$cl = Get-Content "$p\youtube_cliente.json" -Raw | ConvertFrom-Json
if ($cl.installed) { $c = $cl.installed } elseif ($cl.web) { $c = $cl.web } else { $c = $cl }
Poner "YT_CLIENT_ID" $c.client_id
Poner "YT_CLIENT_SECRET" $c.client_secret
Poner "YT_REFRESH_TOKEN" (Get-Content "$p\youtube_token.json" -Raw | ConvertFrom-Json).refresh_token
Poner "NTFY_TEMA" (Get-Content "F:\PZF_MEDIA\00_CONTROL\ntfy_tema.txt" -Raw).Trim()

if ($fallos -eq 0) { Write-Host "`nListo: 6 claves cargadas en GitHub (no se han mostrado)." -ForegroundColor Green }
else { Write-Host "`n$fallos claves fallaron." -ForegroundColor Red }
Stop-Transcript | Out-Null
Read-Host "`nPulsa Enter para cerrar"
