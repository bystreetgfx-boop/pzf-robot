"""ROBOT PZF EN LA NUBE (1 dic 2026). Publica solo, sin el PC de Pablo, gratis, con GitHub Actions.
  python robot/robot.py ig   → cada 20 min (lo lanza .github/workflows/instagram.yml): mira si toca publicar algo en
                               Instagram @shatterdaprice y, si toca, lo publica (como mucho 1 cosa por pasada).
  python robot/robot.py yt   → cada día de madrugada (youtube.yml): sube y deja PROGRAMADOS los Shorts del día en YouTube.
  python robot/robot.py ver  → dice qué haría ahora, sin publicar nada.
Reglas (las mismas que en el PC, 30 nov 2026):
  Instagram: solo 12-22 h (hora de España) · 13:00 historia con la cuenta atrás del día · 3-5 Trial Reels (empieza en 3, +1
  cada 3 días sin quejas, máx. 5) · 20:30 Reel normal (cuenta atrás hasta el 24 dic; después un v4) · ≥90 min entre
  publicaciones · máx. 6 al día · cada uno de una canción distinta y nunca la de la anterior · nunca un trozo ya publicado ·
  nunca la plantilla de las 3 últimas. Si Instagram se queja de "demasiadas acciones": 7 días parado y aviso al móvil (ntfy).
  YouTube: 8 Shorts al día programados de 11 a 22 h · máx. 2 por canción y por plantilla · nunca dos seguidos iguales.
  Cuando se acaba lo nuevo, se reciclan los más antiguos (los publicados hace más de 21 días, el más antiguo primero): así no se para nunca.
Claves (secretos del repositorio, nunca en el código): IG_TOKEN, IG_ID, YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN, NTFY_TEMA.
Estado: datos/estado.json (lo actualiza y lo guarda el propio robot con un commit).
"""
import datetime as dt
import http.client
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
CAT = json.loads((RAIZ / "datos" / "catalogo.json").read_text(encoding="utf-8"))
# 3 dic: un especial al que le falte un campo se ignora (si no, un KeyError pararía todo Instagram)
# 8 dic: «solo_ig»: true → solo Instagram (sin YouTube ni Facebook), no necesita yt_titulo ni yt_desc; «tipo_ig»: "trial" → Trial Reel
CAT["especiales"] = [e for e in CAT.get("especiales", []) if all(k in e for k in ("archivo", "dia", "texto") + (() if e.get("solo_ig") else ("yt_titulo", "yt_desc")))]
SOLO_IG = {e["archivo"] for e in CAT["especiales"] if e.get("solo_ig")}


def nombre_esp(e):
    return (e.get("yt_titulo") or e.get("nombre") or e["archivo"].rsplit(".", 1)[0]).replace("#shorts", "").strip()
EST_P = RAIZ / "datos" / "estado.json"
EST = json.loads(EST_P.read_text(encoding="utf-8"))
TZ = ZoneInfo("Europe/Madrid")
WEB = os.environ.get("WEB_URL", "https://bystreetgfx-boop.github.io/pzf-robot/v/")
SALE = dt.date(2026, 12, 24)
GRAPH = "https://graph.facebook.com/v25.0/"
HORARIO = {3: ["12:30", "15:00", "17:30"], 4: ["12:15", "14:15", "16:15", "18:15"], 5: ["12:00", "13:40", "15:20", "17:00", "18:40"]}
HORA_NORMAL, HORA_HISTORIA = "20:30", "13:00"
HUECO_MIN, TOPE_24H, FRENO_DIAS = 90, 6, 7
YT_POR_DIA = 2  # 2 dic: con 8-12 al día YouTube dejó de enseñarlos (media 16 visitas); antes, 1 cada 2 días daba 500-900
REANUDA = dt.datetime(2026, 11, 30, 16, 0, tzinfo=TZ)


def ahora():
    return dt.datetime.now(TZ)


def guardar():
    EST_P.write_text(json.dumps(EST, ensure_ascii=False, indent=1), encoding="utf-8")


def log(t):
    print(f"{ahora():%Y-%m-%d %H:%M} {t}", flush=True)
    EST.setdefault("diario", []).append(f"{ahora():%Y-%m-%d %H:%M} {t}")
    EST["diario"] = EST["diario"][-300:]


def avisar(t):
    tema = os.environ.get("NTFY_TEMA")
    if not tema:
        return
    try:
        urllib.request.urlopen(urllib.request.Request(f"https://ntfy.sh/{tema}", data=t.encode(), method="POST",
                                                      headers={"Priority": "high"}), timeout=20)
    except Exception:  # noqa: BLE001
        pass


def fecha_de(x):
    try:
        f = dt.datetime.fromisoformat(x["fecha"])
        return f if f.tzinfo else f.replace(tzinfo=TZ)
    except (KeyError, ValueError):
        return None


def cancion_de(nombre):
    p = nombre.split("_")
    base = p[2] if len(p) > 2 and p[0].isdigit() else nombre
    return base.split(" ")[0][:10].lower()


def plantilla_de(nombre):
    return nombre.rsplit("_ed_", 1)[1].split(".")[0] if "_ed_" in nombre else None


def trozo_de(nombre):
    return nombre.split("_")[0] if nombre[:3].isdigit() else nombre


def linea_fecha(hoy):
    enlace = CAT.get("enlace_maqueta")  # 3 dic: Pablo lo pone en catalogo.json cuando la maqueta esté subida
    if hoy < SALE:
        return "📅 La maqueta sale el 24 de diciembre."
    return ("📅 La maqueta sale HOY." if hoy == SALE else "📅 La maqueta ya está fuera.") + (f" 🔗 {enlace}" if enlace else "")


def con_fecha_y_tags(texto, semilla):
    """Mete la línea de fecha antes de los hashtags y cambia 2 hashtags (cada publicación con mezcla distinta)."""
    lineas = texto.rstrip("\n").split("\n")
    k = max((i for i, l in enumerate(lineas) if l.startswith("#")), default=len(lineas))
    if k < len(lineas):
        rnd = random.Random(semilla)
        fijos = [t for t in lineas[k].split() if t in ("#detumaldadvoyasacardinero", "#waxbabosa", "#oneshot")]
        lineas[k] = " ".join(fijos + rnd.sample(CAT["hashtags_extra"], 4))
    lineas[k:k] = [linea_fecha(ahora().date()), ""]
    return "\n".join(lineas).replace("\n\n\n", "\n\n") + "\n"


# ───────────────────────── Instagram ─────────────────────────
def ig(metodo, ruta, _tok=None, **datos):
    tok = _tok or os.environ["IG_TOKEN"]
    url = GRAPH + ruta
    if metodo == "GET":
        req = urllib.request.Request(url + "?" + urllib.parse.urlencode({**datos, "access_token": tok}))
    else:
        req = urllib.request.Request(url + "?" + urllib.parse.urlencode({"access_token": tok}), method="POST",
                                     data=json.dumps(datos, ensure_ascii=False).encode(),
                                     headers={"Content-Type": "application/json"})
    for n in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            txt = e.read().decode(errors="replace")
            try:
                err = json.loads(txt).get("error", {})
            except ValueError:
                err = {"message": txt[:300]}
            if e.code >= 500 or err.get("is_transient"):
                time.sleep(10 * (n + 1))
                continue
            raise RuntimeError(f"Instagram dice ({e.code}): {err.get('message', txt[:300])}") from None
        except urllib.error.URLError as e:
            time.sleep(10 * (n + 1))
            last = e
    raise RuntimeError(f"Instagram no responde: {locals().get('last', '')}")


def ig_publicar(archivo, tipo, texto):
    yo = os.environ.get("IG_ID", "").strip()
    if not yo.isdigit():
        yo = "17841445532119026"  # @shatterdaprice (id público de la cuenta, no es secreto)
    url = WEB + urllib.parse.quote(archivo)
    with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60) as r:  # el vídeo tiene que estar en la web
        if r.status != 200:
            raise RuntimeError(f"el vídeo no está en la web ({r.status})")
    if tipo == "historia":
        cuerpo = {"media_type": "STORIES", "video_url": url}
    else:
        cuerpo = {"media_type": "REELS", "video_url": url, "caption": texto}
        if tipo == "trial":
            cuerpo["trial_params"] = {"graduation_strategy": "SS_PERFORMANCE"}  # si funciona, Instagram lo enseña a los seguidores
    cont = ig("POST", f"{yo}/media", **cuerpo)["id"]
    for _ in range(60):
        time.sleep(10)
        st = ig("GET", cont, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram no aceptó el vídeo: {st.get('status')}")
    else:
        raise RuntimeError("Instagram tardó más de 10 min en procesarlo")
    return ig("POST", f"{yo}/media_publish", creation_id=cont).get("id")


# ───────────────────────── Facebook: página Waxbabosa (2 dic 2026) ─────────────────────────
# Cada reel que sale en Instagram se sube también como reel a la página de Facebook (no las historias).
# Usa el mismo token (cuenta de PZF, sin restricciones) si tiene permiso de página: pages_show_list,
# pages_read_engagement y pages_manage_posts. Página: FB_PAGE_ID o la que se llame «Waxbabosa». Si no hay permiso,
# no hace nada (lo dice en el diario 1 vez al día). Un fallo en Facebook nunca afecta a Instagram.
_FB = {}


def fb_pagina():
    if "p" in _FB:
        return _FB["p"]
    _FB["p"] = None
    try:
        cuentas = ig("GET", "me/accounts", fields="id,name,access_token").get("data", [])
    except RuntimeError as e:
        _FB["error"] = str(e)[:150]
        return None
    pid = os.environ.get("FB_PAGE_ID", "").strip()
    for c in cuentas:
        if (pid and c["id"] == pid) or (not pid and "waxbabosa" in c.get("name", "").lower()):
            _FB["p"] = (c["id"], c["name"], c["access_token"])
    if not _FB["p"]:
        _FB["error"] = f"el token no ve la página (ve: {[c.get('name') for c in cuentas]})"
    return _FB["p"]


def fb_publicar(archivo, texto):
    p = fb_pagina()
    if not p:
        raise RuntimeError("sin página")
    pid, _, ptok = p
    vid = ig("POST", f"{pid}/video_reels", ptok, upload_phase="start")["video_id"]
    req = urllib.request.Request(f"https://rupload.facebook.com/video-upload/v25.0/{vid}", method="POST",
                                 headers={"Authorization": f"OAuth {ptok}", "file_url": WEB + urllib.parse.quote(archivo)})
    with urllib.request.urlopen(req, timeout=300) as r:
        if not json.loads(r.read().decode() or "{}").get("success"):
            raise RuntimeError("Facebook no aceptó el vídeo")
    ig("POST", f"{pid}/video_reels", ptok, upload_phase="finish", video_id=vid, video_state="PUBLISHED",
       description=texto[:2200])
    return vid


def paso_fb(archivo, texto):
    if not fb_pagina():
        hoy = ahora().date().isoformat()
        if EST.get("aviso_fb") != hoy:
            EST["aviso_fb"] = hoy
            log(f"Facebook: sin publicar (sin permiso de página: {_FB.get('error', '')})")
            avisar(f"Facebook (Waxbabosa): el token no ve la página, hoy no se publica en FB. {_FB.get('error', '')[:120]}")
        return
    try:
        vid = fb_publicar(archivo, texto)
        EST.setdefault("fb", []).append({"archivo": archivo, "fecha": ahora().isoformat(timespec="seconds"), "id": vid})
        EST["fb"] = EST["fb"][-300:]
        log(f"Facebook: ¡publicado! reel · {archivo}")
    except Exception as e:  # noqa: BLE001
        log(f"Facebook: falló · {archivo}: {str(e)[:200]}")
        hoy = ahora().date().isoformat()  # 3 dic: si falla 2 veces el mismo día, aviso al móvil (una vez)
        EST.setdefault("fb_fallos", {})[hoy] = EST.get("fb_fallos", {}).get(hoy, 0) + 1
        EST["fb_fallos"] = {k: v for k, v in EST["fb_fallos"].items() if k >= hoy}
        if EST["fb_fallos"][hoy] == 2:
            avisar(f"Facebook (Waxbabosa): 2 fallos hoy al publicar. Último: {str(e)[:150]}")


def ig_pubs(sin_historias=True):
    return [x for x in EST["ig"] if not (sin_historias and x["tipo"] == "historia")]


def trials_del_dia():
    desde = REANUDA
    if EST.get("ultimo_freno"):
        desde = max(desde, dt.datetime.fromisoformat(EST["ultimo_freno"]))
    return min(5, 3 + max(0, (ahora() - desde).days) // 3)


def elegir_ig(prohibidas, normal=False):
    pubs = ig_pubs()
    nombres = {x["archivo"] for x in pubs}
    trozos = {trozo_de(x["archivo"]) for x in pubs if not x.get("pc")}  # ya salidos en v4
    del_pc = {trozo_de(x["archivo"]) for x in pubs if x.get("pc")}     # salidos en una versión vieja (v3/original)
    ult_pl = {plantilla_de(x["archivo"]) for x in pubs[-3:]} - {None}
    lista = [c for c in CAT["v4"] if (c["normal_ok"] or not normal) and cancion_de(c["archivo"]) not in prohibidas
             and EST["fallos"].get(c["archivo"], 0) < 2]
    rnd = random.Random(ahora().strftime("%Y%m%d%H"))
    lista.sort(key=lambda c: -peso(c, rnd))  # lo que mejor funciona, antes (con azar para seguir probando)
    # 0: trozo nunca publicado + plantilla distinta · 1: trozo de versión vieja + plantilla distinta · 2: sin mirar plantilla
    for pasada in (0, 1, 2):
        for c in lista:
            if c["archivo"] in nombres or c["trozo"] in trozos:
                continue
            if pasada == 0 and c["trozo"] in del_pc:
                continue
            if pasada < 2 and c["plantilla"] in ult_pl:
                continue
            return c
    # reciclar: lo publicado hace más de 21 días, el más antiguo primero
    viejos = {x["archivo"]: fecha_de(x) for x in pubs if fecha_de(x) and ahora() - fecha_de(x) > dt.timedelta(days=21)}
    recientes = {x["archivo"] for x in pubs if x["archivo"] not in viejos}
    cands = sorted((c for c in lista if c["archivo"] in viejos and c["archivo"] not in recientes), key=lambda c: viejos[c["archivo"]])
    return cands[0] if cands else None


def que_toca_ig():
    """(archivo, tipo, texto) o None."""
    t = ahora()
    hm, hoy = f"{t:%H:%M}", t.date()
    if not 12 <= t.hour < 22:  # (hora de Madrid)
        return None
    if EST.get("freno_hasta") and t < dt.datetime.fromisoformat(EST["freno_hasta"]):
        return None
    de_hoy = [x for x in EST["ig"] if (fecha_de(x) or t - dt.timedelta(days=9)).date() == hoy]
    cuenta = CAT["cuenta"].get(hoy.isoformat())
    if cuenta and hm >= HORA_HISTORIA and not any(x["tipo"] == "historia" for x in de_hoy) \
            and EST["fallos"].get("historia_" + hoy.isoformat(), 0) < 2:
        return cuenta["archivo"], "historia", ""
    reels = [x for x in ig_pubs() if fecha_de(x)]
    if reels and t - max(fecha_de(x) for x in reels) < dt.timedelta(minutes=HUECO_MIN):
        return None
    if sum(1 for x in reels if t - fecha_de(x) < dt.timedelta(hours=24)) >= TOPE_24H:
        return None
    hoy_reels = [x for x in de_hoy if x["tipo"] != "historia"]
    # 2 dic: vídeos especiales de WAXBABOSA (one shot…) con día fijo en catalogo.json → «especiales»
    hechos_ig = {x["archivo"] for x in EST["ig"]}
    for e in CAT.get("especiales", []):
        if e["dia"] <= hoy.isoformat() and hm >= e.get("hora_ig", "18:00") and e["archivo"] not in hechos_ig                 and EST["fallos"].get(e["archivo"], 0) < 2 and e["archivo"] not in EST.get("vetados", []):
            return e["archivo"], e.get("tipo_ig", "especial"), e["texto"]  # 3 dic (Pablo): los especiales salen con su texto tal cual
    canciones = {cancion_de(x["archivo"]) for x in hoy_reels if x["archivo"][:3].isdigit()}
    ultima = {cancion_de(ig_pubs()[-1]["archivo"])} if ig_pubs() else set()
    if hm >= HORA_NORMAL and not any(x["tipo"] == "normal" for x in hoy_reels):
        if cuenta and not any(x["archivo"] == cuenta["archivo"] and x["tipo"] == "normal" for x in EST["ig"]):
            return cuenta["archivo"], "normal", con_fecha_y_tags(cuenta["texto"], t.timestamp())
        c = elegir_ig(canciones | ultima, normal=True)
        return (c["archivo"], "normal", con_fecha_y_tags(c["texto_normal"], t.timestamp())) if c else None
    n_trials = sum(1 for x in hoy_reels if x["tipo"] == "trial")
    horas = HORARIO[trials_del_dia()]
    if n_trials < len(horas) and hm >= horas[n_trials]:
        # 3 dic (Pablo): especial a las 14:00 → ninguna prueba en los 90 min antes, para que no lo retrase el hueco mínimo
        for e in CAT.get("especiales", []):
            if e["dia"] == hoy.isoformat() and e["archivo"] not in hechos_ig and e["archivo"] not in EST.get("vetados", []):
                sale = dt.datetime.combine(hoy, dt.time(*map(int, e.get("hora_ig", "18:00").split(":"))), tzinfo=TZ)
                if t < sale and sale - t < dt.timedelta(minutes=HUECO_MIN):
                    return None
        c = elegir_ig(canciones | ultima)
        return (c["archivo"], "trial", con_fecha_y_tags(c["texto_trial"], t.timestamp())) if c else None
    return None


def paso_ig(probar=False):
    s = que_toca_ig()
    if not s:
        print("Instagram: ahora no toca nada", flush=True)  # sin cambios en estado.json → sin commit → sin reconstruir la web
        return
    archivo, tipo, texto = s
    if probar:
        print(f"TOCARÍA: {tipo} · {archivo}\n{texto}")
        return
    log(f"Instagram: publicando {tipo} · {archivo}")
    try:
        mid = ig_publicar(archivo, tipo, texto)
        EST["ig"].append({"archivo": archivo, "tipo": tipo, "fecha": ahora().isoformat(timespec="seconds"), "id": mid})
        log(f"Instagram: ¡publicado! {tipo} · {archivo}")
        if tipo != "historia" and archivo not in SOLO_IG:
            paso_fb(archivo, texto)
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        log(f"Instagram: falló {tipo} · {archivo}: {msg[:200]}")
        clave = "historia_" + ahora().date().isoformat() if tipo == "historia" else archivo
        EST["fallos"][clave] = EST["fallos"].get(clave, 0) + 1
        if "too many actions" in msg.lower() or "action blocked" in msg.lower() or "restrict" in msg.lower():
            EST["freno_hasta"] = (ahora() + dt.timedelta(days=FRENO_DIAS)).isoformat(timespec="minutes")
            EST["ultimo_freno"] = ahora().isoformat(timespec="minutes")
            avisar(f"Instagram ha frenado la cuenta: el robot para {FRENO_DIAS} días. ({msg[:120]})")
        elif any(x in msg.lower() for x in ("190", "expired", "session has", "invalid oauth", "access token")):
            # 2 dic 2026: token caducado o revocado → aviso al momento (1 vez al día), no esperar al repaso diario
            hoy = ahora().date().isoformat()
            if EST.get("aviso_token_ig") != hoy:
                EST["aviso_token_ig"] = hoy
                avisar(f"Instagram: el token del robot ha dejado de valer, NO se publica. Genera uno nuevo y cárgalo con CARGAR_CLAVES.cmd. ({msg[:120]})")
        elif EST["fallos"][clave] >= 2:
            avisar(f"Instagram: {archivo} ha fallado 2 veces y se salta. ({msg[:120]})")


# ───────────────────────── YouTube ─────────────────────────
def yt_acceso():
    datos = {"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
             "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=urllib.parse.urlencode(datos).encode(), method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["access_token"]


def yt_subir(tok, archivo, titulo, desc, cuando):
    with urllib.request.urlopen(WEB + urllib.parse.quote(archivo), timeout=300) as r:
        video = r.read()
    estado = {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
              "publishAt": cuando.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if "#shorts" not in (titulo + desc).lower():
        desc += "\n\n#Shorts"
    meta = {"snippet": {"title": titulo[:100], "description": desc[:4900], "categoryId": "10", "defaultLanguage": "es",
                        "defaultAudioLanguage": "es"}, "status": estado}
    req = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                                 data=json.dumps(meta).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                                          "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(video))})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            destino = r.headers["Location"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"YouTube dice ({e.code}): {e.read().decode(errors='replace')[:300]}") from None
    u = urllib.parse.urlparse(destino)
    con = http.client.HTTPSConnection(u.netloc, timeout=900)
    con.request("PUT", u.path + "?" + u.query, body=video, headers={"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"})
    r = con.getresponse()
    cuerpo = r.read().decode(errors="replace")
    if r.status not in (200, 201):
        raise RuntimeError(f"YouTube: la subida falló ({r.status}): {cuerpo[:300]}")
    return json.loads(cuerpo)["id"]


HORAS_YT = [14, 20]  # 2 dic (Pablo): 2 Shorts al día (la cuenta atrás de la maqueta + el trozo que mejor va)
YT_SUBIR_DIA = 3  # se SUBEN 3 y se PUBLICAN 2 → cada día se gana colchón por si GitHub fallara un tiempo.
YT_COLCHON_DIAS = 7  # como mucho 7 días programados por delante (más gastaría los vídeos demasiado rápido)


def cuando_yt(x):
    """Momento en que se publica (o se subió, si es de los viejos del PC)."""
    try:
        f = dt.datetime.fromisoformat(x["publica"])
        return f if f.tzinfo else f.replace(tzinfo=TZ)
    except (KeyError, ValueError):
        return fecha_de(x)


_GANCHOS = ["{F}", "{F} 🖤", "¿TE HA PASADO? {F}", "ESTA VA PARA ALGUIEN: {F}", "{F} · ¿LA CONOCÍAS?"]


def titulo_gancho(c):
    """2 dic: títulos con gancho en mayúsculas (como los Shorts que sí funcionaban) en vez de «frase · Canción #shorts».
    Devuelve (título, tipo) para poder ver más adelante qué fórmula tira más."""
    viejo = c.get("yt_titulo") or ""
    if c.get("cancion") == "especial":
        return viejo, "especial"
    if c.get("cancion") == "maqueta":
        m = re.search(r"(\d+) días", viejo)
        if m:
            n = int(m[1])
            return (f"QUEDAN {n} DÍAS PARA MI MAQUETA 💿 #shorts" if n > 1 else
                    "MAÑANA SALE MI MAQUETA 💿 #shorts" if n == 1 else "HOY SALE MI MAQUETA 💿 #shorts"), "cuenta"
        if "mañana" in viejo.lower():
            return "MAÑANA SALE MI MAQUETA 💿 #shorts", "cuenta"
        if "hoy" in viejo.lower():
            return "HOY SALE MI MAQUETA 💿 #shorts", "cuenta"
        return viejo, "cuenta"
    m = re.search(r"“(.+?)”", viejo)
    if not m:
        return viejo, "viejo"
    frase = m[1].strip().rstrip(".").upper()
    i = int(c.get("trozo") or 0) % len(_GANCHOS)
    tit = _GANCHOS[i].format(F=frase)
    if len(tit) > 88:
        tit, i = frase[:88], 0
    return tit + " #shorts", f"g{i}"


def plan_yt(dia, n, ya_en_dia, cogidos):
    """n Shorts para publicar el día `dia`, variados respecto a lo que ya hay programado ese día."""
    hechos = {x["archivo"] for x in EST["yt"]} | {c["archivo"] for c in cogidos}
    # 2 dic: el trozo solo cuenta como usado si ya salió en v4 (lo del PC era otra versión: v3/original). Primero los nunca usados.
    usados = {x.get("trozo") or trozo_de(x["archivo"]) for x in EST["yt"] if not x.get("pc")} | {c.get("trozo") for c in cogidos}
    del_pc = {trozo_de(x["archivo"]) for x in EST["yt"] if x.get("pc")}
    lista = []
    cuenta = CAT["cuenta"].get(dia.isoformat())
    if cuenta and cuenta["archivo"] not in hechos:
        lista.append({"archivo": cuenta["archivo"], "yt_titulo": cuenta["yt_titulo"], "yt_desc": cuenta["texto"],
                      "cancion": "maqueta", "plantilla": None})
    for e in CAT.get("especiales", []):  # 2 dic: el especial de WAXBABOSA de ese día (o uno atrasado) va antes que los trozos
        if e.get("solo_ig") or e["archivo"] in hechos or e["archivo"] in EST.get("vetados", []) or e["dia"] > dia.isoformat():
            continue
        # 3 dic: a YouTube solo cuando Pablo ha tenido tiempo de vetarlo (8 h desde el aviso), salvo que ya sea su día.
        # Mientras, su hueco de ese día se queda libre (n - 1) para subirlo en una pasada posterior.
        aviso = EST.get("revision_avisado", {}).get(e["archivo"])
        listo = (not os.environ.get("NTFY_TEMA") or e["dia"] <= ahora().date().isoformat()
                 or (aviso is not None and time.time() - aviso >= 8 * 3600))
        if not listo:
            if e["dia"] == dia.isoformat():
                n -= 1
            continue
        if len(lista) < n:
            lista.insert(0, {"archivo": e["archivo"], "yt_titulo": e["yt_titulo"], "yt_desc": e["yt_desc"], "cancion": "especial",
                          "plantilla": None, "trozo": e["archivo"]})
    nuevos = [c for c in CAT["v4"] if c["archivo"] not in hechos and c["trozo"] not in usados]
    if len(nuevos) < n:  # reciclar lo que se publicó hace más de 14 días (respecto al día en que saldrá)
        limite = dt.datetime.combine(dia, dt.time(0), tzinfo=TZ) - dt.timedelta(days=14)
        viejos = sorted((x for x in EST["yt"] if cuando_yt(x) and cuando_yt(x) < limite), key=cuando_yt)
        recientes = {x["archivo"] for x in EST["yt"] if cuando_yt(x) and cuando_yt(x) >= limite} | {c["archivo"] for c in cogidos}
        por_nombre = {c["archivo"]: c for c in CAT["v4"]}
        nuevos += [por_nombre[x["archivo"]] for x in viejos if x["archivo"] in por_nombre and x["archivo"] not in recientes]
    rnd = random.Random(dia.toordinal())
    pesos = {c["archivo"]: peso(c, rnd) for c in nuevos}
    nuevos.sort(key=lambda c: (c["trozo"] in del_pc, -pesos[c["archivo"]]))  # primero nunca salidos; dentro, lo que mejor va
    cuenta_c, cuenta_p, ult_c, ult_p = {}, {}, None, None
    for nombre in ya_en_dia:
        cuenta_c[cancion_de(nombre)] = cuenta_c.get(cancion_de(nombre), 0) + 1
        cuenta_p[plantilla_de(nombre)] = cuenta_p.get(plantilla_de(nombre), 0) + 1
    for tope in (2, 3, 99):
        for c in list(nuevos):
            if len(lista) >= n:
                break
            can, pl = cancion_de(c["archivo"]), c.get("plantilla")
            if c in lista or cuenta_c.get(can, 0) >= tope or can == ult_c or (tope == 2 and (cuenta_p.get(pl, 0) >= 2 or pl == ult_p)):
                continue
            lista.append(c)
            cuenta_c[can] = cuenta_c.get(can, 0) + 1
            cuenta_p[pl] = cuenta_p.get(pl, 0) + 1
            ult_c, ult_p = can, pl
    return lista[:n]


def huecos_yt():
    """[(día, [horas libres])] desde hoy, hasta llenar YT_SUBIR_DIA huecos (máx. YT_COLCHON_DIAS días por delante)."""
    ocupados = {cuando_yt(x).strftime("%Y-%m-%d %H") for x in EST["yt"] if not x.get("pc") and cuando_yt(x)}
    res, total, dia = [], 0, ahora().date()
    while total < YT_SUBIR_DIA and dia <= ahora().date() + dt.timedelta(days=YT_COLCHON_DIAS):
        libres = [h for h in HORAS_YT if f"{dia} {h:02d}" not in ocupados
                  and dt.datetime.combine(dia, dt.time(h), tzinfo=TZ) > ahora() + dt.timedelta(minutes=30)][:YT_SUBIR_DIA - total]
        if libres:
            res.append((dia, libres))
            total += len(libres)
        dia += dt.timedelta(days=1)
    return res


def paso_yt(probar=False):
    hoy = ahora().date()
    if not probar and any((fecha_de(x) or ahora() - dt.timedelta(days=9)).date() == hoy for x in EST["yt"] if not x.get("pc")):
        print("YouTube: lo de hoy ya está subido", flush=True)  # sin commit
        return
    trabajo, cogidos = [], []
    for dia, libres in huecos_yt():
        ya = [x["archivo"] for x in EST["yt"] if cuando_yt(x) and cuando_yt(x).date() == dia and not x.get("pc")]
        lista = plan_yt(dia, len(libres), ya, cogidos)
        cogidos += lista
        trabajo += [(c, dt.datetime.combine(dia, dt.time(h), tzinfo=TZ)) for c, h in zip(lista, libres)]
    if probar:
        for c, cuando in trabajo:
            print(f"YouTube {cuando:%d/%m %H:%M} · {c['archivo']} → «{titulo_gancho(c)[0]}»")
        return
    tok = yt_acceso()
    for c, cuando in trabajo:
        try:
            titulo, tipo_t = titulo_gancho(c)
            desc = c["yt_desc"] if c.get("cancion") == "especial" else con_fecha_y_tags(c["yt_desc"], cuando.timestamp())
            vid = yt_subir(tok, c["archivo"], titulo, desc, cuando)
            EST["yt"].append({"archivo": c["archivo"], "trozo": trozo_de(c["archivo"]), "id": vid, "titulo": tipo_t,
                              "fecha": ahora().isoformat(timespec="seconds"), "publica": cuando.isoformat(timespec="minutes")})
            log(f"YouTube: subido {c['archivo']} · sale a las {cuando:%d/%m %H:%M}")
        except Exception as e:  # noqa: BLE001
            log(f"YouTube: falló {c['archivo']}: {str(e)[:200]}")
            if "quota" in str(e).lower() or "invalid_grant" in str(e):
                avisar(f"YouTube: {str(e)[:150]}")
                break
        guardar()


# ───────────────────────── Aprender de las visitas (2 dic 2026) ─────────────────────────
# Una vez al día lee las visitas e interacciones de lo publicado (Instagram y YouTube, de 1 a 45 días de antigüedad),
# las compara con la mediana de cada red y saca una nota por CANCIÓN y por PLANTILLA (1 = normal, 2 = el doble de bien).
# Al elegir vídeo, lo que mejor funciona sale antes, pero con azar y topes (0,6-1,8) para seguir probando de todo.
# Las reglas de variedad (canción distinta, plantilla distinta, nada repetido) siguen mandando por encima.
def ig_metricas(mid):
    for metricas in ("views,reach,likes,comments,shares,saved", "reach,likes,comments,shares,saved"):
        try:
            datos = ig("GET", f"{mid}/insights", metric=metricas).get("data", [])
        except RuntimeError as e:
            print("Visitas de Instagram:", str(e)[:200])
            if "permission" in str(e).lower():
                break  # el token no tiene el permiso de estadísticas (instagram_manage_insights) → solo me gusta y comentarios
            continue
        r = {}
        for d in datos:
            v = (d.get("values") or [{}])[0].get("value", d.get("total_value", {}).get("value", 0))
            r[d["name"]] = v if isinstance(v, (int, float)) else 0
        return {"vistas": r.get("views") or r.get("reach", 0),
                "inter": sum(r.get(k, 0) for k in ("likes", "comments")) + 2 * sum(r.get(k, 0) for k in ("shares", "saved"))}
    try:  # sin permiso de estadísticas: me gusta + comentarios (los da el permiso básico); las notas son relativas, sirve igual
        d = ig("GET", mid, fields="like_count,comments_count")
        inter = int(d.get("like_count") or 0) + 2 * int(d.get("comments_count") or 0)
        return {"vistas": inter, "inter": inter, "aprox": True}
    except (RuntimeError, ValueError) as e:
        print("Me gusta de Instagram:", str(e)[:200])
        return None


def yt_metricas(tok, ids):
    res = {}
    for i in range(0, len(ids), 50):
        req = urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?part=statistics&id=" + ",".join(ids[i:i + 50]),
                                     headers={"Authorization": f"Bearer {tok}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            for it in json.loads(r.read()).get("items", []):
                s = it.get("statistics", {})
                res[it["id"]] = {"vistas": int(s.get("viewCount", 0)),
                                 "inter": int(s.get("likeCount", 0)) + int(s.get("commentCount", 0))}
    return res


def caducidad_ig():
    """Fecha en que caduca el token de Instagram (None = no caduca). Se mira con debug_token de Meta."""
    tok = os.environ.get("IG_TOKEN", "")
    if not tok:
        return "desconocida"
    try:
        url = GRAPH + "debug_token?" + urllib.parse.urlencode({"input_token": tok, "access_token": tok})
        with urllib.request.urlopen(url, timeout=60) as r:
            d = json.loads(r.read()).get("data", {})
    except urllib.error.HTTPError as e:
        # Sin clave de la app, Meta no enseña la fecha (error #100). Plan B: comprobar que el token sigue valiendo hoy.
        print("Caducidad IG:", e.code, e.read().decode(errors="replace")[:200])
        yo = os.environ.get("IG_ID", "").strip()
        try:
            ig("GET", yo if yo.isdigit() else "17841445532119026", fields="username")
            return "desconocida"  # vale hoy; la fecha no se puede saber
        except RuntimeError as e2:
            m = str(e2).lower()
            return "inválido" if ("190" in m or "expired" in m or "session" in m or "token" in m) else "desconocida"
    except Exception as e:  # noqa: BLE001
        print("Caducidad IG:", str(e)[:200])
        return "desconocida"
    exp = d.get("expires_at")  # 0 = no caduca nunca
    if not d.get("is_valid", True):
        return "inválido"
    return dt.datetime.fromtimestamp(exp, TZ).isoformat(timespec="minutes") if exp else None


def vigilar_token_ig():
    """1 vez al día: guarda cuándo caduca el token de IG y avisa al móvil si quedan ≤10 días o ya no vale.
    Con el token actual Meta no da la fecha ("desconocida"): entonces solo se comprueba que siga valiendo cada día."""
    c = caducidad_ig()
    EST["ig_token_caduca"] = c or "nunca"
    if c == "inválido":
        avisar("Instagram: el token del robot YA NO VALE. Hay que generar uno nuevo y cargarlo con CARGAR_CLAVES.cmd.")
    elif c and c != "desconocida":
        dias = (dt.datetime.fromisoformat(c) - ahora()).days
        if dias <= 10:
            avisar(f"Instagram: el token del robot caduca en {dias} días ({c[:10]}). Renuévalo y cárgalo con CARGAR_CLAVES.cmd.")


def paso_aprender(forzar=False):
    hoy = ahora().date().isoformat()
    if EST.get("aprendido") == hoy and not forzar:
        print("Aprender: lo de hoy ya está hecho", flush=True)
        return
    if not forzar:
        vigilar_token_ig()
    t, met = ahora(), EST.setdefault("metricas", {})
    extra = EST.setdefault("metricas_extra", {})  # 3 dic: maqueta y especiales (para el analista; no cuentan en las notas)
    edad_ok = lambda f: f and dt.timedelta(days=1) < t - f < dt.timedelta(days=45)  # noqa: E731
    n_ig = n_yt = 0
    for x in EST["ig"]:
        if x.get("pc") or not x.get("id") or x["tipo"] == "historia" or not edad_ok(fecha_de(x)):
            continue
        dest = met if x["archivo"][:3].isdigit() else extra
        if (f"ig_{x['id']}" in dest and t - fecha_de(x) > dt.timedelta(days=10)) or n_ig >= 100:
            continue  # pasados 10 días las visitas ya casi no cambian; y máx. 100 consultas al día (límite de Instagram)
        m = ig_metricas(x["id"])
        if m:
            dest[f"ig_{x['id']}"] = {**m, "archivo": x["archivo"], "tipo": x["tipo"], "fecha": x.get("fecha", "")[:16]}
            n_ig += 1
    yt = [x for x in EST["yt"] if not x.get("pc") and x.get("id") and edad_ok(cuando_yt(x))]
    if yt:
        try:
            st = yt_metricas(yt_acceso(), [x["id"] for x in yt])
            for x in yt:
                if x["id"] in st:
                    dest = met if x["archivo"][:3].isdigit() else extra
                    dest[f"yt_{x['id']}"] = {**st[x["id"]], "archivo": x["archivo"], "titulo": x.get("titulo", ""),
                                             "publica": x.get("publica", "")}
                    n_yt += 1
        except Exception as e:  # noqa: BLE001
            print("Aprender: YouTube no dio datos:", str(e)[:200])
    EST["notas"] = calcular_notas(met)
    EST["aprendido"] = hoy
    mejores = lambda d: ", ".join(f"{k} {v:.2f}" for k, v in sorted(d.items(), key=lambda kv: -kv[1])[:3])  # noqa: E731
    log(f"Aprender: {n_ig} de Instagram y {n_yt} de YouTube · canciones: {mejores(EST['notas']['cancion'])}"
        f" · plantillas: {mejores(EST['notas']['plantilla'])}")


def calcular_notas(met):
    """Nota relativa (vistas + interacciones frente a la mediana de su red) por canción y por plantilla."""
    notas = {"cancion": {}, "plantilla": {}}
    for red in ("ig", "yt"):
        filas = [m for k, m in met.items() if k.startswith(red + "_")]
        if len(filas) < 5:
            continue
        med_v = sorted(m["vistas"] for m in filas)[len(filas) // 2] or 1
        med_i = sorted(m["inter"] for m in filas)[len(filas) // 2] or 1
        for m in filas:
            rel = 0.7 * m["vistas"] / med_v + 0.3 * m["inter"] / med_i
            for tipo, clave in (("cancion", cancion_de(m["archivo"])), ("plantilla", plantilla_de(m["archivo"]))):
                if clave:
                    notas[tipo].setdefault(clave, []).append(rel)
    k = 4  # con pocos datos la nota se queda cerca de 1 (no fiarse de un solo vídeo con suerte)
    return {tipo: {c: round(min(1.8, max(0.6, (sum(v) + k) / (len(v) + k))), 3) for c, v in d.items()}
            for tipo, d in notas.items()}


def peso(c, rnd):
    n = EST.get("notas") or {}
    p = n.get("cancion", {}).get(cancion_de(c["archivo"]), 1) * n.get("plantilla", {}).get(c.get("plantilla") or plantilla_de(c["archivo"]), 1)
    return p * rnd.uniform(0.75, 1.25)


# ───────────────────────── Respuestas a comentarios de los reels (2 dic 2026) ─────────────────────────
# Contesta solo, con calma, a los comentarios reales de los reels de los últimos 7 días. Límites para no parecer
# un bot (a COTA −40 la frenó Meta por automatizar): máx. 12 respuestas al día, 2 por pasada, entre 1 y 3 min
# entre una y otra, frases variadas y sin @menciones. No contesta preguntas, quejas, enlaces ni spam: las preguntas
# se apuntan en el diario para que las conteste Pablo. Nunca toca los mensajes privados.
MAX_DIA, MAX_PASADA = 12, 2
_SPAM = ("http", "www.", ".com", "promo", "collab", "colab", "dm me", "send it", "check my", "mira mi", "sígueme",
         "follow me", "f4f", "giveaway", "crypto", "onlyfans", "telegram", "whatsapp")
_MAL = ("basura", "malo", "mierda", "asco", "horrible", "trash", "cringe", "fake", "robado", "copia")
_EMOJIS = ["🔥", "🙏", "🙌", "💯", "🔥🙏", "🖤", "🙌🔥", "💯🔥"]
_GRACIAS = ["Gracias por escuchar 🙏", "Se agradece mucho 🔥", "Gracias de verdad 🙌", "Eso es 🔥 gracias",
            "Mil gracias por el apoyo 🖤", "Gracias, que siga sonando 🔥", "Thank you 🙏🔥", "Gracias por pasarte 🙌",
            "Me alegra que te guste 🔥", "Gracias crack 🙏"]
_FUEGO = ("fuego", "temazo", "tema", "brutal", "bestia", "duro", "durisimo", "durísimo", "fire", "crazy", "hard",
          "love", "goat", "buenísimo", "buenisimo", "joya", "bomba", "locura", "top", "god", "🔥", "💯", "❤", "😍")


def _tipo_comentario(texto):
    t = (texto or "").strip().lower()
    if not t or any(x in t for x in _SPAM) or "@" in t or len(t) > 300:
        return None
    if any(x in t for x in _MAL):
        return None
    if "?" in t or "¿" in t:
        return "pregunta"
    if not any(ch.isalnum() for ch in t):
        return "emoji"
    return "fuego" if any(x in t for x in _FUEGO) else "normal"


def _frase(tipo, cid):
    rnd = random.Random(cid)
    usadas = EST.setdefault("frases_usadas", [])[-6:]  # no repetir las últimas 6
    lista = _EMOJIS if tipo == "emoji" else _GRACIAS
    opciones = [f for f in lista if f not in usadas] or lista
    f = rnd.choice(opciones)
    EST["frases_usadas"] = (usadas + [f])[-20:]
    return f


def paso_comentarios(probar=False):
    t = ahora()
    hoy = t.date().isoformat()
    cuenta = EST.setdefault("respuestas_dia", {})
    for k in [k for k in cuenta if k != hoy]:
        cuenta.pop(k)
    if not (9 <= t.hour < 23):
        return
    hechas = cuenta.get(hoy, 0)
    if hechas >= MAX_DIA and not probar:
        return
    vistos = set(EST.setdefault("comentarios_vistos", []))
    yo = os.environ.get("IG_USUARIO", "shatterdaprice").lower()
    reels = [x for x in EST["ig"] if x.get("id") and x["tipo"] != "historia" and fecha_de(x)
             and t - fecha_de(x) < dt.timedelta(days=7)]
    pendientes = []
    for r in reels[-15:]:
        try:
            datos = ig("GET", f"{r['id']}/comments", fields="id,text,username,timestamp,replies{username}", limit=50)
        except RuntimeError as e:
            print("Comentarios:", str(e)[:150])
            if "permission" in str(e).lower() or "(#10)" in str(e) or "(#200)" in str(e):
                return  # el token no tiene permiso: no insistir
            continue
        for c in datos.get("data", []):
            if c["id"] in vistos or (c.get("username") or "").lower() == yo:
                continue
            if any((x.get("username") or "").lower() == yo for x in (c.get("replies") or {}).get("data", [])):
                vistos.add(c["id"])
                continue
            pendientes.append((r, c))
    hechas_pasada = 0
    for r, c in pendientes:
        tipo = _tipo_comentario(c.get("text"))
        vistos.add(c["id"])
        if tipo is None:
            continue
        if tipo == "pregunta":
            log(f"Comentario con pregunta (contéstalo tú) en {r['archivo'][:40]}: «{c.get('text', '')[:100]}»")
            continue
        if hechas + hechas_pasada >= MAX_DIA or hechas_pasada >= MAX_PASADA:
            vistos.discard(c["id"])  # se queda para otra pasada
            continue
        frase = _frase(tipo, c["id"])
        if probar:
            print(f"RESPONDERÍA a «{c.get('text', '')[:60]}» → «{frase}»")
            hechas_pasada += 1
            continue
        if hechas_pasada:
            time.sleep(random.randint(60, 180))
        try:
            ig("POST", f"{c['id']}/replies", message=frase)
            hechas_pasada += 1
            log(f"Comentario contestado: «{c.get('text', '')[:50]}» → «{frase}»")
        except RuntimeError as e:
            log(f"Comentarios: falló al contestar: {str(e)[:150]}")
            break
    if not probar:
        cuenta[hoy] = hechas + hechas_pasada
        rh = EST.setdefault("respuestas_hist", {})
        rh[hoy] = cuenta[hoy]
        EST["respuestas_hist"] = dict(sorted(rh.items())[-30:])
        EST["comentarios_vistos"] = list(vistos)[-3000:]


# ───────────────────────── Resumen semanal al móvil (2 dic 2026) ─────────────────────────
# Domingo desde las 20:00 (Madrid), una vez por semana: lo publicado en 7 días, el mejor y el peor vídeo,
# seguidores ganados, la canción que más tira y los comentarios contestados. También si Pablo escribe «semana» en ntfy.
def _seguidores():
    r = {}
    try:
        yo = os.environ.get("IG_ID", "").strip()
        r["ig"] = int(ig("GET", yo if yo.isdigit() else "17841445532119026", fields="followers_count").get("followers_count") or 0)
    except Exception as e:  # noqa: BLE001
        print("Resumen: seguidores IG:", str(e)[:150])
    try:
        req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=statistics&mine=true",
                                     headers={"Authorization": f"Bearer {yt_acceso()}"})
        with urllib.request.urlopen(req, timeout=60) as rr:
            r["yt"] = int(json.loads(rr.read())["items"][0]["statistics"].get("subscriberCount", 0))
    except Exception as e:  # noqa: BLE001
        print("Resumen: suscriptores YT:", str(e)[:150])
    return r


def _nombre_corto(archivo):
    p = archivo.rsplit(".", 1)[0].split("_")
    if p[0].isdigit() and len(p) > 2:
        pl = plantilla_de(archivo)
        return p[2][:28] + (f" ({pl})" if pl else "")
    return archivo.rsplit(".", 1)[0][:34]


def texto_resumen_semana(guardar_hist=False):
    t = ahora()
    desde = t - dt.timedelta(days=7)
    reels = [x for x in EST["ig"] if x.get("id") and x["tipo"] != "historia" and not x.get("pc")
             and fecha_de(x) and fecha_de(x) >= desde]
    hist = sum(1 for x in EST["ig"] if x["tipo"] == "historia" and fecha_de(x) and fecha_de(x) >= desde)
    yts = [x for x in EST["yt"] if not x.get("pc") and x.get("id") and cuando_yt(x) and desde <= cuando_yt(x) <= t]
    fbs = sum(1 for x in EST.get("fb", []) if fecha_de(x) and fecha_de(x) >= desde)
    filas = []  # (red, archivo, vistas, inter)
    for x in reels[-40:]:
        m = ig_metricas(x["id"])
        if m:
            filas.append(("IG", x["archivo"], m["vistas"], m["inter"], m.get("aprox")))
    if yts:
        try:
            st = yt_metricas(yt_acceso(), [x["id"] for x in yts])
            filas += [("YT", x["archivo"], st[x["id"]]["vistas"], st[x["id"]]["inter"], False) for x in yts if x["id"] in st]
        except Exception as e:  # noqa: BLE001
            print("Resumen: YouTube:", str(e)[:150])
    L = [f"📊 Semana PZF · {desde:%d/%m} → {t:%d/%m}"]
    L.append(f"📦 Publicado: {len(reels)} reels IG" + (f" + {hist} historias" if hist else "")
             + f" · {len(yts)} Shorts YT" + (f" · {fbs} reels FB" if fbs else ""))
    for red in ("IG", "YT"):
        f = [r for r in filas if r[0] == red]
        if not f:
            continue
        tot = sum(r[2] for r in f)
        palabra = "me gusta+coment." if all(r[4] for r in f) else "visitas"
        L.append(f"{'📸' if red == 'IG' else '▶️'} {red}: {tot} {palabra} en total · media {tot // len(f)}")
        f.sort(key=lambda r: (r[2], r[3]), reverse=True)
        L.append(f"   🥇 Mejor: {_nombre_corto(f[0][1])} → {f[0][2]}")
        if len(f) > 2:
            L.append(f"   🐢 Peor: {_nombre_corto(f[-1][1])} → {f[-1][2]}")
    # canción que más tira (media de visitas relativa a la media de su red)
    por_c = {}
    for red in ("IG", "YT"):
        f = [r for r in filas if r[0] == red and r[1][:3].isdigit()]  # solo trozos de canciones (sin la maqueta)
        media = (sum(r[2] for r in f) / len(f)) if f else 0
        for r in f:
            if media:
                por_c.setdefault(cancion_de(r[1]), []).append(r[2] / media)
    por_c = {c: sum(v) / len(v) for c, v in por_c.items() if len(v) >= 2}
    if por_c:
        top = sorted(por_c.items(), key=lambda kv: -kv[1])
        L.append(f"🎵 Canción que más tira: {top[0][0]} (x{top[0][1]:.1f} de la media)"
                 + (f" · la que menos: {top[-1][0]}" if len(top) > 2 else ""))
    seg, hist_seg = _seguidores(), EST.setdefault("seguidores_hist", {})
    previo = None
    for fecha in sorted(hist_seg):
        if fecha <= (t - dt.timedelta(days=6)).date().isoformat():
            previo = hist_seg[fecha]
    for red, nom in (("ig", "Seguidores IG"), ("yt", "Suscriptores YT")):
        if red in seg:
            dif = f" ({seg[red] - previo[red]:+d} en la semana)" if previo and red in previo else ""
            L.append(f"👥 {nom}: {seg[red]}{dif}")
    resp = sum(v for k, v in EST.get("respuestas_hist", {}).items() if k >= desde.date().isoformat())
    preg = [l for l in EST.get("diario", []) if "Comentario con pregunta" in l and l[:10] >= desde.date().isoformat()]
    L.append(f"💬 Comentarios contestados: {resp}" + (f" · {len(preg)} preguntas esperan tu respuesta" if preg else ""))
    fallos = [l for l in EST.get("diario", []) if ("falló" in l or "frenado" in l) and l[:10] >= desde.date().isoformat()]
    L.append(f"⚠️ Fallos en la semana: {len(fallos)}" if fallos else "✅ Ningún fallo en la semana")
    if guardar_hist and seg:
        hist_seg[t.date().isoformat()] = seg
        EST["seguidores_hist"] = dict(sorted(hist_seg.items())[-60:])
    return "\n".join(L)


def paso_resumen(forzar=False):
    t = ahora()
    semana = f"{t.isocalendar()[0]}-{t.isocalendar()[1]}"
    if not forzar and (t.weekday() != 6 or t.hour < 20 or EST.get("resumen_semana") == semana):
        return
    texto = texto_resumen_semana(guardar_hist=True)
    print(texto, flush=True)
    tema = os.environ.get("NTFY_TEMA")
    if tema:
        try:
            urllib.request.urlopen(urllib.request.Request(
                f"https://ntfy.sh/{tema}", data=texto.encode("utf-8"), method="POST",
                headers={"Tags": "robot,bar_chart", "Title": "Resumen semanal PZF", "Priority": "low"}), timeout=30)
        except Exception as ex:  # noqa: BLE001  (3 dic: se marca igual, para no repetir 40-80 llamadas cada 10 min)
            log(f"resumen: no se pudo mandar: {str(ex)[:120]}")
    if not forzar:
        EST["resumen_semana"] = semana


# ───────────────────────── Revisar antes de publicar (3 dic 2026) ─────────────────────────
# El día antes de cada especial (desde las 19:00), o en cuanto se pueda si ya es el día, el robot manda a ntfy
# el vídeo y su hoja de contacto. Si Pablo contesta «no» (o pulsa el botón «NO publicar»), ese especial no sale
# ni en Instagram ni en YouTube. Si no dice nada, sale a su hora (ya lo había aprobado).
HORA_REVISION = 19


def _pendientes_revision():
    """Especiales avisados que todavía no han salido en Instagram ni están vetados."""
    hechos = {x["archivo"] for x in EST["ig"]}
    av = EST.get("revision_avisado", {})
    return [e for e in CAT.get("especiales", []) if e["archivo"] in av and e["archivo"] not in hechos
            and e["archivo"] not in EST.get("vetados", []) and e["dia"] >= (ahora().date() - dt.timedelta(days=1)).isoformat()]


def procesar_vetos(tema, msgs):
    """Mira si Pablo ha contestado «no» / «sí» a un aviso de revisión. Devuelve los ids de mensaje tratados."""
    tratados = set()
    for i, m in enumerate(msgs):
        txt = (m.get("message") or "").strip().lower()
        if m.get("title") or "robot" in (m.get("tags") or []):
            continue
        es_no = bool(re.fullmatch(r"(no|nop|stop|no publicar|no lo publiques)[.! ]*", txt))  # 3 dic: solo el mensaje entero
        es_si = bool(re.fullmatch(r"(s[ií]|vale|ok|dale)[.! ]*", txt))
        if not (es_no or es_si):
            continue
        tratados.add(m["id"])  # aunque ya no haya nada pendiente: no contestar con el estado general
        pend = [e for e in _pendientes_revision() if EST["revision_avisado"][e["archivo"]] <= m["time"]]
        if not pend:
            continue
        if any("robot" in (r.get("tags") or []) and r["time"] >= m["time"] for r in msgs[i + 1:]):
            if es_no:  # ya contestado antes, pero que el veto quede guardado igualmente
                for e in pend:
                    if e["archivo"] not in EST.setdefault("vetados", []):
                        EST["vetados"].append(e["archivo"])
                guardar()
            continue
        lineas = []
        for e in pend:
            nombre = nombre_esp(e)
            if es_no:
                if e["archivo"] not in EST.setdefault("vetados", []):
                    EST["vetados"].append(e["archivo"])
                log(f"revisión: Pablo dijo NO a {e['archivo']}")
                guardar()
                yt = next((x for x in EST["yt"] if x["archivo"] == e["archivo"] and x.get("id")), None)
                lineas.append(f"🛑 «{nombre}» NO sale en Instagram." + (
                    f"\n   OJO: en YouTube ya estaba programado. Bórralo tú: https://studio.youtube.com/video/{yt['id']}/edit"
                    if yt else "" if e.get("solo_ig") else " Tampoco en YouTube."))
            else:
                lineas.append(f"✅ «{nombre}» sale a su hora ({e['dia'][8:10]}/{e['dia'][5:7]} {e.get('hora_ig', '18:00')}).")
        try:
            urllib.request.urlopen(urllib.request.Request(
                f"https://ntfy.sh/{tema}", data="\n".join(lineas).encode("utf-8"), method="POST",
                headers={"Tags": "robot", "Title": "Revision"}), timeout=30)
        except Exception as ex:  # noqa: BLE001
            log(f"revisión: no se pudo confirmar por ntfy: {str(ex)[:120]}")
    return tratados


def paso_revision(probar=False):
    tema = os.environ.get("NTFY_TEMA")
    t = ahora()
    hoy, manana = t.date().isoformat(), (t.date() + dt.timedelta(days=1)).isoformat()
    hechos = {x["archivo"] for x in EST["ig"]}
    av = EST.setdefault("revision_avisado", {})
    for e in CAT.get("especiales", []):
        a = e["archivo"]
        if a in av or a in hechos or a in EST.get("vetados", []):
            continue
        if not (e["dia"] == hoy and 9 <= t.hour and t.strftime("%H:%M") < e.get("hora_ig", "18:00")
                or e["dia"] == manana and t.hour >= HORA_REVISION):
            continue
        nombre = nombre_esp(e)
        cuando = "HOY" if e["dia"] == hoy else "MAÑANA"
        texto = (f"👀 {cuando} sale «{nombre}»\n"
                 f"📸 Instagram {e.get('hora_ig', '18:00')}"
                 + (" (solo Instagram, Trial Reel)" if e.get("solo_ig") else " · ▶️ YouTube por la tarde") + "\n\n"
                 f"Toca para ver el vídeo. Si NO quieres que salga, pulsa «NO publicar» o contesta «no». "
                 f"Si no dices nada, sale.")
        u = WEB + urllib.parse.quote(a)  # 3 dic: tildes o espacios en el nombre no rompen la URL
        cab = {"Tags": "robot,eyes", "Title": "Revisar antes de publicar", "Priority": "high",
               "Click": u, "Attach": WEB + "hojas/" + urllib.parse.quote(a.rsplit(".", 1)[0]) + ".jpg",
               "Filename": "hoja.jpg"}
        if tema:
            cab["Actions"] = (f"view, Ver video, {u}; "
                              f"http, NO publicar, https://ntfy.sh/{tema}, method=POST, body=no, clear=true")
        if probar:
            print("Revisión: avisaría ahora →", texto.replace("\n", " | "))
            continue
        if not tema:
            continue
        av[a] = int(time.time())  # 3 dic: se apunta ANTES de mandar: si ntfy falla a medias no se repite cada 10 min
        guardar()
        try:
            urllib.request.urlopen(urllib.request.Request(f"https://ntfy.sh/{tema}", data=texto.encode("utf-8"),
                                                          method="POST", headers=cab), timeout=30)
            # la descripción de Instagram, sola en otro mensaje (con el vídeo adjunto el móvil la escondía)
            urllib.request.urlopen(urllib.request.Request(
                f"https://ntfy.sh/{tema}", data=e["texto"].encode("utf-8"), method="POST",
                headers={"Tags": "robot,memo", "Title": "Descripcion de Instagram (mantener pulsado para copiar)"}), timeout=30)
            log(f"revisión: aviso mandado para {a}")
        except Exception as ex:  # noqa: BLE001
            log(f"revisión: falló el aviso de {a}: {str(ex)[:120]}")
    if tema and not probar and _pendientes_revision():
        try:
            procesar_vetos(tema, ntfy_mensajes(tema, desde="24h"))
        except Exception as e:  # noqa: BLE001
            print("revisión:", str(e)[:200], flush=True)


# ───────────────────────── Parte diario (3 dic 2026) ─────────────────────────
# A las 9:00 de Madrid, un solo mensaje con cómo va todo: robot (IG, YT, FB), especiales que vienen y COTA −40
# (sus ejecuciones y el último episodio, leídos de GitHub). Pablo no tiene que preguntar nada.
COTA_REPO = "bystreetgfx-boop/cota40-fabrica"


def _gh_json(url):
    cab = {"Accept": "application/vnd.github+json", "User-Agent": "robot-pzf"}
    tok = os.environ.get("GH_TOKEN")
    if tok:
        cab["Authorization"] = f"Bearer {tok}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=30) as r:
        return json.loads(r.read())


def texto_parte():
    t = ahora()
    ayer = (t - dt.timedelta(days=1)).date()
    lineas = [f"☀️ Parte del {t:%d/%m} · {t:%H:%M}", "", "🎤 WAXBABOSA (robot)"]
    ig_ayer = [x for x in EST["ig"] if fecha_de(x) and fecha_de(x).date() == ayer and not x.get("pc")]
    reels = sum(1 for x in ig_ayer if x["tipo"] != "historia")
    lineas.append(f"📸 Ayer: {reels} reels + {len(ig_ayer) - reels} historias en IG")
    fb_ayer = sum(1 for x in EST.get("fb", []) if x.get("fecha", "")[:10] == ayer.isoformat())
    lineas.append(f"📘 Ayer: {fb_ayer} en Facebook" + ("  ⚠️ sin publicar en FB" if reels and not fb_ayer else ""))
    futuros = sorted(cuando_yt(x) for x in EST["yt"] if not x.get("pc") and cuando_yt(x) and cuando_yt(x) > t)
    lineas.append(f"▶️ YouTube: {sum(1 for f in futuros if f.date() == t.date())} salen hoy · colchón hasta el "
                  f"{futuros[-1]:%d/%m}" if futuros else "▶️ YouTube: ⚠️ nada programado")
    hechos = {x["archivo"] for x in EST["ig"]}
    prox = [e for e in CAT.get("especiales", []) if e["archivo"] not in hechos and e["archivo"] not in EST.get("vetados", [])]
    if prox:
        e = min(prox, key=lambda e: e["dia"])
        lineas.append(f"⭐ Próximo especial: «{nombre_esp(e)}» el "
                      f"{e['dia'][8:10]}/{e['dia'][5:7]} a las {e.get('hora_ig', '18:00')}")
    malos = [l for l in EST.get("diario", [])[-80:] if ("falló" in l or "frenado" in l) and l[:10] >= ayer.isoformat()]
    if not CAT.get("enlace_maqueta") and t.date() >= SALE - dt.timedelta(days=4):  # 3 dic: plan del 24
        lineas.append("🔗 Falta el enlace de la maqueta: pásaselo a Claude y lo meto en todos los textos.")
    lineas.append(f"⚠️ {len(malos)} fallos desde ayer · último: {malos[-1][17:120]}" if malos else "✅ Sin fallos desde ayer")
    lineas += ["", "☢️ COTA −40"]
    try:
        runs = _gh_json(f"https://api.github.com/repos/{COTA_REPO}/actions/runs?per_page=12").get("workflow_runs", [])
        hechas = [r for r in runs if r.get("status") == "completed"]
        rojas = [r for r in hechas if r.get("conclusion") not in ("success", "skipped", "cancelled")]
        lineas.append(f"⚙️ Últimas {len(hechas)} ejecuciones: " + (f"⚠️ {len(rojas)} en rojo" if rojas else "todas bien"))
        est = _gh_json(f"https://raw.githubusercontent.com/{COTA_REPO}/main/trabajo/piloto_estado.json")
        h = (est.get("historial") or [{}])[-1]
        if h:
            f = dt.datetime.fromisoformat(h["fecha"]).replace(tzinfo=TZ)
            viejo = t - f > dt.timedelta(hours=26)
            lineas.append(f"🎬 Último: EP {h.get('ep')} el {f:%d/%m %H:%M}" + ("  ⚠️ hace más de un día" if viejo else ""))
    except Exception as e:  # noqa: BLE001
        lineas.append(f"⚠️ No pude leer COTA: {str(e)[:80]}")
    # 3 dic: los lunes, el informe del analista semanal (tarea en la nube de Claude, lo deja en datos/ a las 8:00)
    inf = RAIZ / "datos" / "informe_analista.md"
    if inf.exists():
        txt = inf.read_text(encoding="utf-8").strip()
        if t.date().isoformat() in txt.split("\n", 1)[0]:
            lineas += ["", "📊 ANALISTA DE LA SEMANA", txt.split("\n", 1)[-1].strip()[:2500]]
    lineas += ["", "Escribe «cómo va» o «semana» para más detalle."]
    return "\n".join(lineas)


def paso_vigia():
    """8 dic 2026: vigilancia cruzada para que no se caiga nada sin que Pablo se entere.
    COTA vigila a este robot (motor/vigia_robot.py) y este robot vigila a COTA y a las tareas en la nube de Claude:
      1) COTA −40 lleva más de 4 h sin ninguna ejecución en GitHub → aviso (como mucho cada 6 h).
      2) Guionista de COTA (nube, 14:30 UTC): de 17 a 20 UTC, si falta el guion de alguna rama del próximo episodio → aviso
         (esa noche lo escribe Gemini; suele ser el límite semanal de Claude).
      3) Analista WAXBABOSA (nube, lunes 7:00 UTC): lunes desde las 12:00 de Madrid sin informe de hoy → aviso.
    Los avisos 2 y 3 salen como mucho una vez al día. Solo mira y avisa: no toca nada."""
    t = ahora()
    utc = dt.datetime.now(dt.timezone.utc)
    vg = EST.setdefault("vigia", {})
    hoy = t.date().isoformat()

    def aviso(clave, titulo, texto, cada_h=None):
        ult = vg.get(clave)
        if ult and (ult == hoy if cada_h is None else
                    t - dt.datetime.fromisoformat(ult) < dt.timedelta(hours=cada_h)):
            return
        vg[clave] = hoy if cada_h is None else t.isoformat(timespec="seconds")
        log(f"vigía: {titulo}")
        tema = os.environ.get("NTFY_TEMA")
        if tema:
            try:
                urllib.request.urlopen(urllib.request.Request(
                    f"https://ntfy.sh/{tema}", data=texto.encode("utf-8"), method="POST",
                    headers={"Title": titulo, "Tags": "robot,rotating_light", "Priority": "high"}), timeout=30)
            except Exception as e:  # noqa: BLE001
                print("vigía: ntfy:", str(e)[:120], flush=True)

    try:  # 1) COTA vivo
        runs = _gh_json(f"https://api.github.com/repos/{COTA_REPO}/actions/runs?per_page=1").get("workflow_runs", [])
        if runs:
            ult = dt.datetime.fromisoformat(runs[0]["created_at"].replace("Z", "+00:00"))
            horas = (utc - ult).total_seconds() / 3600
            print(f"vigía: última ejecución de COTA hace {horas:.1f} h", flush=True)
            if horas > 4:
                aviso("cota_parado", "COTA -40 parado",
                      f"🚨 COTA −40 lleva {int(horas)} h sin ejecutarse en GitHub.\n"
                      "Arreglo: GitHub → cota40-fabrica → Actions → COTA-40 → Run workflow.", cada_h=6)
    except Exception as e:  # noqa: BLE001
        print("vigía cota:", str(e)[:150], flush=True)

    if 17 <= utc.hour < 20 or "--todo" in sys.argv:  # 2) guionista en la nube
        try:
            raw = f"https://raw.githubusercontent.com/{COTA_REPO}/main"
            h = (_gh_json(f"{raw}/trabajo/piloto_estado.json").get("historial") or [{}])[-1]
            nodo = _gh_json(f"{raw}/guion/arbol.json").get("episodios", {}).get(h.get("guion"), {})
            faltan = []
            for gid in sorted(set((nodo.get("siguiente") or {}).values())):
                try:
                    _gh_json(f"{raw}/guion/{gid}.json")
                except urllib.error.HTTPError as e:
                    if e.code == 404:
                        faltan.append(gid)
            print(f"vigía: EP {h.get('ep')} ({h.get('guion')}) → faltan {faltan or 'ninguno'}", flush=True)
            if faltan:
                aviso("guionista", "Guionista COTA sin guion",
                      f"✍️ Falta el guion de {', '.join(faltan)} para el EP {int(h.get('ep', 0)) + 1}. El guionista en la nube "
                      "no lo ha dejado (¿límite semanal de Claude?). Esta noche lo escribe Gemini solo; no hace falta tocar nada.")
        except Exception as e:  # noqa: BLE001
            print("vigía guionista:", str(e)[:150], flush=True)

    if (t.weekday() == 0 and t.hour >= 12) or "--todo" in sys.argv:  # 3) analista semanal en la nube
        inf = RAIZ / "datos" / "informe_analista.md"
        cab = inf.read_text(encoding="utf-8").split("\n", 1)[0] if inf.exists() else ""
        print(f"vigía: informe analista → «{cab or 'no existe'}»", flush=True)
        if t.weekday() == 0 and hoy not in cab:
            aviso("analista", "Analista WAXBABOSA sin informe",
                  "📊 El analista semanal (tarea en la nube de Claude, lunes 8:00) no ha dejado el informe de hoy.\n"
                  "Suele ser el límite semanal de Claude. Desde el móvil: claude.ai/code/routines → «Run now».")


def paso_parte(forzar=False):
    t = ahora()
    hoy = t.date().isoformat()
    if not forzar and (t.hour < 9 or EST.get("parte") == hoy):
        return
    texto = texto_parte()
    print(texto, flush=True)
    tema = os.environ.get("NTFY_TEMA")
    if not forzar:
        EST["parte"] = hoy  # se marca antes de mandar: si ntfy falla no se repite cada 10 min
    if tema:
        try:
            urllib.request.urlopen(urllib.request.Request(f"https://ntfy.sh/{tema}", data=texto.encode("utf-8"), method="POST",
                                   headers={"Tags": "robot,sunny", "Title": "Parte diario", "Priority": "low"}), timeout=30)
        except Exception as e:  # noqa: BLE001
            log(f"parte: no se pudo mandar: {str(e)[:120]}")


# ───────────────────────── Chat de estado por ntfy (2 dic 2026) ─────────────────────────
# Pablo escribe lo que sea en su canal de ntfy ("cómo va") y el robot le contesta con el estado real en segundos.
# Lo hace en los 10 min de espera entre pasadas. No es Claude: es un resumen automático del estado.json.
# Para no contestar dos veces (p. ej. al relanzarse la cadena), un mensaje solo se contesta si no hay ya una
# respuesta del robot (etiqueta "robot") después de él. Se ignoran los avisos con título (los manda el propio sistema).
def ntfy_mensajes(tema, desde="30m"):
    url = f"https://ntfy.sh/{tema}/json?poll=1&since={desde}"
    with urllib.request.urlopen(url, timeout=30) as r:
        filas = [json.loads(l) for l in r.read().decode("utf-8", errors="replace").splitlines() if l.strip()]
    return [m for m in filas if m.get("event") == "message"]


def hora_txt(f):
    return f"{f:%H:%M}" if f.date() == ahora().date() else f"{f:%d/%m %H:%M}"


def resumen_estado():
    t = ahora()
    lineas = [f"🤖 Robot PZF activo · {t:%d/%m %H:%M}"]
    # Instagram
    freno = EST.get("freno_hasta")
    if freno and t < dt.datetime.fromisoformat(freno):
        lineas.append(f"📸 Instagram: EN PAUSA (bloqueo de Instagram) hasta el {dt.datetime.fromisoformat(freno):%d/%m %H:%M}. Sigue solo.")
    else:
        lineas.append("📸 Instagram: funcionando.")
    pubs = [x for x in EST["ig"] if fecha_de(x) and not x.get("pc")]
    ult24 = [x for x in pubs if t - fecha_de(x) < dt.timedelta(hours=24)]
    reels = sum(1 for x in ult24 if x["tipo"] != "historia")
    hist = len(ult24) - reels
    lineas.append(f"   Últimas 24 h: {reels} reels" + (f" + {hist} historia" if hist else ""))
    if pubs:
        u = max(pubs, key=fecha_de)
        lineas.append(f"   Último: {u['tipo']} a las {hora_txt(fecha_de(u))}")
    if not (freno and t < dt.datetime.fromisoformat(freno)):
        try:
            s = que_toca_ig()
        except Exception:  # noqa: BLE001
            s = None
        lineas.append(f"   Ahora toca: {s[1]} (sale en la próxima pasada)" if s else
                      "   Ahora no toca nada (horario 12-22 h, ≥90 min entre publicaciones)")
    # YouTube
    futuros = sorted((cuando_yt(x) for x in EST["yt"] if not x.get("pc") and cuando_yt(x) and cuando_yt(x) > t))
    hoy_q = sum(1 for f in futuros if f.date() == t.date())
    lineas.append(f"▶️ YouTube: {len(futuros)} Shorts programados ({hoy_q} salen hoy)")
    if futuros:
        lineas.append(f"   Próximo: {hora_txt(futuros[0])} · colchón hasta el {futuros[-1]:%d/%m}")
    tc = EST.get("ig_token_caduca")
    if tc and tc != "nunca":
        lineas.append(f"🔑 Token de Instagram: {'NO VALE' if tc == 'inválido' else 'caduca el ' + tc[:10] if tc[:2] == '20' else tc}")
    # Problemas recientes
    malos = [l for l in EST.get("diario", [])[-40:] if "falló" in l or "frenado" in l]
    malos = [l for l in malos if l[:10] >= (t - dt.timedelta(days=1)).strftime("%Y-%m-%d")]
    lineas.append("⚠️ Fallos en 24 h:\n   " + "\n   ".join(l[:140] for l in malos[-3:]) if malos else "✅ Sin fallos en 24 h")
    return "\n".join(lineas)


def escuchar(segundos=600, cada=15):
    tema = os.environ.get("NTFY_TEMA")
    if not tema:
        time.sleep(segundos)
        return
    fin, hechos = time.time() + segundos, set()
    while True:
        try:
            msgs = ntfy_mensajes(tema)
            if _pendientes_revision():  # 3 dic: «no» a un especial avisado → no se publica
                antes = list(EST.get("vetados", []))
                hechos |= procesar_vetos(tema, msgs)
                if EST.get("vetados", []) != antes:
                    guardar()
            for i, m in enumerate(msgs):
                if m.get("title") or "robot" in (m.get("tags") or []) or m["id"] in hechos:
                    continue
                if re.match(r"\s*(ig|insta|instagram)\b", m.get("message", ""), re.I):
                    continue  # «ig A 5 B 2» son votos de COTA −40: los recoge su robot, no este
                if any("robot" in (r.get("tags") or []) and r["time"] >= m["time"] for r in msgs[i + 1:]):
                    continue  # ya contestado
                semanal = bool(re.search(r"seman|resumen", m.get("message", ""), re.I))
                texto = texto_resumen_semana() if semanal else resumen_estado()
                urllib.request.urlopen(urllib.request.Request(
                    f"https://ntfy.sh/{tema}", data=texto.encode("utf-8"), method="POST",
                    headers={"Tags": "robot", "Title": "Resumen semanal PZF" if semanal else "Estado PZF"}), timeout=60)
                hechos.add(m["id"])
                print(f"ntfy: contestado «{m.get('message', '')[:40]}»", flush=True)
        except Exception as e:  # noqa: BLE001
            print("ntfy:", str(e)[:200], flush=True)
        if time.time() + cada >= fin:
            break
        time.sleep(cada)
    time.sleep(max(0, fin - time.time()))


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else "ver"
    if modo == "escuchar":  # espera entre pasadas contestando mensajes de ntfy (no guarda nada)
        escuchar(int(sys.argv[2]) if len(sys.argv) > 2 else 600)
        sys.exit(0)
    if modo == "estado":  # muestra el resumen que se manda por ntfy
        print(resumen_estado())
        sys.exit(0)
    if modo == "semana":  # enseña el resumen semanal sin mandarlo ni guardar nada
        print(texto_resumen_semana())
        sys.exit(0)
    if modo == "resumen":  # domingo desde las 20:00: manda el resumen semanal al móvil (--ya: ahora mismo)
        paso_resumen(forzar="--ya" in sys.argv)
    elif modo == "revision":  # 3 dic: aviso previo de los especiales + vetos por ntfy
        paso_revision(probar="--probar" in sys.argv)
        if "--probar" in sys.argv:
            sys.exit(0)
    elif modo == "vigia":  # 8 dic: vigila COTA, el guionista y el analista en la nube (solo avisa; --todo: mira todo ya)
        paso_vigia()
    elif modo == "parte":  # 3 dic: parte diario a las 9:00 (--ya: ahora, sin marcarlo como mandado)
        paso_parte(forzar="--ya" in sys.argv)
    elif modo == "aprender":
        paso_aprender(forzar="--forzar" in sys.argv)
    elif modo == "ig":
        paso_ig()
    elif modo == "comentarios":
        paso_comentarios(probar="--probar" in sys.argv)
        if "--probar" in sys.argv:
            sys.exit(0)
    elif modo == "yt":
        paso_yt()
    elif modo == "comprobar":  # prueba sin publicar: las claves funcionan y qué haría ahora
        yo = os.environ.get("IG_ID", "").strip()
        yo = yo if yo.isdigit() else "17841445532119026"
        print("Instagram OK, cuenta:", ig("GET", yo, fields="username,media_count").get("username"))
        print("Token de Instagram caduca:", caducidad_ig() or "nunca")
        req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
                                     headers={"Authorization": f"Bearer {yt_acceso()}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            print("YouTube OK, canal:", json.loads(r.read())["items"][0]["snippet"]["title"])
        try:
            permisos = [x["permission"] for x in ig("GET", "me/permissions").get("data", []) if x.get("status") == "granted"]
            print("Permisos del token:", permisos)
        except RuntimeError as e:
            print("Permisos del token: no se pueden leer", str(e)[:150])
        p = fb_pagina()
        print("Facebook:", f"OK, página «{p[1]}»" if p else f"NO publica ({_FB.get('error', '')})")
        print("Instagram, ahora tocaría →", que_toca_ig())
        paso_yt(probar=True)
        paso_revision(probar=True)
        paso_aprender(forzar=True)  # prueba la lectura de visitas (no se guarda)
        paso_comentarios(probar=True)  # qué comentarios contestaría (no contesta nada)
        ult = [x for x in EST["ig"] if x.get("id") and x["tipo"] != "historia"][-1:]
        if ult:
            print("Visitas del último Reel:", ult[0]["archivo"], ig_metricas(ult[0]["id"]))
        uy = [x["id"] for x in EST["yt"] if x.get("id")][:3]
        if uy:
            print("Visitas YouTube:", yt_metricas(yt_acceso(), uy))
        sys.exit(0)  # no guarda nada
    else:
        print("Instagram →", que_toca_ig())
        paso_yt(probar=True)
    guardar()
