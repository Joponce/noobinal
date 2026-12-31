"""Avisos de precio: «avisame si llega a tanto». Los guarda el usuario en mi_avisos_precio.json.

Se miran con los mismos precios de la pantalla, así que solo funcionan con Noobinal abierto. Si el precio pasó por ahí mientras estaba
cerrado y volvió, no se entera; si al abrir ya está del otro lado, avisa en ese momento. Un aviso suena una sola vez. No opera nada.
"""
import json
import math
import threading
import time
import uuid
from datetime import date
from pathlib import Path

import cartera
import fichas

ARCHIVO = Path(__file__).resolve().parent / "mi_avisos_precio.json"
TOPE = 60
candado = threading.RLock()
version = 1  # sube con cada cambio, para que las páginas abiertas se enteren


def leer():
    try:
        d = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        return [a for a in d["avisos"] if fichas.SIMBOLO.match(a["s"]) and a["precio"] > 0 and a["lado"] in ("sube", "baja") and a["id"]]
    except FileNotFoundError:
        return []
    except Exception as e:  # no pisarlo: puede ser recuperable a mano
        aparte = ARCHIVO.with_name(f"mi_avisos_precio_ilegible_{time.strftime('%Y%m%d_%H%M%S')}.json")
        ARCHIVO.replace(aparte)
        print(f"No pude leer tus avisos de precio ({e!r}). Los guardé aparte como {aparte.name}.")
        return []


avisos = leer()


def guardar(nuevos):
    global avisos, version
    temporal = ARCHIVO.with_suffix(".tmp")
    temporal.write_text(json.dumps({"avisos": nuevos}, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(ARCHIVO)
    avisos = nuevos
    version += 1


def simbolos():
    """Los que todavía esperan: hay que seguirles el precio."""
    return list(dict.fromkeys(a["s"] for a in avisos if not a.get("llego")))


def cambiar(d, precio_de):
    """{"agregar": {s, nombre, precio}} | {"quitar": id} | {"visto": true}. `precio_de(s)`: (precio, moneda) de ahora."""
    with candado:
        if "quitar" in d:
            guardar([a for a in avisos if a["id"] != d["quitar"]])
        elif d.get("visto"):
            if any(a.get("llego") and not a.get("visto") for a in avisos):
                guardar([{**a, "visto": True} if a.get("llego") else a for a in avisos])
        else:
            x = d["agregar"]
            s = str(x.get("s", ""))
            if not fichas.SIMBOLO.match(s):
                raise ValueError("Símbolo no válido")
            precio = cartera.numero(x.get("precio"), "El precio")
            if not precio:
                raise ValueError("Poné el precio al que querés que te avise")
            ahora, moneda = precio_de(s)
            if not ahora:
                raise ValueError("Todavía no llegó el precio de ahora. Probá en unos segundos")
            if precio == ahora:
                raise ValueError("Ya está en ese precio. Poné uno más alto o más bajo")
            if len(avisos) >= TOPE:
                raise ValueError(f"Entran hasta {TOPE} avisos. Quitá alguno")
            if any(a["s"] == s and a["precio"] == precio and not a.get("llego") for a in avisos):
                raise ValueError("Ese aviso ya lo tenés")
            guardar([*avisos, {"id": uuid.uuid4().hex[:12], "s": s, "nombre": str(x.get("nombre") or s).strip()[:60], "precio": precio, "lado": "sube" if precio > ahora else "baja",
                               "desde": ahora, "moneda": moneda or "", "creado": date.today().isoformat()}])


def llego(a, filas):
    p = (filas.get(a["s"]) or {}).get("p")
    return p if p and (p >= a["precio"] if a["lado"] == "sube" else p <= a["precio"]) else None


def mirar(filas):
    """Marca los que llegaron. `filas`: los precios de la pantalla."""
    candidatos = [a for a in avisos if not a.get("llego") and llego(a, filas)]
    if not candidatos:
        return
    # el día en que una acción se divide, el precio cae de golpe y parece que llegó: antes de avisar se fija en eso, con datos nuevos
    for s in {a["s"] for a in candidatos if a["creado"] < date.today().isoformat()}:
        fichas.olvidar(("diaria", s))
    revisar_divisiones([a["id"] for a in candidatos])
    with candado:
        ids = {a["id"] for a in candidatos}
        nuevos = [{**a, "llego": time.time(), "a": p} if a["id"] in ids and not a.get("llego") and (p := llego(a, filas)) else a for a in avisos]
        if nuevos != avisos:
            guardar(nuevos)


def revisar_divisiones(solo=None):
    """Si la acción se dividió o el CEDEAR cambió de ratio después de cargar el aviso, el precio pedido se ajusta igual. `f`: lo que ya se ajustó."""
    factor = {}
    for a in list(avisos):
        if not a.get("llego") and a["creado"] < date.today().isoformat() and (solo is None or a["id"] in solo):
            try:
                f = math.prod(x[1] for x in cartera.diaria(a["s"])[2] if x[0].isoformat() > a["creado"])
            except Exception as e:  # sin historia queda como está
                print("Avisos de precio:", a["s"], repr(e)[:100], flush=True)
                continue
            if abs(f / a.get("f", 1) - 1) > 1e-9:
                factor[a["id"]] = f
    if factor:
        with candado:
            guardar([{**a, "precio": a["precio"] * a.get("f", 1) / factor[a["id"]], "desde": a["desde"] * a.get("f", 1) / factor[a["id"]], "f": factor[a["id"]]} if a["id"] in factor else a for a in avisos])


def ver():
    return {"avisos": sorted(avisos, key=lambda a: (not a.get("llego"), -(a.get("llego") or 0), a["nombre"]))}
