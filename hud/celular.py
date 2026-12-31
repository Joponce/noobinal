"""Noobinal en el celular: el celular entra por la red a esta computadora, que sigue buscando los datos.

Está apagado hasta que la persona lo activa desde la pantalla «Usar en el celular». Al activarlo se abre otra puerta (PUERTO), aparte de
la de esta computadora, que atiende PaginaCelular, en servidor.py. Reglas que no se cambian:
  - Sin vincular no se ve nada. Se vincula con un código de un solo uso, que dura diez minutos y se anula a los diez intentos fallidos.
  - Del pase de cada celular se guarda solo la huella (SHA-256): con mi_celular.json no se puede entrar.
  - La cuenta de IOL no pasa por esta puerta: ni saldos ni órdenes.
  - Los celulares se vinculan y se sacan solo desde la computadora.
En la red de la casa los datos viajan sin cifrar: por eso la pantalla pide usarlo solo en una red propia.
"""
import hashlib
import hmac
import ipaddress
import json
import secrets
import socket
import threading
import time
from http.cookies import CookieError, SimpleCookie
from pathlib import Path

ARCHIVO = Path(__file__).resolve().parent / "mi_celular.json"  # datos del usuario
PUERTO = 8780
ESCUCHA = "0.0.0.0"  # en las pruebas, 127.0.0.1: así Windows no pregunta por el firewall
LETRAS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sin las que se confunden
DURA, INTENTOS, TOPE = 600, 10, 10  # segundos del código, intentos fallidos, celulares
GALLETA = "hud-pase"

candado = threading.RLock()
codigo = {"texto": None, "vence": 0, "fallos": 0}
servidor = None
crear = None  # la pone servidor.py: arma el servidor de la puerta del celular
error = ""


def leer():
    try:
        d = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        return {"activo": d["activo"] is True, "aparatos": [{k: a[k] for k in ("id", "nombre", "huella", "desde", "visto")} for a in d["aparatos"]]}
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"No pude leer {ARCHIVO.name} ({type(e).__name__}): hay que volver a vincular el celular.")
    return {"activo": False, "aparatos": []}


datos = leer()


def guardar():
    temporal = ARCHIVO.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(ARCHIVO)


def activo():
    return servidor is not None


def direccion():
    """La dirección de esta computadora en la red de la casa. No manda nada: solo pregunta por dónde saldría."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            ip = s.getsockname()[0]
        return ip if de_casa(ip) and not ip.startswith("127.") else None
    except OSError:
        return None


def de_casa(ip):
    """Redes privadas y la de Tailscale; nunca una dirección de internet."""
    try:
        ip = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback or ip in ipaddress.ip_network("100.64.0.0/10")


def encender():
    global servidor, error
    with candado:
        if servidor:
            return
        try:
            servidor = crear()
        except OSError as e:
            error = "No se pudo abrir la conexión para el celular: otro programa la está usando"
            print("Celular:", repr(e))
            raise ValueError(error)
        error = ""
        threading.Thread(target=servidor.serve_forever, daemon=True).start()


def activar():
    encender()
    with candado:
        datos["activo"] = True
        guardar()
        if not datos["aparatos"]:
            nuevo_codigo()


def desactivar():
    global servidor
    with candado:
        s, servidor = servidor, None  # desde acá, permitido() dice que no a todos
        datos["activo"] = False
        codigo["texto"] = None
        guardar()
    if s:
        s.shutdown()
        s.server_close()


def nuevo_codigo():
    if not activo():
        raise ValueError("Primero hay que activarlo")
    with candado:
        if len(datos["aparatos"]) >= TOPE:
            raise ValueError(f"Hay {TOPE} celulares vinculados: sacá uno para sumar otro")
        codigo.update(texto="".join(secrets.choice(LETRAS) for _ in range(8)), vence=time.time() + DURA, fallos=0)


def vigente():
    return codigo["texto"] if codigo["texto"] and time.time() < codigo["vence"] else None


def nombre(agente):
    return next((n for clave, n in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Celular Android")) if clave in agente), "Otro aparato")


def vincular(texto, agente):
    """Cambia el código por un pase para ese celular. El código sirve una sola vez."""
    texto = "".join(c for c in str(texto).upper() if c.isalnum())[:20]
    with candado:
        bueno = vigente()
        if not bueno:
            raise ValueError("El código venció o ya se usó. Pedí otro en la computadora")
        if not hmac.compare_digest(texto.encode(), bueno.encode()):
            codigo["fallos"] += 1
            if codigo["fallos"] >= INTENTOS:
                codigo["texto"] = None
            raise ValueError("Ese código no es. Fijate cuál muestra la computadora")
        codigo["texto"] = None
        pase, ahora = secrets.token_urlsafe(32), int(time.time())
        datos["aparatos"].append({"id": secrets.token_hex(4), "nombre": nombre(agente or ""), "huella": huella(pase), "desde": ahora, "visto": ahora})
        guardar()
        return pase


def huella(pase):
    return hashlib.sha256(pase.encode()).hexdigest()


def permitido(galletas):
    """Si el pedido trae el pase de un celular vinculado."""
    if not activo() or not galletas:
        return False
    try:
        pase = SimpleCookie(galletas).get(GALLETA)
    except CookieError:
        return False
    if not pase:
        return False
    h = huella(pase.value)
    with candado:
        a = next((a for a in datos["aparatos"] if hmac.compare_digest(a["huella"], h)), None)
        if a and time.time() - a["visto"] > 600:
            a["visto"] = int(time.time())
            try:
                guardar()
            except OSError:
                pass  # es solo la última vez que entró
        return a is not None


def desvincular(quien):
    with candado:
        datos["aparatos"] = [a for a in datos["aparatos"] if a["id"] != quien]
        guardar()


def qr(texto):
    """El dibujo del código QR, en renglones de unos y ceros. Sin reportlab no hay dibujo y se escribe la dirección a mano."""
    try:
        from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel
        q = QRCode(None, QRErrorCorrectLevel.L)
        q.addData(texto)
        q.make()
        return ["".join("1" if x else "0" for x in fila) for fila in q.modules]
    except Exception as e:
        print("Celular: sin código QR:", repr(e)[:120])
        return None


_qr = {}


def ver():
    with candado:
        c, ip = vigente() if activo() else None, direccion()
        base = f"http://{ip}:{PUERTO}" if ip else None
        clave = f"{base}/vincular#{c}" if c and base else None
        if clave and clave not in _qr:
            _qr.clear()
            _qr[clave] = qr(clave)
        return {"activo": activo(), "error": error, "direccion": base, "codigo": f"{c[:4]}-{c[4:]}" if c else None, "vence": round(codigo["vence"] - time.time()) if c else None,
                "qr": _qr.get(clave), "aparatos": [{k: a[k] for k in ("id", "nombre", "desde", "visto")} for a in datos["aparatos"]]}
