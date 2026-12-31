"""Qué esperan los futuros de la tasa de la Reserva Federal para sus próximas reuniones.

Fuentes: futuros de fondos federales a 30 días de la Bolsa de Chicago (por Yahoo, con atraso) y la tasa efectiva y el
rango vigentes, que publica la Reserva Federal de Nueva York (https://markets.newyorkfed.org).

La cuenta: cada contrato vale 100 menos la tasa promedio de su mes. En el mes de una reunión, ese promedio mezcla los días
de antes con los de después, así que se despeja la tasa de después; si el mes siguiente no tiene reunión, ya es la de ese
mes. La diferencia, medida en cuartos de punto, da la probabilidad: 0,20 puntos son 80% de una suba de 0,25.
Es la misma idea que usa la calculadora FedWatch de la bolsa, pero la cuenta es propia y puede diferir en algunos puntos.
"""
import math
import time
from calendar import monthrange
from datetime import date, datetime

import requests
from yfinance.data import YfData

import agenda
import fichas

LETRAS = "FGHJKMNQUVXZ"
PASO = 0.25
MINIMO = 100  # contratos abiertos: con menos, el precio no dice nada


def efectiva():
    r = requests.get("https://markets.newyorkfed.org/api/rates/unsecured/effr/last/1.json", headers={"User-Agent": "hud-mercado/1.0"}, timeout=15)
    r.raise_for_status()
    x = r.json()["refRates"][0]
    return {"fecha": x["effectiveDate"], "tasa": x["percentRate"], "desde": x["targetRateFrom"], "hasta": x["targetRateTo"]}


def futuros(hoy):
    """{(año, mes): tasa promedio que descuenta el futuro} y la hora del último precio."""
    pedir = {}
    for k in range(18):
        a, m = divmod(hoy.year * 12 + hoy.month - 1 + k, 12)
        pedir[f"ZQ{LETRAS[m]}{a % 100:02d}.CBT"] = (a, m + 1)
    r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(pedir)})
    q = [x for x in r["quoteResponse"]["result"] if x.get("regularMarketPrice") and (x.get("openInterest") or 0) >= MINIMO
         and time.time() - (x.get("regularMarketTime") or 0) < 6 * 86400]
    if len(q) < 3:
        raise RuntimeError("Yahoo no devolvió los futuros de la tasa")
    return {pedir[x["symbol"]]: 100 - x["regularMarketPrice"] for x in q}, max(x["regularMarketTime"] for x in q)


def calcular(hoy, tasa, mes, reuniones):
    """Una fila por reunión futura: la tasa que se espera después y, en cuartos de punto, qué se descuenta."""
    con_reunion = {(d.year, d.month) for d in reuniones}
    antes, salida = tasa["tasa"], []
    for d in reuniones:
        if d < date.fromisoformat(tasa["fecha"]):
            continue
        este, sigue = (d.year, d.month), (d.year + d.month // 12, d.month % 12 + 1)
        dias = monthrange(*este)[1]
        quedan = dias - d.day  # la tasa nueva rige desde el día siguiente
        if sigue in mes and sigue not in con_reunion:
            despues = mes[sigue]
        elif este in mes and quedan >= 7:  # con menos días, el error de redondeo del precio se agranda demasiado
            despues = (mes[este] * dias - antes * d.day) / quedan
        else:
            break
        if d >= hoy:
            pasos = (despues - antes) / PASO
            pasos = round(pasos) if abs(pasos - round(pasos)) < .03 else pasos  # el redondeo del precio no es una apuesta
            k = math.floor(pasos)
            prob = {k * PASO: 1 - (pasos - k), (k + 1) * PASO: pasos - k}
            salida.append({"dia": d.isoformat(), "tasa": round(despues, 3), "cambio": round(despues - tasa["tasa"], 3),
                           "prob": [[c, round(p * 100)] for c, p in prob.items() if round(p * 100)]})
        antes = despues
    return salida


def armar():
    if not agenda.fed:
        agenda.leer_fed()
    hoy, tasa = datetime.now(agenda.BAIRES).date(), efectiva()
    mes, hora = futuros(hoy)
    filas = calcular(hoy, tasa, mes, [date.fromisoformat(x["dia"]) for x in agenda.fed if x["tipo"] == "decision"])
    if not filas:
        raise RuntimeError("No alcanzan los futuros para calcular las próximas reuniones")
    return {"tasa": tasa, "hora": hora, "reuniones": filas}


def ver():
    return fichas.recordar(("tasa",), 600, armar)
