"""Portafolio propio: las compras que carga el usuario, guardadas en mi_portafolio.json.

El costo se guarda por acción "de hoy": si después de la compra la acción se dividió (o el CEDEAR cambió
de ratio), el precio pagado se ajusta, para no mostrar una pérdida que no existió.
Los bonos y los fondos argentinos, que Yahoo no tiene, salen de propios.py.
Solo lleva la cuenta: no se conecta con ningún broker ni da recomendaciones.
"""
import json
import math
import threading
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

import yfinance as yf

import fichas
import propios

ARCHIVO = Path(__file__).resolve().parent / "mi_portafolio.json"
TOPE = 200
candado = threading.RLock()


def valido(s):
    return fichas.SIMBOLO.match(s) or propios.es(s)


def leer():
    try:
        d = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        return [c for c in d["compras"] if valido(c["s"]) and c["costo"] > 0]
    except FileNotFoundError:
        return []
    except Exception as e:  # no pisarlo: puede ser recuperable a mano
        aparte = ARCHIVO.with_name(f"mi_portafolio_ilegible_{time.strftime('%Y%m%d_%H%M%S')}.json")
        ARCHIVO.replace(aparte)
        print(f"No pude leer el portafolio ({e!r}). Lo guardé aparte como {aparte.name}.")
        return []


compras = leer()


def guardar(nuevas):
    global compras
    temporal = ARCHIVO.with_suffix(".tmp")
    temporal.write_text(json.dumps({"compras": nuevas}, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(ARCHIVO)
    compras = nuevas


def simbolos():
    return list(dict.fromkeys(c["s"] for c in compras))


# ---------- precios históricos ----------

def diaria(s):
    """Cierres diarios y divisiones: (moneda, [(día, cierre)], [(día, factor, ya ajustado por Yahoo, tipo)])"""
    def hacer():
        t = yf.Ticker(s)
        d = t.history(start="1990-01-01", interval="1d", auto_adjust=False)
        if d is None or d.empty:
            raise LookupError(f"No hay precios históricos de {s.removesuffix('.BA')}")
        d = d[d["Close"].notna()]
        moneda = (t.history_metadata or {}).get("currency") or ""
        k = 0.01 if moneda in fichas.ENTERA else 1
        cierres = [(i.date(), float(c) * k) for i, c in zip(d.index, d["Close"])]
        salto = {cierres[j][0]: cierres[j - 1][1] / cierres[j][1] for j in range(1, len(cierres)) if cierres[j][1]}
        cambios = []
        for i, f in d["Stock Splits"].items():
            f = float(f)
            if f > 0 and abs(f - 1) > 0.02:
                # si Yahoo ajustó los precios viejos, el día de la división no hay salto
                x = salto.get(i.date(), 1)
                ajustado = abs(math.log(x)) < abs(math.log(x / f))
                cambios.append((i.date(), f, ajustado, "división"))
        if s.endswith(".BA") and s[:-3] in fichas.cedears():
            cambios += cambios_de_ratio(s, salto, {c[0] for c in cambios})
        return fichas.ENTERA.get(moneda, moneda), cierres, sorted(cambios)
    return fichas.recordar(("diaria", s), 6 * 3600, hacer)


def cambios_de_ratio(s, salto, ya):
    """Yahoo no informa los cambios de ratio de los CEDEAR: el precio cae de un día para el otro a la mitad,
    un tercio... Se reconocen porque la caída es casi exacta y la acción original no cayó."""
    salida = []
    for dia, x in salto.items():
        if dia in ya or x < 1.6:
            continue
        propio = 1  # lo que se movió ese día la acción original
        try:
            o = yf.Ticker(s[:-3]).history(start=dia - timedelta(days=7), end=dia + timedelta(days=4), auto_adjust=False)["Close"].dropna()
            if len(o) > 1 and (o / o.shift(1)).min() < 0.75:
                continue  # cayó de verdad
            propio = next((b / a for a, b, i in zip(o, o[1:], o.index[1:]) if i.date() == dia), 1)
        except Exception:
            pass
        x *= propio
        entero = round(x) if x < 10 else 5 * round(x / 5)  # los ratios grandes van de 5 en 5
        if entero > 1 and abs(x / entero - 1) < 0.12:
            salida.append((dia, float(entero), False, "división o cambio de ratio"))
    return salida


def cierre(s, dia):
    """Cierre de ese día o del último hábil anterior: como fue entonces y en acciones de hoy."""
    if propios.es(s):
        return propios.cierre(s, dia)
    moneda, cierres, cambios = diaria(s)
    if dia < cierres[0][0]:
        raise LookupError(f"No hay precios tan viejos: empiezan el {cierres[0][0]:%d/%m/%Y}. Poné vos el precio")
    d, c = next(x for x in reversed(cierres) if x[0] <= dia)
    despues = [x for x in cambios if x[0] > d]
    ajustado = c / math.prod(f for _, f, a, _ in despues if not a)
    total = math.prod(f for _, f, _, _ in despues)
    return {"dia": d.isoformat(), "moneda": moneda, "hoy": ajustado, "entonces": ajustado * total, "factor": total,
            "cambios": [[x.isoformat(), f, tipo] for x, f, _, tipo in despues]}


# ---------- compras ----------

def numero(v, que):
    if v is None or v == "":
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 < v < 1e15:
        raise ValueError(f"{que} tiene que ser un número mayor que cero")
    return float(v)


def armar(d):
    """Valida una compra y calcula su costo por acción de hoy."""
    s = str(d.get("s", ""))
    if not valido(s):
        raise ValueError("Elegí una empresa, un bono o un fondo de la lista")
    cantidad, precio, dia = numero(d.get("cantidad"), "La cantidad"), numero(d.get("precio"), "El precio"), None
    monto = numero(d.get("monto"), "La plata que pusiste")
    calculado = bool(cantidad and monto)
    if calculado:  # de un fondo se sabe cuánto se puso y cuántas cuotapartes son: de ahí sale lo que costó cada una
        if precio and abs(precio * cantidad * propios.por(s) / monto - 1) > .01:
            raise ValueError("Esos tres datos no coinciden. Dejá vacío el valor de la cuotaparte y lo calculamos")
        precio = monto / cantidad / propios.por(s)
    if d.get("fecha"):
        try:
            dia = date.fromisoformat(d["fecha"])
        except (TypeError, ValueError):
            raise ValueError("La fecha no es válida") from None
        if dia > date.today():
            raise ValueError("La fecha de compra no puede ser futura")
    if not dia and not precio:
        raise ValueError("Poné las cuotapartes y la plata que pusiste, o la fecha de compra" if s.startswith("FCI:") else "Poné la fecha de compra, el precio o los dos")
    c = {"id": d.get("id") or uuid.uuid4().hex[:12], "s": s, "nombre": str(d.get("nombre") or s).strip()[:60],
         "cantidad": cantidad, "fecha": dia.isoformat() if dia else None, "precio": precio, "costo": precio,
         "dia": None, "cambios": [], "al": date.today().isoformat(), "f": 1}
    if calculado:
        return c
    if precio and propios.es(s):
        propios.revisar_precio(s, precio, dia)
        if propios.es_el_de_ahora(s, precio, dia):
            raise ValueError("Ese es el valor que tiene ahora, no el del día que compraste. Dejalo vacío y poné las cuotapartes y la plata que pusiste")
    if dia:
        try:
            h = cierre(s, dia)
        except LookupError:
            if not precio:
                raise
            return con_monto(c, monto)
        if not precio:
            c |= {"costo": h["hoy"], "dia": h["dia"], "cambios": h["cambios"]}
        elif abs(math.log(precio / h["entonces"])) < abs(math.log(precio / h["hoy"])):
            c |= {"costo": precio / h["factor"], "cambios": h["cambios"]}  # escribió lo que pagó entonces
    return con_monto(c, monto)


def con_monto(c, monto):
    """De un fondo se suele saber cuánta plata se puso y no cuántas cuotapartes son."""
    return {**c, "cantidad": round(monto / c["costo"] / propios.por(c["s"]), 4)} if monto else c


def cambiar(d):
    """{"agregar": compra} | {"editar": compra con id} | {"quitar": id}. Devuelve la compra."""
    if "quitar" in d:
        with candado:
            quitada = next((c for c in compras if c["id"] == d["quitar"]), None)
            guardar([c for c in compras if c["id"] != d["quitar"]])
        return quitada
    if "agregar" in d:
        nueva = armar({**d["agregar"], "id": None})
        with candado:
            if len(compras) >= TOPE:
                raise ValueError(f"Entran hasta {TOPE} compras")
            guardar([*compras, nueva])
        return nueva
    nueva = armar(d["editar"])
    with candado:
        if all(c["id"] != nueva["id"] for c in compras):
            raise ValueError("Esa compra ya no está en el portafolio")
        guardar([nueva if c["id"] == nueva["id"] else c for c in compras])
    return nueva


def de_yahoo():
    """Las compras para el análisis y los dividendos, y los nombres de los bonos y fondos argentinos, que no entran ahí."""
    todas = ver()["compras"]
    return [c for c in todas if not propios.es(c["s"])], list(dict.fromkeys(c["nombre"] for c in todas if propios.es(c["s"])))


def revisar_divisiones():
    """Divisiones ocurridas después de cargar cada compra: multiplican la cantidad y dividen el costo."""
    nuevos = {}
    for c in list(compras):
        if c["al"] < date.today().isoformat() and not propios.es(c["s"]):
            f = math.prod(x[1] for x in diaria(c["s"])[2] if x[0].isoformat() > c["al"])
            if abs(f / c.get("f", 1) - 1) > 1e-9:
                nuevos[c["id"]] = f
    if nuevos:
        with candado:
            guardar([{**c, "f": nuevos.get(c["id"], c.get("f", 1))} for c in compras])


def ver():
    """Las compras como están hoy, y cuántos dólares vale cada moneda (menos el peso, que va por MEP)."""
    lista = [{**c, "costo": c["costo"] / c.get("f", 1), "cantidad": c["cantidad"] and c["cantidad"] * c.get("f", 1),
              **({"cobrado": propios.cobrado(c["s"], c["fecha"])} if propios.es(c["s"]) else {})} for c in compras]
    return {"compras": lista, "hoy": datetime.now().date().isoformat()}
