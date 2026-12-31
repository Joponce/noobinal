"""El mapa de calor: las empresas de un país agrupadas por sector, con lo que vale cada una y cuánto se movió en el día.

También, si se piden los plazos, cuánto cambió en una semana, un mes y un año, y qué tan lejos está de su promedio de 200 ruedas.

Precio, variación y valor de mercado: Yahoo Finance, y los precios en vivo de Noobinal cuando son más nuevos (movidas.py).
Sectores: datos/sp500_fundamentales.csv para el S&P 500 y sectores.json, revisado a mano, para el resto.
"""
import json
from collections import defaultdict
from pathlib import Path

import pandas as pd

import agenda
import clima
import fichas
import movidas
import seguidas

_d = json.loads((Path(__file__).resolve().parent / "sectores.json").read_text(encoding="utf-8"))
SECTOR = {s: k for k, l in _d["sectores"].items() for s in l}
ACCIONES = _d["acciones"]
UNION = ("eu", "de", "es", "fr", "it", "nl", "dk", "se")  # los países de la Unión Europea que tienen lista propia


PLAZOS = {"1s": pd.DateOffset(days=7), "1m": pd.DateOffset(months=1), "1a": pd.DateOffset(years=1)}
FERIADOS = 12  # días corridos sin rueda que puede haber antes de una fecha: la semana dorada de China


def juntas(filas, cual=lambda f: f["pct"]):
    """Cuánto cambió el valor de todas juntas: pesan más las más grandes."""
    con = [(f["vale"], cual(f)) for f in filas if cual(f) is not None]
    antes = sum(v / (1 + p / 100) for v, p in con)
    return round((sum(v for v, _ in con) / antes - 1) * 100, 2) + 0. if antes else None


def cierres(pais, simbolos):
    """Los cierres de dos años. Los del S&P 500 ya los tiene el clima del mercado."""
    listos = clima.historia()["empresas"] if pais == "us" else pd.DataFrame()
    faltan = tuple(sorted(s for s in simbolos if s not in listos))
    otros = movidas.recordar(("cierres", faltan), 3600, lambda: clima.cierres(list(faltan))) if faltan else pd.DataFrame()
    return lambda s: (listos[s] if s in listos else otros[s] if s in otros else pd.Series(dtype=float)).dropna()


def en_plazos(c, dia, precio):
    """Cuánto cambió hasta hoy en cada plazo y la distancia a su promedio de 200 ruedas, contando la de hoy."""
    r, hoy = {}, pd.Timestamp(dia)
    for k, atras in PLAZOS.items():
        t = hoy - atras
        antes = c[(t - pd.Timedelta(days=FERIADOS)).date().isoformat():t.date().isoformat()]
        r[k] = round((precio / float(antes.iloc[-1]) - 1) * 100, 2) + 0. if len(antes) else None
    previos = c[c.index < dia][-199:]
    r["200"] = round((precio / ((float(previos.sum()) + precio) / 200) - 1) * 100, 2) + 0. if len(previos) == 199 else None
    return r


def ver(pais, plazos=False):
    pais = pais if pais in agenda.PAISES else "us"
    cotiza, del_sp = movidas.cotizar(), movidas.sectores()
    filas, sin_dato = {}, []
    for s, (nombre, p) in agenda.conocidas().items():
        if p != pais and not (pais == "eu" and p in UNION):
            continue
        q, precio = cotiza.get(s) or {}, movidas.precio_de(s, cotiza)
        nombre = nombre or seguidas.pelado(q.get("longName") or q.get("shortName") or s)
        vale = q.get("marketCap") or (ACCIONES[s] * precio["p"] if s in ACCIONES and precio else None)
        sector = del_sp.get(s, (None,))[0] or SECTOR.get(s)
        if not precio or not vale or not sector or q.get("quoteType") != "EQUITY":
            sin_dato.append(nombre)
            continue
        cuando, abierta = movidas.rueda(q)
        f = {"s": s, "nombre": nombre, "sector": sector, **precio, "vale": vale * fichas.cambio(precio["moneda"], "USD"),
             "dia": cuando.date().isoformat(), "abierta": abierta, "t": q.get("regularMarketTime") or 0}
        # Alphabet, Fox y News Corp. tienen dos acciones, y Yahoo le da a cada una el valor de la empresa entera
        clave = (q.get("longName") or s).lower()
        if clave not in filas or filas[clave]["vale"] < f["vale"]:
            filas[clave] = f
    if not filas:
        raise LookupError("No hay cotizaciones de ese país en este momento")
    # Alibaba opera en Nueva York: una sola abierta no quiere decir que lo esté la bolsa del país
    dia, abierta = max(f["dia"] for f in filas.values()), sum(f["abierta"] for f in filas.values()) > len(filas) / 2
    sectores = defaultdict(list)
    for f in sorted(filas.values(), key=lambda f: -f["vale"]):
        if f.pop("dia") != dia:
            f["pct"] = None  # todavía no operó en esta rueda: lo que informa Yahoo es de la anterior
        f.pop("abierta")
        f["vale"] = round(f["vale"])
        sectores[f.pop("sector")].append(f)
    if plazos:
        historia = cierres(pais, [f["s"] for l in sectores.values() for f in l])
        for f in (f for l in sectores.values() for f in l):
            k = .01 if cotiza[f["s"]].get("currency") in fichas.ENTERA else 1  # Londres cotiza en peniques
            f["cambia"] = en_plazos(historia(f["s"]) * k, dia, f["p"])
    por_plazo = lambda l: {"cambia": {k: juntas(l, lambda f: f["cambia"][k]) for k in (*PLAZOS, "200")}} if plazos else {}
    grupos = [{"n": movidas.SECTORES[k], "vale": sum(f["vale"] for f in l), "pct": juntas(l), **por_plazo(l), "filas": l} for k, l in sectores.items()]
    todas = [f for l in sectores.values() for f in l]
    return {"pais": pais, "paises": {k: p["nombre"] for k, p in agenda.PAISES.items()}, "dia": dia, "abierta": abierta, "hora": max(f.pop("t") for f in todas),
            "pct": juntas(todas), **por_plazo(todas), "sectores": sorted(grupos, key=lambda g: -g["vale"]), "sin_dato": sin_dato}
