"""Los bonos y los fondos comunes argentinos dentro del Portafolio y de la Watch list.

Yahoo no los tiene, así que llevan un símbolo propio, que nunca se le manda: «BONO:AL30D» (con la letra de la moneda en que se compró) y
«FCI:575» (el número del fondo en la planilla de CAFCI). El precio de un bono va por cada 100 de deuda (valor nominal): tener 1.000 vale diez
veces el precio. El de un fondo es el valor de una cuotaparte.

  - Precio de ahora: data912 para los bonos; la planilla diaria de CAFCI (fci.py) para los fondos.
  - Precio de una fecha: data912 para los bonos públicos más operados. Para los demás, el gráfico de BYMA, que llega a dos años y descuenta de los
    precios viejos lo que el bono pagó después: hay que deshacerlo (cierre_byma). Para los fondos, argentinadatos.com, desde 2024 y con días sin datos.
  - Lo que un bono ya pagó desde la compra se calcula con sus condiciones, y solo si se conocen todas (cobrado).
"""
import math
import re
from datetime import date, datetime, timedelta, timezone

import bonos
import empresas
import fci
import fichas

FORMA = re.compile(r"^(BONO:[A-Z0-9]{3,9}|FCI:\d{1,7})$")
VIEJOS = "https://api.argentinadatos.com/v1/finanzas/fci/{}/{:%Y/%m/%d}"
LISTAS = {"acciones": ["rentaVariable"], "bonos": ["rentaFija"], "dinero": ["mercadoDinero"], "mixto": ["rentaMixta"], "total": ["retornoTotal"]}
ATRAS = 10  # cuántos días se retrocede si el pedido no tiene datos


def es(s):
    return isinstance(s, str) and FORMA.match(s) is not None


def es_bono(s):
    return s.startswith("BONO:")


def por(s):
    """Por cuánto se multiplica precio × cantidad para saber cuánto vale."""
    return .01 if isinstance(s, str) and es_bono(s) else 1


def ahora():
    return datetime.now(timezone(timedelta(hours=-3)))


# ---------- bonos ----------

def raiz(t):
    """El bono al que pertenece un símbolo: AL30D es AL30 en dólares, e YMCXO es YMCX en pesos."""
    r = next((k for k, d in list(bonos.detalle.items()) if any(p["s"] == t for p in d["precios"])), None)
    return r or (t if t in bonos.fichas else t[:-1] if t[:-1] in bonos.fichas or t[:-1] in empresas.fichas else t)


def cotizaciones(r):
    """[{s, p, m, afuera, pct, v}] del bono en cada moneda."""
    if r in bonos.fichas:
        return (bonos.detalle.get(r) or {}).get("precios", [])
    x = empresas.todas().get(r)
    return x[1]["precios"] if x else []


def monedas(r):
    """[[símbolo, moneda, ¿dólares de afuera?]] para elegir con qué se compró; primero, en la que se lo suele mirar."""
    l = [["BONO:" + x["s"], x["m"], bool(x.get("afuera"))] for x in cotizaciones(r)]
    dolares = r not in bonos.fichas or bonos.clase(bonos.fichas[r], bonos.AR["terminos"].get(r, {})) in ("dolar", "pbi")
    return sorted(l, key=lambda x: (x[2], (x[1] == "USD") != dolares))


def vence(r):
    return (bonos.fichas.get(r) or empresas.fichas.get(r) or {}).get("vence") or ""


def precio_bono(s, abierto):
    t = s[5:]
    r = raiz(t)
    x = next((x for x in cotizaciones(r) if x["s"] == t), None)
    if not x:
        return {"p": None, "falta": "ya venció" if "2000" < vence(r) <= ahora().date().isoformat() else "sin precio"}
    opero = bool(x.get("v"))
    return {"p": x["p"], "pct": x.get("pct") if opero else None, "moneda": x["m"], "estado": "REGULAR" if abierto else "CLOSED", "falta": "",
            "nota": "sin operar hoy" if abierto and not opero else "" if abierto else "mercado cerrado"}


def pagos(r, desde):
    """(moneda, [(fecha, primer día en que se compra sin derecho a cobrarlo, monto cada 100)]) de lo que le toca a quien lo compró `desde`
    ese día, hasta hoy. Nada si no se conocen todas las condiciones."""
    hoy = ahora().date()
    if f := bonos.fichas.get(r):
        t = bonos.AR["terminos"].get(r, {})
        c, emision, fin = bonos.clase(f, t), date.fromisoformat(f["emision"]), date.fromisoformat(f["vence"])
        m = "USD" if c == "dolar" else "ARS"
        if not t:  # las letras y los que no tienen cuotas pagan todo al final
            return (m, []) if c in ("fija", "linked") or c == "cer" and re.search("CERO CUP|A DESCUENTO|^LETRA", f["titulo"].upper()) else None
        if c not in ("dolar", "fija", "cer"):
            return None
        l = [x for x in bonos.flujo(t, emision, fin, desde)[0] if x[0] <= hoy + timedelta(days=6)]
        if c == "cer" and l:
            inicial = bonos.AR["cer"].get(r) or bonos.cer(bonos.correr(emision, -10))
            l = [(d, q * bonos.cer(bonos.correr(d, -10)) / inicial) for d, q in l]
    elif f := empresas.fichas.get(r):
        t = empresas.tasa(f)
        if isinstance(t, str) or not f["emision"] or not "2000" < f["vence"][:4] < "2100":
            return None
        m, emision, fin = "USD", date.fromisoformat(f["emision"]), date.fromisoformat(f["vence"])
        l = [x for x in bonos.flujo({"cada": t[1], "cup": [["1900-01-01", t[0]]], "am": None}, emision, fin, desde)[0] if x[0] <= hoy + timedelta(days=6)]
    else:
        return None
    l = [(d, bonos.correr(d, -1), q) for d, q in l]  # se liquida al día hábil siguiente: el anterior al pago ya se opera sin él
    return m, [x for x in l if desde < x[1] <= hoy]


def historia_real(t):
    """Los precios como fueron, de data912: [[día, cierre]], desde 2021. Solo tiene los bonos públicos más operados."""
    def hacer():
        r = bonos.sesion.get("https://data912.com/historical/bonds/" + t, timeout=20)
        d = r.json() if r.ok else None
        return [[x["date"], x["c"]] for x in d if x.get("c")] if isinstance(d, list) else []
    return fichas.recordar(("bono-real", t), 6 * 3600, hacer)


def cierre_bono(t, dia):
    iso, r = dia.isoformat(), raiz(t)
    try:
        h = historia_real(t)
    except Exception as e:
        print("Historia de", t, repr(e)[:120], flush=True)
        h = []
    if h and h[0][0] <= iso and (h[-1][0] >= iso or h[-1][0] >= (date.today() - timedelta(days=7)).isoformat()):
        return next(x for x in reversed(h) if x[0] <= iso)
    return cierre_byma(t, r, dia)


def cierre_byma(t, r, dia):
    """BYMA le descuenta a los precios viejos todo lo que el bono pagó después. Acá se deshace esa cuenta, de lo último a lo primero:
    cada pago los multiplicó por (precio con derecho a cobrarlo - pago) / precio con derecho a cobrarlo."""
    iso, h = dia.isoformat(), empresas.historia(t, "2y")
    if not h:
        raise LookupError("BYMA no tiene los precios viejos de este bono. Poné vos el precio")
    if iso < h[0][0]:
        raise LookupError(f"BYMA da los precios desde el {date.fromisoformat(h[0][0]):%d/%m/%Y}. Poné vos el precio")
    d, p = next(x for x in reversed(h) if x[0] <= iso)
    x = pagos(r, dia)
    if x is None:
        raise LookupError("No sabemos cuánto pagó este bono desde entonces, y sin eso el precio de BYMA engaña. Poné vos el precio")
    m, l = x[0], [q for q in x[1] if q[1] < ahora().date()]  # el pago del día lo descuenta recién al día siguiente
    if l:
        otro = next((q["s"] for q in cotizaciones(r) if q["m"] == m and not q.get("afuera")), None)  # en la moneda en que paga
        serie = empresas.historia(otro, "2y") if otro else []
        k = 1
        for _, sin, q in reversed(l):
            antes = next((c for f, c in reversed(serie) if f < sin.isoformat()), None)
            if not antes:
                raise LookupError("Faltan precios de BYMA para esa fecha. Poné vos el precio")
            con = antes / k + q
            k *= (con - q) / con
        p /= k
    return d, round(p, 4)


# ---------- fondos ----------

def fondo(s):
    d = fci.datos(20)
    if not d:
        raise RuntimeError("La planilla de fondos no responde")
    return d["fondos"].get(s[4:])


def moneda(x):
    return "ARS" if x["m"] == "ARS" else "USD"


def precio_fondo(s):
    x = fondo(s)
    if not x:
        return {"p": None, "falta": "ya no figura"}
    return {"p": x["valor"], "pct": x["dia"], "moneda": moneda(x), "estado": "CLOSED", "falta": "", "nota": f"valor del {int(x['fecha'][8:])}/{int(x['fecha'][5:7])}"}


def viejos(lista, dia):
    """{nombre: (fecha, valor)} de un día, o nada si argentinadatos no lo tiene."""
    def hacer():
        r = bonos.sesion.get(VIEJOS.format(lista, dia), timeout=20)
        if r.status_code == 404:
            return {}
        r.raise_for_status()
        return {re.sub(r"\s+", " ", x["fondo"]).strip().lower(): (x["fecha"], x["vcp"] / 1000) for x in r.json() if x.get("fecha") and x.get("vcp")}
    return fichas.recordar(("fci-viejos", lista, dia), 6 * 3600, hacer)


# ---------- para el portafolio y la watch list ----------

def precios(simbolos):
    """{símbolo: lo que muestra la pantalla}. Si una fuente falla, sus instrumentos no salen y queda lo anterior."""
    salida, t = {}, ahora()
    if los_bonos := [s for s in simbolos if es_bono(s)]:
        bonos.poner_al_dia(8, ("ar_diario",))
        abierto = bonos.habil(t.date()) and (10, 30) <= (t.hour, t.minute) < (17, 0)
        for s in los_bonos:
            r = raiz(s[5:])
            if r in bonos.fichas and not bonos.memoria.get("ar"):
                continue  # todavía no llegó la lista: no es que falte el precio
            try:
                salida[s] = precio_bono(s, abierto)
            except Exception as e:
                print("Precio de", s, repr(e)[:120], flush=True)
    for s in simbolos:
        if not es_bono(s):
            try:
                salida[s] = precio_fondo(s)
            except Exception as e:
                print("Precio de", s, repr(e)[:120], flush=True)
    return salida


def cierre(s, dia):
    """El precio de ese día o del anterior más cercano, con la misma forma que cartera.cierre."""
    if es_bono(s):
        d, p = cierre_bono(s[5:], dia)
        m = next((x["m"] for x in cotizaciones(raiz(s[5:])) if x["s"] == s[5:]), "USD" if s[-1] in "DC" else "ARS")
    else:
        x = fondo(s)
        if not x:
            raise LookupError("Ese fondo ya no figura en la planilla. Poné vos el valor")
        d, p, m, nombre = "", None, moneda(x), x["oficial"].lower()
        if x["fecha"] and dia.isoformat() >= x["fecha"]:
            d, p = x["fecha"], x["valor"]
        elif dia >= date(2024, 1, 1):
            for k in range(ATRAS):
                for lista in LISTAS.get(x["tipo"], ["rentaFija", "otros"]):
                    v = viejos(lista, dia - timedelta(days=k)).get(nombre)
                    if v and not p and v[0] <= dia.isoformat():
                        d, p = v
                if p:
                    break
        if not p:
            raise LookupError("No encontramos cuánto valía este fondo ese día. Poné las cuotapartes y la plata que pusiste, y lo calculamos")
    return {"dia": d, "moneda": m, "hoy": p, "entonces": p, "factor": 1, "cambios": []}


def revisar_precio(s, precio, dia):
    """Avisa si el precio está en otra unidad: hay sitios que dan el del bono por cada 1 y el del fondo por cada 1.000 partes."""
    try:
        cerca = cierre(s, dia)["hoy"] if dia else precios([s])[s]["p"]
    except Exception:
        return
    veces = precio / cerca if cerca else 1
    poner = lambda n: f"{n:.4f}".rstrip("0").rstrip(".").replace(".", ",")
    if es_bono(s) and .004 < veces < .025:
        raise ValueError(f"El precio va por cada 100 de deuda, y ese parece por cada 1. ¿Quisiste poner {poner(precio * 100)}?")
    if not es_bono(s) and 500 < veces < 2000:
        raise ValueError(f"Ese parece el valor de 1.000 cuotapartes. El de una sola es {poner(precio / 1000)}")


def es_el_de_ahora(s, precio, dia):
    """Si cargaron como precio de compra lo que el fondo vale ahora: la ganancia daría siempre cero."""
    x = None if es_bono(s) or not dia else fondo(s)
    return bool(x and x["fecha"] and abs(precio / x["valor"] - 1) < 5e-5 and abs(x["mes"] or 0) > .3 and (date.fromisoformat(x["fecha"]) - dia).days >= 5)


def cobrado(s, desde):
    """Lo que pagó un bono, por cada 100 de deuda, a quien lo compró ese día: {"m", "p", "veces"}. Nada si no se sabe."""
    if not es_bono(s) or not desde:
        return None

    def hacer():
        x = pagos(raiz(s[5:]), date.fromisoformat(desde))
        if not x:
            return None
        ya = [q for f, _, q in x[1] if f <= ahora().date()]
        return {"m": x[0], "p": round(sum(ya), 4), "veces": len(ya)}
    try:
        return fichas.recordar(("cobrado", s, desde, date.today()), 6 * 3600, hacer)
    except Exception as e:
        print("Pagos de", s, repr(e)[:120], flush=True)
        return None


def anio(s):
    """Mínimo, máximo y variación de un año. En los bonos, con los precios de BYMA, que ya descuentan lo que pagaron. De los fondos se
    publica solo la variación."""
    if not es_bono(s):
        x = fondo(s)
        return {"anual": x["doce"]} if x else {}
    h = empresas.historia(s[5:], "1y")
    if len(h) < 20:
        return {}
    v = [c for _, c in h]
    completo = h[0][0] <= (date.today() - timedelta(days=355)).isoformat()
    return {"min": min(v), "max": max(v), "anual": (v[-1] / v[0] - 1) * 100 if completo else None}


def unidad(s):
    if not es(s):
        return None
    return "por cada 100 de deuda" if es_bono(s) else "fondo común argentino"


def clases(i):
    """[[símbolo, clase, nombre completo]] de un mismo fondo: invierten en lo mismo, pero cada una tiene su valor."""
    x = (fci.datos() or {"fondos": {}})["fondos"].get(i)
    if not x:
        return []
    b = fci.base(x["n"])
    return [["FCI:" + y["id"], re.sub(r"^[\s–-]+", "", y["n"].replace(b, "", 1)) or "Única", y["n"]] for y in sorted(fci.familias().get(b, []), key=lambda y: y["n"])]


def buscar(q):
    """(los que coinciden de verdad, los parecidos), con la forma del buscador de compras."""
    import buscador  # recién acá: buscador usa los mismos módulos
    palabras = [w for w in re.split(r"[\s,;/]+", buscador.plano(q)) if w]
    pide = next((buscador.PIDE[w] for w in palabras if w in buscador.PIDE), None)
    sueltas, clase = fci.sin_clase(palabras)
    del_fondo = [w for w in sueltas if w not in buscador.PIDE and w not in buscador.SOBRAN]
    utiles = [w for w in palabras if w not in buscador.PIDE and w not in buscador.SOBRAN]
    if not utiles and (pide not in ("bonos", "fci") or palabras == ["on"]):
        return [], []
    bonos.poner_al_dia(5, ("ar_diario",))
    fuertes, otros = [], []
    for tipo, f in (("bonos", buscador.los_bonos), ("fci", buscador.los_fci)):
        if pide and pide != tipo:
            continue
        for p, x in f(del_fondo or utiles) if tipo == "fci" else f(utiles):
            if x["s"]:  # con el nombre de una empresa se busca antes su acción que sus bonos
                de_empresa = tipo == "bonos" and x["s"] not in bonos.fichas and p < 95
                (fuertes if pide == tipo or p >= 63 and not de_empresa else otros).append((p, tipo, x))

    def armar(l, cuantos):
        salida = []
        for _, tipo, x in sorted(l, key=lambda x: -x[0])[:cuantos]:
            if tipo == "fci":
                cs = clases(x["s"])
                mia = next((c for c in cs if c[1].lower() == f"clase {clase or 'A'}".lower()), None) or next((c for c in cs if c[0] == "FCI:" + x["s"]), ["FCI:" + x["s"], "", x["nombre"]])  # la A suele ser la de las personas
                salida.append({"s": mia[0], "nombre": x["nombre"], "completo": mia[2], "clases": cs, "bolsa": "fondo común" + (", " + x["detalle"] if x["detalle"] else ""), "local": True, "entero": True})
                continue
            ms = monedas(x["s"])
            pedido = next((m for m in ms if m[0] == "BONO:" + q.strip().upper()), None)  # escribió AL30D: ya dijo en qué moneda
            if ms:
                salida.append({"s": (pedido or ms[0])[0], "nombre": x["nombre"], "bolsa": "bono", "local": True, "entero": True, "monedas": ms})
        return salida
    return armar(fuertes, 8 if pide else 4), armar(otros, 3)
