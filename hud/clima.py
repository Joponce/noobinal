"""Clima del mercado: cómo viene el S&P 500 por dentro, el VIX y qué sectores le ganan al índice.

El índice puede subir por unas pocas empresas gigantes; por eso se cuenta cuántas de las 500 están sobre su promedio de 200
ruedas, cuántas tocan su máximo o su mínimo del año y cuántas subieron en la rueda. Los sectores se miden con los fondos
SPDR, que siguen a las empresas de cada uno, sin dividendos. Todo sale de Yahoo Finance.
Muestra los datos por separado: no los junta en un puntaje ni dice si conviene comprar.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pandas as pd
from yfinance.data import YfData

import movidas
import seguidas

SP, VIX = "^GSPC", "^VIX"
FONDOS = {"XLK": "Technology", "XLF": "Financial Services", "XLV": "Healthcare", "XLY": "Consumer Cyclical", "XLP": "Consumer Defensive", "XLE": "Energy",
          "XLI": "Industrials", "XLB": "Basic Materials", "XLU": "Utilities", "XLRE": "Real Estate", "XLC": "Communication Services"}
PLAZOS = {"1m": 1, "3m": 3, "6m": 6, "1a": 12}  # meses
MINIMAS = 400  # empresas con dato para poder contar


def cierres(simbolos):
    """Cierres diarios de dos años: una columna por símbolo."""
    def tanda(l):
        r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/spark", params={"symbols": ",".join(l), "range": "2y", "interval": "1d"})
        salida = {}
        for x in r["spark"]["result"]:
            d = x["response"][0]
            huso = timezone(timedelta(seconds=d["meta"].get("gmtoffset") or 0))
            salida[x["symbol"]] = {datetime.fromtimestamp(t, huso).date().isoformat(): c for t, c in zip(d.get("timestamp") or [], d["indicators"]["quote"][0].get("close") or []) if c}
        return salida
    junto = {}
    with ThreadPoolExecutor(3) as p:
        for x in p.map(tanda, [simbolos[i:i + 20] for i in range(0, len(simbolos), 20)]):
            junto |= {s: pd.Series(d, dtype=float) for s, d in x.items() if d}
    return pd.DataFrame(junto).sort_index()


def historia():
    """Lo que no cambia durante el día: se vuelve a pedir cada hora."""
    def traer():
        sp = [s for s in movidas.sectores()]
        d = cierres([SP, VIX, *FONDOS, *sp])
        ruedas = d[SP].dropna().index
        e = d.reindex(columns=sp).loc[ruedas].ffill(limit=3)
        media = e.rolling(200).mean()
        con = media.notna() & e.notna()
        sobre = ((e > media) & con).sum(axis=1) / con.sum(axis=1).where(con.sum(axis=1) >= MINIMAS) * 100
        sobre = sobre.dropna()[-252:]
        if len(sobre) < 100:
            raise RuntimeError("Yahoo devolvió pocas historias")
        return {"sobre": sobre, "vix": d[VIX].dropna()[-252:], "fondos": d[[SP, *FONDOS]].loc[ruedas].ffill(), "empresas": e}
    return movidas.recordar(("clima",), 3600, traer)


def hace(serie, meses):
    """El valor de hace tantos meses, o del último día hábil anterior."""
    corte = (pd.Timestamp(serie.index[-1]) - pd.DateOffset(months=meses)).date().isoformat()
    antes = serie[:corte].dropna()
    return float(antes.iloc[-1]) if len(antes) else None


def empresa(s, cotiza):
    q = cotiza[s]
    return [s, seguidas.pelado(q.get("displayName") or q.get("longName") or q.get("shortName") or s)]


def mas_grandes(simbolos, cotiza):
    """Las tres más grandes; las que tienen dos clases de acciones (Alphabet) van una sola vez."""
    r = {}
    for s in simbolos:
        r.setdefault(empresa(s, cotiza)[1], s)
    return [[s, n] for n, s in list(r.items())[:3]]


def ver():
    cotiza, sectores = movidas.cotizar(), movidas.sectores()
    todas = {s: q for s in sectores if (q := cotiza.get(s)) and q.get("regularMarketPrice")}
    if len(todas) < MINIMAS or SP not in cotiza:
        raise RuntimeError("Yahoo devolvió pocas cotizaciones")
    ultima, abierta = movidas.rueda(cotiza[SP])
    dia = ultima.date().isoformat()
    # las que no operaron en la última rueda no cuentan para lo del día
    hoy = {s: q for s, q in todas.items() if movidas.rueda(q)[0].date().isoformat() == dia}
    h = historia()
    con = [(s, q["regularMarketPrice"] > q["twoHundredDayAverage"]) for s, q in todas.items() if q.get("twoHundredDayAverage")]
    pct = [q.get("regularMarketChangePercent") or 0 for q in hoy.values()]
    por_valor = lambda l: sorted(l, key=lambda s: -(cotiza[s].get("marketCap") or 0))
    maximos = por_valor(s for s, q in hoy.items() if q.get("fiftyTwoWeekHigh") and max(q.get("regularMarketDayHigh") or 0, q["regularMarketPrice"]) >= q["fiftyTwoWeekHigh"])
    minimos = por_valor(s for s, q in hoy.items() if q.get("fiftyTwoWeekLow") and 0 < min(q.get("regularMarketDayLow") or 9e9, q["regularMarketPrice"]) <= q["fiftyTwoWeekLow"])

    sobre = h["sobre"][h["sobre"].index < dia]
    ahora = sum(x for _, x in con) / len(con) * 100
    marcha = [*sobre.items(), (dia, ahora)][-252:]
    q = cotiza.get(VIX) or {}
    vix = h["vix"]
    if q.get("regularMarketPrice"):
        vix = pd.concat([vix[vix.index < movidas.rueda(q)[0].date().isoformat()], pd.Series({movidas.rueda(q)[0].date().isoformat(): q["regularMarketPrice"]})])[-252:]

    f, filas = h["fondos"], []
    arriba = dict(con)
    base = {k: hace(f[SP], m) for k, m in PLAZOS.items()}
    fin = float(f[SP].iloc[-1])
    for x, sector in FONDOS.items():
        cambia = {}
        for k, m in PLAZOS.items():
            antes = hace(f[x], m)
            if antes and base[k]:
                cambia[k] = round((float(f[x].iloc[-1]) / antes - 1) * 100, 2)
        propias = [s for s in todas if sectores[s][0] == sector]
        medidas = [arriba[s] for s in propias if s in arriba]
        filas.append({"n": movidas.SECTORES[sector], "fondo": x, "cambia": cambia, "sobre": round(sum(medidas) / len(medidas) * 100) if medidas else None, "cuantas": len(propias),
                      "grandes": mas_grandes(por_valor(propias), cotiza)})
    return {"dia": dia, "abierta": abierta, "indice": round(cotiza[SP].get("regularMarketChangePercent") or 0, 2), "suben": sum(v > 0 for v in pct), "bajan": sum(v < 0 for v in pct),
            "empresas": len(con), "sobre": sum(x for _, x in con), "marcha": [[d, round(float(v), 1)] for d, v in marcha],
            "hace_mes": round(hace(pd.Series(dict(marcha)), 1) or 0, 1), "hace_anio": round(float(marcha[0][1]), 1),
            "maximos": [empresa(s, cotiza) for s in maximos], "minimos": [empresa(s, cotiza) for s in minimos],
            "vix": {"hoy": round(float(vix.iloc[-1]), 2), "menor": round(float((vix < vix.iloc[-1]).mean() * 100)), "medio": round(float(vix.median()), 1), "marcha": [[d, round(float(v), 2)] for d, v in vix.items()]},
            "sectores": filas, "sp": {k: round((fin / v - 1) * 100, 2) for k, v in base.items() if v}, "al": str(f.index[-1])}
