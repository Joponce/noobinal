"""Cuenta de IOL (InvertirOnline): saldos, tenencias y órdenes, por su API oficial (https://developers.iolinversiones.com).

Noobinal nunca opera por su cuenta. Una orden sale solo así:
  1. la persona la carga y `preparar` la revisa contra los datos de IOL y arma el resumen, sin enviarla;
  2. la persona confirma ese resumen y `enviar` la manda tal cual. Cada resumen sirve una sola vez y vence al minuto.
Un envío no se reintenta nunca: si no hubo respuesta, se avisa y se mira la lista de órdenes.
La API de IOL no tiene servidor de prueba. Por eso existe el modo práctica, el de arranque: usa precios, comisiones y
saldos verdaderos, pero la orden no sale de esta computadora.

El usuario y la contraseña pasan a IOL y no se guardan. Los permisos que devuelve quedan solo en memoria: al cerrar
Noobinal hay que ingresar de nuevo. Lo único que va a disco es el tope por orden (mi_broker.json). No imprimir ni guardar
credenciales, permisos ni datos de la cuenta.
"""
import json
import secrets
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

import bonos
import fichas

API = "https://api.iolinversiones.com"
ARCHIVO = Path(__file__).resolve().parent / "mi_broker.json"
BUENOS_AIRES = timezone(timedelta(hours=-3))
VALE = 60           # segundos para confirmar un resumen
LEJOS, MUY_LEJOS = 5, 20  # % contra el último precio: avisa y rechaza
PLAZOS = {"T0": "Inmediato", "T1": "24 horas"}

candado = threading.RLock()
sesion = None  # {"clave", "access", "refresh", "vence", "modo", "preparadas", "practicas"}


class Problema(Exception):
    def __init__(self, texto, codigo=400, incierta=False):
        super().__init__(texto)
        self.codigo, self.incierta = codigo, incierta


# ---------- conexión ----------

def llamar(metodo, ruta, permiso=None, **k):
    """Un pedido a IOL, sin reintentos. Devuelve `data` o levanta Problema."""
    cab = {"User-Agent": "hud-mercado/1.0", **k.pop("headers", {})}
    if permiso:
        cab["Authorization"] = "Bearer " + permiso
    try:
        r = requests.request(metodo, API + ruta, headers=cab, timeout=(8, 25), allow_redirects=False, **k)
    except requests.ConnectTimeout:
        raise Problema("No se pudo llegar a IOL. Revisá tu conexión y probá de nuevo", 502) from None
    except requests.RequestException:
        raise Problema("IOL no respondió", 502, incierta=True) from None
    try:
        d = r.json()
        error = d.get("error") or {}
    except (ValueError, AttributeError):
        d, error = {}, {}
    if r.status_code >= 500 or 300 <= r.status_code < 400 or r.status_code == 408:
        raise Problema("IOL tiene un problema en este momento. Probá más tarde", 502, incierta=True)
    if r.status_code >= 400:
        detalle = str(error.get("message") or "")[:300] if isinstance(error, dict) else ""
        raise Problema(detalle or f"IOL rechazó el pedido (código {r.status_code})", 401 if r.status_code == 401 else 429 if r.status_code == 429 else 400)
    if "data" not in d:
        raise Problema("IOL respondió algo que Noobinal no entiende", 502, incierta=True)
    return d["data"]


def guardar_permiso(s, d):
    s["access"], s["refresh"] = d["access_token"], d["refresh_token"]
    s["vence"] = time.time() + float(d.get("expires_in") or 900)


def permiso(s):
    """El permiso vigente; dura 15 minutos y se renueva antes de que venza."""
    with candado:
        if s["vence"] - time.time() < 90:
            try:
                guardar_permiso(s, llamar("POST", "/auth/token", json={"grant_type": "refresh_token", "refresh_token": s["refresh"]}))
            except Problema as e:
                if e.codigo in (400, 401):
                    salir()
                    raise Problema("Tu ingreso a IOL venció. Ingresá de nuevo", 401) from None
                raise
        return s["access"]


def pedir(s, metodo, ruta, **k):
    return llamar(metodo, ruta, permiso(s), **k)


# ---------- sesión y ajustes ----------

def leer_tope():
    try:
        t = float(json.loads(ARCHIVO.read_text(encoding="utf-8"))["tope"])
        return t if 0 < t < 1e12 else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def ingresar(d):
    global sesion
    usuario, contrasena = str(d.get("usuario") or "").strip(), str(d.get("contrasena") or "")
    if not usuario or not contrasena:
        raise Problema("Poné tu usuario y tu contraseña de IOL")
    try:
        r = llamar("POST", "/auth/token", json={"grant_type": "password", "username": usuario, "password": contrasena})
    except Problema as e:
        if e.codigo == 401:
            raise Problema("IOL no reconoce ese usuario o esa contraseña. Si los equivocás varias veces, puede bloquear la cuenta") from None
        raise
    nueva = {"clave": secrets.token_urlsafe(32), "modo": "practica", "preparadas": {}, "practicas": []}
    guardar_permiso(nueva, r)
    with candado:
        sesion = nueva
    return {"clave": nueva["clave"], **ajustes(nueva)}


def salir():
    global sesion
    with candado:
        sesion = None
    return {"ok": True}


def ajustes(s):
    return {"modo": s["modo"], "tope": leer_tope()}


def ajustar(s, d):
    """Cambia entre práctica y real, y el tope por orden. El modo no se guarda: siempre arranca en práctica."""
    modo = d.get("modo")
    if modo not in ("practica", "real"):
        raise Problema("Modo no válido")
    if d.get("tope") is not None:
        tope = numero(d["tope"], "El monto máximo")
        if tope >= 1e12:
            raise Problema("Ese monto máximo es demasiado grande")
        temporal = ARCHIVO.with_suffix(".tmp")
        temporal.write_text(json.dumps({"tope": tope}), encoding="utf-8")
        temporal.replace(ARCHIVO)
    if modo == "real" and not leer_tope():
        raise Problema("Antes de operar en serio, poné un monto máximo por orden")
    with candado:
        s["modo"] = modo
        s["preparadas"].clear()  # un resumen armado en un modo no se puede confirmar en el otro
    return ajustes(s)


def numero(x, que):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 < x < 1e15:
        raise Problema(f"{que} tiene que ser un número mayor que cero")
    return x


# ---------- cuenta ----------

def cuenta(s):
    ahora = datetime.now(BUENOS_AIRES).date()
    saldos = pedir(s, "GET", "/broker/accounts/AR/balances")
    tenencias = pedir(s, "GET", "/broker/accounts/AR/positions", params={"valuation_currency": "ARS"})
    ordenes = pedir(s, "GET", "/broker/accounts/activities/operations",
                    params={"start_date": str(ahora - timedelta(days=7)), "end_date": str(ahora), "country": "AR", "state": "all"})
    return {**ajustes(s),
            "saldos": {m: saldos[m]["available"] for m in ("ars", "usd") if saldos.get(m)},
            "total": tenencias["total_market_value"],
            "tenencias": [{"simbolo": p["instrument"]["symbol"], "nombre": p["instrument"]["name"], "moneda": p["instrument"]["currency"],
                           "operable": p["instrument"]["currency"] == "ARS" and fichas.operable(p["instrument"]["symbol"] + ".BA") is not None,
                           # costo más ganancia y no cantidad por precio: los bonos cotizan cada 100
                           "valor": p["cost_basis"]["total_cost"] + p["profit_loss"]["unrealized_pl"],
                           "cantidad": p["quantity"], "disponible": p["availability"]["quantity_available"],
                           "costo": p["cost_basis"]["average_entry_price"], "precio": p["market_value"]["current_price"],
                           "dia": p["market_value"]["price_change_percent"], "ganancia": p["profit_loss"]["unrealized_pl"],
                           "ganancia_pct": p["profit_loss"]["unrealized_pl_percent"], "peso": p["portfolio_weight_percent"]}
                          for p in tenencias["positions"]],
            "ordenes": [{"id": o["order_id"], "simbolo": o["symbol"], "que": o["description"] or o["type"], "estado": o["status"],
                         "fecha": o["order_date"], "cantidad": o["order"]["qty"], "precio": o["order"]["price"],
                         "hecha": o["executed"]["qty"], "moneda": o["currency"]} for o in ordenes],
            "practicas": list(reversed(s["practicas"]))}


# ---------- órdenes ----------

def proxima_rueda():
    """Hasta cuándo vale la orden: la rueda de hoy o, si ya cerró, la próxima hábil."""
    t = datetime.now(BUENOS_AIRES)
    d = t.date()
    if t.hour >= 17:
        d += timedelta(days=1)
    while not bonos.habil(d):
        d += timedelta(days=1)
    return d, d == t.date() and t.hour >= 11


def dinero(x):
    return "$ " + f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def cotizacion(s, simbolo, plazo="T1"):
    q = pedir(s, "GET", f"/broker/market-data/{simbolo}/quote", params={"market": "BCBA", "term": plazo})
    if q["currency"] != "ARS":
        raise Problema("Por ahora Noobinal solo opera acciones y CEDEAR en pesos")
    precio = q["prices"]["current"] or q["prices"]["previous_close"]
    return {"precio": precio, "actualizado": q["last_updated"]}


def simbolo_de(d):
    """El símbolo de IOL. Solo acciones argentinas y CEDEAR conocidos: en los bonos el precio es cada 100."""
    s = str(d.get("s") or "").upper()
    if not s.endswith(".BA") or fichas.operable(s) != s:
        raise Problema("Por ahora Noobinal solo opera acciones argentinas y CEDEAR en pesos")
    return s[:-3]


def preparar(s, d):
    """Revisa la orden y arma el resumen. No envía nada."""
    simbolo, lado, plazo = simbolo_de(d), d.get("lado"), d.get("plazo")
    if lado not in ("buy", "sell") or plazo not in PLAZOS:
        raise Problema("Orden no válida")
    compra = lado == "buy"
    cantidad, precio = numero(d.get("cantidad"), "La cantidad"), numero(d.get("precio"), "El precio")
    if cantidad != int(cantidad):
        raise Problema("La cantidad tiene que ser un número entero")
    cantidad = int(cantidad)
    modo, bruto, tope = s["modo"], cantidad * precio, leer_tope()
    if tope and bruto > tope:
        raise Problema(f"La orden es de {dinero(bruto)} y tu máximo por orden es {dinero(tope)}")
    if modo == "real" and not tope:
        raise Problema("Antes de operar en serio, poné un monto máximo por orden")

    ficha = pedir(s, "GET", f"/broker/assets/{simbolo}", params={"market": "BCBA"})
    lote, minimo = ficha["trading_info"]["lot_size"] or 1, ficha["trading_info"]["minimum_quantity"] or 1
    if cantidad < minimo or lote >= 1 and cantidad % lote:
        raise Problema(f"La cantidad mínima es {minimo:g}" + (f" y va de a {lote:g}" if lote > 1 else ""))
    ultimo = cotizacion(s, simbolo, plazo)["precio"]
    avisos = []
    if ultimo:
        dif = (precio / ultimo - 1) * 100
        if abs(dif) > MUY_LEJOS:
            raise Problema(f"El precio está un {abs(dif):.0f}% {'arriba' if dif > 0 else 'abajo'} del último ({dinero(ultimo)}). Revisalo: puede ser un error de tipeo")
        if compra and dif > LEJOS or not compra and dif < -LEJOS:
            avisos.append(f"Tu precio está un {abs(dif):.0f}% peor que el último, que fue {dinero(ultimo)}")
        elif compra and dif < -LEJOS or not compra and dif > LEJOS:
            avisos.append(f"Tu precio está lejos del último, {dinero(ultimo)}: es posible que la orden no se cumpla")
    else:
        avisos.append("IOL no informa un último precio para comparar")

    hasta, abierto = proxima_rueda()
    orden = {"symbol": simbolo, "market_id": "BCBA", "side": lado, "order_type": "limit", "quantity": cantidad, "limit_price": precio,
             "due_date": str(hasta), "settlement_term": plazo}
    e = pedir(s, "POST", "/broker/orders/estimate", json=orden)
    partes = [e["commission"], e["regulatory_fees"]["vat"], e["regulatory_fees"]["market_fee"]]
    if any(p["currency"] != "ARS" for p in [e["amount"], *partes]):
        raise Problema("IOL calculó los gastos en otra moneda. Noobinal no prepara esta orden")
    comision, iva, derechos = (p["value"] for p in partes)
    gastos = comision + iva + derechos
    if min(comision, iva, derechos) < 0 or not .97 * (bruto - gastos) <= e["amount"]["value"] <= 1.03 * (bruto + gastos):
        raise Problema("La cuenta de IOL no coincide con la de Noobinal. Por seguridad no se prepara esta orden")
    total = bruto + gastos if compra else bruto - gastos

    if compra:
        hay = pedir(s, "GET", "/broker/accounts/AR/balances")["ars"]["available"][plazo.lower()]
        falta = f"No te alcanza: necesitás {dinero(total)} y tenés {dinero(hay)} disponibles" if total > hay else ""
    else:
        ps = pedir(s, "GET", "/broker/accounts/AR/positions", params={"valuation_currency": "ARS"})["positions"]
        hay = sum(p["availability"]["quantity_available"] for p in ps if p["instrument"]["symbol"].upper() == simbolo)
        falta = f"No tenés tantas: hay {hay:g} disponibles para vender" if cantidad > hay else ""
    if falta and modo == "real":
        raise Problema(falta)
    if falta:
        avisos.append(falta + ". En modo real no se podría enviar")
    if not abierto:
        avisos.append(f"El mercado está cerrado. La orden quedaría para la próxima rueda, el {hasta.day}/{hasta.month}")

    resumen = {"simbolo": simbolo, "nombre": ficha["name"], "lado": lado, "cantidad": cantidad, "precio": precio, "plazo": PLAZOS[plazo],
               "hasta": str(hasta), "bruto": bruto, "comision": comision, "iva": iva, "derechos": derechos, "total": total,
               "modo": modo, "avisos": avisos}
    with candado:
        if s["modo"] != modo:
            raise Problema("Cambió el modo mientras se revisaba la orden. Revisala de nuevo")
        s["preparadas"].clear()  # una orden por vez
        clave = secrets.token_urlsafe(16)
        s["preparadas"][clave] = {"orden": orden, "resumen": resumen, "vence": time.time() + VALE, "unica": str(uuid.uuid4())}
    return {"id": clave, "vale": VALE, **resumen}


def enviar(s, d):
    """Manda la orden ya revisada, exactamente como se mostró."""
    with candado:
        p = s["preparadas"].pop(str(d.get("id") or ""), None)  # se saca antes de enviar: un doble clic no manda dos
        modo = s["modo"]
    if not p or p["vence"] < time.time():
        raise Problema("Ese resumen ya venció. Revisá la orden de nuevo", 409)
    r = p["resumen"]
    if modo != r["modo"]:
        raise Problema("Cambió el modo. Revisá la orden de nuevo", 409)
    if modo != "real":
        s["practicas"].append({**r, "id": "practica-" + p["unica"][:8], "hora": time.time()})
        return {"resultado": "practica"}
    try:
        vigente = permiso(s)
    except Problema as e:
        raise Problema(f"{e}. La orden no se envió", 409 if e.codigo != 401 else 401) from None
    try:
        x = llamar("POST", "/broker/orders", vigente, json=p["orden"], headers={"X-Idempotency-Key": p["unica"]})
    except Problema as e:
        if e.incierta:
            return {"resultado": "incierta", "mensaje": "IOL no contestó y no sabemos si la orden entró. Antes de repetirla, fijate en tus órdenes, acá o en la app de IOL"}
        return {"resultado": "rechazada", "mensaje": str(e)}
    mensajes = ". ".join(str(m.get("message") or "") for m in x.get("messages") or []).strip()[:400]
    if not x.get("successful_purchase"):
        return {"resultado": "rechazada", "mensaje": mensajes or "IOL no aceptó la orden"}
    return {"resultado": "enviada", "orden": x.get("order_id"), "mensaje": mensajes}


def cancelar(s, d):
    n = str(d.get("orden") or "")
    if n.startswith("practica-"):
        s["practicas"][:] = [x for x in s["practicas"] if x["id"] != n]
        return {"cancelada": True}
    if not n or not all(c.isalnum() or c in "-_" for c in n):
        raise Problema("Orden no válida")
    if s["modo"] != "real":
        raise Problema("Estás en modo práctica. Para cancelar una orden verdadera, pasá a modo real")
    return {"cancelada": bool(pedir(s, "DELETE", "/broker/orders/" + n)["cancelled"])}


def precio_de(s, d):
    """Último precio y el nombre que le da IOL: un mismo símbolo puede ser otra empresa en Nueva York."""
    simbolo = simbolo_de(d)
    return {**cotizacion(s, simbolo), "titulo": pedir(s, "GET", f"/broker/assets/{simbolo}", params={"market": "BCBA"})["name"]}


ACCIONES = {"cuenta": lambda s, d: cuenta(s), "ajustes": ajustar, "preparar": preparar, "enviar": enviar, "cancelar": cancelar,
            "precio": precio_de, "estado": lambda s, d: ajustes(s), "salir": lambda s, d: salir()}


def atender(que, d, clave):
    """Todo entra por acá. La clave la recibe solo la ventana que ingresó: otra página o programa no puede operar."""
    if not isinstance(d, dict):
        raise Problema("Pedido no válido")
    if que == "ingresar":
        return ingresar(d)
    if que not in ACCIONES:
        raise Problema("No existe", 404)
    s = sesion
    if not s or not secrets.compare_digest(s["clave"].encode(), str(clave or "").encode()):
        raise Problema("Ingresá a tu cuenta de IOL", 401)
    try:
        return ACCIONES[que](s, d)
    except (KeyError, TypeError, IndexError, AttributeError, ValueError):
        raise Problema("IOL respondió algo que Noobinal no entiende. No se envió nada" if que != "enviar" else "IOL respondió algo inesperado: fijate en tus órdenes antes de repetirla", 502) from None
