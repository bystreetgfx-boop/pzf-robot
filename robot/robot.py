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
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
CAT = json.loads((RAIZ / "datos" / "catalogo.json").read_text(encoding="utf-8"))
EST_P = RAIZ / "datos" / "estado.json"
EST = json.loads(EST_P.read_text(encoding="utf-8"))
TZ = ZoneInfo("Europe/Madrid")
WEB = os.environ.get("WEB_URL", "https://bystreetgfx-boop.github.io/pzf-robot/v/")
SALE = dt.date(2026, 12, 24)
GRAPH = "https://graph.facebook.com/v25.0/"
HORARIO = {3: ["12:30", "15:00", "17:30"], 4: ["12:15", "14:15", "16:15", "18:15"], 5: ["12:00", "13:40", "15:20", "17:00", "18:40"]}
HORA_NORMAL, HORA_HISTORIA = "20:30", "13:00"
HUECO_MIN, TOPE_24H, FRENO_DIAS = 90, 6, 7
YT_POR_DIA = 8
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
    return ("📅 La maqueta sale el 24 de diciembre." if hoy < SALE else "📅 La maqueta sale HOY." if hoy == SALE
            else "📅 La maqueta ya está fuera.")


def con_fecha_y_tags(texto, semilla):
    """Mete la línea de fecha antes de los hashtags y cambia 2 hashtags (cada publicación con mezcla distinta)."""
    lineas = texto.rstrip("\n").split("\n")
    k = max((i for i, l in enumerate(lineas) if l.startswith("#")), default=len(lineas))
    if k < len(lineas):
        rnd = random.Random(semilla)
        fijos = [t for t in lineas[k].split() if t == "#detumaldadvoyasacardinero"]
        lineas[k] = " ".join(fijos + rnd.sample(CAT["hashtags_extra"], 4))
    lineas[k:k] = [linea_fecha(ahora().date()), ""]
    return "\n".join(lineas).replace("\n\n\n", "\n\n") + "\n"


# ───────────────────────── Instagram ─────────────────────────
def ig(metodo, ruta, **datos):
    tok = os.environ["IG_TOKEN"]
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
    trozos = {trozo_de(x["archivo"]) for x in pubs}
    ult_pl = {plantilla_de(x["archivo"]) for x in pubs[-3:]} - {None}
    lista = [c for c in CAT["v4"] if (c["normal_ok"] or not normal) and cancion_de(c["archivo"]) not in prohibidas
             and EST["fallos"].get(c["archivo"], 0) < 2]
    for pasada in (0, 1):
        for c in lista:
            if c["archivo"] in nombres or c["trozo"] in trozos:
                continue
            if pasada == 0 and c["plantilla"] in ult_pl:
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
    if not 12 <= t.hour < 22:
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
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        log(f"Instagram: falló {tipo} · {archivo}: {msg[:200]}")
        clave = "historia_" + ahora().date().isoformat() if tipo == "historia" else archivo
        EST["fallos"][clave] = EST["fallos"].get(clave, 0) + 1
        if "too many actions" in msg.lower() or "action blocked" in msg.lower() or "restrict" in msg.lower():
            EST["freno_hasta"] = (ahora() + dt.timedelta(days=FRENO_DIAS)).isoformat(timespec="minutes")
            EST["ultimo_freno"] = ahora().isoformat(timespec="minutes")
            avisar(f"Instagram ha frenado la cuenta: el robot para {FRENO_DIAS} días. ({msg[:120]})")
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


def plan_yt():
    hoy = ahora().date()
    hechos = {x["archivo"] for x in EST["yt"]}
    usados = {x.get("trozo") or trozo_de(x["archivo"]) for x in EST["yt"]}
    lista = []
    cuenta = CAT["cuenta"].get(hoy.isoformat())
    if cuenta and cuenta["archivo"] not in hechos:
        lista.append({"archivo": cuenta["archivo"], "yt_titulo": cuenta["yt_titulo"], "yt_desc": cuenta["texto"],
                      "cancion": "maqueta", "plantilla": None})
    nuevos = [c for c in CAT["v4"] if c["archivo"] not in hechos and c["trozo"] not in usados]
    if len(nuevos) < YT_POR_DIA:  # reciclar lo de hace más de 21 días
        viejos = sorted((x for x in EST["yt"] if fecha_de(x) and ahora() - fecha_de(x) > dt.timedelta(days=21)), key=fecha_de)
        por_nombre = {c["archivo"]: c for c in CAT["v4"]}
        nuevos += [por_nombre[x["archivo"]] for x in viejos if x["archivo"] in por_nombre]
    random.Random(hoy.toordinal()).shuffle(nuevos)
    cuenta_c, cuenta_p, ult_c, ult_p = {}, {}, None, None
    for tope in (2, 3, 99):
        for c in list(nuevos):
            if len(lista) >= YT_POR_DIA:
                break
            can, pl = cancion_de(c["archivo"]), c.get("plantilla")
            if c in lista or cuenta_c.get(can, 0) >= tope or can == ult_c or (tope == 2 and (cuenta_p.get(pl, 0) >= 2 or pl == ult_p)):
                continue
            lista.append(c)
            cuenta_c[can] = cuenta_c.get(can, 0) + 1
            cuenta_p[pl] = cuenta_p.get(pl, 0) + 1
            ult_c, ult_p = can, pl
    return lista[:YT_POR_DIA]


def paso_yt(probar=False):
    hoy = ahora().date()
    if any((fecha_de(x) or ahora() - dt.timedelta(days=9)).date() == hoy for x in EST["yt"] if not x.get("pc")):
        log("YouTube: lo de hoy ya está subido")
        return
    lista = plan_yt()
    horas = [11 + round(k * 11 / max(1, len(lista) - 1)) for k in range(len(lista))] if len(lista) > 1 else [19]
    if probar:
        for c, h in zip(lista, horas):
            print(f"YouTube {h:02d}:00 · {c['archivo']}")
        return
    tok = yt_acceso()
    for c, h in zip(lista, horas):
        cuando = dt.datetime.combine(hoy, dt.time(h), tzinfo=TZ)
        if cuando < ahora() + dt.timedelta(minutes=30):
            cuando += dt.timedelta(days=1)
        try:
            vid = yt_subir(tok, c["archivo"], c["yt_titulo"], con_fecha_y_tags(c["yt_desc"], cuando.timestamp()), cuando)
            EST["yt"].append({"archivo": c["archivo"], "trozo": trozo_de(c["archivo"]), "id": vid,
                              "fecha": ahora().isoformat(timespec="seconds"), "publica": cuando.isoformat(timespec="minutes")})
            log(f"YouTube: subido {c['archivo']} · sale a las {cuando:%d/%m %H:%M}")
        except Exception as e:  # noqa: BLE001
            log(f"YouTube: falló {c['archivo']}: {str(e)[:200]}")
            if "quota" in str(e).lower() or "invalid_grant" in str(e):
                avisar(f"YouTube: {str(e)[:150]}")
                break
        guardar()


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else "ver"
    if modo == "ig":
        paso_ig()
    elif modo == "yt":
        paso_yt()
    elif modo == "comprobar":  # prueba sin publicar: las claves funcionan y qué haría ahora
        yo = os.environ.get("IG_ID", "").strip()
        yo = yo if yo.isdigit() else "17841445532119026"
        print("Instagram OK, cuenta:", ig("GET", yo, fields="username,media_count").get("username"))
        req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
                                     headers={"Authorization": f"Bearer {yt_acceso()}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            print("YouTube OK, canal:", json.loads(r.read())["items"][0]["snippet"]["title"])
        print("Instagram, ahora tocaría →", que_toca_ig())
        paso_yt(probar=True)
        sys.exit(0)  # no guarda nada
    else:
        print("Instagram →", que_toca_ig())
        paso_yt(probar=True)
    guardar()
