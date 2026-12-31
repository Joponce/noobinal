"""Salidas a la bolsa: empresas que empezaron a cotizar en Estados Unidos en los últimos tres meses y las que figuran para los próximos dos.

El calendario es de Yahoo Finance y mezcla de todo: fondos, bonos, empresas viejas que cambian de bolsa y sociedades vacías que juntan plata
para comprar otra (SPAC). Acá quedan las empresas con negocio propio cuya primera cotización, según Yahoo, coincide con la fecha del calendario.
Puede haber alguna que se separó de otra o que venía de un mercado menor: Yahoo no lo aclara.
"""
import re
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import yfinance as yf

import fichas
import interior
import movidas

ATRAS, ADELANTE = 92, 62
CERCA = 12  # días de diferencia que se aceptan entre el calendario y la primera cotización
NO_ES = re.compile(r"\b(warrants?|rights?|units?|notes?|preferred|when.issued|ETFs?|ETN|funds?|proshares|direxion|exchange.traded|portfolio|series [A-Z])\b|\btrust\b(?!.*\b(bank|bancorp)\b)|% ", re.I)
VACIA = re.compile(r"\b(acquisition|SPAC\w*|blank check|capital partners [IVX]+)\b", re.I)


def calendario():
    hoy = date.today()
    c, partes = yf.Calendars(start=hoy - timedelta(days=ATRAS), end=hoy + timedelta(days=ADELANTE)), []
    for desde in range(0, 1000, 100):
        d = c.get_ipo_info_calendar(limit=100, offset=desde)
        if d.empty:
            break
        partes.append(d)
        if len(d) < 100:
            break
    if not partes:
        raise RuntimeError("Yahoo no dio el calendario")
    d = pd.concat(partes)
    d = d[d["Date"].notna()]
    return d[~d.index.duplicated()]


def dia_de(q):
    ms = q.get("firstTradeDateMilliseconds")
    return datetime.fromtimestamp(ms / 1000, timezone.utc).date() if ms else None


def perfil(s):
    def hacer():
        r = interior.yahoo("v10/finance/quoteSummary/" + s, modules="assetProfile")["quoteSummary"]["result"][0].get("assetProfile") or {}
        return {k: r.get(k) or "" for k in ("sector", "industry", "country")}
    try:
        return fichas.recordar(("perfil", s), 7 * 86400, hacer)
    except Exception:  # las recién llegadas a veces todavía no tienen
        return {"sector": "", "industry": "", "country": ""}


def primeros(simbolos):
    """{símbolo: (cierre del primer día, historia)}"""
    if not simbolos:
        return {}
    d = yf.download(simbolos, period="6mo", interval="1d", auto_adjust=False, progress=False, group_by="ticker", threads=True)
    r = {}
    for s in simbolos:
        try:
            c = d[s]["Close"].dropna()
            if len(c):
                r[s] = (float(c.iloc[0]), c.index[0].date())
        except KeyError:
            pass
    return r


def armar():
    d, hoy = calendario(), date.today()
    limpias = {s: f for s, f in d.iterrows() if isinstance(f["Company"], str) and not NO_ES.search(f["Company"])}
    cotiza = {}
    for i in range(0, len(limpias), 120):
        cotiza |= interior.cotizar(list(limpias)[i:i + 120])
    salieron, vienen, vacias = [], [], 0
    for s, f in limpias.items():
        if "to be renamed" in f["Company"]:
            continue  # una empresa que ya estaba y cambia de nombre
        dia, q = f["Date"].date(), cotiza.get(s) or {}
        primera = dia_de(q)
        nombre = re.sub(r",? *((Class [A-Z] )?(Common|Ordinary|Subordinate Voting) (Stock|Shares?)|American Depositary Shares?|American Depository Shares?|Common Shares?)\b.*$", "", f["Company"], flags=re.I).strip(" ,-")
        x = {"s": s, "nombre": nombre, "bolsa": str(f["Exchange"] or "").replace("NASDAQ", "Nasdaq"), "precio": float(f["Price"]) if pd.notna(f["Price"]) else None,
             "de": float(f["Price From"]) if pd.notna(f["Price From"]) else None, "a": float(f["Price To"]) if pd.notna(f["Price To"]) else None}
        if x["bolsa"] == "nan":
            x["bolsa"] = ""
        if dia > hoy or (dia == hoy and not primera):
            if primera and primera < hoy - timedelta(days=30):
                continue  # ya cotizaba: cambia de bolsa o de nombre
            if VACIA.search(nombre):
                vacias += 1
                continue
            vienen.append({**x, "dia": dia.isoformat()})
            continue
        if q.get("quoteType") != "EQUITY" or not primera or abs((primera - dia).days) > CERCA or not q.get("marketCap") or primera < hoy - timedelta(days=ATRAS):
            continue
        if VACIA.search(nombre):
            vacias += 1
            continue
        salieron.append({**x, "dia": primera.isoformat(), "p": q.get("regularMarketPrice"), "moneda": q.get("currency") or "USD", "pct": q.get("regularMarketChangePercent"), "cap": q["marketCap"]})
    with movidas.ThreadPoolExecutor(6) as p:
        for x, pf in zip(salieron + vienen, p.map(perfil, [x["s"] for x in salieron + vienen])):
            x |= pf
    vacias += sum(x["industry"] == "Shell Companies" for x in salieron)
    salieron = [x for x in salieron if x["industry"] != "Shell Companies"]
    uno = primeros([x["s"] for x in salieron])
    for x in salieron:
        base, desde = uno.get(x["s"], (None, None))
        # si la historia no arranca el día en que salió, ese cierre no es el del primer día
        x["primero"] = base if desde and abs((desde - date.fromisoformat(x["dia"])).days) <= 4 else None
        x["cambio"] = (x["p"] / x["primero"] - 1) * 100 if x["primero"] and x["p"] and x["dia"] != hoy.isoformat() else None
    salieron.sort(key=lambda x: (x["dia"], x["cap"]), reverse=True)
    vienen.sort(key=lambda x: x["dia"])
    return {"salieron": salieron, "vienen": vienen, "vacias": vacias, "hoy": hoy.isoformat(), "dias": ATRAS}


def ver():
    return fichas.recordar(("salidas",), 1800, armar)
