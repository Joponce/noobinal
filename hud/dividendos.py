"""Los dividendos: cuánto pagó cada empresa, cuánto te tocó por lo que cargaste en Portafolio y cuánto tocaría si repite lo del último año.

Todo sale de Yahoo Finance. Un CEDEAR cobra lo de la acción original dividido por su ratio (cedears.json): lo que Yahoo informa para
el CEDEAR mismo no sirve, porque no corrige los cambios de ratio. Los montos son brutos: no descuentan impuestos ni comisiones.
Lo que viene es una cuenta con lo ya pagado, no un pronóstico: la empresa puede bajarlo o dejar de pagar.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from math import prod

import pandas as pd
import yfinance as yf

import analisis
import cartera
import cedear
import fichas
import movidas
import seguidas

GRANDE = .05      # un pago más grande que esto sobre el precio se contrasta con los precios ajustados de Yahoo
CORTE = 365       # días de "el último año"


def historia(s):
    """(moneda, cierres, dividendos, dudosos): todo por acción de hoy. `dudosos`: los que Yahoo informa pero no descuenta de sus propios precios."""
    def hacer():
        t = yf.Ticker(s)
        h = t.history(period="max", auto_adjust=False)
        if h.empty:
            raise LookupError(f"No hay precios históricos de {s.removesuffix('.BA')}")
        h = h[h["Close"].notna() & (h["Close"] > 0)]
        moneda = (t.history_metadata or {}).get("currency") or ""
        k = .01 if moneda in fichas.ENTERA else 1
        h.index = pd.to_datetime([i.date() for i in h.index])
        cierre, ajustado, div = h["Close"], h["Adj Close"], h["Dividends"].fillna(0)
        cambio = cierre.shift(1) / cierre
        partes = [(i, f) for i, f in h["Stock Splits"].items() if f > 0 and abs(f - 1) > .02 and abs(cambio.get(i, 1) / f - 1) < .25]  # solo las que Yahoo no corrigió
        rinde = (ajustado / ajustado.shift(1)) * cambio - 1  # lo que Yahoo descontó ese día
        buenos, dudosos = {}, {}
        for i, d in div[div > 0].items():
            r = d / cierre[i]
            (dudosos if r > GRANDE and not rinde[i] > r / 3 else buenos)[i] = d
        def hoy(x):
            return pd.Series([v * k / prod(f for dia, f in partes if dia > i) for i, v in x.items()], index=pd.DatetimeIndex(list(x.keys())), dtype=float)
        return fichas.ENTERA.get(moneda, moneda), hoy(cierre), hoy(buenos), hoy(dudosos)
    return fichas.recordar(("dividendos", s), 6 * 3600, hacer)


def reinvertido(cierres, divs):
    """Cuánto crece lo invertido si cada dividendo se usa para comprar más de lo mismo, al cierre del día del corte."""
    f = (1 + (divs / cierres.reindex(divs.index)).fillna(0)) if len(divs) else divs
    return cierres * f.cumprod().reindex(cierres.index).ffill().fillna(1) if len(divs) else cierres


def ratio(s):
    """Cuántos CEDEAR forman una acción, hoy. 1 si no es un CEDEAR; None si no se conoce el ratio."""
    if seguidas.original(s) == s:
        return 1
    c = cedear.codigo(s)
    if not c:
        return None
    a, b = cedear.RATIOS[c]
    return a / b * prod(f for dia, f, _, _ in cartera.diaria(s)[2] if dia.isoformat() > cedear.AL)


def proximo(o):
    """El corte y el pago que ya anunció la empresa, si el corte todavía no pasó o el pago está por venir."""
    try:
        d = movidas.analistas(o)
    except Exception:
        return None
    dia = lambda k: (t := movidas.crudo(d, "calendarEvents", k)) and datetime.fromtimestamp(t, timezone.utc).date()
    corte, pago, hoy = dia("exDividendDate"), dia("dividendDate"), date.today()
    if not corte or max(corte, pago or corte) < hoy or corte < hoy - timedelta(days=120):
        return None
    if pago and pago < corte:
        pago = None  # el que trae es el del dividendo anterior
    return {"corte": corte.isoformat(), "pago": pago and pago.isoformat(), "falta_corte": corte > hoy}


def del_anio(divs, hasta=None):
    hasta = pd.Timestamp(hasta or date.today())
    return divs[(divs.index > hasta - pd.Timedelta(days=CORTE)) & (divs.index <= hasta)]


def ver(s):
    """La solapa Dividendos de una ficha."""
    o = seguidas.original(s)
    moneda, cierres, divs, dudosos = historia(o)
    hoy = date.today()
    ultimo, anterior = del_anio(divs), del_anio(divs, hoy - timedelta(days=CORTE))
    por_anio = {int(a): [round(float(x.sum()), 6), len(x)] for a, x in divs.groupby(divs.index.year)}
    seguidos, a = 0, hoy.year if hoy.year in por_anio else hoy.year - 1
    while a in por_anio:
        seguidos, a = seguidos + 1, a - 1
    d = {"s": s, "original": o, "moneda": moneda, "precio": float(cierres.iloc[-1]), "ultimo": float(ultimo.sum()), "pagos": len(ultimo), "anterior": float(anterior.sum()),
         "anios": [[a, *por_anio.get(a, [0, 0])] for a in range(max(min(por_anio), hoy.year - 14), hoy.year + 1)] if por_anio else [],
         "seguidos": seguidos, "desde": int(cierres.index[0].year), "lista": [[i.date().isoformat(), float(v)] for i, v in divs.iloc[::-1].head(40).items()],
         "dudosos": [[i.date().isoformat(), float(v)] for i, v in dudosos.items()][-3:], "proximo": proximo(o)}
    if o != s:
        d["ratio"] = ratio(s)
    return d


def armar(compras):
    """Lo que te tocó por cada compra y lo que tocaría en un año. En dólares; los pesos, al CCL de cada día."""
    con = [c for c in compras if c["cantidad"]]
    simbolos = list(dict.fromkeys(c["s"] for c in con))

    def traer(s):
        try:
            o = seguidas.original(s)
            moneda, cierres, divs, dudosos = historia(o)
            tabla = analisis.dolares(moneda)
            return s, {"o": o, "moneda": moneda, "cierres": cierres, "divs": divs, "dudosos": dudosos, "k": ratio(s), "tabla": tabla, "proximo": proximo(o)}
        except Exception as e:
            print("Dividendos:", s, repr(e)[:120], flush=True)
            return s, None
    with ThreadPoolExecutor(5) as p:
        datos = dict(p.map(traer, simbolos))
    cobros, empresas, viene, sin_datos, sin_fecha, dudosos = [], {}, {}, [], [], []
    for c in con:
        x = datos[c["s"]]
        if not x or not x["k"]:
            sin_datos.append(c["nombre"])
            continue
        n = c["cantidad"] / x["k"]  # en acciones originales
        cambio = lambda i: 1 if x["tabla"] is None else analisis.el_dia(x["tabla"], i)
        e = empresas.setdefault(c["s"], {"s": c["s"], "n": c["nombre"], "cobrado": 0, "veces": 0, "anio": 0, "valor": 0, "fecha": True})
        ultimo = del_anio(x["divs"])
        hoy = cambio(date.today())
        e["anio"] += float(ultimo.sum()) * n * hoy
        e["valor"] += float(x["cierres"].iloc[-1]) * n * hoy
        if x["proximo"]:
            v = viene.setdefault(c["s"], {"s": c["s"], "n": c["nombre"], **x["proximo"], "monto": 0})
            # si el corte ya pasó, ese dividendo ya figura; si no, se calcula con el último
            v["monto"] += float(x["divs"].iloc[-1]) * n * hoy if len(x["divs"]) else 0
        if not c["fecha"]:
            sin_fecha.append(c["nombre"])
            e["fecha"] = False
            continue
        desde = pd.Timestamp(c["fecha"])
        if (x["dudosos"].index > desde).any():
            dudosos.append(c["nombre"])
        for i, v in x["divs"][x["divs"].index > desde].items():
            k = cambio(i)
            if k:
                cobros.append({"dia": i.date().isoformat(), "s": c["s"], "n": c["nombre"], "moneda": x["moneda"], "propio": float(v) * n, "usd": float(v) * n * k})
                e["cobrado"] += float(v) * n * k
    juntos = {}
    for c in cobros:  # dos compras de la misma empresa cobran juntas
        j = juntos.setdefault((c["dia"], c["s"]), {**c, "propio": 0, "usd": 0})
        j["propio"] += c["propio"]
        j["usd"] += c["usd"]
    for dia, s in juntos:
        empresas[s]["veces"] += 1
    lista = sorted(juntos.values(), key=lambda x: x["dia"], reverse=True)
    hace = (date.today() - timedelta(days=CORTE)).isoformat()
    unicos = lambda l: list(dict.fromkeys(l))
    return {"vacia": not con, "sin_cantidad": unicos(c["nombre"] for c in compras if not c["cantidad"]), "sin_datos": unicos(sin_datos), "sin_fecha": unicos(sin_fecha), "dudosos": unicos(dudosos),
            "cobrado": sum(x["usd"] for x in lista), "cobrado_anio": sum(x["usd"] for x in lista if x["dia"] > hace), "anio": sum(e["anio"] for e in empresas.values()),
            "valor": sum(e["valor"] for e in empresas.values()), "empresas": sorted(empresas.values(), key=lambda e: (-e["anio"], -e["cobrado"])),
            "viene": sorted(viene.values(), key=lambda v: v["corte"]), "cobros": lista[:60], "total_cobros": len(lista)}


def mios():
    compras, aparte = cartera.de_yahoo()
    clave = tuple((c["s"], c["cantidad"], c["fecha"], c["nombre"]) for c in compras)
    return {**fichas.recordar(("mis_dividendos", clave, date.today()), 1800, lambda: armar(compras)), "aparte": aparte}
