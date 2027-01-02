"""Fondos comunes de inversión argentinos: la planilla diaria de la cámara que los agrupa (CAFCI), que la publica para uso público.

Es un Excel con unas 4.300 clases. Se baja como mucho cada tres horas y lo leído queda en la carpeta temporal. Trae el valor, cuánto cambió
en el día, el mes, el año y doce meses, el patrimonio y lo que cobra; no trae en qué invirtió cada fondo.

La columna de doce meses lleva en el título una fecha equivocada («28/11/25» el 29/12/26). Contrastada con argentinadatos en 1.257 clases,
el cambio es el de los doce meses justos hasta el día del valor.

Algunos fondos se venden con otro nombre: el «Inflation Linked» de Balanz figura como «Balanz Institucional». fci_nombres.json tiene esos
nombres, cargados a mano, y se agregan entre paréntesis. El de la planilla queda en `oficial`, que es el que usa argentinadatos.
"""
import io
import json
import re
import statistics
import tempfile
import threading
import time
import xml.etree.ElementTree as xml
import zipfile
from pathlib import Path

import requests

import economia

URL = "https://api.pub.cafci.org.ar/pb_get"
RECUERDO = Path(tempfile.gettempdir()) / "hud-mercado-fci.json"
VALE, VERSION = 3 * 3600, 2
VENTA = json.loads((Path(__file__).resolve().parent / "fci_nombres.json").read_text(encoding="utf-8"))["nombres"]
TIPOS = {"Renta Variable": "acciones", "Renta Fija": "bonos", "Renta Mixta": "mixto", "Mercado de Dinero": "dinero", "PyMes": "pymes", "Infraestructura": "infraestructura", "Retorno Total": "total", "ASG": "asg", "RG900": "rg900", "Fondos Cerrados": "cerrado"}
_candado = threading.Lock()
estado = {"t": 0, "d": None, "fallo": 0, "ocupado": False}


def n(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def filas(contenido):
    """[{columna: texto}] de la primera hoja. Sin librerías: es un .xlsx simple."""
    q, salida = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}", []
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        comunes = ["".join(t.text or "" for t in s.iter(q + "t")) for s in xml.fromstring(z.read("xl/sharedStrings.xml"))] if "xl/sharedStrings.xml" in z.namelist() else []
        for _, r in xml.iterparse(z.open("xl/worksheets/sheet1.xml")):
            if r.tag != q + "row":
                continue
            f = {}
            for c in r.iter(q + "c"):
                v, i = c.find(q + "v"), c.find(q + "is")
                t = "".join(x.text or "" for x in i.iter(q + "t")) if i is not None else comunes[int(v.text)] if v is not None and c.get("t") == "s" else v.text if v is not None else None
                if t:
                    f[re.match("[A-Z]+", c.get("r"))[0]] = t
            salida.append(f)
            r.clear()
    return salida


def iso(t):
    m = re.fullmatch(r"(\d\d)/(\d\d)/(\d\d)", t or "")
    return f"20{m[3]}-{m[2]}-{m[1]}" if m else ""


def base(nombre):
    return re.sub(r"\s*[-–]?\s*\bClase\b.*$", "", nombre).strip()


def con_venta(nombre):
    """El nombre de la planilla con el de venta al lado: «Balanz Institucional (Inflation Linked) - Clase A»."""
    b = base(nombre)
    return nombre.replace(b, f"{b} ({VENTA[b]})", 1) if b in VENTA else nombre


def sin_clase(palabras):
    """Separa «clase a» de lo que se busca: (las demás palabras, "A" o None)"""
    for k, w in enumerate(palabras[:-1]):
        if w == "clase" and re.fullmatch("[a-z]", palabras[k + 1]):
            return palabras[:k] + palabras[k + 2:], palabras[k + 1].upper()
    return palabras, None


def de_clase(lista, clase):
    """El de esa clase, o None."""
    return next((x for x in lista if clase and re.search(rf"\bClase {clase}\b", x["n"])), None)


def leer(contenido):
    fs = filas(contenido)
    k = next(i for i, f in enumerate(fs) if f.get("A") == "Fondo")
    if "Variacion" not in fs[k].get("J", "") or fs[k].get("U") != "Código CAFCI" or not iso(fs[k + 1].get("L")):
        raise RuntimeError("CAFCI cambió el formato de su planilla")
    desde, lista, grupo = {c: iso(fs[k + 1].get(x)) for c, x in (("dia", "G"), ("mes", "J"), ("anio", "K"), ("doce", "L"))}, {}, ""
    for f in fs[k + 2:]:
        if len(f) < 8:
            grupo = f.get("A", "").strip()
            if grupo.startswith("Fondos L"):  # desde acá, los que se están cerrando
                break
            continue
        if not f.get("U") or not (n(f.get("O")) or 0) > 0:
            continue
        cuesta = [n(f.get(c)) for c in ("AE", "AF", "AG")]
        nombre = re.sub(r"\s+", " ", f["A"]).strip()
        lista[f["U"]] = {"id": f["U"], "n": con_venta(nombre), "oficial": nombre, "venta": VENTA.get(base(nombre)), "grupo": grupo, "tipo": next((v for t, v in TIPOS.items() if grupo.startswith(t)), ""), "m": f.get("AK") or f.get("B"), "region": f.get("C"), "horizonte": f.get("D"), "fecha": iso(f.get("E")),
                         "valor": (n(f.get("F")) or 0) / 1000, "dia": n(f.get("H")), "mes": n(f.get("J")), "anio": n(f.get("K")), "doce": n(f.get("L")), "patrimonio": n(f.get("O")), "gerente": f.get("X"), "depositaria": f.get("R"), "nota": f.get("T"),
                         "cuesta": round(sum(cuesta), 4) if all(x is not None for x in cuesta) else None, "entrar": n(f.get("AD")), "salir": n(f.get("AH")), "exito": f.get("AJ") == "S", "plazo": n(f.get("AL")), "minimo": n(f.get("AR")), "dinero": f.get("AT")}
    if len(lista) < 1000:
        raise RuntimeError("La planilla de CAFCI vino incompleta")
    return {"version": VERSION, "desde": desde, "fondos": lista}


def renovar():
    try:
        r = requests.get(URL, timeout=60, headers={"User-Agent": "hud-mercado/1.0"})
        r.raise_for_status()
        d = leer(r.content)
        estado.update(t=time.time(), d=d, fallo=0)
        RECUERDO.write_text(json.dumps({"t": estado["t"], "d": d}, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        estado["fallo"] = time.time()
        print("Fondos comunes:", repr(e)[:160], flush=True)
    finally:
        estado["ocupado"] = False


def datos(espera=0):
    """Lo último leído, o None si todavía no llegó. Renueva de fondo."""
    with _candado:
        if not estado["d"]:
            try:
                g = json.loads(RECUERDO.read_text(encoding="utf-8"))
                if g["d"].get("version") == VERSION:
                    estado.update(t=g["t"], d=g["d"])
            except (OSError, ValueError, KeyError):
                pass
        if time.time() - estado["t"] > VALE and time.time() - estado["fallo"] > 300 and not estado["ocupado"]:
            estado["ocupado"] = True
            threading.Thread(target=renovar, daemon=True).start()
    fin = time.time() + espera
    while not estado["d"] and estado["ocupado"] and time.time() < fin:
        time.sleep(.1)
    return estado["d"]


def familias():
    """{nombre sin la clase: [clases, la de mayor patrimonio primero]}"""
    d = datos()
    if not d:
        return {}
    if estado.get("familias_de") != estado["t"]:
        g = {}
        for x in d["fondos"].values():
            g.setdefault(base(x["n"]), []).append(x)
        for l in g.values():
            l.sort(key=lambda x: -x["patrimonio"])
        estado.update(familias=g, familias_de=estado["t"])
    return estado["familias"]


def inflacion():
    """La de los últimos doce meses publicados: {"p": 28.1, "hasta": "2026-11"}"""
    try:
        u = economia.traer("argentina")["mes"][-12:]
        p = 1
        for _, v in u:
            p *= 1 + v / 100
        return {"p": round((p - 1) * 100, 1), "hasta": u[-1][0][:7]}
    except Exception as e:
        print("Fondos comunes, inflación:", repr(e)[:100], flush=True)
        return None


def ver(i):
    d = datos(20)
    if not d:
        raise RuntimeError("La planilla de fondos no responde")
    x = d["fondos"].get(i)
    if not x:
        raise LookupError("No encontré ese fondo en la planilla de hoy. Puede haberse cerrado")
    # el del medio de su mismo tipo y moneda, contando cada fondo una vez
    pares = {}
    for y in d["fondos"].values():
        if y["grupo"] == x["grupo"]:
            b = base(y["n"])
            if b not in pares or y["patrimonio"] > pares[b]["patrimonio"]:
                pares[b] = y
    medio = {k: round(statistics.median(l), 3) for k in ("mes", "anio", "doce", "cuesta") if len(l := [y[k] for y in pares.values() if y[k] is not None]) >= 5}
    return {**x, "base": base(x["n"]), "desde": d["desde"], "medio": medio, "pares": len(pares), "inflacion": inflacion() if x["m"] == "ARS" else None,
            "clases": [{k: y[k] for k in ("id", "n", "m", "valor", "doce", "cuesta", "minimo", "patrimonio")} for y in sorted(familias().get(base(x["n"]), []), key=lambda y: y["n"])]}
