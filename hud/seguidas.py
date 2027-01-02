"""La watch list del usuario (mi_watch_list.json): los instrumentos que eligió seguir. Lo que carga en Portafolio
entra solo, y se queda aunque después lo quite del portafolio; puede sacarlo cuando quiera.

Encabeza Qué se mueve y filtra la Agenda y las Noticias. Acá también se decide con qué palabras se reconoce a cada
empresa en un titular: se respetan las mayúsculas, porque muchos nombres son además palabras comunes (Visa, Meta, Vale).
"""
import json
import re
import threading
import time
import unicodedata
from pathlib import Path

import cartera
import fichas
import propios

AQUI = Path(__file__).resolve().parent
ARCHIVO = AQUI / "mi_watch_list.json"
PAISES = json.loads((AQUI / "empresas.json").read_text(encoding="utf-8"))
TOPE = 200
candado = threading.RLock()


def leer():
    try:
        d = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        return [[s, str(n)[:60]] for s, n in d["instrumentos"] if cartera.valido(s)]
    except FileNotFoundError:  # la primera vez arranca con lo que ya haya en el portafolio
        return [[c["s"], c["nombre"]] for c in {c["s"]: c for c in cartera.compras}.values()]
    except Exception as e:  # no pisarlo: puede ser recuperable a mano
        aparte = ARCHIVO.with_name(f"mi_watch_list_ilegible_{time.strftime('%Y%m%d_%H%M%S')}.json")
        ARCHIVO.replace(aparte)
        print(f"No pude leer tu watch list ({e!r}). La guardé aparte como {aparte.name}.")
        return []


elegidas = leer()


def guardar(nuevas):
    global elegidas
    temporal = ARCHIVO.with_suffix(".tmp")
    temporal.write_text(json.dumps({"instrumentos": nuevas}, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(ARCHIVO)
    elegidas = nuevas

# CEDEAR cuyo símbolo en Buenos Aires no es el de la acción original
OTRO = {"BRKB": "BRK-B", "DISN": "DIS", "NOKA": "NOK", "KOFM": "KOF", "XROX": "XRX", "TEN": "TS", "TXR": "TX", "TRVV": "TRV", "WBO": "WB",
        "BNG": "BG", "BBV": "BBVA", "BAYN": "BAYN.DE", "BA.C": "BAC", "PKS": "PKX", "BPA11": "BPAC11.SA", "AKO.B": "AKO-B", "ADGO": "AGRO"}


def original(s, seguro=False):
    """La acción de la que sale un CEDEAR; las demás quedan igual. `seguro`: ya se sabe que es un CEDEAR."""
    if not s.endswith(".BA"):
        return s
    base = s[:-3]
    try:
        if not seguro and base not in fichas.cedears():
            return s
    except Exception:
        return s  # sin la lista no se sabe: se vuelve a mirar en el próximo pedido
    return OTRO.get(base) or (base + ".SA" if re.fullmatch(r"[A-Z0-9]{4}(3|4|11)", base) else base)


def simbolos():
    return [s for s, _ in elegidas]


def lista():
    """Cada empresa una vez, con el símbolo de la acción original. Los índices, los futuros, los bonos y los fondos argentinos no son empresas: no van."""
    salida, compradas = {}, set(cartera.simbolos())
    for s, nombre in list(elegidas):
        if s.startswith("^") or s.endswith("=F") or propios.es(s):
            continue
        o = original(s)
        x = salida.setdefault(o, {"s": o, "nombre": re.sub(r" \(CEDEAR\)$", "", nombre), "compra": False, "como": []})
        x["compra"] |= s in compradas
        x["como"].append(s)
    return list(salida.values())


def ver():
    """`mias`: las empresas, para filtrar. `lista`: cada instrumento como lo eligió, para mostrar."""
    compradas = set(cartera.simbolos())
    return {"mias": lista(), "lista": [{"s": s, "nombre": n, "compra": s in compradas} for s, n in list(elegidas)]}


def sumar(s, nombre):
    """Suma lo que se cargó en Portafolio. Devuelve si es nuevo; si no se puede, la compra vale igual."""
    if s in simbolos():
        return False
    try:
        cambiar({"agregar": [[s, nombre]]})
        return True
    except (ValueError, OSError) as e:
        print(f"No pude sumar {s} a la watch list: {e!r}")
        return False


def cambiar(d):
    """{"agregar": [[símbolo, nombre]], "quitar": [símbolo], "exacto": si se quita solo ese o también su CEDEAR,
    "orden": [símbolos], para devolver a su lugar lo que se quitó}"""
    with candado:
        cual = (lambda s: s) if d.get("exacto") else original
        sacar = {cual(s) for s in d.get("quitar") or []}
        nuevas = [[s, n] for s, n in elegidas if cual(s) not in sacar]
        ya = {s for s, _ in nuevas}
        for s, n in d.get("agregar") or []:
            if not isinstance(s, str) or not cartera.valido(s):
                raise ValueError("Símbolo no válido")
            if s not in ya:
                ya.add(s)
                nuevas.append([s, str(n).strip()[:60] or s])
        if lugar := {s: i for i, s in enumerate(d.get("orden") or [])}:
            nuevas.sort(key=lambda x: lugar.get(x[0], len(lugar)))
        if len(nuevas) > max(TOPE, len(elegidas)):  # al juntar dos aparatos puede haber más: que se pueda ir sacando
            raise ValueError(f"En la watch list entran hasta {TOPE}")
        guardar(nuevas)


# ---------- reconocerlas en un titular ----------

def nombres_conocidos():
    return {sin_tildes(re.sub(r"\s*\(.*?\)", "", n)) for p in PAISES.values() for _, n in p["empresas"]}


def formas():
    """[(símbolo, nombre, expresión)] de cada empresa del usuario."""
    mias, otros = lista(), nombres_conocidos()
    return [(x["s"], x["nombre"], f) for x in mias if (f := forma(x["s"], x["nombre"], otros))]


def sin_tildes(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c)).replace("’", "'")


# Nombres que también son otra cosa, o que la prensa escribe distinto: la expresión reemplaza al nombre de la lista.
# Se prueba contra el título sin tildes y respetando las mayúsculas.
FORMAS = {
    "GGAL.BA": r"(Banco|Grupo( Financiero)?) Galicia|GGAL|Galicia (Financial|Mas)",
    "BMA.BA": r"Banco Macro|BMA", "TECO2.BA": r"Telecom Argentina|TECO|(?<!Deutsche )(?<!China )(?<!Chunghwa )Telecom (compr|vend|invi|gan|perd|lanz|pag|emit|y (Telefonica|Claro|Movistar))\w*",
    "TXAR.BA": r"Ternium|TXAR", "BBAR.BA": r"BBVA (Argentina|Frances)|BBAR", "TGSU2.BA": r"TGS|Transportadora de Gas del Sur", "BYMA.BA": r"BYMA|Byma|Bolsas y Mercados Argentinos",
    "CVH.BA": r"Cablevision|CVH", "PAMP.BA": r"Pampa Energia|PAMP", "YPFD.BA": r"YPF", "LOMA.BA": r"Loma Negra", "TRAN.BA": r"Transener", "IRSA.BA": r"IRSA|Irsa", "ALUA.BA": r"Aluar", "CEPU.BA": r"Central Puerto",
    "V": r"Visa (Inc|and Mastercard|y Mastercard|e Mastercard|earnings|stock|shares|Direct)|(Mastercard|Amex|American Express)( and| y| e|,) Visa|acciones de Visa",
    "META": r"(?<!^)(?<![.:?!] )Meta(?= )(?! (de|anual|fiscal|mensual|para))|Meta (Platforms|AI|Quest|says|to|plans|is|has|will|shares|stock|faces|wins|loses|cuts|unveils|launches|signs|hires|lanza|compra|anuncia|despide|invierte|presenta|enfrenta)|Facebook|Instagram|WhatsApp",
    "GOOGL": r"Google|Alphabet|YouTube|Waymo", "GOOG": r"Google|Alphabet|YouTube|Waymo", "LLY": r"Eli Lilly|Lilly", "BRK-B": r"Berkshire( Hathaway)?|Warren Buffett", "MSFT": r"Microsoft|LinkedIn", "TSLA": r"Tesla",
    "AMZN": r"Amazon(?! (rainforest|basin|forest|river|deforest|tribe|region|jungle))|AWS", "AAPL": r"Apple(?! (pie|juice|cider|orchard|grower|farm|crop))", "JPM": r"JP ?Morgan|J\.P\. Morgan", "MU": r"Micron(?! Solutions)", "AMD": r"AMD",
    "VALE3.SA": r"Vale SA|Vale S\.A\.|(minera|mineradora|miner|mining giant) Vale|acoes da Vale|(?<!^)(?<!\")Vale's|Vale (e|and|y) (Petrobras|BHP)|Petrobras (e|and|y) Vale",
    "PETR4.SA": r"Petrobras", "VIVT3.SA": r"Telefonica Brasil|(operadora|telco|empresa) Vivo|Vivo (e|and) (TIM|Claro)", "BBAS3.SA": r"Banco do Brasil", "B3SA3.SA": r"\bB3\b", "BBDC4.SA": r"Bradesco", "ITUB4.SA": r"Itau", "ITSA4.SA": r"Itausa",
    "SAN.MC": r"(Banco|Grupo) Santander|Santander(?=.*\b(banco|bank|bancos|banks|banca|BBVA|Botin|profit|beneficio|acciones|shares|UK|Webster|TSB)\b)|\b(banco|bank|bancos|BBVA)\b.*Santander",
    "BBVA.MC": r"BBVA(?! (Argentina|Mexico|Colombia|Peru))", "AI.PA": r"Air Liquide", "ISA.CL": r"Interconexion Electrica|\bISA (Energia|Interchile|y Ecopetrol)", "EXITO.CL": r"(Grupo|Almacenes) Exito", "MINEROS.CL": r"Mineros S\.?A",
    "CPG.L": r"Compass Group", "GMG.AX": r"Goodman Group", "INVE-B.ST": r"Investor AB", "6098.T": r"Recruit Holdings", "VAPORES.SN": r"Compania Sud ?Americana de Vapores|CSAV", "ANDINA-B.SN": r"(Embotelladora|Coca-Cola) Andina",
    "RELIANCE.NS": r"Reliance (Industries|Retail|Jio)|Jio\b|Ambani", "LICI.NS": r"LIC\b(?! OF)", "TITAN.NS": r"Titan Company", "HEXA-B.ST": r"Hexagon AB", "G.MI": r"Generali", "ENI.MI": r"\bEni\b|ENI\b", "TRN.MI": r"Terna\b", "LDO.MI": r"Leonardo (SpA|DRS|e |CEO)|(gruppo|defen[cs]e group) Leonardo",
    "PNDORA.CO": r"Pandora (A/S|jewel|sales|shares)|jewell?er Pandora", "ZURN.SW": r"Zurich (Insurance|Seguros)|(insurer|aseguradora) Zurich", "SHEL.L": r"Shell(?! (company|companies|shock|script))", "NG.L": r"National Grid", "2308.TW": r"Delta Electronics", "2882.TW": r"Cathay Financial",
    "2382.TW": r"Quanta Computer", "3711.TW": r"ASE Technology", "WOW.AX": r"Woolworths(?! (South|Holdings))", "NAB.AX": r"\bNAB\b|National Australia Bank", "CP.TO": r"Canadian Pacific|CPKC", "TD.TO": r"TD Bank|Toronto-Dominion", "BN.TO": r"Brookfield", "RY.TO": r"Royal Bank of Canada|RBC\b",
    "S": r"SentinelOne", "UMG.AS": r"Universal Music", "9984.T": r"SoftBank", "9983.T": r"Uniqlo|Fast Retailing", "2317.TW": r"Foxconn|Hon Hai", "2330.TW": r"TSMC", "8306.T": r"\bMUFG\b|Mitsubishi UFJ", "PE&OLES.MX": r"Industrias Penoles|Penoles(?=.*\b(minera|plata|BMV)\b)", "ASURB.MX": r"\bAsur\b", "ISP.MI": r"Intesa( Sanpaolo)?",
    "SUPV.BA": r"Supervielle", "EDN.BA": r"Edenor", "CRES.BA": r"Cresud", "COME.BA": r"Comercial del Plata", "TGNO4.BA": r"TGN|Transportadora de Gas del Norte", "METR.BA": r"Metro[Gg][Aa][Ss]", "MIRG.BA": r"Mirgor", "HARG.BA": r"Holcim Argentina",
    "MELI": r"Mercado ?Libre", "GLOB": r"Globant", "VIST": r"Vista (Energy|Oil)|Galuccio", "TS": r"Tenaris", "TX": r"Ternium",
    # del S&P 500
    "MSCI": r"MSCI Inc", "WMB": r"Williams (Companies|Cos)", "EQT": r"EQT Corp",
    "NDAQ": r"Nasdaq (Inc|Private Market)", "SPGI": r"S&P Global(?! (Market Intelligence|Commodity|Mobility|PMI|Platts|Flash|manufacturing|services))", "MCO": r"Moody's (Corp|shares|earnings|stock)", "TGT": r"Target(?= (Corp|stores?|shares|stock|CEO|sales|earnings|shoppers|to (cut|hire|close|open)))|(Walmart|Costco)( and| y|,) Target",
    "GEN": r"Gen Digital", "VTR": r"Ventas (Inc|REIT)", "DOW": r"Dow (Inc|Chemical)", "BALL": r"Ball Corp", "XYZ": r"Block Inc|(Dorsey|Cash App|Square).*\bBlock\b|\bBlock\b.*(Dorsey|Cash App|Square)", "BKNG": r"Booking(\.com| Holdings)", "CARR": r"Carrier Global", "SO": r"Southern Co(mpany)?\b", "PGR": r"Progressive Corp",
    "POOL": r"Pool Corp", "RF": r"Regions (Financial|Bank)", "ROST": r"Ross Stores", "STT": r"State Street", "TRV": r"Travelers (Cos|Companies)|insurer Travelers", "MTCH": r"Match Group|Tinder", "PSA": r"Public Storage", "ALL": r"Allstate", "FOX": r"Fox Corp", "FOXA": r"Fox Corp", "NWS": r"News Corp", "NWSA": r"News Corp",
    "F": r"Ford(?! (Foundation|administration|presidency))(?= (Motor|to|recalls?|says|shares|stock|CEO|plans|cuts|will|and|y|anuncia|invierte|compra|lanza|Otosan|India|Europe))|Ford Motor|(GM|General Motors|Stellantis|Volkswagen|Toyota)( and| y|,) Ford", "GM": r"General Motors|\bGM\b", "GE": r"GE Aerospace|General Electric", "KEY": r"KeyCorp|KeyBank",
    "D": r"Dominion Energy", "DOV": r"Dover Corp", "J": r"Jacobs Solutions", "LIN": r"Linde\b", "O": r"Realty Income", "ON": r"onsemi|ON Semiconductor", "IT": r"Gartner", "A": r"Agilent", "C": r"Citigroup|Citi\b(?!( Field|es))", "BAC": r"Bank of America|BofA", "WFC": r"Wells Fargo", "T": r"AT&T", "KO": r"Coca-Cola(?! (FEMSA|HBC|Europacific|Consolidated|Andina))",
    "PEP": r"PepsiCo|Pepsi\b", "MCD": r"McDonald's", "IBM": r"\bIBM\b", "HD": r"Home Depot", "X": r"US Steel|U\.S\. Steel", "SNDK": r"SanDisk|Sandisk", "PLTR": r"Palantir", "ORCL": r"Oracle(?! (of|cards?))", "CAT": r"Caterpillar", "DE": r"John Deere|Deere\b", "TPR": r"Tapestry Inc|Coach owner Tapestry", "HUM": r"Humana\b(?= (Inc|shares|stock|CEO|to|says))|insurer Humana",
    "EL": r"Estee Lauder", "PARA": r"Paramount", "PSKY": r"Paramount", "WBD": r"Warner Bros", "CME": r"CME Group", "ICE": r"Intercontinental Exchange", "ED": r"Con(solidated)? Edison|ConEd", "EIX": r"Edison International", "CB": r"Chubb\b", "L": r"Loews Corp", "WELL": r"Welltower", "RL": r"Ralph Lauren", "APP": r"AppLovin", "NOW": r"ServiceNow",
}
# las argentinas que además cotizan en Nueva York
FORMAS |= {a: FORMAS[b + ".BA"] for a, b in {"GGAL": "GGAL", "BMA": "BMA", "TEO": "TECO2", "BBAR": "BBAR", "TGS": "TGSU2", "PAM": "PAMP", "YPF": "YPFD",
                                             "LOMA": "LOMA", "IRS": "IRSA", "CEPU": "CEPU", "SUPV": "SUPV", "EDN": "EDN", "CRESY": "CRES"}.items()}
COLA = re.compile(r",? (Incorporated|Inc\.?|Corporation|Corp\.?|Company|Compan(y|ies)|& Co\.?|Co\.?,? ?Ltd\.?|Co\.|Limited|Ltd\.?|Holdings?|Group|PLC|plc|AG|SE|NV|N\.V\.|S\.p\.A\.|A/S|AB|ASA|Oyj|S\.A\.B?\.?( de C\.V\.)?|SA|The|\(publ\)|\(The\)|Class [A-C])$")


def pelado(nombre):
    """El nombre sin "Inc.", "S.A." y demás."""
    n = nombre.strip().removeprefix("The ")
    while (m := COLA.sub("", n).rstrip(" ,&")) != n and len(m) > 1:
        n = m
    return n


def forma(s, nombre, otros=()):
    """La expresión que reconoce a la empresa en un título, o nada si el nombre no alcanza para saberlo."""
    partes = [FORMAS[s]] if s in FORMAS else []
    if not partes:
        n = sin_tildes(nombre)
        for p in [re.sub(r"\s*\(.*?\)", "", n), *re.findall(r"\(([^)]{3,})\)", n)]:
            p = pelado(p)
            if len(p) < 2 or p.isdigit() or p in ("CEDEAR", "Bancolombia S"):
                continue
            # "Siemens" no es "Siemens Energy", si esa también es una empresa conocida
            resto = {o[len(p):].split()[0] for o in otros if o.startswith(p + " ")}
            partes.append(re.escape(p) + (f"(?! ({'|'.join(map(re.escape, resto))})\\b)" if resto else ""))
    base = re.escape(s.split(".")[0])
    if re.fullmatch(r"[A-Z][A-Z\\-]*", base):
        partes.append(rf"\({base}\)|\${base}|(?:NYSE|NASDAQ|Nasdaq): ?{base}")
    return re.compile(rf"(?<![A-Za-z0-9])(?:{'|'.join(f'(?:{p})' for p in partes)})(?![A-Za-z0-9])") if partes else None
