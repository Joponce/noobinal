"""Cuenta de Google: el mismo portafolio, watch list, avisos de precio y columnas en la computadora y en el celular.

Cada persona guarda lo suyo en su propio Google Drive, en la carpeta oculta que Drive le da a cada programa. Noobinal pide solo ese permiso
(drive.appdata): no puede ver los demás archivos. Nada pasa por el creador de Noobinal. La cuenta de IOL, el correo de la SEC y los celulares
vinculados no se comparten.

Cómo se junta: cada aparato escribe solamente su archivo, con todo lo que sabe, y lee los de los otros. Así, dos que guardan a la vez no se pisan.
Cada dato (una compra, una empresa de la lista) lleva la hora de su último cambio y vale el más nuevo; lo borrado queda anotado como borrado.
Lo que falta sin que la persona lo haya borrado desde la pantalla, por ejemplo por un archivo roto, no se borra en los otros: se repone.

En la computadora se entra con el navegador (OAuth con PKCE) y el permiso queda cifrado por Windows, que solo lo abre para este usuario. En la
app de Android lo maneja Google Play Services y acá no se guarda: de_android la pone telefono.py.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import uuid
import webbrowser
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

import requests

import alertas
import cartera
import fichas
import seguidas

AQUI = Path(__file__).resolve().parent
ARCHIVO = AQUI / "mi_google.json"         # con qué cuenta, y el permiso cifrado
ESTADO = AQUI / "mi_google_estado.json"   # lo que se sabe de cada dato
CODIGO = AQUI / "mi_google_codigo.json"   # el secreto de Noobinal ante Google, cifrado: lo pide para las computadoras y no se puede publicar
CLIENTE = json.loads((AQUI / "nube.json").read_text(encoding="utf-8"))  # identifica a Noobinal ante Google: es público
ENTRAR = "https://accounts.google.com/o/oauth2/v2/auth"
PERMISO = "https://oauth2.googleapis.com/token"
DRIVE = "https://www.googleapis.com"
ALCANCE = "https://www.googleapis.com/auth/drive.appdata"
VUELTA = "http://127.0.0.1:8770/google"  # el servidor la pisa si usa otro puerto
CADA = 30  # segundos entre una mirada y otra
TOPE = 5_000_000

de_android = None    # en la app: da el permiso, o nada si la persona todavía no lo dio
olvidar_android = lambda permiso: None
abrir = webbrowser.open
al_llegar = lambda: None  # lo que hace el servidor cuando llegaron cambios de otro aparato
version = 0          # sube con cada cambio que llegó, para avisarle a la página
candado = threading.RLock()     # el estado y los datos
candado_red = threading.Lock()  # una sincronización por vez
despertar = threading.Event()
sesion = {"permiso": None, "vence": 0, "al_dia": None, "falla": None}
pedido = {}          # la entrada que se está esperando del navegador
leidos = {}          # archivo de otro aparato -> (versión, contenido)
subido = None


class Afuera(Exception):
    """Hay que volver a entrar con la cuenta."""


def leer(archivo):
    try:
        return json.loads(archivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def escribir(archivo, d):
    temporal = archivo.with_suffix(".tmp")
    temporal.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(archivo)


cuenta, estado = leer(ARCHIVO), leer(ESTADO)  # estado: {"aparato", "cosas": {"compras/ID": [hora, valor o null si se borró]}}


def activa():
    return bool(cuenta.get("activa"))


# ---------- cifrado de Windows ----------

def cifrar(t, al_reves=False):
    import ctypes
    from ctypes import wintypes

    class Bloque(ctypes.Structure):
        _fields_ = [("largo", wintypes.DWORD), ("datos", ctypes.POINTER(ctypes.c_char))]

    b = base64.b64decode(t) if al_reves else t.encode()
    entra, sale = Bloque(len(b), ctypes.cast(ctypes.create_string_buffer(b, len(b)), ctypes.POINTER(ctypes.c_char))), Bloque()
    hacer = getattr(ctypes.windll.crypt32, "CryptUnprotectData" if al_reves else "CryptProtectData")
    if not hacer(ctypes.byref(entra), None, None, None, None, 1, ctypes.byref(sale)):  # 1: sin ventanas
        raise OSError("Windows no pudo cifrar el permiso")
    try:
        r = ctypes.string_at(sale.datos, sale.largo)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(sale.datos, ctypes.c_void_p))
    return r.decode() if al_reves else base64.b64encode(r).decode()


def codigo():
    """Google no deja canjear nada sin él, aunque su documentación diga que es opcional (1/1/2027). En la app de Android no hace falta."""
    try:
        return cifrar(leer(CODIGO)["codigo"], True)
    except (KeyError, TypeError, ValueError, OSError):
        return ""


def guardar_codigo(t):
    """Lo prueba con Google antes de guardarlo: con un permiso inventado, Google dice si lo que está mal es el código."""
    m = re.search(r"GOCSPX-[\w-]{10,80}", str(t))
    if not m:
        raise ValueError("Ese no es el código: los de Google empiezan con «GOCSPX-»")
    try:
        r = requests.post(PERMISO, data={"client_id": CLIENTE["cliente"], "client_secret": m[0], "grant_type": "refresh_token", "refresh_token": "ninguno"}, timeout=20, headers={"User-Agent": "Noobinal"})
        e = r.json().get("error")
    except (requests.RequestException, ValueError):
        raise ValueError("No se pudo hablar con Google para probar el código. Probá de nuevo en un rato") from None
    if e == "invalid_client":
        raise ValueError("Google no reconoce ese código. Fijate que esté completo")
    if e != "invalid_grant":
        print("Código de Google:", r.status_code, e, flush=True)
        raise ValueError("Google respondió algo inesperado. Probá de nuevo en un rato")
    escribir(CODIGO, {"codigo": cifrar(m[0])})


# ---------- lo que se comparte ----------
# Cada parte: leer() da {clave: valor} en el orden de la persona, poner() lo guarda y revisar() descarta lo que no sirve.

def numero(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and 0 < x < 1e15


def compra_buena(k, c):
    return (isinstance(c, dict) and c.get("id") == k and isinstance(c.get("s"), str) and bool(cartera.valido(c["s"])) and numero(c.get("costo"))
            and (c.get("cantidad") is None or numero(c["cantidad"])) and numero(c.get("f", 1)) and isinstance(c.get("nombre"), str) and es_dia(c.get("al"))
            and (c.get("fecha") is None or es_dia(c["fecha"])) and isinstance(c.get("cambios"), list))


def aviso_bueno(k, a):
    return (isinstance(a, dict) and a.get("id") == k and isinstance(a.get("s"), str) and bool(fichas.SIMBOLO.match(a["s"])) and numero(a.get("precio")) and numero(a.get("desde"))
            and numero(a.get("f", 1)) and a.get("lado") in ("sube", "baja") and isinstance(a.get("nombre"), str) and es_dia(a.get("creado")))


def es_dia(x):
    try:
        return bool(date.fromisoformat(x))
    except (TypeError, ValueError):
        return False


PARTES = {
    "compras": (lambda: {c["id"]: c for c in cartera.compras}, lambda d: cartera.guardar(list(d.values())), compra_buena),
    "watch": (lambda: dict(map(tuple, seguidas.elegidas)), lambda d: seguidas.guardar([[s, n] for s, n in d.items()]),
              lambda k, n: bool(cartera.valido(k)) and isinstance(n, str) and len(n) <= 60),
    "avisos": (lambda: {a["id"]: a for a in alertas.avisos}, lambda d: alertas.guardar(list(d.values())), aviso_bueno),
}  # servidor.py suma "columnas"
SIN_ORDEN = {"columnas"}
CANDADOS = [cartera.candado, seguidas.candado, alertas.candado]


class Todo:
    """Nadie cambia los datos mientras se juntan."""
    def __enter__(self):
        candado.acquire()
        for c in CANDADOS:
            c.acquire()

    def __exit__(self, *_):
        for c in reversed(CANDADOS):
            c.release()
        candado.release()


def texto(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True)


def ahora():
    """Siempre mayor que toda hora conocida: un aparato con el reloj atrasado no pierde sus cambios."""
    estado["reloj"] = max(int(time.time() * 1000), estado.get("reloj", 0) + 1)
    return estado["reloj"]


def ordenadas(parte):
    """Las claves vivas de una parte: primero como las ordenó la persona y después las nuevas, por antigüedad."""
    cosas, n = estado["cosas"], len(parte) + 1
    if parte in SIN_ORDEN:
        return sorted(k[n:] for k, (_, v) in cosas.items() if k.startswith(parte + "/") and v is not None)
    lugar = {k: i for i, k in enumerate((cosas.get("orden/" + parte) or [0, None])[1] or [])}
    vivas = [k[n:] for k, (_, v) in cosas.items() if k.startswith(parte + "/") and v is not None]
    return sorted(vivas, key=lambda k: (0, lugar[k], "") if k in lugar else (1, cosas[f"{parte}/{k}"][0], k))


def anotar(borrar=True):
    """Pasa al estado lo que la persona cambió en este aparato. `borrar`: si lo que falta es porque lo borró."""
    cosas, cambio = estado["cosas"], False
    for parte, (ver, _, _) in PARTES.items():
        mios = ver()
        for k, v in mios.items():
            x = cosas.get(f"{parte}/{k}")
            if not x or texto(x[1]) != texto(v):
                cosas[f"{parte}/{k}"], cambio = [ahora(), v], True
        if borrar:
            for k in ordenadas(parte):
                if k not in mios:
                    cosas[f"{parte}/{k}"], cambio = [ahora(), None], True
        if parte not in SIN_ORDEN and [k for k in ordenadas(parte) if k in mios] != list(mios):
            cosas["orden/" + parte], cambio = [ahora(), list(mios)], True
    return cambio


def juntar(otros):
    """Suma al estado lo que saben los otros aparatos."""
    cosas = estado["cosas"]
    for d in otros:
        for k, x in d.items():
            try:
                t, v = x
                parte, clave = k.split("/", 1)
                bueno = isinstance(t, int) and 0 <= t < 1e14 and (v is None or (clave in PARTES and isinstance(v, list) and all(isinstance(c, str) for c in v) if parte == "orden"
                                                                                else parte in PARTES and PARTES[parte][2](clave, v)))
            except (TypeError, ValueError, KeyError, AttributeError):
                bueno = False
            if not bueno or parte != "orden" and parte not in PARTES:
                continue
            mio = cosas.get(k)
            if not mio or (t, texto(v)) > (mio[0], texto(mio[1])):
                cosas[k] = [t, v]
            estado["reloj"] = max(estado.get("reloj", 0), t)


def poner():
    """Deja los datos de este aparato como dice el estado. Devuelve si algo cambió."""
    cambio = False
    for parte, (ver, guardar, _) in PARTES.items():
        quiere = {k: estado["cosas"][f"{parte}/{k}"][1] for k in ordenadas(parte)}
        if [[k, texto(v)] for k, v in quiere.items()] != [[k, texto(v)] for k, v in ver().items()]:
            guardar(quiere)
            cambio = True
    return cambio


def igual(parte, v):
    """Lo que hace que dos compras, o dos avisos, sean la misma cargada en dos aparatos."""
    return texto([v.get(x) for x in {"compras": ("s", "cantidad", "fecha", "precio"), "avisos": ("s", "precio", "lado", "llego")}[parte]])


def primera_vez(otros):
    """Al conectar no se pierde nada: queda lo de la cuenta más lo de este aparato, sin repetir."""
    mios = {parte: ver() for parte, (ver, _, _) in PARTES.items()}
    if any(mios.values()):
        escribir(ESTADO.with_name("mi_respaldo_antes_de_google.json"), mios)
    estado["cosas"] = {}
    juntar(otros)
    cosas = estado["cosas"]
    for parte, l in mios.items():
        estan = [igual(parte, cosas[f"{parte}/{k}"][1]) for k in ordenadas(parte)] if parte in ("compras", "avisos") else []
        for k, v in l.items():
            if (cosas.get(f"{parte}/{k}") or [0, None])[1] is not None:
                continue  # ya está en la cuenta
            if estan and igual(parte, v) in estan:
                estan.remove(igual(parte, v))
                continue
            cosas[f"{parte}/{k}"] = [ahora(), v]


# ---------- Google ----------

def permiso():
    if de_android:
        p = de_android(cuenta.get("correo") or "")
        if not p:
            raise Afuera
        sesion["permiso"] = p
        return p
    if sesion["permiso"] and time.time() < sesion["vence"]:
        return sesion["permiso"]
    if not cuenta.get("permiso"):
        raise Afuera
    try:
        largo = cifrar(cuenta["permiso"], True)
    except (OSError, ValueError):
        raise Afuera from None  # se copió de otra computadora u otro usuario
    recibir_permiso(pedir_permiso({"grant_type": "refresh_token", "refresh_token": largo}))
    return sesion["permiso"]


def pedir_permiso(d):
    r = requests.post(PERMISO, data={"client_id": CLIENTE["cliente"], "client_secret": codigo(), **d}, timeout=20, headers={"User-Agent": "Noobinal"})
    x = r.json() if r.headers.get("Content-Type", "").startswith("application/json") else {}
    if r.status_code in (400, 401):
        print("Google:", x.get("error"), str(x.get("error_description"))[:120], flush=True)
        if x.get("error") == "invalid_grant":
            raise Afuera
        if x.get("error") == "invalid_client":  # el código cambió: la pantalla lo vuelve a pedir
            CODIGO.unlink(missing_ok=True)
            raise Afuera
        raise ValueError("Google no aceptó a Noobinal")
    r.raise_for_status()
    return x


def recibir_permiso(x):
    sesion.update(permiso=x["access_token"], vence=time.time() + x.get("expires_in", 3600) - 120)


def drive(metodo, ruta, **k):
    for intento in (0, 1):
        p = permiso()
        r = requests.request(metodo, DRIVE + ruta, timeout=25, **{**k, "headers": {"Authorization": "Bearer " + p, "User-Agent": "Noobinal", **k.get("headers", {})}})
        if r.status_code != 401:
            break
        sesion["permiso"] = None
        olvidar_android(p)
    if r.status_code == 401:
        raise Afuera
    if r.status_code != 404:
        if r.status_code == 403:
            print("Google Drive:", r.text[:300], flush=True)
        r.raise_for_status()
    return r


def conocer():
    """Con qué cuenta se entró, para mostrarlo."""
    return drive("GET", "/drive/v3/about", params={"fields": "user(emailAddress)"}).json()["user"]["emailAddress"]


def archivos():
    l, sigue = [], None
    while True:
        d = drive("GET", "/drive/v3/files", params={"spaces": "appDataFolder", "pageSize": 100, "fields": "nextPageToken,files(id,name,version,size)", **({"pageToken": sigue} if sigue else {})}).json()
        l += [f for f in d.get("files", []) if f["name"].startswith("noobinal-")]
        sigue = d.get("nextPageToken")
        if not sigue:
            return l


def traer(mio, lista):
    """Lo que saben los otros aparatos. Solo se bajan los archivos que cambiaron."""
    for f in lista:
        if f["name"] == mio or leidos.get(f["id"], (None,))[0] == f["version"] or int(f.get("size") or 0) > TOPE:
            continue
        r = drive("GET", f"/drive/v3/files/{f['id']}", params={"alt": "media"})
        if r.status_code == 404:
            continue
        try:
            d = json.loads(r.content)["cosas"]
        except (ValueError, KeyError, TypeError):
            d = None
        leidos[f["id"]] = (f["version"], d if isinstance(d, dict) else {})
    return [leidos[f["id"]][1] for f in lista if f["id"] in leidos]


def subir(mio, lista, cuerpo):
    ya = next((f["id"] for f in lista if f["name"] == mio), None)
    if ya and drive("PATCH", f"/upload/drive/v3/files/{ya}", params={"uploadType": "media", "fields": "id"}, data=cuerpo, headers={"Content-Type": "application/json"}).status_code != 404:
        return
    corte = secrets.token_hex(12)
    datos = json.dumps({"name": mio, "parents": ["appDataFolder"], "mimeType": "application/json"}).encode()
    junto = b"".join((f"--{corte}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode(), datos, f"\r\n--{corte}\r\nContent-Type: application/json\r\n\r\n".encode(), cuerpo, f"\r\n--{corte}--".encode()))
    drive("POST", "/upload/drive/v3/files", params={"uploadType": "multipart", "fields": "id"}, data=junto, headers={"Content-Type": f"multipart/related; boundary={corte}"})


def sincronizar():
    global subido, version
    with candado_red:
        if not activa():
            return
        with candado:
            estado.setdefault("aparato", uuid.uuid4().hex)
            mio = f"noobinal-{estado['aparato']}.json"
        lista = archivos()
        otros = traer(mio, lista)
        with Todo():
            if not activa():
                return  # salió de la cuenta mientras tanto
            if "cosas" in estado:
                anotar()
                juntar(otros)
            else:
                primera_vez(otros)
            llego = poner()
            cuerpo = json.dumps({"formato": 1, "cosas": estado["cosas"]}, ensure_ascii=False).encode()
            escribir(ESTADO, estado)
        if llego:
            version += 1
            al_llegar()
        huella = hashlib.sha256(cuerpo).hexdigest()
        if huella != subido or all(f["name"] != mio for f in lista):
            subir(mio, lista, cuerpo)
            subido = huella
        sesion.update(al_dia=time.time(), falla=None)


def seguir():
    """Mira cada medio minuto, y a los dos segundos de un cambio de la persona. Si Google falla, insiste cada vez más espaciado."""
    espera = fallas = 0
    while True:
        if despertar.wait(espera):
            time.sleep(2)  # junta varios cambios seguidos
            despertar.clear()
        espera = CADA
        if activa():
            try:
                sincronizar()
                fallas = 0
            except Afuera:
                sesion["falla"] = "volver"
                espera = 600
            except requests.ConnectionError:
                sesion["falla"] = "red"
            except Exception as e:
                print("Cuenta de Google:", type(e).__name__, str(e)[:200], flush=True)
                sesion["falla"] = "google"
                espera = CADA * 2 ** min(fallas, 4)
                fallas += 1


def arrancar():
    """Antes de atender a la página: lo que falta en este momento no lo borró la persona, se repone."""
    if activa() and "cosas" in estado:
        try:
            with Todo():
                anotar(borrar=False)
                poner()
                escribir(ESTADO, estado)
        except Exception as e:
            print("Cuenta de Google, al abrir:", repr(e)[:200], flush=True)


def cambio():
    """La persona cambió algo: se anota enseguida, aunque no haya conexión, y se sube."""
    if activa() and "cosas" in estado:
        try:
            with Todo():
                if anotar():
                    escribir(ESTADO, estado)
        except OSError as e:
            print("Cuenta de Google:", repr(e)[:120], flush=True)
        despertar.set()


# ---------- entrar y salir ----------

def conectar(correo, cifrado=None):
    """Deja la cuenta puesta. Si es otra que la de antes, se empieza de cero: lo de este aparato se suma a la nueva."""
    global subido
    with candado:
        quien = hashlib.sha256(correo.encode()).hexdigest()
        if estado.get("quien") != quien:
            estado.clear()
            estado["quien"] = quien
        subido = None
        leidos.clear()
        cuenta.clear()
        cuenta.update({"activa": True, "correo": correo, **({"permiso": cifrado} if cifrado else {})})
        escribir(ARCHIVO, cuenta)
        sesion.update(falla=None, al_dia=None)
    despertar.set()


def entrar():
    """La dirección de Google donde la persona elige su cuenta. Su contraseña la ve solo Google."""
    if not CLIENTE["cliente"] or de_android:
        raise ValueError("Falta registrar Noobinal en Google")
    if not codigo():
        raise ValueError("Falta cargar el código de conexión")
    prueba = secrets.token_urlsafe(64)
    pedido.clear()
    pedido.update(estado=secrets.token_urlsafe(32), prueba=prueba, hasta=time.time() + 600, falla=None)
    return ENTRAR + "?" + urlencode({"client_id": CLIENTE["cliente"], "redirect_uri": VUELTA, "response_type": "code", "scope": ALCANCE, "state": pedido["estado"], "access_type": "offline", "prompt": "select_account consent",
                                     "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(prueba.encode()).digest()).rstrip(b"=").decode(), "code_challenge_method": "S256"})


def volver(d):
    """La respuesta que trae el navegador. Devuelve si salió bien y qué decirle a la persona."""
    if not pedido.get("estado") or time.time() > pedido["hasta"] or not secrets.compare_digest(d.get("state", "").encode(), pedido["estado"].encode()):
        return False, "Este enlace ya se usó o venció. Volvé a Noobinal y tocá de nuevo «Conectar con Google»."
    prueba = pedido.pop("prueba")
    pedido["estado"] = None  # sirve una sola vez
    try:
        if d.get("error") or not d.get("code"):
            raise ValueError("No diste el permiso, así que no se conectó nada")
        x = pedir_permiso({"grant_type": "authorization_code", "code": d["code"], "code_verifier": prueba, "redirect_uri": VUELTA})
        if ALCANCE not in x.get("scope", "").split() or not x.get("refresh_token"):
            raise ValueError("Falta un permiso: al entrar, dejá marcado el de guardar los datos de Noobinal")
        recibir_permiso(x)
        conectar(conocer(), cifrar(x["refresh_token"]))
        return True, "Listo: Noobinal quedó conectado. Ya podés cerrar esta pestaña."
    except Afuera:
        m = "Google no confirmó la entrada. Probá de nuevo"
    except ValueError as e:
        m = str(e) if type(e) is ValueError else "Google respondió algo inesperado. Probá de nuevo"
    except (requests.RequestException, OSError, KeyError) as e:
        print("Entrar con Google:", type(e).__name__, flush=True)
        m = "No se pudo terminar la conexión con Google. Probá de nuevo en un rato"
    pedido["falla"] = m
    return False, m + "."


def salir():
    """Este aparato deja de compartir. No borra nada, ni acá ni en la cuenta, y los otros aparatos siguen conectados."""
    with candado_red, candado:
        cuenta.clear()
        estado.pop("cosas", None)  # al volver a entrar se suma todo, como la primera vez
        escribir(ESTADO, estado)
        sesion.update(permiso=None, vence=0, al_dia=None, falla=None)
        ARCHIVO.unlink(missing_ok=True)


def cambiar(d):
    que = d.get("que")
    if que == "entrar":
        url = entrar()
        abrir(url)
        return {"url": url}
    if que == "conectar" and de_android:  # la app ya mostró la ventana de Google
        try:
            conectar(conocer())
        except Afuera:
            raise ValueError("Google no dio el permiso. Probá de nuevo") from None
        except requests.RequestException:
            raise ValueError("No se pudo hablar con Google. Probá de nuevo en un rato") from None
    elif que == "codigo" and not de_android:
        guardar_codigo(d.get("codigo"))
        despertar.set()
    elif que == "salir":
        salir()
    elif que == "ya":
        despertar.set()
    else:
        raise ValueError("Pedido no válido")
    return ver()


def ver():
    cuantas = {p: len(f[0]()) for p, f in PARTES.items()}
    return {"lista": bool(de_android or CLIENTE["cliente"] and os.name == "nt"), "activa": activa(), "correo": cuenta.get("correo"), "al_dia": sesion["al_dia"] and round(time.time() - sesion["al_dia"]), "falla": sesion["falla"],
            "esperando": bool(pedido.get("estado")) and time.time() < pedido["hasta"], "no_entro": pedido.get("falla"), "cuantas": cuantas, "falta_codigo": bool(not de_android and CLIENTE["cliente"] and not codigo())}
