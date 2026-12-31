"""Cuánto debería costar un CEDEAR: el precio de la acción original, al dólar CCL, dividido por cuántos CEDEAR la forman.

Los ratios son los de la lista oficial de BYMA (cedears.json). Cambian cada tanto: si el precio queda muy lejos de la cuenta, se
busca un cambio posterior a la lista en el salto del precio (cartera.diaria) y, si no aparece, no se muestra una cuenta que puede estar mal.
Solo compara: que un CEDEAR esté por debajo no dice nada sobre si la empresa conviene.
"""
import json
import math
from pathlib import Path

import requests
from yfinance.data import YfData

import cartera
import fichas
import seguidas

_d = json.loads((Path(__file__).resolve().parent / "cedears.json").read_text(encoding="utf-8"))
AL, RATIOS = _d["al"], {k: tuple(v) for k, v in _d["ratios"].items()}
DE = {seguidas.original(k + ".BA", True): k for k in RATIOS}  # acción original -> CEDEAR
LEJOS = 0.2       # más que esto no es una diferencia de precio: cambió el ratio o hay un dato mal
POCAS = 10        # operaciones en el día; con menos, el último precio puede ser viejo


def codigo(s):
    """El CEDEAR de este símbolo, sea la acción original o el propio CEDEAR."""
    base = s.removesuffix(".BA")
    return base if s.endswith(".BA") and base in RATIOS else DE.get(s)


def precios():
    def traer():
        r = requests.get("https://data912.com/live/arg_cedears", timeout=10)
        r.raise_for_status()
        return {x["symbol"]: x for x in r.json()}
    return fichas.recordar("precios_cedear", 30, traer)


def cotizar(simbolos):
    def traer():
        r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(simbolos)})
        return {q["symbol"]: q for q in r["quoteResponse"]["result"]}
    return fichas.recordar(("cotizar", *simbolos), 30, traer)


def lo_que_se_paga(x):
    """El último precio. Si quedó afuera de lo que piden y ofrecen ahora, la punta más cercana: es a lo que se puede operar."""
    ultimo, compra, venta = x.get("c") or 0, x.get("px_bid") or 0, x.get("px_ask") or 0
    if compra and venta and compra <= venta < compra * 1.1:
        return min(max(ultimo, compra), venta)
    return ultimo


def ratio_vigente(c, real, equivale):
    """(cantidad de CEDEAR, acciones, día del cambio si es posterior a la lista), o None si no se puede confiar."""
    a, b = RATIOS[c]
    cerca = lambda f: abs(math.log(real / (equivale * b / a / f))) < LEJOS
    if cerca(1):
        return a, b, None
    f = 1
    for dia, x, _, _ in cartera.diaria(c + ".BA")[2]:
        if dia.isoformat() > AL:
            f *= x
            if cerca(f):
                n = a * f / b
                return (round(n), 1, dia.isoformat()) if n >= 1 else (1, round(1 / n), dia.isoformat())
    return None


def ver(s, ccl):
    """`ccl`: el dólar CCL, precio de venta."""
    c = codigo(s)
    if not c:
        return {}
    o = seguidas.original(c + ".BA", True)
    q = cotizar([o, "GGAL.BA", "BRLUSD=X", "EURUSD=X"])  # GGAL dice si la bolsa argentina está abierta
    accion, x = q.get(o) or {}, precios().get(c) or {}
    d = {"codigo": c, "original": o, "al": AL}
    if not ccl:
        return d | {"falta": "No llegó el dólar CCL."}
    if not accion.get("regularMarketPrice"):
        return d | {"falta": "Yahoo no tiene el precio de la acción original."}
    real = lo_que_se_paga(x)
    if not real:
        return d | {"falta": "Este CEDEAR no tiene precio en Buenos Aires."}
    p, m = accion["regularMarketPrice"], accion.get("currency")
    k = 1 if m == "USD" else (q.get(f"{m}USD=X") or {}).get("regularMarketPrice")
    if not k:
        return d | {"falta": "No llegó el tipo de cambio de la acción original."}
    try:
        r = ratio_vigente(c, real, p * k * ccl)
    except LookupError:
        r = None
    if not r:
        return d | {"falta": "El precio está muy lejos de la cuenta con el ratio de la lista de BYMA. Puede haber cambiado hace poco."}
    justo, ultimo = p * k * ccl * r[1] / r[0], x.get("c") or 0
    return d | {"ratio": r[:2], "cambio": r[2], "accion": p, "moneda": m, "usd": p * k, "ccl": ccl, "justo": justo, "real": real,
                "dif": (real / justo - 1) * 100, "ultimo": ultimo if ultimo and abs(ultimo / real - 1) > .01 else None,
                "poco": (x.get("q_op") or 0) < POCAS, "abierta": accion.get("marketState") == "REGULAR",
                "abierta_ba": (q.get("GGAL.BA") or {}).get("marketState") == "REGULAR"}
