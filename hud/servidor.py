"""Noobinal: junta los precios y los sirve a la página en http://127.0.0.1:8770

Fuentes (gratuitas, no oficiales):
  - Yahoo Finance: transmisión en vivo + consulta en lote cada 15 s (todo menos Argentina)
  - data912.com:   acciones argentinas y CEDEAR, que publica cada 30 s (si falla, se usa Yahoo con 20 min de atraso)
  - dolarapi.com:  tipos de dólar, cada 60 s
Para no esperar los 15 a 20 minutos de atraso de Yahoo, con la bolsa abierta mandan estas:
  - Cboe Europe:   las mismas empresas europeas en otra bolsa, en tiempo real (llega por Yahoo)
  - Tencent:       China y Hong Kong, con el Hang Seng, cada 5 s
  - Naver:         Corea del Sur, con el KOSPI, al ritmo que pide la propia fuente (su hora es la de la
                   consulta, no la de la operación)
Los bonos salen de bancos centrales, tesoros y otras fuentes: ver bonos.py. Las noticias, de los canales
RSS de unos 60 medios: ver noticias.py. Los documentos presentados ante la SEC: ver sec.py. Los balances y las reuniones de la Reserva Federal: ver agenda.py.
Qué se mueve y por qué: movidas.py. El mapa de calor: mapa.py. El volumen inusual: volumen.py, con movidas.py. ¿Vale lo que cuesta?: vale.py. Lo que se espera de la Reserva Federal: tasa.py.
Los ratios de cada empresa y la comparación entre varias: ratios.py. La watch list: seguidas.py, watch.py y sus avisos, avisos.py. Futuros y opciones: derivados.py.
La tendencia de cada ficha: tendencia.py. Clima del mercado y sectores: clima.py. Quién gana y quién pierde fuerza: fuerza.py. Las compras de los directivos: directivos.py. Las carteras de los grandes fondos: fondos.py. Las apuestas a la baja: cortos.py. La economía de cada país: economia.py. Los dividendos: dividendos.py. ¿Y si hubiera invertido?: invertido.py. El buscador con filtros: filtros.py.
El índice Merval sale de BYMA, con 20 minutos de atraso: el de Yahoo está congelado. Si BYMA no lo publica, se muestra uno estimado y se avisa: merval.py.
Si alguna falla o no trae la empresa, queda el precio de Yahoo. Cerrada la bolsa, manda siempre Yahoo.
Taiwán y Japón siguen con Yahoo: sus fuentes gratuitas no permiten consultas automáticas.

La app de escritorio, sin ventana negra: app.pyw. Las versiones nuevas que se bajan de GitHub: versiones.py. El uso desde el celular: celular.py.
La cuenta de IOL y las órdenes, que siempre confirma la persona, están en broker.py. Uso: python servidor.py [--sin-ventana]
"""
import calendar
import html
import json
import logging
import os
import subprocess
import sys
import threading
import time
import warnings
import webbrowser
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import requests

import yfinance as yf
from yfinance.data import YfData

import versiones
import afuera
import agenda
import alertas
import analisis
import avisos
import bonos
import buscador
import broker
import cartera
import cedear
import celular
import clima
import derivados
import dividendos
import economia
import empresas
import directivos
import cortos
import fci
import fichas
import filtros
import fondos
import fuerza
import interior
import invertido
import mapa
import merval
import monedas
import movidas
import noticias
import nube
import propios
import ratios
import salidas
import sec
import seguidas
import tasa
import tendencia
import vale
import watch

warnings.filterwarnings("ignore", category=DeprecationWarning)  # va después de importar yfinance
logging.getLogger("yfinance").setLevel(logging.CRITICAL)

AQUI = Path(__file__).resolve().parent
PUERTO = 8770
URL = f"http://127.0.0.1:{PUERTO}"
LATIDO = "BTC-USD"  # opera siempre: si deja de llegar, la transmisión está cortada

PAISES = json.loads((AQUI / "empresas.json").read_text(encoding="utf-8"))  # listas originales
INDICES = json.loads((AQUI / "indices.json").read_text(encoding="utf-8"))
MERVAL = "^MERV"
MIAS = AQUI / "mis_columnas.json"  # lo que el usuario cambió desde la pantalla
COLUMNAS = 4
COLUMNAS_ORIGINALES = ["us", "ar", "cn", "eu"]
POR_COLUMNA = 30  # tope de empresas en una columna
POR_INDICES = 8   # tope de índices en la franja
EXTRAS = 30       # empresas fuera de pantalla que se siguen por haber abierto su ficha


def leer_mias():
    """Lo personalizado, descartando cualquier parte que no sirva."""
    mias = {"columnas": COLUMNAS_ORIGINALES, "empresas": {}, "indices": None}
    try:
        d = json.loads(MIAS.read_text(encoding="utf-8"))
        mias["columnas"] = revisar_columnas(d["columnas"])
        mias["empresas"] = {p: revisar_empresas(l) for p, l in d["empresas"].items() if p in PAISES}
        if d.get("indices") is not None:
            mias["indices"] = revisar_empresas(d["indices"], POR_INDICES)
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"No pude leer {MIAS.name} ({e!r}): uso las columnas originales.")
    return mias


def revisar_columnas(c):
    if not isinstance(c, list) or len(c) != COLUMNAS or len(set(c)) != COLUMNAS or not set(c) <= PAISES.keys():
        raise ValueError(f"Tienen que ser {COLUMNAS} países distintos de la lista")
    return c


def revisar_empresas(lista, tope=POR_COLUMNA):
    limpia = {}
    if not isinstance(lista, list) or len(lista) > tope:
        raise ValueError(f"Entran hasta {tope}")
    for s, nombre in lista:
        if not isinstance(s, str) or not fichas.SIMBOLO.match(s):
            raise ValueError("Símbolo no válido")
        limpia.setdefault(s, str(nombre).strip()[:60] or s)
    return [[s, n] for s, n in limpia.items()]


def empresas_de(pais):
    return mias["empresas"].get(pais, PAISES[pais]["empresas"])


def indices():
    if mias["indices"] is not None:
        return mias["indices"]
    nombres = dict(INDICES["todos"])
    return [[s, nombres[s]] for s in INDICES["mostrar"]]


def en_pantalla():
    return list(dict.fromkeys([s for p in mias["columnas"] for s, _ in empresas_de(p)]
                              + [s for s, _ in indices()] + cartera.simbolos() + seguidas.simbolos() + alertas.simbolos()))


mias = leer_mias()
ver_columnas = 0
extras = []  # empresas buscadas, de la más vieja a la más nueva
HIJAS = {}   # acción de Nueva York -> las de otras bolsas que muestran su precio fuera de hora


def con_nueva_york(simbolos):
    """Los símbolos pedidos más las acciones de Nueva York que hacen falta para el precio fuera de hora."""
    global HIJAS
    h = {}
    for s in simbolos:
        if m := afuera.en_nueva_york(s):
            h.setdefault(m, []).append(s)
    HIJAS = h
    return list(dict.fromkeys([*simbolos, *h]))


TODOS = con_nueva_york(en_pantalla())  # símbolos que se siguen ahora; se reemplaza entera, no se modifica

# Cboe usa el símbolo de la bolsa principal más una letra: ASML.AS es ASMLA.XD y SHEL.L es SHELL.XC.
# Copenhague, Estocolmo y Helsinki no están: Yahoo ya las da en tiempo real.
CBOE = {"AS": "A.XD", "PA": "P.XD", "BR": "B.XD", "LS": "U.XD", "DE": "D.XD", "MC": "E.XD", "MI": "M.XD",
        "VI": "V.XD", "L": "L.XC", "SW": "Z.XC"}


def en_cboe(simbolos):
    """{símbolo en Cboe: símbolo en la bolsa principal}"""
    r = {}
    for s in simbolos:
        base, _, bolsa = s.rpartition(".")
        if bolsa in CBOE:
            r[base.replace("-", "").replace(".", "") + CBOE[bolsa]] = s
    return r


def a_transmitir(simbolos):
    return [s for s in simbolos if not es_arg(s) and s != MERVAL and not propios.es(s)] + list(en_cboe(simbolos))


def es_arg(s):
    return s.endswith(".BA")


cond = threading.Condition()
version = 0
filas = {s: {"s": s} for s in TODOS}   # precio, pct, t (hora de la operación), estado, moneda, ext...
ver_fila = dict.fromkeys(TODOS, 0)
dolares, ver_dolares = [], 0
fuentes = {f: {"ok": 0, "error": ""} for f in ("stream", "yahoo", "data912", "dolar", "tencent", "naver", "byma")}


def actualizar(simbolo, **campos):
    """Guarda los campos que cambiaron y avisa a las páginas abiertas."""
    global version
    with cond:
        fila = filas[simbolo]
        if all(fila.get(k) == v for k, v in campos.items()):
            return
        fila.update(campos)
        version += 1
        ver_fila[simbolo] = version
        if "ext" in campos or "estado" in campos:
            for h in HIJAS.get(simbolo, ()):
                desde_nueva_york(h, simbolo)
        cond.notify_all()


def desde_nueva_york(s, madre):
    """Le pone a una acción de otra bolsa el precio fuera de hora de la de Nueva York, con el cierre de allá."""
    f = filas.get(madre) or {}
    ny = {**f["ext"], "s": madre, "cierre": f.get("p"), "del": f.get("t")} if f.get("ext") else None
    if not ny and f.get("p") and f.get("estado") != "REGULAR" and madre in extendidas:
        ny = {"s": madre, "nada": True}  # cerró y todavía nadie operó: la pantalla lo dice, para que no parezca que falta
    if s in filas and filas[s].get("ny") != ny:
        filas[s]["ny"] = ny
        ver_fila[s] = version


def marcar(fuente, error=""):
    if error:
        fuentes[fuente]["error"] = str(error)[:160]
    else:
        fuentes[fuente] = {"ok": time.time(), "error": ""}


def repetir(fuente, cada, tarea):
    while True:
        # una fuente caída no debe frenar a las demás; una tarea puede indicar cuánto esperar
        time.sleep(una_vez(fuente, tarea) or cada)


# ---------- fuentes ----------

abierta = {}  # última vez que Yahoo informó que la bolsa de esa empresa estaba abierta
base = {}     # lo último de la bolsa principal: precio, cierre anterior, hora y huso


def hace_abierta(s):
    return time.time() - abierta.get(s, 0)


def precio_rapido(s, precio, t, via, pct=None):
    """Precio de una fuente con menos atraso que Yahoo. Vale con la bolsa abierta y 10 minutos más,
    para tomar el cierre; después hay fuentes que pasan a informar el horario extendido."""
    b = base.get(s)
    if not b or not precio or hace_abierta(s) > 600 or t < filas[s].get("t", 0):
        return
    if abs(precio / b["p"] - 1) > 0.2:
        return  # muy lejos de la bolsa principal: puede ser un error o no ser la misma acción
    if pct is None:
        dia = lambda x: (x + b["huso"]) // 86400
        # recién abierta, la bolsa principal todavía informa el día anterior: ese precio es el cierre
        cierre = b["cierre"] if dia(b["t"]) == dia(t) else b["p"]
        pct = (precio / cierre - 1) * 100 if cierre else None
    actualizar(s, p=precio * escala.get(s, 1), pct=pct, t=t, via=via, ext=None)


# Solo lo que cotiza en Nueva York tiene precio fuera de hora en Yahoo; lo dice en cada cotización
extendidas = set()
en_nextrade = set()  # las coreanas que operan en Nextrade, la otra bolsa de allá, antes y después de la rueda
NUEVA_YORK = ZoneInfo("America/New_York")


def fuera_de_hora(s, opciones):
    """El último precio con la bolsa cerrada, contra el cierre. `opciones`: [(hora, precio, momento si no es Nueva York)].
    Lo anterior al cierre no cuenta: al cerrar, Yahoo todavía informa lo de antes de abrir."""
    b, viejo = base.get(s), filas[s].get("ext")
    if not b or not b["p"]:
        return viejo
    k = escala.get(s, 1)
    if viejo:
        opciones = opciones + [(viejo["t"], viejo["p"] / k, viejo["cuando"])]
    t, p, *cuando = max((o for o in opciones if o[0] and o[1] and o[0] > b["t"]), key=lambda o: o[0], default=(0, 0))
    if not t:
        return None
    return {"p": p * k, "pct": (p / b["p"] - 1) * 100, "t": t, "cuando": cuando[0] if cuando else momento(t)}


def momento(t):
    """pre, post o noche, según la hora de Nueva York"""
    d = datetime.fromtimestamp(t, NUEVA_YORK)
    h = d.hour + d.minute / 60
    return "pre" if 4 <= h < 9.5 else "post" if 9.5 <= h < 20 else "noche"


def leer_yahoo():
    cboe = en_cboe(TODOS)
    pedir, resultado = [s for s in [*TODOS, *cboe] if s != MERVAL and not propios.es(s)], []
    for i in range(0, len(pedir), 200):
        r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote",
                                  params={"symbols": ",".join(pedir[i:i + 200]), "overnightPrice": "true"})
        resultado += r["quoteResponse"]["result"]
    if not resultado:
        raise RuntimeError("Yahoo no devolvió cotizaciones")
    for q in resultado:
        s = q.get("symbol")
        if s not in filas or q.get("regularMarketPrice") is None:
            continue
        moneda = q.get("currency", "")
        k = escala[s] = 0.01 if moneda in fichas.ENTERA else 1
        precio = q["regularMarketPrice"] * k
        campos = {"estado": q.get("marketState", ""), "moneda": fichas.ENTERA.get(moneda, moneda),
                  "zona": q.get("exchangeTimezoneName")}
        t = q.get("regularMarketTime") or 0
        if es_arg(s):
            campos["t"] = t
        if es_arg(s) and (campos["estado"] == "PRE" or time.time() - t < 1800 and datetime.now(merval.ARGENTINA).hour < 18):
            campos["estado"] = "REGULAR"  # Yahoo cree que BYMA opera de 11 a 17, pero desde el 2/11/2026 va de 10:30 a 18
        if campos["estado"] == "REGULAR":
            abierta[s] = time.time()
        base[s] = {"p": q["regularMarketPrice"], "cierre": q.get("regularMarketPreviousClose"), "t": t,
                   "huso": (q.get("gmtOffSetMilliseconds") or 0) // 1000, "moneda": moneda}
        # media hora después del cierre Yahoo ya tiene el precio oficial, aunque su hora sea anterior
        oficial = filas[s].get("via") in ("cboe", "tencent", "naver") and hace_abierta(s) > 1800
        if es_arg(s):
            # data912 manda; Yahoo solo entra si no la tiene o si lleva más de 3 minutos sin responder
            if s not in en_data912 or time.time() - fuentes["data912"]["ok"] > 180:
                campos |= {"p": precio, "pct": q.get("regularMarketChangePercent"),
                           "t": t, "via": "yahoo"}
        elif oficial or t >= filas[s].get("t", 0):  # no pisar un precio más nuevo de otra fuente
            campos |= {"p": precio, "pct": q.get("regularMarketChangePercent"), "t": t, "via": "yahoo"}
        (extendidas.add if q.get("hasPrePostMarketData") and not es_arg(s) else extendidas.discard)(s)
        campos["ext"] = None if campos["estado"] == "REGULAR" or s not in extendidas | en_nextrade else fuera_de_hora(
            s, [(q.get(m + "MarketTime"), q.get(m + "MarketPrice")) for m in ("pre", "post", "overnight")])
        actualizar(s, **campos)
    for q in resultado:  # después de la bolsa principal, que es la referencia
        s = cboe.get(q.get("symbol"))
        if s in base and q.get("currency") == base[s]["moneda"]:
            precio_rapido(s, q.get("regularMarketPrice"), q.get("regularMarketTime") or 0, "cboe")


CHINA = {".SS": "sh", ".SZ": "sz", ".HK": "r_hk"}  # sin la «r_», Hong Kong llega con 15 minutos de atraso
HSI, KOSPI = "^HSI", "^KS11"
DE_TENCENT, DE_NAVER = (*CHINA, HSI), (".KS", ".KQ", KOSPI)
sesion = {"tencent": requests.Session(), "naver": requests.Session()}
for _s in sesion.values():
    _s.headers["User-Agent"] = "hud-mercado/1.0"


def abiertas(finales):
    return [s for s in TODOS if s.endswith(finales) and hace_abierta(s) < 600]


def leer_tencent():
    pedir = {"r_hkHSI" if s == HSI else CHINA[s[-3:]] + (s[:-3].zfill(5) if s.endswith(".HK") else s[:-3]): s
             for s in abiertas(DE_TENCENT)}
    if not pedir:
        return None  # todo cerrado: no hace falta consultar
    r = sesion["tencent"].get("https://qt.gtimg.cn/q=" + ",".join(pedir), timeout=10)
    r.raise_for_status()
    llegaron = 0
    for linea in r.content.decode("gbk", "replace").split(";"):
        clave, _, valor = linea.strip().partition("=")
        s, c = pedir.get(clave.removeprefix("v_")), valor.split("~")
        if not s or len(c) < 33:
            continue
        try:
            hora = "".join(x for x in c[30] if x.isdigit())  # hora de China, UTC+8
            t = calendar.timegm(time.strptime(hora, "%Y%m%d%H%M%S")) - 8 * 3600
            precio_rapido(s, float(c[3]), t, "tencent", float(c[32]))
            llegaron += 1
        except ValueError:
            continue  # una acción con datos rotos no frena a las demás
    if not llegaron:
        raise RuntimeError("Tencent no devolvió cotizaciones")


COREA = ZoneInfo("Asia/Seoul")
nextrade = {"cuando": 0, "vistas": set()}


def leer_nextrade():
    """Con Corea cerrada, lo que se opera en Nextrade: de 8:00 a 8:50 y de 15:30 a 20:00 de allá."""
    coreanas = {s.split(".")[0]: s for s in TODOS if s.endswith((".KS", ".KQ")) and s in base and filas[s].get("estado") != "REGULAR"}
    ahora = datetime.now(COREA)
    opera = ahora.weekday() < 5 and ("08:00" <= f"{ahora:%H:%M}" < "09:00" or "15:30" <= f"{ahora:%H:%M}" < "20:10")
    if not coreanas or set(coreanas) <= nextrade["vistas"] and time.time() - nextrade["cuando"] < (60 if opera else 1800):
        return
    nextrade.update(cuando=time.time(), vistas=set(coreanas))
    r = sesion["naver"].get("https://polling.finance.naver.com/api/realtime/domestic/stock/" + ",".join(coreanas), timeout=10)
    r.raise_for_status()
    for x in r.json().get("datas") or []:
        s, o = coreanas.get(x["itemCode"]), x.get("overMarketPriceInfo") or {}
        cuando = {"PRE_MARKET": "pre", "AFTER_MARKET": "post"}.get(o.get("tradingSessionType"))
        if s and cuando and o.get("overPrice") and o.get("localTradedAt"):
            en_nextrade.add(s)
            t = int(datetime.fromisoformat(o["localTradedAt"]).timestamp())
            actualizar(s, ext=fuera_de_hora(s, [(t, float(o["overPrice"].replace(",", "")), cuando)]))


def leer_naver():
    leer_nextrade()
    pedir = {"KOSPI" if s == KOSPI else s.split(".")[0]: s for s in abiertas(DE_NAVER)}
    if not pedir:
        return None
    espera = 5
    for tipo, codigos in (("stock", [c for c in pedir if c != "KOSPI"]), ("index", [c for c in pedir if c == "KOSPI"])):
        if not codigos:
            continue
        r = sesion["naver"].get(f"https://polling.finance.naver.com/api/realtime/domestic/{tipo}/" + ",".join(codigos), timeout=10)
        r.raise_for_status()
        d = r.json()
        if not d.get("datas"):
            raise RuntimeError("Naver no devolvió cotizaciones")
        for x in d["datas"]:
            s = pedir.get(x["itemCode"])
            if s:
                t = datetime.fromisoformat(x["localTradedAt"]).timestamp()
                precio_rapido(s, float(x["closePrice"].replace(",", "")), int(t), "naver", float(x["fluctuationsRatio"]))
        espera = max(espera, (d.get("pollingInterval") or 5000) / 1000)
    return min(70, espera)


en_data912 = set()  # símbolos que data912 informa
escala = {}         # 0,01 en las que cotizan en centavos (Londres: peniques)


def leer_propios():
    """Los bonos y los fondos argentinos del portafolio y de la watch list."""
    if mios := [s for s in TODOS if propios.es(s)]:
        for s, campos in propios.precios(mios).items():
            actualizar(s, **campos)


def cuidar_propios():
    while True:
        try:
            leer_propios()
        except Exception as e:
            print("Bonos y fondos propios:", repr(e)[:160], flush=True)
        time.sleep(45)


def leer_data912():
    global en_data912
    argentinas = [s for s in TODOS if es_arg(s)]
    if not argentinas:
        return None
    datos, espera = {}, None
    for lista, tiene in (("arg_stocks", "GGAL"), ("arg_cedears", "AAPL")):
        if lista == "arg_cedears" and all(s in datos for s in argentinas):
            break  # los CEDEAR se piden solo si hay alguno en pantalla
        r = requests.get("https://data912.com/live/" + lista, timeout=15)
        r.raise_for_status()
        d = {x["symbol"] + ".BA": x for x in r.json()}
        if tiene + ".BA" not in d:
            raise RuntimeError(f"data912 devolvió {lista} incompleto")
        datos = d | datos
        if espera is None:  # renueva cada 30 s: volver a pedir apenas salga la próxima
            espera = min(31, max(2, 30.5 - int(r.headers.get("Age") or 0)))
    en_data912 = {s for s, x in datos.items() if x.get("c")}
    for s in argentinas:
        x = datos.get(s)
        if x and x.get("c"):
            actualizar(s, p=x["c"], pct=x.get("pct_change"), via="data912", moneda="ARS")
    return espera


merval_oficial = merval.leer(merval.CIERRE)  # lo último que publicó BYMA; el estimado no entra acá


def leer_byma():
    global merval_oficial
    if MERVAL not in TODOS:
        return None
    ahora = datetime.now(merval.ARGENTINA)
    en_hora = bonos.habil(ahora.date()) and "11:00" <= f"{ahora:%H:%M}" < "17:20"
    debida, falla, nuevo = merval.rueda_debida(ahora), None, None
    try:
        x = merval.tabla()
        if x:  # fuera de rueda BYMA a veces no manda la fecha: ahí decide el calendario de feriados
            nuevo = {"p": x["price"], "pct": x["variation"] * 100, "dia": x.get("date") or debida} | ({"t": int(time.time()) - 1200} if en_hora else {})
    except (requests.RequestException, ValueError) as e:
        falla = e
    if not nuevo:
        try:
            nuevo, falla = merval.cierre(), None
        except (requests.RequestException, ValueError, RuntimeError) as e:
            falla = falla or e
        if merval_oficial and (not nuevo or nuevo["dia"] <= merval_oficial["dia"]):
            nuevo = merval_oficial  # lo que ya se había leído es igual de nuevo o más
    if nuevo:
        if nuevo is not merval_oficial:
            nuevo.setdefault("t", int(datetime.fromisoformat(nuevo["dia"] + "T17:00:00-03:00").timestamp()))
            merval_oficial = nuevo
            merval.guardar(merval.CIERRE, nuevo)
        viejo = nuevo["dia"] < debida
        if viejo and not merval.pesos:
            merval.renovar_pesos()  # la primera vez hay que esperarlos; después se renuevan sin demorar el precio
        ver = viejo and merval.estimar(nuevo, ahora, debida) or nuevo | {"est": None}
        actualizar(MERVAL, **ver, moneda="ARS", via="byma", viejo=viejo,
                   estado="REGULAR" if en_hora and ver["dia"] == ahora.date().isoformat() else "CLOSED")
    if not falla:
        merval.renovar_pesos()
    if falla:
        raise falla
    return 120 if en_hora else 600


def leer_dolares():
    global dolares, ver_dolares, version
    r = requests.get("https://dolarapi.com/v1/dolares", timeout=15)
    r.raise_for_status()
    nuevos = [{"casa": d["casa"], "compra": d["compra"], "venta": d["venta"], "t": d["fechaActualizacion"]}
              for d in r.json() if d.get("venta")]
    if not nuevos:
        raise RuntimeError("dolarapi no devolvió datos")
    if nuevos != dolares:
        with cond:
            dolares = nuevos
            version += 1
            ver_dolares = version
            cond.notify_all()


def al_llegar(m):
    marcar("stream")
    s, precio = m.get("id"), m.get("price")
    principal = en_cboe(TODOS).get(s)
    if principal and precio and m.get("market_hours", 0) == 1:
        precio_rapido(principal, precio, int(m.get("time", 0)) // 1000, "cboe")
    if s not in filas or es_arg(s) or not precio:
        return
    if s not in escala and s.endswith((".L", ".IL", ".TA", ".JO", "=F")):
        return  # todavía no se sabe si viene en centavos
    precio *= escala.get(s, 1)
    t = int(m.get("time", 0)) // 1000
    pct = m.get("change_percent", 0.0)
    if m.get("market_hours", 0) == 1:
        if t >= filas[s].get("t", 0):
            actualizar(s, p=precio, pct=pct, t=t, ext=None, via="yahoo")
    elif filas[s].get("estado") != "REGULAR" and s in extendidas:  # va aparte del cierre
        actualizar(s, ext=fuera_de_hora(s, [(t, m["price"])]))


ws_actual = None


def transmitir():
    global ws_actual
    while True:
        try:
            ws_actual = yf.WebSocket(verbose=False)
            marcar("stream")
            ws_actual.subscribe(a_transmitir(TODOS) + [LATIDO])
            ws_actual.listen(al_llegar)  # vuelve cuando se corta
            marcar("stream", "conexión cortada")
        except Exception as e:
            marcar("stream", repr(e))
        time.sleep(4)


def vigilar_stream():
    """Si no llega nada en 90 s, cierra la conexión para que transmitir() la reabra."""
    while True:
        time.sleep(15)
        if ws_actual and time.time() - fuentes["stream"]["ok"] > 90:
            try:
                ws_actual.close()
            except Exception:
                pass


def cambiar_seguidos():
    """Ajusta lo que se sigue a las columnas y fichas actuales. Devuelve los símbolos nuevos."""
    global TODOS, version
    with cond:
        antes = set(TODOS)
        ahora = con_nueva_york(list(dict.fromkeys(en_pantalla() + extras)))
        nuevos = [s for s in ahora if s not in antes]
        version += 1
        for s in nuevos:
            filas.setdefault(s, {"s": s})
            ver_fila[s] = version  # para que las páginas abiertas reciban su último precio
        for m, hijas in HIJAS.items():
            for s in hijas:
                desde_nueva_york(s, m)
        TODOS = ahora
        cond.notify_all()
    antes, ahora = set(a_transmitir(antes)), set(a_transmitir(ahora))
    sobran, faltan = list(antes - ahora), list(ahora - antes)
    if ws_actual:
        try:
            if sobran:
                ws_actual.unsubscribe(sobran)
            if faltan:
                ws_actual.subscribe(faltan)
        except Exception:
            pass  # si está reconectando, transmitir() ya usa la lista nueva
    return nuevos


def seguir(s, info):
    """Suma a los precios en vivo una empresa que no está en la pantalla principal."""
    if s in TODOS:
        return
    with cond:
        extras.append(s)
        del extras[:-EXTRAS]
    cambiar_seguidos()
    if filas[s].get("p") is None:
        actualizar(s, p=info["regularMarketPrice"], pct=info["regularMarketChangePercent"],
                   moneda=info["currency"] or "", estado=info["marketState"] or "")


def buscar_yahoo(q, pais):
    """Para el portafolio y la watch list, donde van también índices, y futuros de derivados.py."""
    salida = []
    for x in fichas.buscar(q, tipos=("EQUITY", "ETF", "CRYPTOCURRENCY") + (("INDEX",) if pais == "watch" else ())):
        salida.append({**x, "local": True})
        if x["s"] in fichas.cedears():
            salida.append({"s": x["s"] + ".BA", "nombre": x["nombre"] + " (CEDEAR)", "bolsa": "Buenos Aires", "local": True})
    if pais == "watch":
        salida = derivados.buscar(q) + salida
    return list({x["s"]: x for x in reversed(salida)}.values())[::-1]


def buscar(q, pais=None):
    """`pais` puede ser también "ix" (índices) o "cartera" (acciones, fondos y criptos), "tenencias" (lo mismo más
    los bonos y fondos argentinos: todo lo que se puede cargar en el portafolio) o "watch"."""
    if pais == "ix":
        return [{**x, "local": True} for x in fichas.buscar(q, tipos=("INDEX",)) if x["s"] != MERVAL]
    if pais in ("tenencias", "watch"):  # si Yahoo falla, lo argentino se encuentra igual
        fuertes, otros = propios.buscar(q)
        try:
            resto = buscar_yahoo(q, pais)
        except Exception:
            if not fuertes + otros:
                raise
            resto = []
        return fuertes + resto[:max(2, 9 - len(fuertes) - len(otros))] + otros
    if pais == "cartera":
        return buscar_yahoo(q, pais)
    datos = fichas.buscar(q, PAISES.get(pais, {}).get("bolsas"))
    if pais != "ar":
        return datos
    # Yahoo no ofrece los CEDEAR al buscar: se arman con la lista de data912
    cedears = fichas.cedears()
    ya = {x["s"] for x in datos}
    de_aca = [{"s": x["s"] + ".BA", "nombre": x["nombre"] + " (CEDEAR)", "bolsa": "Buenos Aires", "local": True}
               for x in datos if x["s"] in cedears and x["s"] + ".BA" not in ya]
    return sorted(datos + de_aca, key=lambda x: not x["local"])[:8]


def con_empresas(d):
    """A los bonos argentinos les suma los de empresas. Si fallan, los demás se muestran igual."""
    if d["id"] == "ar":
        try:
            d = {**d, "grupos": d["grupos"] + [empresas.grupo()]}
        except Exception as e:
            print("Bonos de empresas:", repr(e)[:160], flush=True)
    return d


candado_columnas = threading.RLock()


def guardar_mias(nuevas):
    global mias
    temporal = MIAS.with_suffix(".tmp")
    temporal.write_text(json.dumps(nuevas, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(MIAS)
    mias = nuevas


def personalizar(d):
    """Cambia los países de las columnas o las empresas de un país, y lo guarda."""
    global ver_columnas
    with candado_columnas:
        nuevas = {**mias, "empresas": dict(mias["empresas"])}
        if "indices" in d:
            nuevas["indices"] = None if d["indices"] is None else revisar_empresas(d["indices"], POR_INDICES)
        if "columnas" in d:
            nuevas["columnas"] = revisar_columnas(d["columnas"])
        if "pais" in d:
            if d["pais"] not in PAISES:
                raise ValueError("Ese país no está en la lista")
            if d.get("empresas") is None:  # volver a la lista original
                nuevas["empresas"].pop(d["pais"], None)
            else:
                nuevas["empresas"][d["pais"]] = revisar_empresas(d["empresas"])
        guardar_mias(nuevas)
        nuevos = cambiar_seguidos()
        ver_columnas = version
    pedir_ya(nuevos)


# ---------- lo que se comparte con la cuenta de Google: ver nube.py ----------

def partes_mias():
    """Lo que la persona cambió de la pantalla de Mercados, de a una cosa por clave."""
    d = {"columnas": mias["columnas"]} if mias["columnas"] != COLUMNAS_ORIGINALES else {}
    if mias["indices"] is not None:
        d["indices"] = mias["indices"]
    return dict(sorted({**d, **{"empresas/" + p: l for p, l in mias["empresas"].items()}}.items()))


def poner_partes(d):
    guardar_mias({"columnas": d.get("columnas", COLUMNAS_ORIGINALES), "indices": d.get("indices"), "empresas": {k[9:]: l for k, l in d.items() if k.startswith("empresas/")}})


def parte_buena(k, v):
    if k == "columnas":
        return revisar_columnas(v) == v
    return (k == "indices" or k.startswith("empresas/") and k[9:] in PAISES) and revisar_empresas(v, POR_INDICES if k == "indices" else POR_COLUMNA) == v


def llego_de_otro():
    global ver_columnas
    nuevos = cambiar_seguidos()
    ver_columnas = version
    pedir_ya(nuevos)
    threading.Thread(target=agenda.completar_ya, daemon=True).start()


nube.PARTES["columnas"] = (partes_mias, poner_partes, parte_buena)
nube.CANDADOS.append(candado_columnas)
nube.al_llegar = llego_de_otro
nube.VUELTA = URL + "/google"


def pedir_ya(nuevos):
    if any(map(propios.es, nuevos)):
        threading.Thread(target=leer_propios, daemon=True).start()
        nuevos = [s for s in nuevos if not propios.es(s)]
    for fuente, tarea, hace_falta in (("yahoo", leer_yahoo, nuevos), ("data912", leer_data912, any(map(es_arg, nuevos))),
                                      ("byma", leer_byma, MERVAL in nuevos)):
        if hace_falta:  # primer precio enseguida, sin esperar la próxima vuelta
            threading.Thread(target=una_vez, args=(fuente, tarea), daemon=True).start()


def cambiar_cartera(d):
    antes = set(cartera.simbolos())
    c = cartera.cambiar(d)
    # lo que entra al portafolio entra a la watch list; al editar, solo si cambió de instrumento
    nueva = "quitar" not in d and ("agregar" in d or c["s"] not in antes) and seguidas.sumar(c["s"], c["nombre"])
    pedir_ya(cambiar_seguidos())
    if nueva:
        threading.Thread(target=agenda.completar_ya, daemon=True).start()
    return {"compra": c, "sumada": nueva, "watch": seguidas.ver(), **ver_cartera()}


def cambiar_watch(d):
    seguidas.cambiar(d)
    pedir_ya(cambiar_seguidos())
    agenda.completar_ya()
    return seguidas.ver()


def cambiar_alertas(d):
    alertas.cambiar(d, lambda s: (lambda f: (f.get("p"), f.get("moneda")))(filas.get(s) or {}))
    pedir_ya(cambiar_seguidos())
    return alertas.ver()


def ver_cartera():
    d = cartera.ver()
    d["dolar"] = {}
    for s in cartera.simbolos():
        m = filas.get(s, {}).get("moneda")
        if m and m not in ("ARS", "USD") and m not in d["dolar"]:
            try:
                d["dolar"][m] = fichas.cambio(m, "USD")
            except Exception:
                pass  # sin ese cambio no se suma al total en dólares, y la página lo avisa
    return d


def cuidar_divisiones():
    while True:
        try:
            cartera.revisar_divisiones()
        except Exception as e:
            print(f"No pude revisar las divisiones de acciones: {e!r}")
        alertas.revisar_divisiones()
        time.sleep(6 * 3600)


def cuidar_alertas():
    while True:
        try:
            alertas.mirar(filas)
        except Exception as e:
            print(f"No pude mirar los avisos de precio: {e!r}", flush=True)
        time.sleep(2)


def una_vez(fuente, tarea):
    try:
        espera = tarea()
        marcar(fuente)
        return espera
    except Exception as e:
        marcar(fuente, repr(e))
        return None


def columnas():
    return {"columnas": [{"pais": p, "empresas": empresas_de(p), "cambiada": p in mias["empresas"]} for p in mias["columnas"]],
            "paises": PAISES, "tope": POR_COLUMNA,
            "indices": {"mios": indices(), "todos": INDICES["todos"], "mostrar": INDICES["mostrar"], "tope": POR_INDICES,
                        "cambiada": mias["indices"] is not None}}


# ---------- ventanas y celular ----------

ventanas = {"abiertas": 0, "se_fue": 0, "ultima": time.time()}
candado_ventanas = threading.Lock()


# con qué versión del programa arrancó: las páginas se leen del disco en cada pedido, el programa no
PROGRAMA = str(max(p.stat().st_mtime_ns for f in ("*.py", "*.pyw", "*.json") for p in AQUI.glob(f) if not p.name.startswith(("mi_", "mis_"))))


def version_pagina():
    return str(max(p.stat().st_mtime_ns for p in (AQUI / n for n, _ in ARCHIVOS.values())))


def ventana_cerrada(_):
    ventanas["se_fue"] = time.time()


def cambiar_celular(d):
    que = d.get("que")
    if que == "apagar":
        threading.Timer(.5, apagar).start()  # medio segundo, para que llegue la respuesta
        return None
    if que == "desvincular":
        celular.desvincular(d["id"])
    elif que in ("activar", "desactivar", "codigo"):
        {"activar": celular.activar, "desactivar": celular.desactivar, "codigo": celular.nuevo_codigo}[que]()
    else:
        raise ValueError("Pedido no válido")
    return celular.ver()


def apagar():
    print("Noobinal apagado.", flush=True)
    os._exit(0)


def cuidar_ventanas():
    """En la app, sin la ventana negra, el programa se apaga solo cuando no queda ninguna ventana de Noobinal, salvo que lo use el celular.
    Espera unos segundos porque volver a cargar la página también la cierra. Si Edge se cerró de golpe y no avisó, a los diez minutos."""
    while True:
        time.sleep(1)
        ahora = time.time()
        if ventanas["abiertas"] > 0:
            if ahora - ventanas["se_fue"] > 8:
                ventanas["se_fue"] = 0  # se cerró una, pero queda otra
        elif not celular.activo() and (ventanas["se_fue"] and ahora - ventanas["se_fue"] > 8 or ahora - ventanas["ultima"] > 600):
            apagar()


# ---------- servidor web ----------

ARCHIVOS = {"/": ("index.html", "text/html"), "/base.css": ("base.css", "text/css"), "/ficha.js": ("ficha.js", "text/javascript"),
            "/ficha.css": ("ficha.css", "text/css"), "/mover.js": ("mover.js", "text/javascript"), "/columnas.js": ("columnas.js", "text/javascript"),
            "/columnas.css": ("columnas.css", "text/css"), "/portafolio.js": ("portafolio.js", "text/javascript"),
            "/portafolio.css": ("portafolio.css", "text/css"), "/analisis.js": ("analisis.js", "text/javascript"), "/analisis.css": ("analisis.css", "text/css"),
            "/bonos.js": ("bonos.js", "text/javascript"), "/bonos.css": ("bonos.css", "text/css"), "/economia.js": ("economia.js", "text/javascript"), "/economia.css": ("economia.css", "text/css"),
            "/dividendos.js": ("dividendos.js", "text/javascript"), "/dividendos.css": ("dividendos.css", "text/css"), "/invertido.js": ("invertido.js", "text/javascript"),
            "/noticias.js": ("noticias.js", "text/javascript"), "/noticias.css": ("noticias.css", "text/css"),
            "/movidas.js": ("movidas.js", "text/javascript"), "/movidas.css": ("movidas.css", "text/css"), "/mapa.js": ("mapa.js", "text/javascript"), "/mapa.css": ("mapa.css", "text/css"), "/glosario.js": ("glosario.js", "text/javascript"), "/explicar.js": ("explicar.js", "text/javascript"), "/explicar.css": ("explicar.css", "text/css"), "/ratios.js": ("ratios.js", "text/javascript"), "/ratios.css": ("ratios.css", "text/css"), "/ratios.json": ("ratios.json", "application/json"),
            "/comparar.js": ("comparar.js", "text/javascript"), "/comparar.css": ("comparar.css", "text/css"), "/tasa.js": ("tasa.js", "text/javascript"), "/seguidas.js": ("seguidas.js", "text/javascript"), "/watch.js": ("watch.js", "text/javascript"), "/watch.css": ("watch.css", "text/css"), "/derivados.js": ("derivados.js", "text/javascript"), "/derivados.css": ("derivados.css", "text/css"), "/agenda.js": ("agenda.js", "text/javascript"), "/agenda.css": ("agenda.css", "text/css"),
            "/avisos.js": ("avisos.js", "text/javascript"), "/grafico.js": ("grafico.js", "text/javascript"), "/tendencia.js": ("tendencia.js", "text/javascript"), "/clima.js": ("clima.js", "text/javascript"), "/fuerza.js": ("fuerza.js", "text/javascript"), "/cortos.js": ("cortos.js", "text/javascript"), "/filtros.js": ("filtros.js", "text/javascript"), "/filtros.css": ("filtros.css", "text/css"), "/clima.css": ("clima.css", "text/css"), "/grandes.js": ("grandes.js", "text/javascript"),
            "/interior.js": ("interior.js", "text/javascript"), "/interior.css": ("interior.css", "text/css"), "/monedas.js": ("monedas.js", "text/javascript"), "/monedas.css": ("monedas.css", "text/css"), "/salidas.js": ("salidas.js", "text/javascript"), "/alertas.js": ("alertas.js", "text/javascript"), "/alertas.css": ("alertas.css", "text/css"), "/excel.js": ("excel.js", "text/javascript"), "/buscador.js": ("buscador.js", "text/javascript"), "/bono.js": ("bono.js", "text/javascript"), "/fci.js": ("fci.js", "text/javascript"), "/bono.css": ("bono.css", "text/css"),
            "/broker.js": ("broker.js", "text/javascript"), "/broker.css": ("broker.css", "text/css"), "/celular.js": ("celular.js", "text/javascript"), "/celular.css": ("celular.css", "text/css"), "/nube.js": ("nube.js", "text/javascript")}
# lo que un celular puede pedir antes de vincularse: nada de esto tiene datos
SUELTOS = {"/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"), "/sw.js": ("sw.js", "text/javascript"), "/apagado.html": ("apagado.html", "text/html"),
           **{f"/icono-{n}.png": (f"icono-{n}.png", "image/png") for n in ("48", "180", "192", "512", "mascara")}}
ARCHIVOS |= SUELTOS


class Pagina(BaseHTTPRequestHandler):
    es_celular = False
    es_app = False  # la app de Android, que tiene el programa adentro: android/app/src/main/python/telefono.py

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("X-Frame-Options", "DENY")  # que otro sitio no la muestre adentro para robarle un clic
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def host_propio(self):
        """Que el pedido sea a esta computadora por su nombre: evita que otro sitio se haga pasar por ella."""
        return self.headers.get("Host") in (f"127.0.0.1:{PUERTO}", f"localhost:{PUERTO}")

    def origen_propio(self):
        return urlsplit(self.headers.get("Origin", "")).netloc in (f"127.0.0.1:{PUERTO}", f"localhost:{PUERTO}")

    def sigue(self):
        """Si los precios en vivo se le pueden seguir mandando a esta página."""
        return True

    def do_GET(self):
        if not self.host_propio():
            self.send_error(403)
            return
        url = urlsplit(self.path)
        pedido = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path in ARCHIVOS:
            nombre, tipo = ARCHIVOS[url.path]
            cuerpo = (AQUI / nombre).read_bytes()
            if url.path == "/":
                if self.es_celular:
                    cuerpo = cuerpo.replace(b"<html ", b"<html data-celular data-app " if self.es_app else b"<html data-celular ", 1)
                else:
                    ventanas["se_fue"] = 0  # se abrió o se volvió a cargar una ventana
            self.responder(200, tipo, cuerpo)
        elif url.path == "/eventos":
            self.eventos()
        elif url.path == "/google" and not self.es_celular:
            self.volver_de_google(pedido)
        elif url.path.startswith("/api/"):
            self.api(url.path[5:], pedido)
        else:
            self.send_error(404)

    def do_POST(self):
        # solo la propia página puede cambiar la configuración, no otro sitio abierto en el navegador
        if (not self.host_propio() or not self.origen_propio()
                or self.headers.get_content_type() != "application/json"):
            self.send_error(403)
            return
        codigo, datos = 200, {"ok": True}
        if self.path.startswith("/api/broker/"):
            self.operar()
            return
        try:
            largo = int(self.headers.get("Content-Length", 0))
            hacer = {"/api/columnas": personalizar, "/api/portafolio": cambiar_cartera, "/api/watch": cambiar_watch, "/api/alertas": cambiar_alertas,
                     **({} if self.es_celular else {"/api/celular": cambiar_celular, "/api/cerrar": ventana_cerrada}),
                     **({} if self.es_celular and not self.es_app else {"/api/correo": sec.guardar_correo, "/api/google": nube.cambiar})}.get(self.path)
            if not hacer or not 0 < largo < 20000:
                raise ValueError("Pedido no válido")
            datos = hacer(json.loads(self.rfile.read(largo))) or datos
            if self.path in ("/api/columnas", "/api/portafolio", "/api/watch", "/api/alertas"):
                nube.cambio()
        except requests.RequestException as e:
            codigo, datos = 502, {"error": "No se pudieron consultar los precios. Probá de nuevo"}
        except (ValueError, TypeError, KeyError, AttributeError, LookupError) as e:
            codigo, datos = 400, {"error": str(e.args[0] if e.args else e)}
        except OSError as e:
            codigo, datos = 500, {"error": f"No se pudo guardar: {e}"}
        self.responder(codigo, "application/json", json.dumps(datos, ensure_ascii=False).encode())

    def volver_de_google(self, pedido):
        """Acá vuelve el navegador después de elegir la cuenta."""
        bien, texto = nube.volver(pedido)
        self.responder(200 if bien else 400, "text/html", (AQUI / "google.html").read_text(encoding="utf-8").replace("{titulo}", "Listo" if bien else "No se conectó").replace("{texto}", html.escape(texto)).encode())

    def operar(self):
        try:
            largo = int(self.headers.get("Content-Length", 0))
            if not 0 < largo < 5000:
                raise ValueError
            codigo, datos = 200, broker.atender(self.path[12:], json.loads(self.rfile.read(largo)), self.headers.get("X-Sesion"))
        except broker.Problema as e:
            codigo, datos = e.codigo, {"error": str(e)}
        except (ValueError, OSError):  # sin detalle: podría contener datos de la cuenta
            codigo, datos = 400, {"error": "Pedido no válido"}
        self.responder(codigo, "application/json", json.dumps(datos, ensure_ascii=False).encode())

    def responder(self, codigo, tipo, cuerpo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(cuerpo)
        except OSError:
            pass  # se cerró la página antes de recibirlo

    def api(self, que, pedido):
        s = pedido.get("s", "").upper()
        codigo, datos = 200, None
        try:
            if que == "buscar":
                q = pedido.get("q", "").strip()[:60]
                datos = buscar(q, pedido.get("pais")) if q else []
            elif que == "todo":
                q = pedido.get("q", "").strip()[:60]
                tipo = pedido.get("tipo") if pedido.get("tipo") in ("acciones", "etf", "bonos", "commodities") else None
                datos = buscador.buscar(q, tipo) if q else buscador.lista(tipo) if tipo else {"grupos": [], "falta": False, "falla": False}
            elif que == "bono":
                try:
                    datos = empresas.historia(s, pedido["r"]) if pedido.get("r") in empresas.RANGOS and fichas.SIMBOLO.match(s) else empresas.ver(s)
                except (RuntimeError, requests.RequestException) as e:
                    print("Bono:", s, repr(e)[:120], flush=True)
                    codigo, datos = 502, {"error": "Los precios de los bonos no responden en este momento"}
            elif que == "fci":
                try:
                    datos = fci.ver(pedido.get("id", ""))
                except RuntimeError as e:
                    codigo, datos = 502, {"error": str(e)}
            elif que == "portafolio":
                datos = ver_cartera()
            elif que == "analisis":
                datos = analisis.ver()
            elif que == "dividendos" and not s:
                datos = dividendos.mios()
            elif que == "economia":
                datos = economia.pais(pedido["p"]) if pedido.get("p") else economia.ver()
            elif que == "agenda":
                datos = agenda.ver()
            elif que == "movidas":
                datos = movidas.pedido(pedido.get("pais", ""), pedido.get("por") == "volumen")
            elif que == "mapa":
                datos = mapa.ver(pedido.get("pais", ""), bool(pedido.get("plazos")))
            elif que == "tasa":
                datos = tasa.ver()
            elif que == "clima":
                datos = clima.ver()
            elif que == "fuerza":
                datos = fuerza.ver(pedido.get("de", ""))
            elif que == "cortos":
                datos = cortos.ver()
            elif que == "filtros":
                datos = filtros.ver()
            elif que == "directivos":
                datos = directivos.ver()
            elif que == "fondos":
                datos = fondos.ver(pedido.get("id", ""))
            elif que == "avisos":
                datos = avisos.ver()
            elif que == "programa" and not self.es_celular:
                datos = {"programa": PROGRAMA, "ventanas": ventanas["abiertas"]}
            elif que == "celular" and not self.es_celular:
                datos = celular.ver()
            elif que == "google" and (self.es_app or not self.es_celular):
                datos = nube.ver()
            elif que == "version":
                datos = versiones.ver()
            elif que == "watch":
                datos = watch.ver() if pedido.get("detalle") else seguidas.ver()
            elif que == "monedas":
                datos = monedas.ver()
            elif que == "salidas":
                datos = salidas.ver()
            elif que == "derivados":
                datos = derivados.futuros()
            elif que == "noticias":
                v = pedido.get("v", "")
                datos = noticias.pedido(int(v) if v.isdigit() else 0, pedido.get("de"))
            elif que == "bonos":
                try:
                    datos = con_empresas(bonos.pais(pedido["p"])) if pedido.get("p") else bonos.resumen()
                except RuntimeError as e:
                    print("Bonos:", e, flush=True)
                    codigo, datos = (503, {"error": "Buscando los bonos", "buscando": True}) if "todavía sin datos" in str(e) else (502, {"error": "Los bonos no responden en este momento"})
            elif que == "cierre" and propios.es(s):
                try:
                    datos = propios.cierre(s, date.fromisoformat(pedido.get("f", "")))
                except (RuntimeError, requests.RequestException) as e:
                    print("Cierre de", s, repr(e)[:120], flush=True)
                    codigo, datos = 502, {"error": "Los precios de esa fecha no responden en este momento. Poné vos el precio"}
            elif not fichas.SIMBOLO.match(s):
                codigo, datos = 400, {"error": "Símbolo no válido"}
            elif que == "curva":
                datos = derivados.curva(s)
            elif que == "opciones":
                datos = derivados.opciones(s, pedido.get("v", ""))
            elif que == "cierre":
                datos = cartera.cierre(s, date.fromisoformat(pedido.get("f", "")))
            elif que == "ficha":
                datos = {**fichas.ficha(s), "operable": None if self.es_celular else fichas.operable(s)}
                if nombre := derivados.nombre(s):
                    datos["info"] = {**datos["info"], "longName": nombre}
                datos["fondo"] = interior.es_fondo(s, datos["info"].get("quoteType"))
                seguir(s, datos["info"])
            elif que == "sec":
                datos = {"temas": sec.motivos(s, pedido["ids"].split(","))} if pedido.get("ids") else sec.ver(s)
            elif que == "cedear":
                datos = cedear.ver(s, next((d["venta"] for d in dolares if d["casa"] == "contadoconliqui"), None))
            elif que == "dividendos":
                datos = dividendos.ver(s)
            elif que == "invertido":
                datos = invertido.ver(s, date.fromisoformat(pedido.get("f", "")), float(pedido.get("n", "")), pedido.get("m") == "ARS")
            elif que == "interior":
                datos = interior.ver(s)
            elif que == "vale":
                datos = vale.ver(s)
            elif que == "tendencia":
                datos = tendencia.ver(s)
            elif que == "ratios":
                datos = ratios.ver(s)
            elif que == "marcha" and pedido.get("r") in ("1mo", "6mo", "1y", "5y"):
                datos = ratios.marcha(s, pedido["r"])
            elif que == "historia" and pedido.get("r") in fichas.RANGOS:
                datos = fichas.historia(s, pedido["r"])
            else:
                codigo, datos = 404, {"error": "No existe"}
        except LookupError as e:
            codigo, datos = 404, {"error": str(e)}
        except Exception as e:
            codigo, datos = 502, {"error": "Yahoo no respondió: " + repr(e)[:120]}
        self.responder(codigo, "application/json", json.dumps(datos, ensure_ascii=False).encode())

    def enviar(self, tipo, datos):
        self.wfile.write(f"event: {tipo}\ndata: {json.dumps(datos, ensure_ascii=False)}\n\n".encode())
        self.wfile.flush()

    def eventos(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not self.es_celular:
            with candado_ventanas:
                ventanas["abiertas"] += 1
        try:
            self.enviar("version", version_pagina())
            visto, ultimo_estado = 0, 0
            vistas = alertas_vistas = -1
            nube_vista = nube.version
            while self.sigue():
                with cond:
                    cond.wait_for(lambda: version > visto, timeout=2)
                    cambios = {"filas": [dict(filas[s]) for s in TODOS if ver_fila[s] > visto]}
                    if ver_dolares > visto:
                        cambios["dolares"] = dolares
                    visto = version
                    nuevas = columnas() if ver_columnas != vistas else None
                    vistas = ver_columnas
                if nuevas:
                    self.enviar("inicio", nuevas)
                if cambios["filas"] or "dolares" in cambios:
                    self.enviar("datos", cambios)
                if alertas.version != alertas_vistas:
                    alertas_vistas = alertas.version
                    self.enviar("alertas", alertas.ver())
                if nube.version != nube_vista:
                    nube_vista = nube.version
                    self.enviar("google", {})  # llegaron cambios de otro aparato
                if time.time() - ultimo_estado > 2:
                    ahora = time.time()
                    sin_uso = {f for f, b in (("tencent", DE_TENCENT), ("naver", DE_NAVER)) if not abiertas(b)}
                    if MERVAL not in TODOS:
                        sin_uso.add("byma")
                    self.enviar("fuentes", {f: {"hace": round(ahora - d["ok"]) if d["ok"] else None,
                                                "error": d["error"]} for f, d in fuentes.items() if f not in sin_uso})
                    ultimo_estado = ahora
                time.sleep(0.25)  # agrupa los cambios: como mucho 4 envíos por segundo
        except OSError:
            pass  # se cerró la página
        finally:
            if not self.es_celular:
                with candado_ventanas:
                    ventanas["abiertas"] -= 1
                    ventanas["ultima"] = time.time()


class PaginaCelular(Pagina):
    """La puerta del celular: lo mismo que la página, pero solo con el pase de un celular vinculado y sin la cuenta de IOL. Las reglas, en celular.py."""
    es_celular = True
    timeout = 60  # una conexión que no manda nada no se queda para siempre

    def host_propio(self):
        return celular.de_casa(self.client_address[0]) and bool(self.headers.get("Host"))

    def origen_propio(self):
        return urlsplit(self.headers.get("Origin", "")).netloc == self.headers["Host"]

    def sigue(self):
        return celular.permitido(self.headers.get("Cookie"))

    def ir(self, a, *cabeceras):
        self.send_response(302)
        for k, v in (("Location", a), ("Content-Length", "0"), ("Cache-Control", "no-store"), *cabeceras):
            self.send_header(k, v)
        self.end_headers()

    def do_GET(self):
        ruta = urlsplit(self.path).path
        if not self.host_propio():
            self.send_error(403)
        elif ruta in SUELTOS:
            super().do_GET()
        elif not self.sigue():
            if ruta == "/vincular":
                self.responder(200, "text/html", (AQUI / "vincular.html").read_bytes())
            elif ruta == "/":
                self.ir("/vincular")
            else:
                self.send_error(401)
        elif ruta == "/vincular":
            self.ir("/#")
        else:
            super().do_GET()

    def do_POST(self):
        if self.path == "/api/vincular":
            self.vincular()
        elif not self.sigue():
            self.send_error(401)
        else:
            super().do_POST()

    def vincular(self):
        if not self.host_propio() or not self.origen_propio() or self.headers.get_content_type() != "application/json":
            self.send_error(403)
            return
        try:
            largo = int(self.headers.get("Content-Length", 0))
            if not 0 < largo < 500:
                raise ValueError("Pedido no válido")
            pase = celular.vincular(json.loads(self.rfile.read(largo))["codigo"], self.headers.get("User-Agent"))
        except (ValueError, TypeError, KeyError) as e:
            propio = type(e) is ValueError  # los de json traen detalles que no ayudan
            self.responder(400, "application/json", json.dumps({"error": str(e) if propio else "Pedido no válido"}, ensure_ascii=False).encode())
            return
        except OSError:
            self.responder(500, "application/json", json.dumps({"error": "No se pudo guardar en la computadora"}).encode())
            return
        segura = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        self.send_response(200)
        self.send_header("Set-Cookie", f"{celular.GALLETA}={pase}; Path=/; Max-Age=34560000; HttpOnly; SameSite=Lax{segura}")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", "2")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b"{}")

    def operar(self):
        self.send_error(403)  # la cuenta de IOL no se usa desde el celular


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # en Windows evita dos Noobinal en el mismo puerto
    # la página pide más de diez archivos de golpe: con los 5 lugares que trae Python, al arrancar
    # Windows rechazaba algunos y Noobinal quedaba vacío hasta abrirlo de nuevo
    request_queue_size = 128


def abrir_ventana():
    for base in ("ProgramFiles(x86)", "ProgramFiles"):
        edge = Path(os.environ.get(base, "")) / "Microsoft/Edge/Application/msedge.exe"
        if edge.is_file():
            subprocess.Popen([str(edge), f"--app={URL}", "--start-maximized"])
            return
    webbrowser.open(URL)


def relevar():
    """Con el celular activado, Noobinal sigue andando sin ventana. Si desde entonces se actualizó, se apaga el viejo y arranca este.
    Con una ventana abierta no se toca: puede haber algo a medio hacer. Devuelve el servidor nuevo, o None si sigue el que estaba."""
    try:
        r = requests.get(URL + "/api/programa", timeout=5)
        d = r.json() if r.ok else {}  # sin respuesta, es de antes de que existiera esta consulta
        if d.get("programa") == PROGRAMA or d.get("ventanas"):
            return None
        requests.post(URL + "/api/celular", json={"que": "apagar"}, headers={"Origin": URL}, timeout=5).raise_for_status()
    except (requests.RequestException, ValueError):
        return None
    for _ in range(40):
        time.sleep(.25)
        try:
            return Servidor(("127.0.0.1", PUERTO), Pagina)
        except OSError:
            pass
    return None


def main(app=False):
    ventana = "--sin-ventana" not in sys.argv
    try:
        servidor = Servidor(("127.0.0.1", PUERTO), Pagina)
    except OSError:
        servidor = relevar()
        if not servidor:
            print("Noobinal ya está abierto: muestro la ventana.")
            if ventana:
                abrir_ventana()
            return
    nube.arrancar()
    movidas.vivos = filas
    atender = threading.Thread(target=servidor.serve_forever, daemon=True)
    atender.start()  # primero la página, después las fuentes, que ocupan el arranque
    for f, args in ((repetir, ("yahoo", 15, leer_yahoo)), (repetir, ("data912", 20, leer_data912)),
                    (repetir, ("tencent", 5, leer_tencent)), (repetir, ("naver", 5, leer_naver)),
                    (repetir, ("byma", 120, leer_byma)), (cuidar_divisiones, ()), (cuidar_alertas, ()), (cuidar_propios, ()), (noticias.seguir, ()), (agenda.seguir, ()), (nube.seguir, ()),
                    (repetir, ("dolar", 60, leer_dolares)), (transmitir, ()), (vigilar_stream, ())):
        threading.Thread(target=f, args=args, daemon=True).start()
    celular.crear = lambda: Servidor((celular.ESCUCHA, celular.PUERTO), PaginaCelular)
    if celular.datos["activo"]:
        try:
            celular.encender()
        except ValueError:
            pass  # la pantalla «Usar en el celular» lo dice
    if app:
        ventanas["ultima"] = time.time()
        threading.Thread(target=cuidar_ventanas, daemon=True).start()
    print(f"Noobinal funcionando en {URL}" + ("" if app else "\nDejá esta ventana abierta. Para apagarlo, cerrala."))
    if ventana:
        abrir_ventana()
    try:
        while atender.is_alive():
            atender.join(1)  # de a un segundo, para que Ctrl+C responda
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
