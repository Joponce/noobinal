"""Qué acciones tienen los grandes fondos y qué cambiaron en el último trimestre.

En EE.UU. todo el que maneja más de US$ 100 millones en acciones presenta su lista cada tres meses en un formulario 13F, hasta
45 días después de que termina el trimestre. O sea que el dato es viejo: puede tener entre un mes y medio y cuatro meses y medio.
Trae solo lo comprado que cotiza en EE.UU.: no muestra ventas en corto, bonos, efectivo ni lo que tengan en otros países.

La lista identifica a cada empresa con un número (CUSIP) que no es gratis traducir a símbolo. Se busca por el nombre en la lista de
la SEC y solo se acepta si, además, el precio al cierre de ese trimestre coincide: el nombre solo confunde empresas.
"""
import json
import re
import statistics
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lxml import etree
from yfinance.data import YfData

import clima
import directivos
import fichas
import movidas
import sec

AMANO = json.loads((fichas.AQUI / "fondos.json").read_text(encoding="utf-8"))
FONDOS, ETF = AMANO["fondos"], AMANO["etf"]
RECUERDO = Path(tempfile.gettempdir()) / "hud-mercado-fondos.json"
VERSION = 2
CERCA = .02     # cuánto puede diferir el precio para aceptar que es la misma empresa
CAMBIO = .1     # menos que esto en la cantidad de acciones no se cuenta como un cambio
COLA = {"INC", "CORP", "CORPORATION", "CO", "COMPANY", "LTD", "LIMITED", "PLC", "LLC", "LP", "SA", "NV", "AG", "SE", "THE", "NEW", "DEL", "DE", "COM", "HLDGS", "HLDG", "HOLDINGS", "HOLDING", "GROUP", "GRP",
        "OF", "AND", "TR", "TRUST", "CL", "CLASS", "A", "B", "C", "ADR", "ADS", "SPON", "SPONSORED", "N", "V", "S", "MD", "NY", "CAYMAN", "ISLANDS"}
candado = threading.Lock()


def recuperar():
    try:
        d = json.loads(RECUERDO.read_text(encoding="utf-8"))
        return d if d.get("version") == VERSION else {}
    except (OSError, ValueError):
        return {}


guardado = {"version": VERSION, "listas": {}, "simbolos": {}} | recuperar()  # listas: {número de documento: posiciones}


def leer_lista(cik, numero):
    """{CUSIP: [nombre, dólares, acciones]} de un formulario 13F, sin opciones ni bonos."""
    if numero in guardado["listas"]:
        return guardado["listas"][numero]
    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{numero.replace('-', '')}"
    nombres = [x["name"] for x in sec.traer(base + "/index.json").json()["directory"]["item"]]
    tabla = next(n for n in nombres if n.lower().endswith(".xml") and n.lower() != "primary_doc.xml")
    e = etree.fromstring(sec.traer(f"{base}/{tabla}").content, etree.XMLParser(resolve_entities=False, no_network=True, recover=True, huge_tree=True))
    r = {}
    for x in e.iter("{*}infoTable"):
        lee = lambda k: next((y.text.strip() for y in x.iter("{*}" + k) if y.text), "")
        if lee("putCall") or lee("sshPrnamtType") != "SH":
            continue
        v, n = float(lee("value") or 0), float(lee("sshPrnamt") or 0)
        nombre = lee("nameOfIssuer")
        if re.match(r"ISHARES|VANGUARD|SPDR|SELECT SECTOR|INVESCO|PROSHARES|STATE STR", nombre, re.I):  # un emisor con muchos fondos: importa cuál
            nombre = f"{nombre.split()[0]}: {lee('titleOfClass')}"
        g = r.setdefault(lee("cusip").upper(), [nombre, 0, 0])
        g[1], g[2] = g[1] + v, g[2] + n
    # la SEC pide dólares desde 2023, pero algunos siguen informando en miles: se nota porque cada acción valdría centavos
    if r and statistics.median(v / n for _, v, n in r.values() if n) < 1:
        for g in r.values():
            g[1] *= 1000
    guardado["listas"][numero] = r
    return r


def ultimas(cik):
    """Los dos últimos trimestres presentados: [(cierre del trimestre, presentado, número)]."""
    f = sec.traer(f"https://data.sec.gov/submissions/CIK{cik:010d}.json").json()["filings"]["recent"]
    r = {}
    for tipo, cierra, dia, numero in zip(f["form"], f["reportDate"], f["filingDate"], f["accessionNumber"]):
        if tipo == "13F-HR" and cierra not in r:
            r[cierra] = (cierra, dia, numero)
    return sorted(r.values(), reverse=True)[:2]


# ---------- de qué empresa es cada CUSIP ----------

def palabras(nombre):
    return [p for p in re.sub(r"[^A-Z0-9 ]", "", re.sub(r"[./&-]", " ", nombre.upper())).split() if p not in COLA]


def abrevia(a, b):
    """«MATLS» abrevia «MATERIALS»: empieza igual y sus letras están en el mismo orden."""
    if len(a) > len(b):
        a, b = b, a
    letras = iter(b)
    return a[0] == b[0] and all(x in letras for x in a)


def candidatas(nombre, lista):
    """[(parecido, símbolo)] de los nombres que empiezan igual, del más al menos parecido."""
    p, r = palabras(nombre), {}
    for q, s in lista.get(p[0], []) if p else []:
        iguales = sum(abrevia(a, b) for a, b in zip(p, q))
        if iguales == min(len(p), len(q)) or iguales >= 2:
            r[s] = max(r.get(s, 0), iguales - abs(len(p) - len(q)) / 10)
    return sorted(((v, s) for s, v in r.items()), key=lambda x: (-x[0], len(x[1]), x[1]))[:8]


def traducir(posiciones, cierra):
    """Completa guardado["simbolos"] con {CUSIP: símbolo o ""}. `posiciones`: {CUSIP: [nombre, dólares, acciones]}."""
    guardado["simbolos"] |= ETF
    faltan = {c: g for c, g in posiciones.items() if c not in guardado["simbolos"] and g[2]}
    if not faltan:
        return
    lista = {}
    for x in sec.traer("https://www.sec.gov/files/company_tickers.json").json().values():
        if q := palabras(x["title"]):
            lista.setdefault(q[0], []).append((q, x["ticker"]))
    for s, x in movidas.cotizar().items():  # Yahoo escribe algunas de otra forma: «D.R. Horton», y en la SEC «HORTON D R INC»
        if "." not in s and "^" not in s and (q := palabras(x.get("longName") or "")):
            lista.setdefault(q[0], []).append((q, s))
    opciones = {c: candidatas(g[0], lista) for c, g in faltan.items()}
    todos = sorted({s for l in opciones.values() for _, s in l})
    precios = clima.cierres(todos) if todos else None
    hoy = time.strftime("%Y-%m-%d")
    for c, g in faltan.items():
        halladas = []
        for v, s in opciones[c]:
            if s not in precios or not len(x := precios[s][:cierra].dropna()) or x.index[-1] < cierra[:8] + "15":
                continue
            k = float(x.iloc[-1]) / (g[1] / g[2])
            if abs(k - 1) >= CERCA and k < .7:  # si la acción se dividió después de ese trimestre, los precios de Yahoo ya están corregidos
                k *= divisiones(s, cierra, hoy) or 1
            if abs(k - 1) < CERCA:
                halladas.append((-int(v), abs(k - 1), s))
        guardado["simbolos"][c] = min(halladas)[2] if halladas else ""  # entre dos clases de la misma empresa, la del precio más parecido


def divisiones(s, desde, hasta):
    """Cuántas acciones de `hasta` hay por cada una de `desde`."""
    try:
        r = YfData().get_raw_json("https://query1.finance.yahoo.com/v8/finance/chart/" + s, params={"interval": "1d", "range": "1y", "events": "split"})["chart"]["result"][0]
        f = 1
        for x in ((r.get("events") or {}).get("splits") or {}).values():
            if desde < time.strftime("%Y-%m-%d", time.gmtime(x["date"])) <= hasta:
                f *= x["numerator"] / x["denominator"]
        return f
    except Exception:
        return None


def titulo(t):
    """«BANK AMER CORP» -> «Bank Amer Corp»: el nombre tal como lo escribió el fondo."""
    return " ".join(p if len(p) <= 3 and p not in ("INC", "THE", "NEW", "DEL", "COM", "LTD") else p.capitalize() for p in t.split())


def comparar(fondo):
    docs = ultimas(fondo["id"])
    if not docs:
        raise LookupError("Este fondo no presentó su lista")
    ahora = leer_lista(fondo["id"], docs[0][2])
    # el trimestre anterior tiene que ser el anterior de verdad, no uno de hace un año
    seguido = len(docs) > 1 and 80 < (time.mktime(time.strptime(docs[0][0], "%Y-%m-%d")) - time.mktime(time.strptime(docs[1][0], "%Y-%m-%d"))) / 86400 < 100
    antes = leer_lista(fondo["id"], docs[1][2]) if seguido else {}
    total = sum(g[1] for g in ahora.values())
    orden = sorted(ahora, key=lambda c: -ahora[c][1])
    cambios = []
    for c in ahora.keys() | antes.keys() if seguido else ():
        a, b = antes.get(c), ahora.get(c)
        n0, n1 = a[2] if a else 0, b[2] if b else 0
        precio = b[1] / b[2] if b and b[2] else a[1] / a[2] if a and a[2] else 0
        cambios.append([c, n0, n1, (n1 - n0) * precio, a[1] / a[2] if a and a[2] else None, precio])
    cambios.sort(key=lambda x: -abs(x[3]))
    mirar = set(orden[:12]) | {x[0] for x in cambios[:40]}
    traducir({c: ahora[c] for c in mirar if c in ahora}, docs[0][0])
    if seguido:
        traducir({c: antes[c] for c in mirar if c in antes and c not in ahora}, docs[1][0])
    simbolos, propios = guardado["simbolos"], directivos.nombres()
    cotiza = dict(movidas.cotizar())
    otros = sorted({s for c in mirar if (s := simbolos.get(c)) and s not in cotiza})
    if otros:
        r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(otros)})
        cotiza |= {q["symbol"]: q for q in r["quoteResponse"]["result"]}

    def quien(c):
        s, crudo = simbolos.get(c, ""), (ahora.get(c) or antes[c])[0]
        return {"s": s, "nombre": propios.get(s, ("", ""))[1] or (clima.empresa(s, cotiza)[1] if s in cotiza else titulo(crudo))}

    compro, vendio = [], []
    for c, n0, n1, plata, p0, p1 in cambios[:40]:
        # si el precio cambió mucho de un trimestre al otro puede ser una división de la acción, no una compra
        if n0 and n1 and not .75 < p1 / p0 < 1.35:
            f = divisiones(simbolos.get(c), docs[1][0], docs[0][0]) if simbolos.get(c) else 1 if .6 < p1 / p0 < 1.6 else None
            if f is None:
                continue
            n0 *= f
            plata = (n1 - n0) * p1
        if n0 and n1 and abs(n1 / n0 - 1) < CAMBIO or abs(plata) < total * .001:
            continue
        x = {**quien(c), "plata": round(abs(plata)), "pct": round((n1 / n0 - 1) * 100) if n0 and n1 else None, "que": "nueva" if not n0 else "salio" if not n1 else "mas" if n1 > n0 else "menos"}
        (compro if n1 > n0 else vendio).append(x)
    por_plata = lambda l: sorted(l, key=lambda x: -x["plata"])[:8]
    return {**fondo, "cierra": docs[0][0], "presentado": docs[0][1], "antes": docs[1][0] if seguido else None, "total": round(total), "cuantas": len(ahora),
            "mayores": [{**quien(c), "pct": round(ahora[c][1] / total * 100, 1), "plata": round(ahora[c][1])} for c in orden[:10]], "compro": por_plata(compro), "vendio": por_plata(vendio),
            "url": f"https://www.sec.gov/Archives/edgar/data/{fondo['id']}/{docs[0][2].replace('-', '')}/{docs[0][2]}-index.htm"}


def ver(cual):
    lista = [[f["id"], f["nombre"]] for f in FONDOS]
    fondo = next((f for f in FONDOS if str(f["id"]) == cual), FONDOS[0])
    if not sec.correo():
        return {"fondos": lista, "sin_correo": True}

    def hacer():
        with candado:
            antes = len(guardado["listas"]), len(guardado["simbolos"])
            d = comparar(fondo)
            if (len(guardado["listas"]), len(guardado["simbolos"])) != antes:
                RECUERDO.write_text(json.dumps(guardado, ensure_ascii=False), encoding="utf-8")
            return d
    return {"fondos": lista, **movidas.recordar(("fondo", fondo["id"]), 6 * 3600, hacer)}
