# Robot PZF (Instagram + YouTube sin PC)

Publica solo, gratis, con GitHub Actions. Los vídeos están en `v/` y GitHub Pages los sirve.
- `robot/robot.py`: las reglas (ver el principio del archivo).
- `.github/workflows/instagram.yml`: cada 20 min · `youtube.yml`: cada madrugada.
- `datos/catalogo.json`: vídeos y textos · `datos/estado.json`: lo publicado y el diario del robot.
- Pestaña **Actions** de GitHub: ahí se ve cada pasada (y se puede lanzar a mano con "Run workflow").
- Para parar Instagram una temporada: en `datos/estado.json` pon `"freno_hasta": "2027-01-15T12:00"`.
