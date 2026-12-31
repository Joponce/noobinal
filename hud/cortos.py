"""Apuestas a la baja: qué parte de las acciones de cada empresa está vendida en corto.

En Estados Unidos los corredores informan esas posiciones dos veces por mes, y se publican con más de una semana de atraso.
Se leen de Yahoo Finance, que las copia de ese informe. El porcentaje lo calcula Noobinal: acciones vendidas en corto sobre todas
las acciones de la empresa. El que da Yahoo es sobre las que circulan, y en varias empresas no cierra con sus propias cantidades
(Las Vegas Sands: 29% contra 9%). Los días para recomprar son esas mismas acciones sobre el volumen diario de los últimos tres meses.

Entran las empresas del S&P 500 y las de la watch list que cotizan solo en Estados Unidos: en una extranjera, el total de acciones
incluye las que se operan en su país. Se leen de a una, tarda unos veinte segundos y se guarda doce horas en la carpeta temporal.
"""
import json
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from yfinance.data import YfData

import fichas
import movidas
import seguidas

RECUERDO = Path(tempfile.gettempdir()) / "hud-mercado-cortos.json"
VERSION, VALE, VIEJO = 1, 12 * 3600, 60 * 86400  # un dato de más de dos meses no se muestra
MINIMO = .003  # si además cotizan preferidas u otra clase (BAC, Ford, NextEra), Yahoo trae las vendidas de esas: da casi cero y no sirve
candado = threading.Lock()
estado = {"t": 0, "v": {}, "corre": False, "van": 0, "total": 0, "fallo": 0}

try:
    _d = json.loads(RECUERDO.read_text(encoding="utf-8"))
    if _d["version"] == VERSION:
        estado.update(t=_d["t"], v=_d["v"])
except (OSError, ValueError, KeyError, TypeError):
    pass


def universo(cot):
    sp = movidas.sectores()
    return [s for s, q in cot.items() if q.get("market") == "us_market" and q.get("quoteType") == "EQUITY" and (s in sp or q.get("financialCurrency") == "USD")]


def leer(s):
    r = YfData().get_raw_json("https://query2.finance.yahoo.com/v10/finance/quoteSummary/" + s, params={"modules": "defaultKeyStatistics"})
    k = ((r["quoteSummary"]["result"] or [{}])[0]).get("defaultKeyStatistics") or {}
    d = {n: movidas.crudo(k, c) for n, c in (("hoy", "sharesShort"), ("total", "sharesOutstanding"), ("fecha", "dateShortInterest"), ("antes", "sharesShortPriorMonth"), ("fecha_antes", "sharesShortPreviousMonthDate"))}
    return d if d["hoy"] and d["total"] and d["fecha"] else None


def medir(cot):
    try:
        lista = universo(cot)
        estado.update(van=0, total=len(lista))
        v, fallan = {}, 0

        def una(s):
            for intento in (0, 1):
                try:
                    return s, leer(s), True
                except Exception as e:
                    if "404" in repr(e):  # Yahoo no la tiene: no es una falla
                        return s, None, True
                    time.sleep(2 * intento + 1)
            return s, None, False
        with ThreadPoolExecutor(4) as p:
            for s, d, bien in p.map(una, lista):
                estado["van"] += 1
                fallan += not bien
                if fallan > 60:
                    raise RuntimeError("Yahoo dejó de responder")
                if d:
                    v[s] = d
        estado.update(v=v, t=time.time())
        RECUERDO.write_text(json.dumps({"version": VERSION, "t": estado["t"], "v": v}), encoding="utf-8")
    except Exception as e:
        print("Apuestas a la baja: sin datos:", repr(e)[:150], flush=True)
        estado["fallo"] = time.time()
    finally:
        estado["corre"] = False


def preparar(cot):
    """Si no hay datos, vencieron o falta alguna de la watch list, los empieza a leer aparte."""
    with candado:
        vencido = time.time() - estado["t"] > VALE
        if vencido and not estado["corre"] and time.time() - estado["fallo"] > 600:
            estado["corre"] = True
            threading.Thread(target=medir, args=(cot,), daemon=True).start()
    return {k: estado[k] for k in ("corre", "van", "total")} | {"listo": bool(estado["v"]), "fallo": not estado["corre"] and not estado["v"]}


def dia(t):
    return datetime.fromtimestamp(t, timezone.utc).date().isoformat()


def parte(s):
    """{"de": de cada 100 acciones, cuántas están vendidas en corto, "antes", "fecha", "fecha_antes", "hoy"} o None."""
    d = estado["v"].get(s)
    if not d or time.time() - d["fecha"] > VIEJO or not MINIMO < d["hoy"] / d["total"] < 1:
        return None
    r = {"de": round(d["hoy"] / d["total"] * 100, 2), "hoy": d["hoy"], "fecha": dia(d["fecha"]), "antes": None}
    # si cambió a más del doble o a menos de la mitad pudo haber una división de acciones, que Yahoo no corrige: no se compara
    if d["antes"] and d["fecha_antes"] and .5 < d["hoy"] / d["antes"] < 2 and 20 * 86400 < d["fecha"] - d["fecha_antes"] < 45 * 86400:
        r |= {"antes": round(d["antes"] / d["total"] * 100, 2), "fecha_antes": dia(d["fecha_antes"])}
    return r


def ver():
    cot = movidas.cotizar()
    como, sp, nombres, filas = preparar(cot), movidas.sectores(), movidas.agenda.conocidas(), []
    for s in estado["v"]:
        x, q = parte(s), cot.get(s)
        if not x or not q:
            continue
        comun = q.get("averageDailyVolume3Month")
        filas.append({"s": s, "n": nombres.get(s, ("",))[0] or seguidas.pelado(q.get("longName") or q.get("shortName") or s), "sector": movidas.SECTORES.get(sp.get(s, ("",))[0], ""),
                      **x, "dias": round(x["hoy"] / comun, 1) if comun else None, "p": q["regularMarketPrice"], "anio": round(v, 1) if (v := q.get("fiftyTwoWeekChangePercent")) is not None else None, "vale": q.get("marketCap")})
    filas.sort(key=lambda f: -f["de"])
    fechas = [f["fecha"] for f in filas]
    fecha = max(set(fechas), key=fechas.count) if fechas else None
    antes = [f["fecha_antes"] for f in filas if f["antes"] is not None]
    seguidas_ = {seguidas.original(x["s"]): x["nombre"] for x in seguidas.lista()}
    estan = {f["s"] for f in filas}
    return {**como, "fecha": fecha, "fecha_antes": max(set(antes), key=antes.count) if antes else None, "cuantas": len(filas), "faltan": sum(s in cot and s not in estan for s in sp), "medio": round(median(f["de"] for f in filas if f["s"] in sp), 1) if filas else None,
            "filas": filas[:50], "mias": [f for f in filas if f["s"] in seguidas_], "sin": [n for s, n in seguidas_.items() if s not in estan]}
