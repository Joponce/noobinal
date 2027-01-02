"""El buscador de arriba: empresas, ETF y fondos de afuera (Yahoo), bonos argentinos y de otros países, y fondos comunes argentinos.

Los bonos y los fondos argentinos se buscan en listas propias, sin salir a internet. etfs.json tiene los ETF más conocidos con palabras en
castellano, porque Yahoo solo los encuentra por su nombre en inglés: «oro», «chips», «brasil». Los commodities son los de futuros.json.

`lista` da todo lo que hay de un tipo, ordenado en grupos, para mirar sin escribir. Los nombres de las empresas salen de acciones.json.
"""
import csv
import json
import math
import re
import threading
import unicodedata
from datetime import date

import bonos
import empresas
import fci
import fichas

ETFS = json.loads((bonos.AQUI / "etfs.json").read_text(encoding="utf-8"))
CLASE = {"dolar": "en dólares", "cer": "ajustado por inflación", "fija": "a tasa fija", "linked": "atado al dólar oficial", "tamar": "a tasa variable", "dual": "a tasa variable", "pbi": "atado al PBI", "euro": "en euros"}
ACCIONES = json.loads((bonos.AQUI / "acciones.json").read_text(encoding="utf-8"))
PAISES = json.loads((bonos.AQUI / "empresas.json").read_text(encoding="utf-8"))
SP500 = bonos.AQUI.parent / "datos" / "sp500_fundamentales.csv"
MATERIAS = [(g["nombre"], f) for g in json.loads((bonos.AQUI / "futuros.json").read_text(encoding="utf-8"))["grupos"] for f in g["filas"]
            if g["nombre"] in ("Energía", "Metales", "Granos y alimentos") or f["s"].endswith(".ROS")]
MATERIAS.sort(key=lambda x: x[0] == "Argentina")  # los de Rosario, al final
DICHOS = {"NG=F": "", "CL=F": "crudo barril", "BZ=F": "crudo barril", "RB=F": "gasolina combustible", "GC=F": "metal", "SI=F": "metal", "HG=F": "metal", "PL=F": "metal"}
DE_FONDO = [("dinero", "de mercado de dinero"), ("bonos", "de bonos"), ("mixto", "mixtos"), ("acciones", "de acciones"), ("total", "de retorno total"), ("pymes", "de pymes"), ("infraestructura", "de infraestructura"),
            ("asg", "sustentables"), ("rg900", "de un régimen especial"), ("cerrado", "cerrados"), ("", "otros")]
FONDO = {"acciones": "acciones", "bonos": "bonos", "mixto": "mixto", "dinero": "mercado de dinero", "pymes": "pymes", "infraestructura": "infraestructura", "total": "retorno total", "asg": "sustentable", "rg900": "", "cerrado": "cerrado"}
PIDE = {"bonos": "bono bonos letra letras titulo titulos on ons obligacion obligaciones negociable negociables", "etf": "etf etfs", "fci": "fci comun comunes", "acciones": "accion acciones cedear cedears empresa empresas"}
PIDE = {w: t for t, l in PIDE.items() for w in l.split()}
SOBRAN = set("de del la el los las en un una y a con fondo fondos inversion inversiones".split())
OTROS_NOMBRES = {"us": "treasury treasuries tesoro eeuu usa", "gb": "gilt gilts inglaterra", "de": "bund bunds", "br": "tesouro", "eu": "euro europa"}
CONOCIDOS = ("AL30", "GD30", "GD35", "AE38", "TX28")


def plano(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c)).replace(".", "")


def puntos(palabras, simbolo, nombre, otras=""):
    """Qué tan bien coincide: 0 si falta alguna palabra."""
    s, n, o = plano(simbolo), plano(nombre), plano(otras)
    q = " ".join(palabras)
    if q == s:
        return 100
    sueltas = re.split(r"[^\w&]+", n + " " + o)
    if not all(any(x.startswith(p) for x in sueltas) or s.startswith(p) or len(p) > 3 and p in n for p in palabras):
        return 0
    return 72 if q == n else 66 if n.startswith(q) else 64 if s.startswith(q) else 60 if all(p in sueltas for p in palabras) else 40


def los_bonos(palabras):
    hoy, salida = date.today().isoformat(), []
    vivos = {x["s"] for g in bonos.memoria.get("ar", (0, {"grupos": []}))[1]["grupos"] for x in g["filas"]}
    for s, f in list(bonos.fichas.items()):
        if f["vence"] <= hoy or vivos and s not in vivos:
            continue
        t = bonos.AR["terminos"].get(s, {})
        c = bonos.clase(f, t)
        n = bonos.nombre_corto(f, t, c)
        p = puntos(palabras, s, n, f"{f['emisor']} {f['titulo']} {CLASE.get(c, '')} argentina") if palabras else 60 - CONOCIDOS.index(s) if s in CONOCIDOS else 0
        if palabras and p < 100 and (palabras[0] in (s.lower() + "d", s.lower() + "c") or any(x["s"].lower() == palabras[0] for x in (bonos.detalle.get(s) or {}).get("precios", []))):
            p = 100
        if p:
            salida.append((p + 3 + (s in CONOCIDOS), {"s": s, "nombre": n, "detalle": f"{s}, {CLASE.get(c, 'bono')}, vence en {f['vence'][:4]}", "ir": "#bono/" + s}))
    if palabras:
        for r, f in list(empresas.fichas.items()):
            if f["vence"] and f["vence"] <= hoy:
                continue
            n = empresas.nombre(f)
            p = 100 if re.fullmatch(plano(r) + "[odc]?", palabras[0]) and len(palabras) == 1 else puntos(palabras, r, n, f["emisor"])
            if p:
                salida.append((p - 2 + (plano(empresas.quien(f["emisor"])) == " ".join(palabras)), {"s": r, "nombre": n, "detalle": f"{r}, bono de empresa" + (f", vence en {f['vence'][:4]}" if "2000" < f["vence"][:4] < "2100" else ""), "ir": "#bono/" + r}))
        for c, (n, *_) in bonos.PAISES.items():
            p = puntos(palabras, "", n, OTROS_NOMBRES.get(c, ""))
            if p:
                salida.append((min(p, 66) + .5, {"s": "", "nombre": "Bonos de " + n, "detalle": "todos los plazos", "ir": "#bonos", "pais": c}))
    return salida


def los_etf(palabras, de_bonos=False):
    salida = []
    try:
        cedears = fichas.cedears()
    except Exception:
        cedears = set()
    for k, (s, x) in enumerate(ETFS.items()):
        p = puntos(palabras, s, x["n"], x["p"]) if palabras else 50
        if p:
            if palabras and p < 100:
                n, todo = plano(x["n"]), plano(x["n"] + " " + x["p"]).split()
                p = 97 if n == " ".join(palabras) else max(p, 70 + 3 * n.startswith(palabras[0])) if all(w in todo for w in palabras) else p
                p += 20 * (de_bonos and p < 97 and re.search(r"\b(bonos|letras)\b", x["p"]) is not None)
            salida.append((p - k / 1000, {"s": s, "nombre": x["n"], "detalle": s + (", con CEDEAR" if s in cedears else ", ETF"), "ir": "#" + s}))
    return salida


def los_commodities(palabras):
    salida = []
    for g, f in MATERIAS:
        n = f["nombre"]
        p = max(puntos(palabras, f.get("raiz", ""), n, f"{g} {DICHOS.get(f['s'], 'campo')} commodity commodities comodity comodities materias primas futuros"), 98 if plano(n).split()[0] == " ".join(palabras) else 0) if palabras else 50
        if p:
            salida.append((p - len(salida) / 1000, una_materia(f)))
    return salida


def una_materia(f):
    de_aca = f["s"].endswith(".ROS")
    return {"s": f["s"], "nombre": f["nombre"], "detalle": f"en dólares, {f['unidad']}", "ir": "#derivados" if de_aca else "#" + f["s"], **({"futuro": f["s"]} if de_aca else {})}


def los_fci(palabras, clase=None):
    salida = []
    for n, l in fci.familias().items():
        x = fci.de_clase(l, clase) or l[0]
        p = puntos(palabras, "", n, f"{x['gerente']} {FONDO.get(x['tipo'], '')} {'pesos' if x['m'] == 'ARS' else 'dolares'}") if palabras else 50
        if palabras and x["venta"]:  # también como lo muestra quien lo vende, con su marca adelante o sin ella
            p = max(p, *(puntos(palabras, "", t, "") for t in (x["venta"], n.split()[0] + " " + x["venta"])))
        if p:
            tipo = FONDO.get(x["tipo"])
            salida.append((min(p, 66) + math.log10(max(1, x["patrimonio"] * (1 if x["m"] == "ARS" else 1600))) / 20, {"s": x["id"], "nombre": n, "detalle": ", ".join(t for t in (tipo, "en pesos" if x["m"] == "ARS" else "en dólares") if t), "ir": "#fci/" + x["id"]}))
    return salida


def de_yahoo(q):
    q = q.lower()
    acciones, otros = [], []
    for k, x in enumerate(fichas.buscar(q, tipos=("EQUITY", "ETF", "MUTUALFUND"), cuantos=20)):
        p = 95 if x["s"].lower() == q else 62 if plano(x["nombre"]).startswith(plano(q)) else 62 if re.search(rf"\b{re.escape(plano(q))}\b", plano(x["nombre"])) else 45 if plano(q) in plano(x["nombre"]) else 30
        f = {"s": x["s"], "nombre": x["nombre"], "detalle": x["s"].removesuffix(".BA") + (", " + x["bolsa"] if x["bolsa"] else ""), "ir": "#" + x["s"]}
        if x["t"] == "EQUITY":
            cerca = p > 30 and ("." not in x["s"] or x["s"].endswith(".BA"))  # las de Nueva York y Buenos Aires, antes que las demás
            acciones.append((p + 4 * cerca - k / 100, f))
        else:
            otros.append((min(p, 90) - 5 - k / 100, {**f, "detalle": f["detalle"] + (", fondo" if x["t"] == "MUTUALFUND" else "")}))
    return acciones, otros


def buscar(q, tipo=None):
    """`tipo`: acciones, etf (con los fondos argentinos), bonos o commodities, para ver solo eso, con más resultados."""
    todas = [w for w in re.split(r"[\s,;/]+", plano(q)) if w]
    pide = next((PIDE[w] for w in todas if w in PIDE), None)
    palabras = [w for w in todas if w not in PIDE and w not in SOBRAN]
    if not palabras and (todas == ["on"] or not pide and not any(w.startswith("fondo") for w in todas)):  # DE y ON también son símbolos
        palabras, pide = todas, None
    sueltas, clase = fci.sin_clase(todas)
    sueltas = [w for w in sueltas if w not in PIDE and w not in SOBRAN]
    del_fondo = (sueltas, clase) if clase and sueltas else (palabras, None)
    if not palabras:
        ver = [pide] if pide else ["etf", "fci"]
    else:
        ver = ["acciones", "etf", "bonos", "fci", "commodities"]
    threading.Thread(target=bonos.poner_al_dia, args=(0, ("ar_diario",)), daemon=True).start()
    g, falla = {"acciones": [], "etf": los_etf(palabras, pide == "bonos"), "bonos": los_bonos(palabras), "commodities": los_commodities(palabras), "fci": los_fci(*del_fondo)}, False
    if palabras and tipo not in ("bonos", "commodities"):
        try:
            g["acciones"], mas = de_yahoo(" ".join(w for w in q.split() if plano(w) not in PIDE and plano(w) not in ("fondo", "fondos")) or q)
            ya = {x["s"] for _, x in g["etf"]}
            g["etf"] += [x for x in mas if x[1]["s"] not in ya]
        except Exception as e:
            print("Buscador:", repr(e)[:120], flush=True)
            falla = True
    if max((p for t in ("etf", "bonos", "fci", "commodities") for p, _ in g[t]), default=0) >= 60:  # Yahoo, si no encuentra nada, inventa parecidos
        g["acciones"] = [x for x in g["acciones"] if x[0] > 44]
    salida = []
    for t, l in g.items():
        if not l or t != tipo and (tipo and (tipo, t) != ("etf", "fci") or not tipo and t not in ver):
            continue
        l.sort(key=lambda x: -x[0])
        salida.append((l[0][0] + (100 if t == pide or t == "commodities" and re.search(r"^comm?odit|^materias? primas?$", plano(q.strip())) else 2 if t == "acciones" else 0), t, l))
    salida.sort(key=lambda x: -x[0])
    return {"grupos": [{"t": t, "total": len(l), "filas": [x for _, x in l[:40 if tipo else 5 if not k else 4]]} for k, (_, t, l) in enumerate(salida)], "falta": not fci.datos(), "falla": falla}


# ---------- todo lo que hay, para mirar sin escribir ----------

def acciones():
    """Las listas de Mercados, el S&P 500, todas las argentinas y los CEDEAR."""
    fila = lambda s, n: {"s": s, "nombre": n, "detalle": s.removesuffix(".BA"), "ir": "#" + s}
    orden = lambda l: sorted(l, key=lambda x: plano(x["nombre"]))
    de = lambda p: dict(PAISES[p]["empresas"])
    try:
        with SP500.open(encoding="utf-8", newline="") as f:
            us = {x["ticker"]: ACCIONES["nombres"].get(x["ticker"], x["ticker"]) for x in csv.DictReader(f)}
    except OSError:
        us = {}
    try:
        hay = fichas.cedears()
    except Exception:  # sin data912 se muestran los conocidos
        hay = set(ACCIONES["nombres"]) - {"BRK-B", "BF-B"} if not us else {s for s in ACCIONES["nombres"] if s not in us}
    ar = de("ar") | {s + ".BA": n for s, n in ACCIONES["ar"].items()}
    return [{"parte": "Argentina", "titulo": "Argentina", "filas": orden(fila(s, n) for s, n in ar.items())},
            {"parte": "Estados Unidos", "titulo": "Estados Unidos", "filas": orden(fila(s, n) for s, n in (us | de("us")).items())},
            {"parte": "CEDEAR", "titulo": "CEDEAR: empresas de afuera que se compran en pesos", "filas": orden(fila(s + ".BA", n) for s, n in ACCIONES["nombres"].items() if s in hay)},
            *({"parte": "Otros países", "titulo": p["nombre"], "filas": [fila(s, n) for s, n in p["empresas"]]} for c, p in PAISES.items() if c not in ("ar", "us"))]


def todos_los_bonos():
    grupos = bonos.memoria.get("ar", (0, {"grupos": []}))[1]["grupos"]
    salida = [{"parte": "Provincias" if g["sub"] else "Del Estado", "titulo": g["titulo"], "filas": [{"s": x["s"], "nombre": x["n"], "detalle": f"{x['s']}, vence en {x['vence'][:4]}", "ir": "#bono/" + x["s"]} for x in g["filas"]]} for g in grupos]
    hoy, de = date.today().isoformat(), []
    for r, f in list(empresas.fichas.items()):
        if not f["vence"] or f["vence"] > hoy:
            de.append({"s": r, "nombre": empresas.nombre(f), "detalle": r + (f", vence en {f['vence'][:4]}" if "2000" < f["vence"][:4] < "2100" else ""), "ir": "#bono/" + r})
    return salida + [{"parte": "De empresas", "titulo": "De empresas argentinas (obligaciones negociables)", "filas": sorted(de, key=lambda x: plano(x["nombre"]))},
                     {"parte": "Otros países", "titulo": "De otros países", "filas": [{"s": "", "nombre": "Bonos de " + n, "detalle": "todos los plazos", "ir": "#bonos", "pais": c} for c, (n, *_) in bonos.PAISES.items() if c != "ar"]}]


def todos_los_fondos():
    grupos = {}
    try:
        cedears = fichas.cedears()
    except Exception:
        cedears = set(ACCIONES["etf"])
    for s, x in ETFS.items():
        grupos.setdefault(x["g"], []).append((s, x["n"]))
    grupos["Otros que tienen CEDEAR"] = list(ACCIONES["etf"].items())
    salida = [{"parte": "De afuera (ETF)", "titulo": t, "filas": [{"s": s, "nombre": n, "detalle": s + (", con CEDEAR" if s in cedears else ""), "ir": "#" + s} for s, n in l]} for t, l in grupos.items()]
    de_aca = {}
    for p, x in los_fci([]):
        y = fci.datos()["fondos"][x["s"]]
        de_aca.setdefault(y["tipo"], []).append((p, {**x, "detalle": "en pesos" if y["m"] == "ARS" else "en dólares"}))
    return salida + [{"parte": "Argentinos", "titulo": "Fondos comunes argentinos " + t, "filas": [x for _, x in sorted(de_aca[k], key=lambda x: -x[0])]} for k, t in DE_FONDO if k in de_aca]


def commodities():
    salida = {}
    for g, f in MATERIAS:
        salida.setdefault(g if g != "Argentina" else "Granos de Rosario", []).append(una_materia(f))
    return [{"parte": "", "titulo": t, "filas": l} for t, l in salida.items()]


def lista(tipo):
    """Todo lo que hay de un tipo: {"grupos": [{"parte", "titulo", "filas"}], "falta": ¿alguna fuente todavía no llegó?}"""
    if tipo == "bonos":
        bonos.poner_al_dia(1, ("ar_diario",))
    if tipo == "etf":
        fci.datos(1)
    g = {"acciones": acciones, "etf": todos_los_fondos, "bonos": todos_los_bonos, "commodities": commodities}[tipo]()
    return {"grupos": [x for x in g if x["filas"]], "falta": tipo == "etf" and not fci.datos() or tipo == "bonos" and not bonos.memoria.get("ar")}
