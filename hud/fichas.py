"""Ficha de una empresa: junta lo que publica Yahoo Finance con los textos propios de fichas.json."""
import json
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

import requests
import yfinance as yf
from yfinance.data import YfData

AQUI = Path(__file__).resolve().parent
PROPIAS = json.loads((AQUI / "fichas.json").read_text(encoding="utf-8"))
OFICIALES = set(json.loads((AQUI / "cedears.json").read_text(encoding="utf-8"))["ratios"])  # los CEDEAR de la lista de BYMA
SIMBOLO = re.compile(r"^[\^A-Z0-9][A-Z0-9.\-&=]{0,14}$")  # ^ es de los índices

# rango: (período, intervalo, segundos que vale la copia guardada)
RANGOS = {"1d": ("1d", "5m", 60), "5d": ("5d", "30m", 300), "1mo": ("1mo", "1d", 1800), "6mo": ("6mo", "1d", 1800),
          "1y": ("1y", "1d", 1800), "5y": ("5y", "1wk", 1800)}

# grupo -> (tabla de yfinance, [(nombre visible, filas posibles en orden de preferencia)])
ESTADOS = {
    "Resultados": ("income_stmt", [
        ("Ingresos", []), ("Ganancia bruta", ["Gross Profit"]),
        ("Ganancia operativa", ["Operating Income"]), ("EBITDA", ["EBITDA", "Normalized EBITDA"]),
        ("Intereses netos", ["Net Interest Income"]), ("Ganancia antes de impuestos", ["Pretax Income"]),
        ("Ganancia neta", ["Net Income", "Net Income Common Stockholders"])]),
    "Balance": ("balance_sheet", [
        ("Activo total", ["Total Assets"]), ("Activo corriente", ["Current Assets"]),
        ("Caja e inversiones líquidas", ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"]),
        ("Inventarios", ["Inventory"]), ("Pasivo total", []),
        ("Pasivo corriente", ["Current Liabilities"]), ("Deuda financiera", ["Total Debt"]),
        ("Patrimonio neto", ["Total Equity Gross Minority Interest", "Stockholders Equity"])]),
    "Flujo de caja": ("cashflow", [
        ("Caja que genera el negocio", ["Operating Cash Flow"]), ("Inversión en activos", ["Capital Expenditure"]),
        ("Flujo de caja libre", ["Free Cash Flow"]), ("Dividendos pagados", ["Cash Dividends Paid", "Common Stock Dividend Paid"]),
        ("Recompra de acciones", ["Repurchase Of Capital Stock"])]),
}

# lo que cotiza en centavos (Londres: peniques; los granos de Chicago: centavos de dólar); el valor de mercado y las ganancias van en la moneda entera
ENTERA = {"GBp": "GBP", "ILA": "ILS", "ZAc": "ZAR", "USX": "USD"}
EN_CENTAVOS = """open previousClose dayLow dayHigh fiftyTwoWeekLow fiftyTwoWeekHigh targetLowPrice targetMeanPrice
targetHighPrice regularMarketPrice""".split()

_guardado, _candado = {}, threading.Lock()


def recordar(clave, vale, hacer):
    with _candado:
        g = _guardado.get(clave)
    if g and time.time() - g[0] < vale:
        return g[1]
    dato = hacer()
    with _candado:
        if len(_guardado) > 400:
            _guardado.clear()
        _guardado[clave] = (time.time(), dato)
    return dato


def olvidar(clave):
    with _candado:
        _guardado.pop(clave, None)


def limpio(v):
    """Deja solo valores que JSON acepta: sin NaN ni infinitos."""
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


def ingresos(d):
    """Ventas totales. "Operating Revenue" a veces viene duplicado (Novo Nordisk), así que
    se prefiere costo de ventas + ganancia bruta, que por definición suman las ventas."""
    if "Total Revenue" in d.index:
        return d.loc["Total Revenue"]
    otra = d.loc["Operating Revenue"] if "Operating Revenue" in d.index else None
    if "Gross Profit" in d.index and "Cost Of Revenue" in d.index:
        suma = d.loc["Gross Profit"] + d.loc["Cost Of Revenue"]
        return suma if otra is None else suma.fillna(otra)
    return otra


def pasivo(d):
    """Yahoo omite el pasivo total de algunas empresas (Alphabet, NVIDIA): es activo menos patrimonio."""
    if "Total Liabilities Net Minority Interest" in d.index:
        return d.loc["Total Liabilities Net Minority Interest"]
    patrimonio = next((k for k in ("Total Equity Gross Minority Interest", "Stockholders Equity") if k in d.index), None)
    return d.loc["Total Assets"] - d.loc[patrimonio] if patrimonio and "Total Assets" in d.index else None


CALCULADAS = {"Ingresos": ingresos, "Pasivo total": pasivo}


def cambio(de, a):
    """Cuántas unidades de la moneda `a` vale una de `de`."""
    if de == a:
        return 1.0
    return recordar(("cambio", de, a), 6 * 3600, lambda: float(yf.Ticker(f"{de}{a}=X").fast_info["lastPrice"]))


def moneda_cierta(dice, de_las_cifras, cotiza, cap, pb, patrimonio):
    """La moneda de los balances: (moneda, "" | "corregida" | "dudosa").
    Yahoo a veces declara mal la de la empresa (YPF y SMIC figuran en pesos y yuanes y están en dólares), pero la que pone
    en cada cifra está bien. Es dudosa si el patrimonio no cierra con lo que vale la empresa."""
    aviso = "corregida" if dice and dice != de_las_cifras else ""
    if cotiza and cap and patrimonio and patrimonio > 0:
        propio = cap * cambio(cotiza, de_las_cifras) / patrimonio
        if not 0.05 < propio < 150 or cotiza == de_las_cifras != "USD" and pb and pb > 0 and not 0.4 < propio / pb < 2.5:
            aviso = "dudosa"
    return de_las_cifras, aviso


def moneda_real(s, info):
    import ratios  # acá, porque ratios usa este archivo
    l = ratios.base(s)
    return moneda_cierta(info.get("financialCurrency"), l.moneda, info.get("currency"), info.get("marketCap"), info.get("priceToBook"), l.saldo("StockholdersEquity", l.corte()))


def armar_estados(t, trimestral):
    pre = "quarterly_" if trimestral else ""
    grupos, periodos = [], set()
    for grupo, (tabla, filas) in ESTADOS.items():
        d = getattr(t, pre + tabla)
        salida = []
        if d is not None and not d.empty:
            for nombre, claves in filas:
                fila = CALCULADAS[nombre](d) if nombre in CALCULADAS else next((d.loc[k] for k in claves if k in d.index), None)
                if fila is None or (nombre == "Intereses netos" and "Gross Profit" in d.index):
                    continue  # los intereses netos son la ganancia bruta de los bancos
                valores = {c.date().isoformat(): limpio(v) for c, v in fila.items()}
                valores = {k: v for k, v in valores.items() if v is not None}
                if valores:
                    salida.append({"nombre": nombre, "valores": valores})
                    periodos |= valores.keys()
        if salida:
            grupos.append({"nombre": grupo, "filas": salida})
    # descarta períodos con casi todo vacío (Yahoo agrega uno viejo incompleto)
    total = sum(len(g["filas"]) for g in grupos)
    llenos = [p for p in sorted(periodos, reverse=True)
              if sum(p in f["valores"] for g in grupos for f in g["filas"]) >= total * 0.4]
    return {"periodos": llenos[:5], "grupos": grupos}


def armar_noticias(t):
    salida = []
    for n in t.news or []:
        c = n.get("content") or {}
        url = ((c.get("canonicalUrl") or {}).get("url")) or ((c.get("clickThroughUrl") or {}).get("url")) or ""
        if c.get("title") and url.startswith("https://"):
            salida.append({"titulo": c["title"], "medio": (c.get("provider") or {}).get("displayName", ""),
                           "fecha": c.get("pubDate"), "url": url})
    return salida


def armar_accionistas(t):
    d = t.institutional_holders
    if d is None or d.empty:
        return []
    return [{"nombre": f.get("Holder"), "pct": limpio(f.get("pctHeld")), "acciones": limpio(f.get("Shares")),
             "fecha": limpio(f.get("Date Reported"))} for f in d.to_dict("records")]


def armar_votos(t):
    d = t.recommendations_summary
    if d is None or d.empty:
        return None
    f = d.iloc[0]
    return {k: int(f.get(k, 0)) for k in ("strongBuy", "buy", "hold", "sell", "strongSell")}


CAMPOS = """shortName longName currency financialCurrency fullExchangeName sector industry country city website
longBusinessSummary fullTimeEmployees marketCap open previousClose dayLow dayHigh volume averageVolume
fiftyTwoWeekLow fiftyTwoWeekHigh 52WeekChange beta trailingPE forwardPE trailingEps priceToBook dividendYield
dividendRate exDividendDate sharesOutstanding impliedSharesOutstanding floatShares sharesPercentSharesOut heldPercentInsiders
heldPercentInstitutions enterpriseToEbitda profitMargins operatingMargins returnOnEquity debtToEquity revenueGrowth
targetLowPrice targetMeanPrice targetHighPrice numberOfAnalystOpinions recommendationKey mostRecentQuarter
regularMarketPrice regularMarketChangePercent marketState quoteType""".split()


def armar_ficha(s):
    t = yf.Ticker(s)
    info = t.info or {}
    if info.get("regularMarketPrice") is None:
        raise LookupError(f"Yahoo no tiene datos de {s}")
    i = {k: limpio(info.get(k)) for k in CAMPOS}
    if i["currency"] in ENTERA:
        i["currency"] = ENTERA[i["currency"]]
        for k in EN_CENTAVOS:
            i[k] = i[k] / 100 if i[k] is not None else None
    # Yahoo mezcla monedas en estos dos (ej.: P/E futuro de YPF en pesos = 0,54): mejor no mostrarlos
    if s.endswith(".BA"):
        i["forwardPE"] = None
    i["directivos"] = [{"nombre": o.get("name"), "cargo": o.get("title")} for o in (info.get("companyOfficers") or [])[:8]]

    if (i["priceToBook"] or 0) < 0.02:  # negativo, o mal calculado (Berkshire: 0,001)
        i["priceToBook"] = None
    if (i["sharesPercentSharesOut"] or 0) < .003:  # si además cotizan preferidas (BAC, Ford), Yahoo trae las vendidas de esas: ver cortos.py
        i["sharesPercentSharesOut"] = None
    # sharesOutstanding cuenta una sola clase de acciones (Alphabet, Visa, Telecom); el otro, todas
    i["sharesOutstanding"] = i.pop("impliedSharesOutstanding") or i["sharesOutstanding"]
    fallas = []

    def acciones_del_balance():
        for d in (t.quarterly_balance_sheet, t.balance_sheet):
            if d is not None and "Ordinary Shares Number" in d.index and not d.loc["Ordinary Shares Number"].dropna().empty:
                return float(d.loc["Ordinary Shares Number"].dropna().iloc[0])
        return None

    def parte(nombre, hacer):
        try:
            return hacer()
        except Exception as e:  # si falta una parte, el resto de la ficha sirve igual
            fallas.append(f"{nombre}: {e!r}"[:160])
            return None

    def proximo_balance():
        fechas = (t.calendar or {}).get("Earnings Date") or []
        return limpio(fechas[0]) if fechas else None

    with ThreadPoolExecutor(6) as p:
        partes = {n: p.submit(parte, n, f) for n, f in {
            "anual": lambda: armar_estados(t, False), "trimestral": lambda: armar_estados(t, True),
            "noticias": lambda: armar_noticias(t), "accionistas": lambda: armar_accionistas(t),
            "votos": lambda: armar_votos(t), "proximo_balance": proximo_balance}.items()}
    if not i["marketCap"]:  # pasa con Kweichow Moutai
        i["sharesOutstanding"] = i["sharesOutstanding"] or parte("acciones", acciones_del_balance)
        if i["sharesOutstanding"]:
            i["marketCap"] = i["sharesOutstanding"] * i["regularMarketPrice"]
    moneda = parte("moneda", lambda: moneda_real(s, i))
    if moneda:
        i["financialCurrency"], i["monedaBalance"] = moneda
    if i["currency"] != i["financialCurrency"]:
        i["enterpriseToEbitda"] = None
    ficha = {"s": s, "info": i, "propia": PROPIAS.get(s), **{n: f.result() for n, f in partes.items()}}
    ficha["fallas"] = fallas
    return ficha


def ficha(s):
    d = recordar(("ficha", s), 1800, lambda: armar_ficha(s))
    if d["fallas"]:  # incompleta: que el próximo pedido lo vuelva a intentar
        with _candado:
            _guardado.pop(("ficha", s), None)
    return d


def historia(s, rango):
    periodo, intervalo, vale = RANGOS[rango]

    def hacer():
        t = yf.Ticker(s)
        d = t.history(period=periodo, interval=intervalo, auto_adjust=False)
        k = 0.01 if (t.history_metadata or {}).get("currency") in ENTERA else 1
        d = d[d["Close"].notna()]
        return [[int(i.timestamp()), round(float(c) * k, 4), int(v)] for i, c, v in zip(d.index, d["Close"], d["Volume"])]
    return recordar(("historia", s, rango), vale, hacer)


def de_bolsa(s, bolsas):
    """Si el símbolo cotiza en alguna de esas terminaciones ("" es Estados Unidos, que no lleva)."""
    return any(s.endswith(b) if b else "." not in s for b in bolsas)


def cedears():
    """Símbolos de los CEDEAR en pesos (sin .BA), según data912. La lista trae también los mismos papeles en dólares, con una letra
    más al final (NVDAD, NVDAC). Se sacan porque algunos coinciden con otra empresa: en Buenos Aires, BAC es Boeing (BA) en dólares
    y no Bank of America, que es BA.C; y MPC es MP Materials y no Marathon Petroleum."""
    en_dolares = lambda x: x not in OFICIALES and x[-1] in "BCD" and x[:-1] in OFICIALES
    return recordar("cedears", 3600, lambda: {
        x["symbol"] for x in requests.get("https://data912.com/live/arg_cedears", timeout=10).json() if not en_dolares(x["symbol"])})


def argentinas():
    """Símbolos de las acciones argentinas (sin .BA), según data912."""
    return recordar("argentinas", 3600, lambda: {
        x["symbol"] for x in requests.get("https://data912.com/live/arg_stocks", timeout=10).json()})


def operable(s):
    """Con qué símbolo se compra en Buenos Aires: el mismo, el de su CEDEAR, o nada."""
    base = s.removesuffix(".BA")
    try:
        if base in cedears() or s.endswith(".BA") and base in argentinas():
            return base + ".BA"
    except (requests.RequestException, ValueError, KeyError):
        pass
    return None


def buscar(q, bolsas=None, tipos=("EQUITY",), cuantos=8):
    """Busca empresas; con `bolsas`, pone primero las que cotizan ahí."""
    def hacer():
        r = YfData().get_raw_json("https://query2.finance.yahoo.com/v1/finance/search",
                                  params={"q": q, "quotesCount": 20, "newsCount": 0, "enableFuzzyQuery": "true"})
        return [{"s": x["symbol"], "nombre": x.get("longname") or x.get("shortname") or x["symbol"], "bolsa": x.get("exchDisp", ""), "t": x["quoteType"]}
                for x in r.get("quotes", []) if x.get("quoteType") in tipos and SIMBOLO.match(x.get("symbol", ""))]
    r = recordar(("buscar", q.lower(), tipos), 3600, hacer)
    if bolsas:
        r = sorted(({**x, "local": de_bolsa(x["s"], bolsas)} for x in r), key=lambda x: not x["local"])
    return r[:cuantos]
