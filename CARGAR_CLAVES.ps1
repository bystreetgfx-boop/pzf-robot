# Carga las claves de Instagram, YouTube y el aviso al móvil como SECRETOS del repositorio pzf-robot en GitHub.
# Lo ejecuta Pablo (no Claude): lee los archivos de claves del PC y se los pasa a GitHub sin enseñarlos en pantalla.
# Antes: gh auth login   (una vez)
$ErrorActionPreference = "Stop"
$repo = "bystreetgfx-boop/pzf-robot"
$p = "F:\PZF_MEDIA\02_PROYECTOS\videos\pablo"

$ig = Get-Content "$p\instagram.json" -Raw | ConvertFrom-Json
$ig.token | gh secret set IG_TOKEN -R $repo
"$($ig.ig_id)" | gh secret set IG_ID -R $repo

$cl = Get-Content "$p\youtube_cliente.json" -Raw | ConvertFrom-Json
if ($cl.installed) { $c = $cl.installed } elseif ($cl.web) { $c = $cl.web } else { $c = $cl }
$c.client_id | gh secret set YT_CLIENT_ID -R $repo
$c.client_secret | gh secret set YT_CLIENT_SECRET -R $repo
(Get-Content "$p\youtube_token.json" -Raw | ConvertFrom-Json).refresh_token | gh secret set YT_REFRESH_TOKEN -R $repo

(Get-Content "F:\PZF_MEDIA\00_CONTROL\ntfy_tema.txt" -Raw).Trim() | gh secret set NTFY_TEMA -R $repo

Write-Host "Listo: claves cargadas en GitHub (no se han mostrado)." -ForegroundColor Green
gh secret list -R $repo
