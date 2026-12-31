"""Los datos de la sección Watch list: el último año y el próximo balance de cada instrumento. El precio llega en vivo.

El año sale de Yahoo, salvo en lo que cotiza en Buenos Aires: ahí da mínimos en cero y no registra los cambios de ratio
de los CEDEAR, así que se calcula con los cierres diarios, corregidos (cartera.diaria). El de los bonos y fondos argentinos sale de propios.py. También donde falte el mínimo (México). La lista la guarda seguidas.py.
"""
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from yfinance.data import YfData

import agenda
import cartera
import derivados
import fichas
import propios
import seguidas


def anio_calculado(s):
    """Mínimo, máximo y variación de un año, en acciones de hoy."""
    _, cierres, cambios = cartera.diaria(s)
    desde = date.today() - timedelta(days=365)
    propios = [(d, c / math.prod(f for dia, f, ajustado, _ in cambios if dia > d and not ajustado)) for d, c in cierres if d >= desde]
    if len(propios) < 20:
        return {}
    v = [c for _, c in propios]
    completo = propios[0][0] <= desde + timedelta(days=10)
    return {"min": min(v), "max": max(v), "anual": (v[-1] / v[0] - 1) * 100 if completo else None}


def de_yahoo(q):
    k = .01 if q.get("currency") in fichas.ENTERA else 1
    bajo, alto = q.get("fiftyTwoWeekLow"), q.get("fiftyTwoWeekHigh")
    return {"min": bajo * k if bajo and alto and bajo < alto else None, "max": alto * k if bajo and alto and bajo < alto else None,
            "anual": q.get("fiftyTwoWeekChangePercent")}


def armar(simbolos):
    cotiza, todos = {}, simbolos
    simbolos = [s for s in todos if not propios.es(s)]
    for i in range(0, len(simbolos), 100):
        r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(simbolos[i:i + 100])})
        cotiza |= {q["symbol"]: q for q in r["quoteResponse"]["result"]}
    if simbolos and not cotiza:
        raise RuntimeError("Yahoo no devolvió cotizaciones")

    def uno(s):
        if propios.es(s):
            try:
                return propios.anio(s)
            except Exception as e:
                print("Watch list:", s, repr(e)[:120], flush=True)
                return {}
        q = cotiza.get(s, {})
        d = {"tipo": q.get("quoteType", ""), "bolsa": q.get("fullExchangeName", "")}
        y = {} if s.endswith(".BA") else de_yahoo(q)
        if y.get("min") is None:
            try:
                y = anio_calculado(s) or y
            except Exception:
                pass  # sin historia no se inventa: la celda queda vacía
        return d | y
    with ThreadPoolExecutor(5) as p:
        return dict(zip(todos, p.map(uno, todos)))


def proximo(s):
    """{"dia", "firme"} del próximo balance, según la Agenda."""
    hoy = date.today().isoformat()
    x = next((x for x in sorted(agenda.balances.get(seguidas.original(s)) or [], key=lambda x: x["dia"]) if x["dia"] >= hoy and not x.get("pasada")), None)
    return x and {"dia": x["dia"], "firme": x["firme"]}


def ver():
    d = seguidas.ver()
    agenda.pedida.set()  # los balances salen de la Agenda
    ss = tuple(x["s"] for x in d["lista"])
    try:
        datos = fichas.recordar(("watch", ss), 300, lambda: armar(list(ss))) if ss else {}
        falla = False
    except Exception as e:
        print("Watch list:", repr(e)[:160], flush=True)
        datos, falla = {}, True
    for x in d["lista"]:
        x |= datos.get(x["s"], {}) | {"balance": proximo(x["s"]), "cotiza": derivados.unidad(x["s"]) or propios.unidad(x["s"])}
    return d | {"falla": falla, "balances": bool(agenda.estado["balances"]["ok"])}
