"""Futuros y opciones, para la sección Derivados.

Fuentes:
  - Futuros del mundo y opciones de Estados Unidos: Yahoo Finance, con 10 a 15 minutos de atraso.
  - Dólar futuro y granos de Rosario: los cierres que publica A3 Mercados (ex Matba Rofex) en su centro de estadísticas.
    Se consultan cada media hora: es un precio por día. El último queda guardado, por si A3 no responde.
  - Si A3 no responde, los granos van al precio de pizarra, que publica cada día la Cámara Arbitral de Cereales de Rosario:
    es lo que vale hoy el grano ya cosechado, no un futuro, y la pantalla tiene que decirlo.
  - Opciones de acciones argentinas: data912, que copia a BYMA.
Lo demás es cuenta propia con el modelo de Black y Scholes: volatilidad implícita, cuánto cambia con la acción (delta) y
cuánto pierde por día (theta). El modelo supone que se ejerce solo al vencer y que no hay dividendos, así que es aproximado.
Acá no se opera: es información.
"""
import json
import math
import re
import tempfile
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from yfinance.data import YfData

import bonos
import fichas

FUTUROS = json.loads((Path(__file__).resolve().parent / "futuros.json").read_text(encoding="utf-8"))["grupos"]
FILAS = {f["s"]: f | {"a3": bool(g.get("a3"))} for g in FUTUROS for f in g["filas"]}
LETRAS = "FGHJKMNQUVXZ"
MESES = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
BAIRES = timezone(timedelta(hours=-3))
YAHOO = "https://query1.finance.yahoo.com/v7/finance/"
A3 = "https://apicem.matbarofex.com.ar/api/v2/"
PIZARRA = "https://www.cac.bcr.com.ar/es/precios-de-pizarra"
GRANOS = {"SOJ.ROS": "soja", "MAI.ROS": "maiz", "TRI.ROS": "trigo"}
GUARDADO = Path(tempfile.gettempdir()) / "hud-mercado-a3.json"  # lo último que contestó A3 y los últimos días de pizarra
caida = {"t": 0}  # cuándo falló A3: no se insiste enseguida
MINIMO = 50  # contratos abiertos: con menos, el precio de ese mes no dice nada
CABECERA = {"User-Agent": "hud-mercado/1.0"}


def hoy():
    return datetime.now(BAIRES).date()


def cotizar(simbolos):
    r = YfData().get_raw_json(YAHOO + "quote", params={"symbols": ",".join(simbolos)})
    return {q["symbol"]: q for q in r["quoteResponse"]["result"] if q.get("regularMarketPrice")}


# ---------- futuros ----------

def unidad(s):
    """En qué cotiza un futuro en Yahoo, para la watch list, donde el precio va como lo da la fuente."""
    if not s.endswith("=F"):
        return None
    f = FILAS.get(s)
    if not f:
        return "futuro"
    chicago = {"ZS=F": "por bushel", "ZC=F": "por bushel", "ZW=F": "por bushel", "ZL=F": "por libra", "ZM=F": "por tonelada corta"}
    u = chicago.get(s, f["unidad"])
    return "futuro" if u == "puntos" else "futuro, " + u


def leer_guardado():
    try:
        return json.loads(GUARDADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def guardar(clave, dato):
    d = leer_guardado()
    if d.get(clave) != dato:
        try:
            GUARDADO.write_text(json.dumps({**d, clave: dato}), encoding="utf-8")
        except OSError:
            pass  # solo sirve para cuando la fuente no responde


def o_lo_guardado(clave, hacer):
    """Lo que contesta A3 o, si no responde, lo último que contestó."""
    def probar():
        if time.time() - caida["t"] < 300:
            raise RuntimeError("A3 no respondió hace un momento")
        try:
            dato = hacer()
        except requests.RequestException:
            caida["t"] = time.time()
            raise
        caida["t"] = 0
        guardar(clave, dato)
        return dato
    try:
        return fichas.recordar(("a3", clave), 1800, probar)
    except Exception:
        viejo = leer_guardado().get(clave)
        if not viejo:
            raise
        return viejo


def a3(producto):
    """Los contratos futuros de un producto, del último día con cierre: (día, contratos)"""
    def hacer():
        r = requests.get(A3 + "closing-prices", headers=CABECERA, timeout=20,
                         params={"product": producto, "type": "FUT", "from": (hoy() - timedelta(days=12)).isoformat(), "to": hoy().isoformat(), "pageSize": 2000})
        r.raise_for_status()
        filas = [x for x in r.json()["data"] if x.get("settlement") and not x.get("optionType")]
        if not filas:
            raise RuntimeError(f"A3 no devolvió {producto}")
        ultimo = max(x["dateTime"][:10] for x in filas)
        return [ultimo, [x for x in filas if x["dateTime"][:10] == ultimo]]
    return o_lo_guardado(producto, hacer)


def leer_pizarra(pagina):
    """{"dia", "soja": {"pesos", "usd", "estimado"}, …} de la página de la Cámara Arbitral."""
    d, m, a = re.search(r"Precios Pizarra del d[ií]a\s*(\d\d)/(\d\d)/(\d{4})", pagina).groups()
    salida = {"dia": f"{a}-{m}-{d}"}
    for parte in re.split(r'class="board board-', pagina)[1:]:
        texto = re.sub(r"<[^>]+>|&nbsp;", " ", parte)
        n = [float(x.replace(".", "").replace(",", ".")) for x in re.findall(r"\d[\d.]*,\d\d", texto)[:2]]
        if len(n) == 2 and 50 < n[1] < 2000 and n[0] > n[1]:  # pesos y después dólares; sin los dos, no hay precio
            salida[re.match(r"\w+", parte)[0]] = {"pesos": n[0], "usd": n[1], "estimado": "(E)" in texto}
    return salida


def pizarra():
    """El último precio de pizarra, con cuánto cambió si se conoce el de la rueda anterior."""
    def hacer():
        r = requests.get(PIZARRA, headers=CABECERA, timeout=15)
        r.raise_for_status()
        hoy_ = leer_pizarra(r.text)
        dias = {x["dia"]: x for x in leer_guardado().get("pizarra", [])} | {hoy_["dia"]: hoy_}
        guardar("pizarra", [dias[k] for k in sorted(dias)[-5:]])
        antes = date.fromisoformat(hoy_["dia"]) - timedelta(days=1)
        while not bonos.habil(antes):
            antes -= timedelta(days=1)
        return hoy_, dias.get(antes.isoformat(), {})
    return fichas.recordar("pizarra", 3600, hacer)


def de_pizarra(f):
    """La fila de un grano al precio de pizarra."""
    d, antes = pizarra()
    x, y = d[GRANOS[f["s"]]], antes.get(GRANOS[f["s"]])
    return basico(f) | {"unidad": "por tonelada, de pizarra", "p": x["usd"], "pct": (x["pesos"] / y["pesos"] - 1) * 100 if y else None, "dia": d["dia"],
                        "pizarra": {"pesos": x["pesos"], "estimado": x["estimado"]}}


def fila_a3(f):
    """El contrato más cercano o, en los granos, el precio de pizarra si A3 no dio nada o lo que dio es más viejo."""
    try:
        dia, meses = curva_a3(f)
        m, x = meses[0]
        fila = basico(f) | {"p": x["settlement"], "pct": x["changePercent"], "mes": f"{m[0]}-{m[1]:02d}", "dia": dia}
    except Exception:
        if f["s"] not in GRANOS:
            raise
        return de_pizarra(f)
    if caida["t"] and f["s"] in GRANOS:
        try:
            p = de_pizarra(f)
            return p if p["dia"] > fila["dia"] else fila
        except Exception as e:
            print("Pizarra:", repr(e)[:160], flush=True)
    return fila


def mes_de(simbolo):
    """(año, mes) de DLR012027 o SOJ.ROS/ENE27."""
    if m := re.fullmatch(r"[A-Z]+(\d\d)(20\d\d)", simbolo):
        return int(m[2]), int(m[1])
    if (m := re.search(r"/([A-Z]{3})(\d\d)$", simbolo)) and m[1] in MESES:
        return 2000 + int(m[2]), MESES.index(m[1]) + 1
    return None


def curva_a3(f):
    dia, filas = a3(f["producto"])
    propias = sorted((m, x) for x in filas if x["symbol"].startswith(f["prefijo"]) and (m := mes_de(x["symbol"])))
    return dia, [(m, x) for m, x in propias if m >= (hoy().year, hoy().month)]


def ultimo_habil(anio, mes):
    d = date(anio + mes // 12, mes % 12 + 1, 1) - timedelta(days=1)
    while not bonos.habil(d):
        d -= timedelta(days=1)
    return d


def mayorista(dia):
    """El dólar mayorista (Comunicación A 3500 del Banco Central) de ese día, que es contra el que se liquida el futuro."""
    def hacer():
        r = requests.get(A3 + "spot-prices", headers=CABECERA, timeout=20, params={"spot": "BCRA", "from": dia, "to": dia, "pageSize": 50})
        r.raise_for_status()
        return [dia, next(x["price"] for x in r.json()["data"] if x["spot"] == "BCRA" and x["dateTime"][:10] == dia)]
    de, precio = o_lo_guardado("mayorista", hacer)
    if de != dia:
        raise RuntimeError("No hay dólar mayorista de ese día")
    return precio


def basico(f):
    return {k: f.get(k) for k in ("s", "nombre", "que", "unidad", "dec")} | {"moneda": f.get("moneda", "USD"), "a3": f["a3"]}


def futuros():
    """La lista con el contrato más cercano de cada uno."""
    propios = [f for f in FILAS.values() if not f["a3"]]
    salida, fallas = [], []
    try:
        q = fichas.recordar("futuros", 12, lambda: cotizar([f["s"] for f in propios]))
    except Exception as e:
        print("Futuros:", repr(e)[:160], flush=True)
        q = {}
    if not q:
        fallas.append("Yahoo")
    for g in FUTUROS:
        filas = []
        for f in (FILAS[x["s"]] for x in g["filas"]):
            try:
                if f["a3"]:
                    filas.append(fila_a3(f))
                elif x := q.get(f["s"]):
                    d = datetime.fromtimestamp(x["expireDate"], timezone.utc).date().isoformat() if x.get("expireDate") else None
                    filas.append(basico(f) | {"p": x["regularMarketPrice"] * f.get("f", 1), "pct": x.get("regularMarketChangePercent"),
                                              "t": x.get("regularMarketTime"), "abierta": x.get("marketState") == "REGULAR", "vence": d})
            except Exception as e:
                print("Futuros:", f["s"], repr(e)[:160], flush=True)
                if "A3 Mercados" not in fallas and f["a3"]:
                    fallas.append("A3 Mercados")
        salida.append({"nombre": g["nombre"], "filas": filas})
    if caida["t"] and "A3 Mercados" not in fallas:  # lo que se ve es lo guardado o la pizarra
        fallas.append("A3 Mercados")
    return {"grupos": salida, "fallas": fallas}


def curva(s):
    """El precio de cada vencimiento de un futuro."""
    f = FILAS.get(s)
    if not f:
        raise LookupError("Ese futuro no está en la lista")
    if f["a3"]:
        dia, meses = curva_a3(f)
        puntos = [{"mes": f"{a}-{m:02d}", "p": x["settlement"], "abiertos": x["openInterest"], "operados": x["volume"]} for (a, m), x in meses
                  if x["openInterest"] or x["volume"]]
        d = basico(f) | {"dia": dia}
        if s == "DLR":
            contado = mayorista(dia)
            d["contado"] = contado
            for x in puntos:
                a, m = map(int, x["mes"].split("-"))
                fin = ultimo_habil(a, m)
                dias = (fin - date.fromisoformat(dia)).days
                x |= {"vence": fin.isoformat(), "suba": (x["p"] / contado - 1) * 100}
                if dias >= 15:  # con menos días, un peso de diferencia se vuelve una tasa enorme
                    x |= {"anual": (x["p"] / contado - 1) * 36500 / dias, "mensual": ((x["p"] / contado) ** (30.4 / dias) - 1) * 100}
    else:
        def hacer():
            h, pedir = hoy(), {}
            for k in range(-1, 24):
                a, m = divmod(h.year * 12 + h.month - 1 + k, 12)
                if LETRAS[m] in f["meses"]:
                    pedir[f"{f['raiz']}{LETRAS[m]}{a % 100:02d}.{f['bolsa']}"] = f"{a}-{m + 1:02d}"
            q, r = cotizar(list(pedir)), []
            for y, mes in pedir.items():
                x = q.get(y)
                vence = x and x.get("expireDate") and datetime.fromtimestamp(x["expireDate"], timezone.utc).date()
                if x and (x.get("openInterest") or 0) >= MINIMO and time.time() - (x.get("regularMarketTime") or 0) < 6 * 86400 and (not vence or vence >= h):
                    r.append({"mes": mes, "p": x["regularMarketPrice"] * f.get("f", 1), "abiertos": x["openInterest"], "operados": x.get("regularMarketVolume"),
                              "vence": vence and vence.isoformat(), "t": x["regularMarketTime"]})
            return r
        puntos = fichas.recordar(("curva", s), 300, hacer)
        d = basico(f) | {"t": max((x["t"] for x in puntos), default=None)}
    if not puntos:
        raise LookupError(f"No hay vencimientos con operaciones de {f['nombre']}")
    return d | {"puntos": puntos, "contrato": f["contrato"], "tam": f["tam"]}


def nombre(s):
    return s in FILAS and FILAS[s]["nombre"] + " (futuro)"


def buscar(q):
    """Los futuros por su nombre en castellano: en el buscador de Yahoo «soja» no existe."""
    llano = lambda t: "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))
    claves = llano(q).split()
    return [{"s": f["s"], "nombre": nombre(f["s"]), "bolsa": "Futuros", "local": True} for f in FILAS.values()
            if not f["a3"] and claves and all(c in llano(f["nombre"] + " futuros") or c == f["raiz"].lower() for c in claves)]


# ---------- la cuenta de las opciones ----------

def normal(x):
    return (1 + math.erf(x / math.sqrt(2))) / 2


def bs(call, s, k, t, r, v):
    """Precio de una opción, cuánto cambia si la acción sube 1 (delta) y cuánto pierde por día (theta)."""
    raiz = v * math.sqrt(t)
    d1 = (math.log(s / k) + (r + v * v / 2) * t) / raiz
    d2, kd = d1 - raiz, k * math.exp(-r * t)
    signo = 1 if call else -1
    precio = signo * (s * normal(signo * d1) - kd * normal(signo * d2))
    densidad = math.exp(-d1 * d1 / 2) / math.sqrt(2 * math.pi)
    theta = (-s * densidad * v / (2 * math.sqrt(t)) - signo * r * kd * normal(signo * d2)) / 365
    return precio, signo * normal(signo * d1), theta


def implicita(call, p, s, k, t, r):
    """La volatilidad que hace que el modelo dé ese precio, por bisección. Nada si el precio no es posible."""
    bajo, alto = .01, 6.
    if p <= bs(call, s, k, t, r, bajo)[0] + 1e-9 or p >= bs(call, s, k, t, r, alto)[0]:
        return None
    for _ in range(60):
        medio = (bajo + alto) / 2
        if bs(call, s, k, t, r, medio)[0] < p:
            bajo = medio
        else:
            alto = medio
    return medio


def completar(call, o, s, dias, r):
    """A una opción con precio le agrega el punto de equilibrio y lo que sale del modelo."""
    k, p = o["k"], o["p"]
    o["equilibrio"] = k + p if call else k - p
    o["falta"] = (o["equilibrio"] / s - 1) * 100
    if r is None or dias < 1:
        return o
    t = dias / 365
    v = implicita(call, p, s, k, t, r)
    if v:
        _, delta, theta = bs(call, s, k, t, r, v)
        o |= {"vol": v * 100, "delta": delta, "theta": max(theta, -p)}
    return o


def precio(compra, venta, ultimo):
    """A mitad de camino entre lo que ofrecen y lo que piden; si no hay ofertas de los dos lados, la última operación."""
    if compra and venta and venta >= compra:
        return (compra + venta) / 2, "medio"
    return (ultimo, "ultimo") if ultimo else (None, None)


def armar_cadena(calls, puts, s, dias, r):
    listas = {}
    for nombre, l, call in (("calls", calls, True), ("puts", puts, False)):
        # una última operación que vale menos que ejercerla ya mismo quedó vieja: mostrarla haría creer que hay un regalo
        filas = [completar(call, o, s, dias, r) for o in l if o["p"] and (o["como"] == "medio" or o["p"] >= .98 * (s - o["k"] if call else o["k"] - s))]
        listas[nombre] = sorted(filas, key=lambda o: o["k"])
    ambas = {o["k"]: o for o in listas["calls"]}
    pares = [(abs(o["k"] / s - 1), ambas[o["k"]]["p"] + o["p"], o["k"]) for o in listas["puts"] if o["k"] in ambas]
    if pares and min(pares)[0] < .04:
        _, juntas, k = min(pares)
        listas["movimiento"] = {"pct": juntas / s * 100, "k": k, "p": juntas}
    return listas


# ---------- opciones de Estados Unidos ----------

def tasa_eeuu():
    return fichas.recordar("tasa_eeuu", 6 * 3600, lambda: cotizar(["^IRX"])["^IRX"]["regularMarketPrice"] / 100)


def cadena_yahoo(s, vence=None):
    def hacer():
        r = YfData().get_raw_json(YAHOO + "options/" + s, params={"date": vence} if vence else None)["optionChain"]["result"]
        if not r or not r[0].get("expirationDates"):
            raise LookupError(f"No hay opciones de {s} en Yahoo")
        return r[0]
    return fichas.recordar(("opciones", s, vence), 60, hacer)


def de_yahoo(s, v):
    base = cadena_yahoo(s)
    fechas = {datetime.fromtimestamp(x, timezone.utc).date().isoformat(): x for x in base["expirationDates"]}
    h = hoy().isoformat()
    vivas = [f for f in sorted(fechas) if f >= h]
    if not vivas:
        raise LookupError(f"No hay opciones de {s} en Yahoo")
    if v not in vivas:
        v = elegir(vivas)
    d = cadena_yahoo(s, fechas[v])
    q = d["quote"]
    dias = (date.fromisoformat(v) - hoy()).days
    k = .01 if q.get("currency") in fichas.ENTERA else 1

    def leer(l):
        for o in l:
            if o.get("contractSize", "REGULAR") != "REGULAR":
                continue
            p, como = precio(o.get("bid"), o.get("ask"), o.get("lastPrice"))
            yield {"k": o["strike"], "p": p, "como": como, "compra": o.get("bid") or None, "venta": o.get("ask") or None, "ultimo": o.get("lastPrice"),
                   "operados": o.get("volume") or 0, "abiertos": o.get("openInterest") or 0, "t": o.get("lastTradeDate")}
    try:
        r = tasa_eeuu()
    except Exception:
        r = None
    s0, x = q["regularMarketPrice"] * k, d["options"][0]
    return {"s": s, "nombre": q.get("longName") or q.get("shortName") or s, "p": s0, "moneda": fichas.ENTERA.get(q.get("currency"), q.get("currency")), "t": q.get("regularMarketTime"),
            "abierta": q.get("marketState") == "REGULAR", "vence": v, "vencimientos": vivas, "dias": dias, "lote": 100, "fuente": "yahoo", "tasa": r,
            **armar_cadena(leer(x["calls"]), leer(x["puts"]), s0, dias, r)}


def elegir(fechas):
    """El primer vencimiento a tres semanas o más: los de pocos días son los más difíciles de entender."""
    limite = (hoy() + timedelta(days=21)).isoformat()
    return next((f for f in fechas if f >= limite), fechas[-1])


# ---------- opciones de acciones argentinas ----------

# las tres primeras letras de la opción -> la acción
RAICES = {"GFG": "GGAL", "YPF": "YPFD", "COM": "COME", "ALU": "ALUA", "EDN": "EDN", "TRA": "TRAN", "MET": "METR", "PAM": "PAMP", "BHI": "BHIP", "BYM": "BYMA",
          "CEC": "CECO2", "TGN": "TGNO4", "BBA": "BBAR", "SUP": "SUPV", "TXA": "TXAR", "BMA": "BMA", "CEP": "CEPU", "TGS": "TGSU2", "TEC": "TECO2", "CRE": "CRES", "LOM": "LOMA"}
VENCE = {"EN": 1, "FE": 2, "MA": 3, "AB": 4, "MY": 5, "JU": 6, "JL": 7, "AG": 8, "SE": 9, "OC": 10, "NO": 11, "DI": 12,
         "F": 2, "J": 6, "O": 10, "D": 12, "A": (4, 8)}  # con un precio largo solo entra la primera letra


def tercer_viernes(mes):
    """El próximo tercer viernes de ese mes, o el hábil anterior si es feriado."""
    h = hoy()
    for a in (h.year, h.year + 1):
        d = date(a, mes, 15)
        d += timedelta(days=(4 - d.weekday()) % 7)
        while not bonos.habil(d):
            d -= timedelta(days=1)
        if d >= h:
            return d


def data912(que):
    def hacer():
        r = requests.get("https://data912.com/live/" + que, headers=CABECERA, timeout=15)
        r.raise_for_status()
        return r.json()
    return fichas.recordar(("data912", que), 45, hacer)


def argentinas():
    """{acción: [opciones]}, con el precio pactado y el vencimiento que dice el nombre: GFGC6000FE es Galicia, call, 6.000, febrero."""
    acciones = {x["symbol"]: x for x in data912("arg_stocks") if x.get("c")}
    salida = {}
    for x in data912("arg_options"):
        m = re.fullmatch(r"([A-Z]{3})([CV])(\d+\.?\d*)([A-Z]{1,2})", x["symbol"])
        accion = m and RAICES.get(m[1])
        if not accion or m[4] not in VENCE or accion not in acciones:
            continue
        s0, k, mes = acciones[accion]["c"], float(m[3]), VENCE[m[4]]
        if k > 4 * s0:  # después de un dividendo el precio lleva decimales sin la coma: 54372 es 5.437,2
            k /= 10
        if not .1 < k / s0 < 4:
            continue
        vence = min(tercer_viernes(n) for n in mes) if isinstance(mes, tuple) else tercer_viernes(mes)
        p, como = precio(x.get("px_bid"), x.get("px_ask"), x.get("c"))
        salida.setdefault(accion + ".BA", []).append({"call": m[2] == "C", "vence": vence.isoformat(), "k": k, "p": p, "como": como, "compra": x.get("px_bid"), "venta": x.get("px_ask"),
                                                      "ultimo": x.get("c") or None, "operados": x.get("v") or 0, "operaciones": x.get("q_op") or 0, "abiertos": None})
    return salida, acciones


def tasa_argentina(vence):
    """La tasa de caución que descuentan los futuros de A3 para ese mes: es lo que rinden los pesos mientras tanto."""
    _, filas = a3("Tasa de Caución")
    meses = sorted((m, x["settlement"]) for x in filas if (m := mes_de(x["symbol"])))
    d = date.fromisoformat(vence)
    return next((t for m, t in meses if m >= (d.year, d.month)), meses[-1][1]) / 100


def de_argentina(s, v):
    todas, acciones = argentinas()
    propias = [o for o in todas.get(s, []) if o["p"]]
    if not propias:
        raise LookupError(f"No hay opciones con precio de {s.removesuffix('.BA')}")
    vivas = sorted({o["vence"] for o in propias})
    if v not in vivas:
        v = elegir(vivas)
    dias = (date.fromisoformat(v) - hoy()).days
    try:
        r = tasa_argentina(v)
        r = math.log(1 + r * dias / 365) * 365 / dias if dias else r
    except Exception as e:
        print("Opciones: sin tasa de caución,", repr(e)[:120], flush=True)
        r = None
    a = acciones[s.removesuffix(".BA")]
    de = lambda call: ({k: x for k, x in o.items() if k not in ("call", "vence")} for o in propias if o["vence"] == v and o["call"] == call)
    return {"s": s, "nombre": None, "p": a["c"], "moneda": "ARS", "t": None, "vence": v, "vencimientos": vivas, "dias": dias, "lote": 100, "fuente": "data912", "tasa": r,
            **armar_cadena(de(True), de(False), a["c"], dias, r)}


def opciones(s, v=""):
    if s.endswith(".BA"):
        return de_argentina(s, v)
    if "." in s or s.startswith("^") or "=" in s or s.endswith("-USD"):
        raise LookupError("Solo hay opciones de acciones y fondos de Estados Unidos y de algunas acciones argentinas")
    return de_yahoo(s, v)
