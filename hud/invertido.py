"""¿Y si hubiera invertido?: cuánto valdría hoy una plata puesta en una empresa hace un tiempo, con los dividendos reinvertidos, contra el S&P 500.

Los precios y los dividendos son de Yahoo Finance; lo que no cotiza en dólares se pasa al cambio de cada día, y los pesos, al CCL
(argentinadatos, desde 2013). Un CEDEAR se sigue con la acción original, que es la que manda en su precio. Si la cuenta es en pesos, también
dice cuánto hacía falta para empatarle a la inflación, con el índice del INDEC que publica argentinadatos.
Mira para atrás con el resultado ya sabido: no dice qué conviene comprar hoy.
"""
from datetime import date, timedelta

import pandas as pd
import requests

import analisis
import dividendos
import fichas
import seguidas

SP = "^SP500TR"   # el S&P 500 con dividendos reinvertidos; empieza en 1988
PUNTOS = 260


def inflacion():
    """Cuánto subieron los precios cada mes en la Argentina, en porcentaje, por último día del mes."""
    def traer():
        r = requests.get("https://api.argentinadatos.com/v1/finanzas/indices/inflacion", headers={"User-Agent": "hud-mercado/1.0"}, timeout=20)
        r.raise_for_status()
        x = pd.Series({pd.Timestamp(d["fecha"]) + pd.offsets.MonthEnd(0): float(d["valor"]) for d in r.json()}).sort_index()
        if len(x) < 100:
            raise RuntimeError("argentinadatos devolvió pocos meses")
        return x
    return fichas.recordar("inflacion_mensual", 6 * 3600, traer)


def precios_ar(desde, dias):
    """Cuánto se multiplicaron los precios desde ese día, en cada uno de `dias`. El último mes publicado queda fijo."""
    x = inflacion()
    x = x[x.index > desde]
    if not len(x):
        return None, None
    nivel = (1 + x / 100)
    primero = nivel.index[0]
    nivel.iloc[0] **= (primero - desde).days / primero.day  # el mes de la compra cuenta solo por los días que quedaban
    nivel = pd.concat([pd.Series({desde: 1.}), nivel.cumprod()])
    entre = nivel.reindex(nivel.index.union(dias)).interpolate("time").reindex(dias)
    return entre, nivel.index[-1].date().isoformat()


def ver(s, desde, monto, pesos):
    if not 0 < monto < 1e13:
        raise LookupError("Poné un monto mayor que cero")
    if desde > date.today() - timedelta(days=7):
        raise LookupError("Elegí una fecha de hace más de una semana")
    o = seguidas.original(s)
    moneda, cierres, divs, dudosos = dividendos.historia(o)
    dia = pd.Timestamp(desde)
    if dia < cierres.index[0]:
        raise LookupError(f"No hay precios tan viejos: empiezan el {cierres.index[0]:%d/%m/%Y}")
    ccl = analisis.ccl() if pesos or moneda == "ARS" else None
    if ccl is not None and dia < ccl.index[0]:
        raise LookupError(f"Para pasar pesos a dólares hay datos desde el {ccl.index[0]:%d/%m/%Y}. Elegí una fecha posterior" + (" o hacé la cuenta en dólares" if moneda != "ARS" else ""))
    if moneda not in ("USD", "ARS") and dia < (t := analisis.dolares(moneda).index[0]):
        raise LookupError(f"El tipo de cambio de esa moneda empieza el {t:%d/%m/%Y}. Elegí una fecha posterior")
    con = analisis.en_dolares(dividendos.reinvertido(cierres, divs), moneda)
    solo = analisis.en_dolares(cierres, moneda)
    sp = dividendos.historia(SP)[1]
    compra = con.index[con.index.searchsorted(dia, side="right") - 1]
    hoy = con.index[-1]
    dias = pd.date_range(compra, hoy, periods=min(PUNTOS, max(3, (hoy - compra).days))).normalize().unique().union([hoy])
    en = lambda x: x.reindex(x.index.union(dias)).ffill().reindex(dias)
    k = en(ccl) if pesos else 1
    puesto = monto / analisis.el_dia(ccl, compra) if pesos else monto  # en dólares
    una = en(con) / float(con[compra]) * puesto * k
    indice = en(sp) / analisis.el_dia(sp, compra) * puesto * k if compra >= sp.index[0] else None
    tabla = pd.DataFrame({"una": una, "sp": indice if indice is not None else float("nan"), "puesto": monto}, index=dias)
    total, sin = float(una.iloc[-1]), float(solo.iloc[-1] / solo[compra]) * puesto * (float(k.iloc[-1]) if pesos else 1)
    anios = (hoy - compra).days / 365.25
    tramo = con[compra:] if not pesos else (con * ccl.reindex(ccl.index.union(con.index)).ffill().reindex(con.index))[compra:]
    d = {"s": s, "cedear": o != s, "compra": compra.date().isoformat(), "hoy": hoy.date().isoformat(), "total": total, "sin": sin, "anual": ((total / monto) ** (1 / anios) - 1) * 100 if anios >= 1 else None,
         "sp": float(indice.iloc[-1]) if indice is not None else None, "caida": analisis.caida(tramo) if len(tramo) > 5 else None, "pagos": int((divs.index > compra).sum()),
         "dudosos": int((dudosos.index > compra).sum()), "usd": [puesto, total / (float(k.iloc[-1]) if pesos else 1)] if pesos else None}
    if pesos:
        try:
            nivel, al = precios_ar(compra, dias)
            if nivel is not None:
                tabla["inflacion"] = nivel * monto
                d["inflacion"], d["inflacion_al"] = float(nivel.iloc[-1]) * monto, al
        except Exception as e:
            print("Invertido:", repr(e)[:120], flush=True)
    d["marcha"] = [[i.date().isoformat(), *(None if v != v else round(float(v), 2) for v in f)] for i, *f in tabla.itertuples()]
    return d
