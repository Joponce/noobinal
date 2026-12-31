"""El análisis de la cartera cargada en Portafolio: contra el S&P 500, por sector, en los peores momentos y qué se mueve junto.

Todo en dólares y con cierres diarios, sin dividendos, como el resto de Noobinal. Los pesos se pasan al CCL de cada día
(api.argentinadatos.com, de los mismos autores que dolarapi), porque es el dólar con el que se forman los precios de los CEDEAR.
Un CEDEAR se sigue con la acción original, que tiene más historia y no tiene saltos por cambios de ratio.
Describe lo que ya pasó: no anticipa, no pone puntajes y no dice qué comprar ni vender.
"""
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from math import prod

import pandas as pd
import requests
import yfinance as yf
from yfinance.data import YfData

import cartera
import fichas
import mapa
import movidas
import seguidas

SP = "^GSPC"
ANIOS = 5           # hasta cuánto se mira para atrás en los peores momentos
MINIMO = 365        # días de historia para entrar en esa cuenta
JUNTAS = 3          # años de semanas para ver qué se mueve parecido
SEMANAS = 26        # menos que esto no alcanza para comparar dos
MAYORES = 12        # de cuántas empresas se comparan los pares
CLASES = {"ETF": "fondos", "MUTUALFUND": "fondos", "CRYPTOCURRENCY": "criptomonedas"}


def serie(pares):
    x = pd.Series(dict(pares), dtype=float)
    x.index = pd.to_datetime(x.index)
    return x[x > 0].sort_index()


def ccl():
    """El dólar CCL de cada día desde 2013: promedio entre compra y venta."""
    def traer():
        r = requests.get("https://api.argentinadatos.com/v1/cotizaciones/dolares/contadoconliqui", headers={"User-Agent": "hud-mercado/1.0"}, timeout=20)
        r.raise_for_status()
        x = serie((d["fecha"], (d["compra"] + d["venta"]) / 2) for d in r.json() if d.get("compra") and d.get("venta"))
        if len(x) < 1000:
            raise RuntimeError("argentinadatos devolvió pocos días")
        return x
    return fichas.recordar("ccl_historico", 3 * 3600, traer)


def dolares(moneda):
    """Cuántos dólares vale una unidad de la moneda, cada día. None si es el dólar."""
    if moneda == "USD":
        return None
    if moneda == "ARS":
        return 1 / ccl()
    return serie(cartera.diaria(f"{moneda}USD=X")[1])


def en_dolares(precios, moneda):
    k = dolares(moneda)
    if k is None:
        return precios
    return (precios * k.reindex(k.index.union(precios.index)).ffill().reindex(precios.index)).dropna()


def precios(s):
    """(moneda, cierres en acciones de hoy)."""
    moneda, cierres, cambios = cartera.diaria(s)
    faltan = [(d, f) for d, f, ajustado, _ in cambios if not ajustado]
    return moneda, serie((d, c / prod(f for dia, f in faltan if dia > d)) for d, c in cierres)


def el_dia(x, dia):
    """El valor de ese día o del último anterior; None si todavía no había."""
    i = bisect_right(x.index, pd.Timestamp(dia))
    return float(x.iloc[i - 1]) if i else None


def clase(s, q):
    """El sector, en palabras."""
    if q.get("quoteType") in CLASES:
        return CLASES[q["quoteType"]]
    k = movidas.sectores().get(s, (None,))[0] or mapa.SECTOR.get(s) or mapa.SECTOR.get(s + ".BA")
    if not k:
        try:
            k = fichas.recordar(("sector", s), 7 * 86400, lambda: yf.Ticker(s).info.get("sector") or "")
        except Exception:
            k = ""
    return movidas.SECTORES.get(k, "sin clasificar")


def semanal(x):
    return x.resample("W-FRI").last()


def caida(x):
    """La peor baja desde un máximo: (cuánto, día del máximo, día del piso, día en que se recuperó o None)."""
    abajo = x / x.cummax() - 1
    piso = abajo.idxmin()
    alto = x[:piso].idxmax()
    despues = x[piso:][x[piso:] >= x[alto]]
    dia = lambda t: t.date().isoformat()
    return {"pct": float(abajo.min()) * 100, "desde": dia(alto), "hasta": dia(piso), "vuelta": dia(despues.index[0]) if len(despues) else None}


def movimiento(r):
    """`r`: lo que cambió cada día. Una semana común, la peor y la peor caída."""
    x = (1 + r).cumprod()
    s = semanal(x).pct_change().dropna()
    return {"comun": float(s.abs().median()) * 100, "peor": float(s.min()) * 100, "peor_dia": s.idxmin().date().isoformat(), "caida": caida(x)}


def contra_indice(compras, series, ahora, sp):
    """Lo que se puso en cada compra con fecha, lo que vale hoy y lo que valdría en el S&P 500. Con la marcha semana a semana."""
    usa, afuera = [], []
    for c in compras:
        dia, k = c["fecha"] and date.fromisoformat(c["fecha"]), None
        if dia:
            tabla = dolares(c["moneda"])
            k, antes = 1 if tabla is None else el_dia(tabla, dia), el_dia(sp, dia)
        if not dia or not k or not antes:
            afuera.append(c["nombre"])
            continue
        puesto = c["costo"] * c["cantidad"] * k
        usa.append({"dia": pd.Timestamp(dia), "puesto": puesto, "hoy": c["valor"], "sp": puesto / antes, "o": c["o"]})
    if not usa:
        return {"afuera": list(dict.fromkeys(afuera))}
    desde, hasta = min(c["dia"] for c in usa), max(sp.index[-1], *(series[c["o"]].index[-1] for c in usa))
    largo = (hasta - desde).days
    dias = pd.date_range(desde, hasta, freq="D" if largo < 200 else "7D").union([hasta])
    dias = dias[(dias.dayofweek < 5) | (dias == hasta)] if largo < 200 else dias
    en = lambda x: x.reindex(x.index.union(dias)).ffill().reindex(dias)
    marcha = pd.DataFrame(0., index=dias, columns=["puesto", "cartera", "sp"])
    referencia = en(sp)
    for c in usa:  # la marcha usa la acción original y termina justo en lo que vale hoy
        x, ya = en(series[c["o"]]), dias >= c["dia"]
        marcha.loc[ya, "puesto"] += c["puesto"]
        marcha.loc[ya, "cartera"] += (c["hoy"] * x / ahora[c["o"]])[ya].fillna(c["puesto"])
        marcha.loc[ya, "sp"] += (c["sp"] * referencia)[ya]
    puesto, hoy, indice = sum(c["puesto"] for c in usa), sum(c["hoy"] for c in usa), sum(c["sp"] for c in usa) * float(sp.iloc[-1])
    return {"puesto": puesto, "hoy": hoy, "sp": indice, "desde": desde.date().isoformat(), "compras": len(usa), "afuera": list(dict.fromkeys(afuera)),
            "marcha": [[d.date().isoformat(), round(a, 2), round(b, 2), round(c, 2)] for d, a, b, c in marcha.itertuples()]}


def peores(pesos, series, sp, nombres):
    """Qué habría pasado con el reparto de hoy, mantenido siempre igual, en los últimos años."""
    hoy = sp.index[-1]
    viejas = {o: w for o, w in pesos.items() if (hoy - series[o].index[0]).days >= MINIMO}
    nuevas = [nombres[o] for o in pesos if o not in viejas]
    if not viejas or sum(viejas.values()) < .5:
        return {"nuevas": nuevas}
    primera = {o: series[o].index[0] for o in viejas}
    desde = max(hoy - pd.DateOffset(years=ANIOS), *primera.values())
    juntas = pd.DataFrame({o: series[o] for o in viejas} | {SP: sp}).sort_index().ffill()[desde:]
    juntas = juntas[juntas.index.dayofweek < 5].dropna()
    r = juntas.pct_change().dropna()
    total = sum(viejas.values())
    corta = max(primera, key=primera.get)
    return {"desde": juntas.index[0].date().isoformat(), "nuevas": nuevas, "parte": total * 100,
            "corta": nombres[corta] if primera[corta] == desde else None,
            "cartera": movimiento(sum(r[o] * w / total for o, w in viejas.items())), "sp": movimiento(r[SP])}


def parecidas(pesos, series, nombres):
    """Qué pares se mueven igual, semana a semana, y cuánto explica cada una de los vaivenes de la cartera."""
    mayores = sorted(pesos, key=pesos.get, reverse=True)[:MAYORES]
    s = pd.DataFrame({o: semanal(series[o]) for o in mayores}).ffill().pct_change(fill_method=None)
    s = s[s.index > s.index[-1] - pd.DateOffset(years=JUNTAS)]
    con = [o for o in mayores if s[o].count() >= SEMANAS]
    pares = []
    for i, a in enumerate(con):
        for b in con[i + 1:]:
            v = s[a].corr(s[b], min_periods=SEMANAS)
            if v == v:
                pares.append({"a": nombres[a], "b": nombres[b], "v": round(float(v), 2)})
    pares.sort(key=lambda p: -p["v"])
    riesgo = None
    x = s[con].dropna()
    if len(con) == len(pesos) > 1 and len(x) >= SEMANAS:
        w = pd.Series({o: pesos[o] for o in con})
        cov = x.cov() @ w
        total = float(w @ cov)
        if total > 0:
            aporta = w * cov / total
            mas = aporta.idxmax()
            riesgo = {"nombre": nombres[mas], "peso": float(w[mas]) * 100, "aporta": min(float(aporta[mas]) * 100, 100)}
    return {"pares": pares, "riesgo": riesgo, "cortas": [nombres[o] for o in mayores if o not in con], "comparadas": len(con), "total": len(pesos)}


def armar(compras):
    con, sin_cantidad = [c for c in compras if c["cantidad"]], list(dict.fromkeys(c["nombre"] for c in compras if not c["cantidad"]))
    if not con:
        return {"vacia": True, "sin_cantidad": sin_cantidad}
    simbolos = list(dict.fromkeys(c["s"] for c in con))
    origen = {s: seguidas.original(s) for s in simbolos}

    def traer(s):
        try:
            return s, precios(s)
        except Exception as e:
            print("Análisis:", s, repr(e)[:120], flush=True)
            return s, None
    with ThreadPoolExecutor(5) as p:
        crudos = dict(p.map(traer, {*simbolos, *origen.values(), SP}))
    if not crudos[SP]:
        raise RuntimeError("no llegó el S&P 500")
    sp, series, sin_precio, tengo = crudos[SP][1], {}, [], []
    for c in con:
        s, o = c["s"], origen[c["s"]]
        if not crudos[s]:
            sin_precio.append(c["nombre"])
            continue
        if not crudos[o]:
            o = origen[s] = s  # sin la original, se sigue con el propio CEDEAR
        try:
            if o not in series:
                series[o] = en_dolares(crudos[o][1], crudos[o][0])
            moneda, x = crudos[s]
            k = dolares(moneda)
        except LookupError:
            sin_precio.append(c["nombre"])
            continue
        valor = float(x.iloc[-1]) * c["cantidad"] * (1 if k is None else float(k.iloc[-1]))
        tengo.append({**c, "o": o, "moneda": moneda, "valor": valor})
    if not tengo:
        raise RuntimeError("no llegó ningún precio")
    total = sum(c["valor"] for c in tengo)
    pesos, nombres, sectores = {}, {}, {}
    for c in tengo:
        pesos[c["o"]] = pesos.get(c["o"], 0) + c["valor"] / total
        nombres.setdefault(c["o"], c["nombre"].replace(" (CEDEAR)", ""))
    r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(pesos)})
    q = {x["symbol"]: x for x in r["quoteResponse"]["result"]}
    for o, w in pesos.items():
        x = sectores.setdefault(clase(o, q.get(o, {})), {"pct": 0, "de": []})
        x["pct"] += w * 100
        x["de"].append([nombres[o], w * 100])
    for x in sectores.values():
        x["de"].sort(key=lambda y: -y[1])
    return {"total": total, "empresas": sorted(([nombres[o], w * 100] for o, w in pesos.items()), key=lambda x: -x[1]),
            "sectores": sorted(({"n": k, **x} for k, x in sectores.items()), key=lambda x: -x["pct"]),
            "indice": contra_indice(tengo, series, {o: float(x.iloc[-1]) for o, x in series.items()}, sp),
            "peores": peores(pesos, series, sp, nombres), "juntas": parecidas(pesos, series, nombres), "hasta": sp.index[-1].date().isoformat(),
            "sin_cantidad": sin_cantidad, "sin_precio": list(dict.fromkeys(sin_precio)), "fondos": any(x in ("fondos",) for x in sectores)}


def ver():
    compras, aparte = cartera.de_yahoo()
    clave = tuple((c["s"], c["cantidad"], c["costo"], c["fecha"], c["nombre"]) for c in compras)
    return {**fichas.recordar(("analisis", clave), 1800, lambda: armar(compras)), "aparte": aparte}
