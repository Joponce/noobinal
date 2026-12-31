"""Los avisos de la watch list: qué le pasa hoy a cada cosa que sigue el usuario.

  balance      presenta su balance dentro de los próximos siete días (Agenda)
  maximo/minimo  el último precio supera a todos los cierres del año anterior, por arriba o por abajo
  movimiento   se movió 1,5% o más y al menos el doble de lo que se mueve un día común
  volumen      se operó al menos una vez y media lo habitual (volumen.py)
  promedio     cruzó su promedio de 200 ruedas, después de diez o más del otro lado
  directivos   un directivo compró acciones en los últimos siete días, si ya se leyeron de la SEC

Son hechos, no consejos: un aviso no dice si conviene comprar o vender.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pandas as pd
from yfinance.data import YfData

import agenda
import clima
import directivos
import movidas
import propios
import sec
import seguidas
import vale
import volumen
import watch

DIAS_BALANCE = 7
ORDEN = {"balance": 0, "movimiento": 1, "maximo": 2, "minimo": 2, "promedio": 3, "volumen": 4, "directivos": 5}


def historias(simbolos):
    """{símbolo: cierres de dos años}. De Buenos Aires, de a uno, para corregir los cambios de ratio."""
    def traer():
        r, afuera = {}, [s for s in simbolos if not s.endswith(".BA")]
        if afuera:
            d = clima.cierres(afuera)
            r = {s: d[s].dropna() for s in d}

        def uno(s):
            try:
                c = vale.serie(s)
                return s, pd.Series(c.values, index=[i.date().isoformat() for i in c.index])
            except Exception as e:
                print("Avisos:", s, repr(e)[:120], flush=True)
                return s, None
        with ThreadPoolExecutor(5) as p:
            r |= {s: c for s, c in p.map(uno, [s for s in simbolos if s.endswith(".BA")]) if c is not None}
        return r
    return movidas.recordar(("avisos-historia", simbolos), 1800, traer)


def del_precio(c, p, pct, dia):
    """Lo que se ve comparando el precio de ahora con los cierres anteriores."""
    antes, r = c[c.index < dia], []
    if len(antes) < 60:
        return r
    comun = antes[-61:].pct_change().abs().median() * 100
    if abs(pct) >= max(1.5, 2 * comun):
        r.append({"tipo": "movimiento", "pct": round(pct, 2), "comun": round(float(comun), 2)})
    if len(antes) >= 240:
        anio = antes[-252:]
        if p > anio.max():
            r.append({"tipo": "maximo"})
        elif p < anio.min():
            r.append({"tipo": "minimo"})
        media = antes.rolling(200).mean().dropna()
        lado = (antes[media.index] > media)[-10:]
        ahora = p > (antes[-199:].sum() + p) / 200
        if len(lado) == 10 and lado.nunique() == 1 and bool(lado.iloc[-1]) != bool(ahora):
            r.append({"tipo": "promedio", "arriba": bool(ahora)})
    return r


def armar():
    lista = [x for x in seguidas.ver()["lista"] if not propios.es(x["s"])]
    ss = tuple(x["s"] for x in lista)
    if not ss:
        return {"lista": [], "falla": False}
    agenda.pedida.set()
    cotiza, falla = dict(movidas.cotizar()), False
    if otros := [s for s in ss if s not in cotiza]:
        r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(otros)})
        cotiza |= {q["symbol"]: q for q in r["quoteResponse"]["result"]}
    try:
        historia = historias(ss)
    except Exception as e:
        print("Avisos:", repr(e)[:160], flush=True)
        historia, falla = {}, True
    propias = {s: q for s in ss if (q := cotiza.get(s))}
    cuanto = volumen.partes(cotiza) if any(q.get("marketState") == "REGULAR" for q in propias.values()) else {}
    sin_sec = False
    try:
        compras = {x["s"]: x for x in directivos.juntar()} if directivos.estado["dias"] else {}
    except Exception as e:  # sin la SEC faltan las compras de directivos, pero los demás avisos sirven igual
        print("Avisos, directivos:", repr(e)[:160], flush=True)
        compras, sin_sec = {}, True
    hoy, semana = date.today().isoformat(), (date.today() - timedelta(days=7)).isoformat()
    salida, balances = [], set()
    for x in lista:
        s, hechos = x["s"], []
        origen = seguidas.original(s)
        b = watch.proximo(s)
        if b and b["dia"] <= (date.today() + timedelta(days=DIAS_BALANCE)).isoformat() and origen not in balances:
            balances.add(origen)  # la acción y su CEDEAR presentan el mismo balance
            hechos.append({"tipo": "balance", **b, "clave": b["dia"]})
        q, precio = cotiza.get(s), movidas.precio_de(s, cotiza)
        if q and precio and precio["p"]:
            dia = movidas.rueda(q)[0].date().isoformat()
            if dia >= (date.today() - timedelta(days=4)).isoformat():
                if s in historia:
                    k = .01 if q.get("currency") in movidas.fichas.ENTERA and not s.endswith(".BA") else 1
                    hechos += [{**h, "dia": dia, "clave": dia} for h in del_precio(historia[s] * k, precio["p"], precio["pct"], dia)]
                v = volumen.comparar(q, cuanto) if q.get("quoteType") in ("EQUITY", "ETF") else None
                if v and v["veces"] >= volumen.INUSUAL:
                    hechos.append({"tipo": "volumen", "veces": v["veces"], "abierta": v["parte"] < 1, "dia": dia, "clave": dia})
        c = compras.get(origen)
        nuevas = [y for y in c["compras"] if y["al"] >= semana] if c else []
        if nuevas:
            hechos.append({"tipo": "directivos", "cuantas": len(nuevas), "pago": sum(y["pago"] for y in nuevas), "dia": nuevas[0]["al"], "clave": nuevas[0]["al"]})
        if hechos:
            hechos.sort(key=lambda h: ORDEN[h["tipo"]])
            salida.append({"s": s, "nombre": x["nombre"], "hechos": hechos})
    # primero los balances, por fecha; después, lo que más se movió
    salida.sort(key=lambda x: (next((h["dia"] for h in x["hechos"] if h["tipo"] == "balance"), "9"), -max((abs(h.get("pct", 0)) for h in x["hechos"]), default=0), -len(x["hechos"])))
    return {"lista": salida, "falla": falla, "sin_sec": sin_sec, "hoy": hoy}


def ver():
    ss = tuple(seguidas.simbolos())
    return movidas.recordar(("avisos", ss), 60, armar)
