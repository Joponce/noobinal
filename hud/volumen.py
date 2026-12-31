"""Cuántas veces su volumen habitual operó cada acción.

Con la bolsa cerrada es una división: el volumen de la rueda por el promedio diario de tres meses. Con la bolsa abierta,
comparar medio día con un día entero no sirve; por eso el promedio se reduce a la parte que suele operarse hasta esa hora.
Esa parte se mide en cada bolsa con ocho empresas, de la más grande a la más chica: volumen cada 15 minutos de las últimas
veinte ruedas.
Todo sale de Yahoo Finance.
"""
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from statistics import median

from yfinance.data import YfData

INUSUAL = 1.5     # desde cuántas veces lo habitual se muestra
TEMPRANO = .06    # si todavía no se operó ni esta parte del día, cualquier orden parece enorme
DE_REFERENCIA = 8
curvas = {}       # mercado, como lo nombra Yahoo («us_market») -> (hora en que se midió, {minuto del día: parte ya operada})


def grafico(s, cada):
    r = YfData().get_raw_json("https://query1.finance.yahoo.com/v8/finance/chart/" + s, params={"interval": cada, "range": "1mo"})["chart"]["result"][0]
    return zip(r.get("timestamp") or [], r["indicators"]["quote"][0].get("volume") or []), r["meta"].get("gmtoffset") or 0


def medir(s):
    """Para cada rueda completa: {minuto en que termina cada tramo: parte del volumen del día operada hasta ahí}."""
    diario, huso = grafico(s, "1d")
    dias = {(t + huso) // 86400: v for t, v in diario if v}
    ruedas = defaultdict(list)
    for t, v in grafico(s, "15m")[0]:
        ruedas[(t + huso) // 86400].append(((t + huso) % 86400 // 60, v or 0))
    salida = []
    for dia, tramos in ruedas.items():
        # la de hoy no terminó; si los tramos suman más que el día, trae un dato roto; con pocos, fue media rueda
        if dia == (time.time() + huso) // 86400 or not dias.get(dia) or sum(v for _, v in tramos) > 1.05 * dias[dia] or len(tramos) < 16:
            continue
        van, r = 0, {}
        for m, v in tramos:
            van += v
            r[m + 15] = van / dias[dia]
        salida.append(r)
    return salida


def curva(mercado, referencias):
    g = curvas.get(mercado)
    if g and time.time() - g[0] < (12 * 3600 if g[1] else 600):
        return g[1]
    def una(s):
        try:
            return medir(s)
        except Exception as e:  # con las otras alcanza
            print("Volumen: sin el detalle por hora de", s, repr(e)[:100], flush=True)
            return []
    with ThreadPoolExecutor(4) as p:
        ruedas = [r for l in p.map(una, referencias) for r in l]
    minutos = sorted({m for r in ruedas for m in r})
    # los tramos sin operaciones no vienen: vale lo que se llevaba hasta el anterior
    c = {m: median(max((p for n, p in r.items() if n <= m), default=0) for r in ruedas) for m in minutos} if len(ruedas) >= 15 else {}
    curvas[mercado] = (time.time(), c)
    return c


def parte(c, minuto):
    """La parte del día operada hasta ese minuto, siguiendo la línea entre dos mediciones."""
    if not c:
        return None
    antes = max((m for m in c if m <= minuto), default=None)
    despues = min((m for m in c if m > minuto), default=None)
    if antes is None:
        return c[despues] * max(0, 1 - (despues - minuto) / 15)
    if despues is None:
        return c[antes]
    return c[antes] + (c[despues] - c[antes]) * (minuto - antes) / (despues - antes)


def hora_local(q):
    """Segundos de la última operación, en la hora de su bolsa."""
    return (q.get("regularMarketTime") or 0) + (q.get("gmtOffSetMilliseconds") or 0) // 1000


def partes(cotiza):
    """{mercado: (día, parte de ese día que ya debería haberse operado)}, solo de los que están abiertos."""
    abiertas = defaultdict(list)
    for s, q in cotiza.items():
        if q.get("marketState") == "REGULAR" and q.get("quoteType") == "EQUITY" and q.get("regularMarketVolume"):
            abiertas[q.get("market")].append(q)

    def una(par):
        mercado, l = par
        l.sort(key=lambda q: -(q.get("marketCap") or 0))
        n = min(DE_REFERENCIA, len(l))
        muestra = [l[round(i * (len(l) - 1) / max(1, n - 1))] for i in range(n)]
        ultima = max(map(hora_local, l))
        return mercado, (ultima // 86400, parte(curva(mercado, [q["symbol"] for q in muestra]), ultima % 86400 / 60))
    with ThreadPoolExecutor(4) as p:
        return dict(p.map(una, abiertas.items()))


def comparar(q, cuanto):
    """{"hoy", "comun", "parte", "veces"} de una cotización, o None si no se puede comparar. `cuanto`: lo que devuelve partes()."""
    hoy, comun = q.get("regularMarketVolume"), q.get("averageDailyVolume3Month")
    p = 1
    if q.get("marketState") == "REGULAR":
        dia, p = cuanto.get(q.get("market")) or (None, None)
        if hora_local(q) // 86400 != dia:  # hoy todavía no operó: ese volumen es de la rueda anterior
            return None
    if not hoy or not comun or not p or p < TEMPRANO:
        return None
    return {"hoy": hoy, "comun": comun, "parte": round(p, 3), "veces": round(hoy / (comun * p), 2)}
