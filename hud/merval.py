"""El Merval: el que publica BYMA y, cuando BYMA no lo publica, uno estimado con las acciones líderes.

- La tabla de índices de BYMA sigue la rueda con 20 minutos de atraso, pero a veces viene vacía durante horas.
- El gráfico de BYMA trae un valor por día, el cierre oficial, y anda aunque la tabla esté vacía.
- El estimado parte del último cierre oficial y le suma lo que cambió hoy cada acción líder (data912), cada una con su peso.
  BYMA no da los pesos en su página gratuita: salen de buscar cuáles explican mejor el Merval de las últimas ruedas, y se
  recalculan una vez por día. Medido el 30/12/2026 sobre 190 ruedas, le erró 0,14 puntos en promedio y 9 de cada 10 días menos de 0,3.
El estimado nunca se guarda como si fuera un cierre, y la pantalla siempre dice que es estimado y que BYMA no responde.
"""
import json
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import requests
import yfinance as yf

import bonos

ARGENTINA = timezone(timedelta(hours=-3))
BYMA = "https://open.bymadata.com.ar/vanoms-be-core/rest/api/bymadata/free/"
AGENTE = {"User-Agent": "hud-mercado/1.0"}
CIERRE = Path(tempfile.gettempdir()) / "hud-mercado-merval.json"  # el último oficial, por si BYMA no contesta al abrir
PESOS = Path(tempfile.gettempdir()) / "hud-mercado-merval-pesos.json"
RUEDAS = 60  # con cuántas ruedas se buscan los pesos
PRUEBA = 30  # en cuántas se mide cuánto le erra
LIDERES = ["ALUA", "BBAR", "BMA", "BYMA", "CEPU", "CRES", "ECOG", "EDN", "GGAL", "LOMA", "METR", "PAMP", "SUPV", "TGNO4", "TGSU2",
           "TRAN", "TXAR", "VALO", "YPFD"]  # al 30/12/2026, por si BYMA no contesta; si contesta, se usa su lista


def leer(archivo):
    try:
        return json.loads(archivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def guardar(archivo, d):
    try:
        archivo.write_text(json.dumps(d), encoding="utf-8")
    except OSError:
        pass  # solo sirve para el próximo arranque


def rueda_anterior(dia):
    dia -= timedelta(days=1)
    while not bonos.habil(dia):
        dia -= timedelta(days=1)
    return dia


def rueda_debida(ahora):
    """El día de la última rueda de la que ya tendría que haber un Merval. BYMA lo publica con 20 minutos de atraso."""
    dia = ahora.date()
    return (dia if bonos.habil(dia) and f"{ahora:%H:%M}" >= "11:25" else rueda_anterior(dia)).isoformat()


# ---------- lo que publica BYMA ----------

def tabla():
    """El Merval de la tabla de índices, o None si BYMA la publica vacía."""
    r = requests.post(BYMA + "index-price", json={}, headers=AGENTE, timeout=15)
    r.raise_for_status()
    x = next((x for x in r.json().get("data") or [] if "MERVAL" in (x.get("description") or "")), None)
    return x if x and x.get("price") and x.get("variation") is not None else None


def cierres(dias):
    """Los cierres oficiales, del gráfico de la página de BYMA: [(día, puntos)]."""
    ahora = int(time.time())
    r = requests.get(BYMA + "chart/index-historical-series/history", headers=AGENTE, timeout=15,
                     params={"symbol": "M", "resolution": "D", "from": ahora - dias * 86400, "to": ahora})
    r.raise_for_status()
    d = r.json()
    return [(datetime.fromtimestamp(t, ARGENTINA).date().isoformat(), c) for t, c in zip(d.get("t") or [], d.get("c") or []) if c]


def cierre():
    c = cierres(20)
    if len(c) < 2:
        raise RuntimeError("BYMA no devolvió el Merval")
    return {"p": c[-1][1], "pct": (c[-1][1] / c[-2][1] - 1) * 100, "dia": c[-1][0]}


# ---------- el estimado ----------

def ajustar(acciones, indice):
    """Los pesos, nunca negativos, que mejor explican los cambios del índice con los de las acciones. Tiran un poco hacia pesos
    parejos, para que dos acciones que se mueven igual no se repartan el peso al azar."""
    n = acciones.shape[1]
    a, b = np.vstack([acciones, np.eye(n) * 2]), np.r_[indice, np.full(n, 2 / n)]
    m, v, w = a.T @ a, a.T @ b, np.full(n, 1 / n)
    for _ in range(400):  # de a un peso por vez, hasta que se acomodan
        for j in range(n):
            w[j] = max(0, w[j] + (v[j] - m[j] @ w) / m[j, j])
    return w / w.sum()


def calcular_pesos():
    try:
        r = requests.post(BYMA + "leading-equity", json={"excludeZeroPxAndQty": False, "T2": False, "T1": True, "T0": False}, headers=AGENTE, timeout=15)
        r.raise_for_status()
        lideres = sorted({x["symbol"] for x in r.json()["data"]})
    except (requests.RequestException, ValueError, KeyError, TypeError):
        lideres = []
    if not 10 <= len(lideres) <= 40:
        lideres = LIDERES
    indice = dict(cierres(190))
    # corregidos por dividendos: el Merval los cuenta como si se reinvirtieran
    precios = yf.download([s + ".BA" for s in lideres], period="7mo", auto_adjust=True, progress=False)["Close"]
    precios.index = [i.date().isoformat() for i in precios.index]
    precios = precios.dropna(axis=1, thresh=int(len(precios) * .9)).ffill()
    dias = [d for d in sorted(indice) if d in precios.index]
    p, i = precios.loc[dias].to_numpy(), np.array([indice[d] for d in dias])
    acciones, cambio = (p[1:] / p[:-1] - 1) * 100, (i[1:] / i[:-1] - 1) * 100
    # más de 15% en un día no es la rueda: en octubre de 2026 BYMA le cambió la escala al índice
    sirve = (abs(cambio) < 15) & np.isfinite(acciones).all(axis=1)
    acciones, cambio = acciones[sirve], cambio[sirve]
    if len(cambio) < RUEDAS + PRUEBA or acciones.shape[1] < 10:
        raise RuntimeError("Faltan precios para estimar el Merval")
    # cada rueda de prueba se estima solo con las anteriores, como se haría ese día
    fallas = [abs(acciones[k] @ ajustar(acciones[k - RUEDAS:k], cambio[k - RUEDAS:k]) - cambio[k]) for k in range(len(cambio) - PRUEBA, len(cambio))]
    w = ajustar(acciones[-RUEDAS:], cambio[-RUEDAS:])
    return {"hecho": time.time(), "falla": round(float(np.mean(fallas)), 2), "ruedas": PRUEBA,
            "pesos": {s[:-3]: round(float(x), 4) for s, x in zip(precios.columns, w) if x >= .0005}}


pesos = leer(PESOS) or {}
probado = 0


def renovar_pesos():
    """Una vez por día. Si no se puede, siguen los de antes: la composición del índice cambia cada tres meses."""
    global pesos, probado
    if time.time() - pesos.get("hecho", 0) < 20 * 3600 or time.time() - probado < 1800:
        return
    probado = time.time()
    try:
        pesos = calcular_pesos()
        guardar(PESOS, pesos)
    except Exception as e:  # sin pesos nuevos no se pierde nada de lo que ya se ve
        print("No se pudieron renovar los pesos del Merval estimado:", repr(e), flush=True)


def estimar(oficial, ahora, debida):
    """El Merval de hoy según las líderes, o None si no se puede estimar bien."""
    hoy = ahora.date()
    if (debida != hoy.isoformat() or not oficial or oficial["dia"] != rueda_anterior(hoy).isoformat()
            or not pesos.get("pesos") or time.time() - pesos["hecho"] > 45 * 86400):
        return None  # el cambio de hoy se suma al cierre de la rueda anterior: con uno más viejo daría cualquier cosa
    try:
        r = requests.get("https://data912.com/live/arg_stocks", headers=AGENTE, timeout=15)
        r.raise_for_status()
        hay = {x["symbol"]: x["pct_change"] for x in r.json() if x.get("c") and x.get("pct_change") is not None and abs(x["pct_change"]) < 40}
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None
    usados = {s: w for s, w in pesos["pesos"].items() if s in hay}
    total = sum(usados.values())
    if total < .9:
        return None
    pct = sum(w * hay[s] for s, w in usados.items()) / total
    return {"p": oficial["p"] * (1 + pct / 100), "pct": pct, "dia": hoy.isoformat(), "t": int(time.time()),
            "est": {"p": oficial["p"], "dia": oficial["dia"], "falla": pesos["falla"], "ruedas": pesos["ruedas"]}}
