"""¿Vale lo que cuesta?: cuatro comparaciones para mirar el precio de una acción. No da un veredicto.

  1. El precio contra su propia historia: promedios de 50 y 200 ruedas y distancia al máximo del año.
  2. El precio contra su sector: cuántas veces se paga la ganancia esperada, contra la mediana de su sector en el S&P 500.
  3. Lo que ganó contra lo que los analistas esperaban, en los últimos cuatro trimestres.
  4. Lo que se espera que gane, y cuánto cambió esa estimación en 30 y 90 días.

Todo sale de Yahoo. Las argentinas y las brasileñas usan las estimaciones de su acción en Nueva York, en dólares: las que Yahoo tiene en
pesos mezclan monedas y quedan viejas con la inflación. El sector de cada empresa del S&P 500 sale de datos/.
"""
import time
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from statistics import median

import yfinance as yf

import cartera
import fichas
import movidas
import sec
import seguidas

RUEDAS = 252  # las de un año
MINIMAS = 8   # empresas del sector con dato para poder comparar


def serie(s):
    """Los cierres de dos años, en acciones de hoy: a los CEDEAR les corrige los cambios de ratio, que Yahoo no registra."""
    def traer():
        t = yf.Ticker(s)
        c = t.history(period="2y", interval="1d", auto_adjust=False)["Close"].dropna()
        if s.endswith(".BA"):
            for dia, f, ajustado, _ in cartera.diaria(s)[2]:
                if not ajustado:
                    c[c.index.date < dia] /= f
        return c * (.01 if (t.history_metadata or {}).get("currency") in fichas.ENTERA else 1)
    return movidas.recordar(("serie", s), 1800, traer).copy()


def precios(s):
    """[[hora, cierre, promedio de 50, promedio de 200]] del último año."""
    c = serie(s)
    n = lambda v: None if v != v else round(float(v), 4)
    return [[int(i.timestamp()), n(v), n(a), n(b)] for i, v, a, b in zip(c.index, c, c.rolling(50).mean(), c.rolling(200).mean())][-RUEDAS:]


def por_ganancia(q):
    """Cuántas veces se paga la ganancia esperada: solo si precio y estimación están en la misma moneda y hay ganancia."""
    v = q.get("forwardPE")
    return v if v and 0 < v < 1000 else None


def sector_de(info, cotiza, propias):
    """La mediana del sector, sin contar a la propia empresa, y la del S&P 500 entero."""
    mapa = movidas.sectores()
    todas = sorted(v for s in mapa if (v := por_ganancia(cotiza.get(s, {}))))
    del_sector = sorted(v for s, x in mapa.items() if x[0] == info.get("sector") and s not in propias and (v := por_ganancia(cotiza.get(s, {}))))
    if len(todas) < 100:
        return None
    r = {"sp": round(median(todas), 2), "n_sp": len(todas)}
    if len(del_sector) >= MINIMAS:
        r |= {"mediana": round(median(del_sector), 2), "n": len(del_sector), "_lista": del_sector}
    return r


def estimaciones(a):
    salida = []
    for x in (a.get("earningsTrend") or {}).get("trend") or []:
        hoy = movidas.crudo(x, "epsTrend", "current")
        if x.get("period") in ("0y", "+1y") and hoy is not None and x.get("endDate"):
            salida.append({"cierra": x["endDate"], "hoy": hoy, "hace30": movidas.crudo(x, "epsTrend", "30daysAgo"), "hace90": movidas.crudo(x, "epsTrend", "90daysAgo"),
                           "analistas": movidas.crudo(x, "earningsEstimate", "numberOfAnalysts"), "suben": movidas.crudo(x, "epsRevisions", "upLast30days"), "bajan": movidas.crudo(x, "epsRevisions", "downLast30days"),
                           "moneda": x["epsTrend"].get("epsTrendCurrency") or x["earningsEstimate"].get("earningsCurrency")})
    return salida


def trimestres(a):
    filas = [{"cierra": h["quarter"]["fmt"], "gano": movidas.crudo(h, "epsActual"), "espera": movidas.crudo(h, "epsEstimate"), "moneda": h.get("currency")}
             for h in (a.get("earningsHistory") or {}).get("history") or [] if (h.get("quarter") or {}).get("raw", 0) > time.time() - 500 * 86400]
    filas = [f for f in filas if f["gano"] is not None and f["espera"] is not None]
    return filas if len(filas) >= 2 else []


def ver(s):
    info = fichas.ficha(s)["info"]
    # de dónde salen las estimaciones: la propia acción, la original si es un CEDEAR, o la que cotiza en Nueva York
    u = seguidas.original(s)
    if u.endswith((".BA", ".SA")):
        u = sec.simbolo(u) or (u if u.endswith(".SA") else None)
    with ThreadPoolExecutor(3) as p:
        serie, cot = p.submit(precios, s), p.submit(movidas.cotizar)
        a = p.submit(movidas.analistas, u) if u else None
        fallas = []

        def sacar(f, que, vacio):
            try:
                return f.result() if f else vacio
            except Exception as e:
                fallas.append(que)
                print("Vale:", s, que, repr(e)[:120], flush=True)
                return vacio
        serie, cotiza, a = sacar(serie, "precios", []), sacar(cot, "sector", {}), sacar(a, "analistas", {})
    # la bolsa donde cotiza y las estimaciones pueden estar en monedas distintas (Vale: reales y dólares): ahí se usa Nueva York
    esp = estimaciones(a)
    precio = movidas.crudo(a, "financialData", "currentPrice")
    moneda = info["currency"] if u == s else (cotiza.get(u) or {}).get("currency") or (fichas.ficha(u)["info"]["currency"] if u else None)
    if u and moneda in fichas.ENTERA:
        moneda, precio = fichas.ENTERA[moneda], precio and precio / 100
    otra = sec.simbolo(s) if esp and esp[-1]["moneda"] != moneda else None
    if otra and otra != u:
        try:
            b = movidas.analistas(otra)
            q = fichas.ficha(otra)["info"]
            if estimaciones(b) and estimaciones(b)[-1]["moneda"] == q["currency"]:
                u, a, esp, moneda, precio = otra, b, estimaciones(b), q["currency"], movidas.crudo(b, "financialData", "currentPrice")
        except Exception as e:
            print("Vale:", otra, repr(e)[:120], flush=True)
    veces = None
    if esp and precio and esp[-1]["moneda"] == moneda:
        veces = {"valor": round(precio / esp[-1]["hoy"], 2) if esp[-1]["hoy"] > 0 else None, "cierra": esp[-1]["cierra"]}
    comp = sector_de(info, cotiza, {s, u, seguidas.original(s)})
    if comp and "_lista" in comp:
        l = comp.pop("_lista")
        if veces and veces["valor"]:
            comp["mas_baratas"] = bisect_left(l, veces["valor"])
    metas = {k: movidas.crudo(a, "financialData", c) for k, c in (("baja", "targetLowPrice"), ("media", "targetMeanPrice"), ("alta", "targetHighPrice"), ("n", "numberOfAnalystOpinions"))}
    if moneda and (cotiza.get(u) or {}).get("currency") in fichas.ENTERA:
        metas |= {k: metas[k] and metas[k] / 100 for k in ("baja", "media", "alta")}
    return {"s": s, "de": u if u != s else None, "moneda": info["currency"], "moneda_estimada": moneda, "sector": info.get("sector"), "precios": serie, "veces": veces, "comparacion": comp,
            "estimaciones": esp if not esp or esp[-1]["moneda"] == moneda or u == s else [], "trimestres": trimestres(a),
            "metas": metas | {"precio": precio} if metas["media"] and precio and (metas["n"] or 0) >= 3 else None, "fallas": fallas}
