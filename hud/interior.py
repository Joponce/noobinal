"""Qué hay adentro de un fondo que cotiza (ETF): en qué invierte, las diez cosas que más pesan, los sectores y cuánto cobra por año.

Todo sale de Yahoo Finance, que da solo las diez primeras y actualiza cada tanto, no todos los días. Un CEDEAR de un fondo se mira con el
fondo original. Lo que Yahoo no trae se omite: los fondos europeos, por ejemplo, vienen sin el costo.

Cuánto ganó se calcula con los cierres ajustados por dividendos. Yahoo publica los suyos, pero cerrados a fin del mes anterior aunque les pone
una fecha más nueva; comprobado el 30/12/2026 con cinco fondos: a esa misma fecha, la cuenta de acá da casi lo mismo.
"""
import json
import time
from datetime import datetime, timezone

from yfinance.data import YfData

import fichas
import movidas
import seguidas

COSAS = [("stockPosition", "acciones"), ("bondPosition", "bonos"), ("cashPosition", "efectivo"), ("preferredPosition", "preferidas"), ("convertiblePosition", "convertibles"), ("otherPosition", "otros")]


ETFS = json.loads((fichas.AQUI / "etfs.json").read_text(encoding="utf-8"))
MES, ANIO = 30.44 * 86400, 365.25 * 86400


def yahoo(ruta, **p):
    return YfData().get_raw_json("https://query1.finance.yahoo.com/" + ruta, params=p)


def cotizar(simbolos):
    if not simbolos:
        return {}
    return {q["symbol"]: q for q in yahoo("v7/finance/quote", symbols=",".join(simbolos))["quoteResponse"]["result"]}


def es_fondo(s, tipo=None):
    """`tipo`: lo que Yahoo dice de ese símbolo. De los CEDEAR dice siempre que son acciones: hay que mirar el original."""
    if tipo in ("ETF", "MUTUALFUND"):
        return True
    o = seguidas.original(s)
    if o == s:
        return False
    try:
        return fichas.recordar(("tipo", o), 86400, lambda: cotizar([o]).get(o, {}).get("quoteType")) in ("ETF", "MUTUALFUND")
    except Exception as e:
        print("Fondos por dentro:", s, repr(e)[:120], flush=True)
        return False


def ganancias(o):
    """Lo que ganó hasta el último cierre, con los dividendos adentro: [[plazo en años, total %, % por año]] y desde cuándo cotiza."""
    r = yahoo("v8/finance/chart/" + o, range="11y", interval="1d")["chart"]["result"][0]
    f = [(t, v) for t, v in zip(r.get("timestamp") or [], r["indicators"]["adjclose"][0].get("adjclose") or []) if v]
    salida = []
    if len(f) > 5 and time.time() - f[-1][0] < 15 * 86400:
        fin = f[-1]
        for a in (1 / 12, 1, 3, 5, 10):
            corte = fin[0] - (MES if a < 1 else a * ANIO)
            if f[0][0] > corte + 4 * 86400:
                break
            antes = [x for x in f if x[0] <= corte + 43200] or f[:1]
            g = fin[1] / antes[-1][1]
            salida.append([round(a, 2), round((g - 1) * 100, 2), round((g ** (1 / a) - 1) * 100, 2) if a > 1 else None])
    primera = r["meta"].get("firstTradeDate")
    return {"gano": salida, "hasta": datetime.fromtimestamp(f[-1][0], timezone.utc).date().isoformat() if f else None, "primera": primera}


def ver(s):
    o = seguidas.original(s)

    def hacer():
        r = yahoo("v10/finance/quoteSummary/" + o, modules="topHoldings,fundProfile,summaryDetail,price,defaultKeyStatistics,assetProfile")["quoteSummary"]["result"]
        if not r or not r[0].get("topHoldings"):
            raise LookupError(f"Yahoo no informa qué hay adentro de {o}")
        return r[0]
    d = fichas.recordar(("interior", o), 12 * 3600, hacer)
    t, f = d["topHoldings"], d.get("fundProfile") or {}
    n = lambda x, k: movidas.crudo(d, x, k)
    crudo = lambda x: x.get("raw") if isinstance(x, dict) else x
    tiene = [[k, v] for c, k in COSAS if (v := crudo(t.get(c))) and v > .0005]
    lista = [{"s": x.get("symbol") or "", "n": x.get("holdingName") or x.get("symbol") or "", "p": crudo(x.get("holdingPercent")) or 0} for x in t.get("holdings") or []]
    precios = fichas.recordar(("interior-hoy", o), 60, lambda: cotizar([x["s"] for x in lista if fichas.SIMBOLO.match(x["s"])]))
    for x in lista:  # Yahoo escribe mal algunos (ITUB4 sin .SA): los que no cotizan van sin enlace
        q = precios.get(x["s"])
        x["ficha"] = bool(q and q.get("regularMarketPrice"))
        x["pct"] = q.get("regularMarketChangePercent") if x["ficha"] else None
    if (crudo(t.get("stockPosition")) or 0) < .5:  # en los de bonos, Yahoo llena los sectores con cualquier cosa
        t = {**t, "sectorWeightings": []}
    if sum(x["p"] for x in lista) < .02:  # solo figura el efectivo
        lista = []
    costo = crudo(((f.get("feesExpensesInvestment") or {}).get("annualReportExpenseRatio")))
    otros = crudo(((f.get("feesExpensesInvestmentCat") or {}).get("annualReportExpenseRatio")))
    try:
        g = fichas.recordar(("interior-gano", o), 1800, lambda: ganancias(o))
    except Exception as e:
        print("Fondos por dentro, ganancias:", o, repr(e)[:120], flush=True)
        g = {"gano": [], "hasta": None, "primera": None}
    nacio = min((x for x in (n("defaultKeyStatistics", "fundInceptionDate"), g["primera"]) if x), default=None)
    pe = crudo((t.get("equityHoldings") or {}).get("priceToEarnings"))  # Yahoo lo da al revés: ganancia sobre precio
    return {**g, "que": (ETFS.get(o) or {}).get("que"), "nacio": datetime.fromtimestamp(nacio, timezone.utc).date().isoformat() if nacio else None,
            "pe": round(1 / pe, 1) if pe and .005 < pe < 1 and (crudo(t.get("stockPosition")) or 0) > .5 else None, "rinde": n("summaryDetail", "yield") or None,
            "descripcion": (d.get("assetProfile") or {}).get("longBusinessSummary") or (d.get("assetProfile") or {}).get("description"),
            "s": s, "original": o, "nombre": (d.get("price") or {}).get("longName") or o, "tiene": tiene, "lista": [x for x in lista if x["p"]],
            "sectores": sorted(([k, v] for x in t.get("sectorWeightings") or [] for k, w in x.items() if (v := crudo(w)) and v > .0005), key=lambda x: -x[1]),
            "costo": costo or None, "costo_grupo": otros or None, "tamano": n("summaryDetail", "totalAssets"), "moneda": (d.get("price") or {}).get("currency") or "USD",
            "familia": f.get("family"), "tipo": f.get("categoryName"), "calidad": sorted(([k, v] for x in t.get("bondRatings") or [] for k, w in x.items() if k != "us_government" and (v := crudo(w)) and v > .0005), key=lambda x: -x[1])}
