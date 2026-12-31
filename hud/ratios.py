"""Ratios financieros de una empresa: rentabilidad, liquidez, deuda, eficiencia, caja, crecimiento y valuación.

La lista, con nombres, cuentas y explicaciones, está en ratios.json: la lee también la pantalla. Acá se arman las
cantidades (ventas, patrimonio promedio, caja libre…) con los balances de Yahoo y se hacen las divisiones.

Criterios:
  - «Hoy» usa los últimos doce meses para lo que se gana y el último balance para lo que se tiene. Los años son fiscales.
  - Lo que se compara con lo que se gana en un año (patrimonio, activo) va en promedio entre el principio y el final.
  - Los balances argentinos en pesos usan el saldo final y no llevan crecimiento: Yahoo mezcla años ajustados por inflación con otros que no.
  - Un CEDEAR usa los datos de la empresa original.
  - Si el dato falta o el resultado no significa nada (patrimonio negativo, pérdida), no hay número y se dice por qué.
  - Las referencias son la mediana de cada sector del S&P 500, calculada igual. Tarda cerca de un minuto y se guarda tres días.
"""
import json
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import median

from yfinance.data import YfData

import fichas
import movidas
import sec
import seguidas

LISTA = json.loads((Path(__file__).resolve().parent / "ratios.json").read_text(encoding="utf-8"))
DEFS = [r for g in LISTA["grupos"] for r in g["ratios"]]
GRUPO = {r["k"]: g["k"] for g in LISTA["grupos"] for r in g["ratios"]}
RECUERDO = Path(tempfile.gettempdir()) / "hud-mercado-ratios.json"
VERSION, VALE, MINIMAS = 2, 3 * 86400, 8

CUENTAS = """OperatingRevenue CostOfRevenue GrossProfit OperatingIncome EBIT NormalizedEBITDA PretaxIncome TaxProvision NetIncome
NetIncomeCommonStockholders InterestExpense InterestPaidSupplementalData InterestPaidCFF InterestPaidCFO ReconciledDepreciation NetInterestIncome NonInterestExpense CreditLossesProvision TotalAssets
CurrentAssets CashAndCashEquivalents CashCashEquivalentsAndShortTermInvestments Inventory AccountsReceivable Receivables CurrentLiabilities
AccountsPayable TotalDebt LongTermDebt StockholdersEquity TotalEquityGrossMinorityInterest TotalLiabilitiesNetMinorityInterest RetainedEarnings
GoodwillAndOtherIntangibleAssets OrdinarySharesNumber NetLoan TotalDeposits OperatingCashFlow CapitalExpenditure FreeCashFlow CashDividendsPaid
RepurchaseOfCapitalStock""".split()


# ---------- balances ----------

def bajar(s):
    """{cuenta: {"annual" | "quarterly" | "trailing": {fecha: valor}}} y la moneda en que está escrito."""
    ahora = int(time.time())
    r = YfData().get_raw_json("https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/" + s, params={
        "symbol": s, "period1": ahora - 6 * 366 * 86400, "period2": ahora, "type": ",".join(p + c for c in CUENTAS for p in ("annual", "quarterly", "trailing"))})
    c, monedas = {}, {}
    for x in r["timeseries"]["result"] or []:
        clave = x["meta"]["type"][0]
        p = next(p for p in ("annual", "quarterly", "trailing") if clave.startswith(p))
        for v in x.get(clave) or []:
            if v and v["reportedValue"].get("raw") is not None:
                c.setdefault(clave[len(p):], {}).setdefault(p, {})[v["asOfDate"]] = (v["reportedValue"]["raw"], v.get("currencyCode"))
                if clave[len(p):] == "TotalAssets":
                    monedas[v["asOfDate"]] = v.get("currencyCode")
    if not monedas:
        raise LookupError(f"Yahoo no tiene balances de {s}")
    moneda = monedas[max(monedas)]
    # si la empresa cambió de moneda, lo viejo no se puede mezclar
    return {n: {p: {f: v for f, (v, m) in d.items() if m == moneda or n == "OrdinarySharesNumber"} for p, d in t.items()} for n, t in c.items()}, moneda


def dias(a, b):
    return (date.fromisoformat(a) - date.fromisoformat(b)).days


class Libro:
    """Lee las cuentas de una empresa en una fecha."""

    def __init__(self, c, moneda):
        self.c, self.moneda, self.inflacion = c, moneda, moneda == "ARS"
        self.anios = sorted(f for f in self.serie("TotalAssets", "annual") if f in self.neta("annual"))[-4:]
        self.fecha, self.modo = self.ultimo()

    def serie(self, n, p):
        return self.c.get(n, {}).get(p, {})

    def neta(self, p):
        return {**self.serie("NetIncome", p), **self.serie("NetIncomeCommonStockholders", p)}

    def ultimo(self):
        """El período más nuevo: doce meses (los da Yahoo o se suman cuatro trimestres) o, si no hay, el último año."""
        anual = self.anios[-1] if self.anios else ""
        movil = max(self.neta("trailing"), default="")
        q = sorted(self.neta("quarterly"))[-4:]
        if movil > anual and movil >= max(q, default=""):
            return movil, "trailing"
        if len(q) == 4 and q[-1] > anual and 250 < dias(q[-1], q[0]) < 290:
            return q[-1], "suma"
        if movil > anual:
            return movil, "trailing"
        if not anual:
            raise LookupError("Yahoo no tiene un año completo de resultados de esta empresa")
        return anual, "annual"

    def flujo(self, n, f, modo):
        """Lo que pasó en el período que termina en esa fecha."""
        if modo == "suma":
            return self.sumar(n, f)
        v = self.serie(n, modo).get(f)
        return self.sumar(n, f) if v is None and modo == "trailing" else v

    def sumar(self, n, f):
        q = sorted((k, v) for k, v in self.serie(n, "quarterly").items() if k <= f)[-4:]
        return sum(v for _, v in q) if len(q) == 4 and q[-1][0] == f and 250 < dias(q[-1][0], q[0][0]) < 290 else None

    def saldo(self, n, f, margen=20):
        """Lo que había en esa fecha, o cerca."""
        todo = {**self.serie(n, "quarterly"), **self.serie(n, "annual")}
        cerca = min(todo, key=lambda k: abs(dias(k, f)), default=None)
        return todo[cerca] if cerca and abs(dias(cerca, f)) <= margen else None

    def corte(self):
        """La fecha del último balance: puede ser posterior a la de los resultados."""
        return max([*self.serie("TotalAssets", "quarterly"), *self.serie("TotalAssets", "annual")])


def ventas_de(costo, bruta, operativas):
    # las ventas de Yahoo a veces vienen duplicadas (Novo Nordisk): se prefiere la suma que por definición las da
    return costo + bruta if costo is not None and bruta is not None else operativas


def suma(*v):
    return None if any(x is None for x in v) else sum(v)


def cantidades(l, f, modo, balance):
    """Todo lo que hace falta para las cuentas, en la moneda del balance."""
    flujo, saldo = (lambda n: l.flujo(n, f, modo)), (lambda n: l.saldo(n, balance))
    un_anio_antes = date.fromisoformat(f).replace(year=int(f[:4]) - 1, day=min(28, int(f[8:]))).isoformat()

    def primero(leer, *ns):
        return next((v for n in ns if (v := leer(n)) is not None), None)

    def promedio(leer):
        ahora, antes = leer(balance), None if l.inflacion else leer(un_anio_antes)
        return ahora if ahora is None or antes is None else (ahora + antes) / 2

    def efectivo(d):
        return next((v for n in ("CashCashEquivalentsAndShortTermInvestments", "CashAndCashEquivalents") if (v := l.saldo(n, d)) is not None), None)

    def cobrar(d):
        return next((v for n in ("AccountsReceivable", "Receivables") if (v := l.saldo(n, d)) is not None), None)

    def deuda(d):  # si nunca figura deuda, no tiene; si falta solo en el último balance (Aluar), vale la del anterior
        if not l.c.get("TotalDebt"):
            return 0 if l.saldo("CurrentLiabilities", d) is not None else None
        return l.saldo("TotalDebt", d, 100)

    def capital(d):
        p, c = l.saldo("StockholdersEquity", d), efectivo(d)
        total = l.saldo("TotalEquityGrossMinorityInterest", d)
        return suma(deuda(d), p if total is None else total, None if c is None else -c)

    m = {"ventas": ventas_de(flujo("CostOfRevenue"), flujo("GrossProfit"), flujo("OperatingRevenue")), "bruta": flujo("GrossProfit"), "costo": flujo("CostOfRevenue"),
         "operativa": flujo("OperatingIncome"), "neta": primero(flujo, "NetIncomeCommonStockholders", "NetIncome"),
         "caja_operativa": flujo("OperatingCashFlow"), "libre": flujo("FreeCashFlow"), "activo": saldo("TotalAssets"), "corriente": saldo("CurrentAssets"),
         "pasivo_corriente": saldo("CurrentLiabilities"), "efectivo": efectivo(balance), "pasivo": saldo("TotalLiabilitiesNetMinorityInterest"),
         "patrimonio": saldo("StockholdersEquity"), "retenidas": saldo("RetainedEarnings"), "neto_intereses": flujo("NetInterestIncome"), "gastos": flujo("NonInterestExpense"),
         "prestamos": saldo("NetLoan"), "depositos": saldo("TotalDeposits"), "acciones": saldo("OrdinarySharesNumber")}
    # se arma con sus partes: el EBITDA ya hecho de Yahoo a veces está mal (CME figura con la décima parte)
    m["ebitda"] = suma(flujo("OperatingIncome"), flujo("ReconciledDepreciation"))
    if m["ebitda"] is None:
        m["ebitda"] = flujo("NormalizedEBITDA")
    # si no detalla los intereses del período, los que pagó; negativo es un dato mal cargado (Aluar)
    pagos = flujo("InterestExpense")
    m["intereses"] = pagos if pagos and pagos > 0 else next((abs(v) for n in ("InterestPaidSupplementalData", "InterestPaidCFF", "InterestPaidCFO") if (v := flujo(n))), None)
    for k, n in (("inversion", "CapitalExpenditure"), ("previsiones", "CreditLossesProvision")):
        m[k] = None if flujo(n) is None else abs(flujo(n))
    # si presentó el flujo de caja y no figuran dividendos o recompras, no hubo; salvo que estén en el último año y falten en los doce meses (Aluar)
    for k, n in (("dividendos", "CashDividendsPaid"), ("recompras", "RepurchaseOfCapitalStock")):
        m[k] = abs(flujo(n)) if flujo(n) is not None else 0 if m["caja_operativa"] is not None and (modo == "annual" or not (l.anios and l.serie(n, "annual").get(l.anios[-1]))) else None
    minoritarios = saldo("TotalEquityGrossMinorityInterest")
    if m["pasivo"] is None and m["activo"] is not None:
        m["pasivo"] = suma(m["activo"], -(minoritarios if minoritarios is not None else m["patrimonio"])) if (minoritarios if minoritarios is not None else m["patrimonio"]) is not None else None
    m["minoritarios"] = max(0, minoritarios - m["patrimonio"]) if minoritarios is not None and m["patrimonio"] is not None else 0
    banco = m["corriente"] is None and (m["prestamos"] is not None or m["neto_intereses"] is not None) and m["operativa"] is None
    m["deuda"] = deuda(balance)
    m["deuda_neta"] = suma(m["deuda"], None if m["efectivo"] is None else -m["efectivo"])
    antes, impuesto = flujo("PretaxIncome"), flujo("TaxProvision")
    tasa = min(.5, max(0, impuesto / antes)) if antes and antes > 0 and impuesto is not None else .25
    m["nopat"] = None if m["operativa"] is None else m["operativa"] * (1 - tasa)
    m["activo_prom"], m["patrimonio_prom"] = promedio(lambda d: l.saldo("TotalAssets", d)), promedio(lambda d: l.saldo("StockholdersEquity", d))
    m["capital_prom"], m["cobrar_prom"] = promedio(capital), promedio(cobrar)
    m["inventario_prom"], m["pagar_prom"] = promedio(lambda d: l.saldo("Inventory", d)), promedio(lambda d: l.saldo("AccountsPayable", d))
    m["rapido"] = suma(m["efectivo"], cobrar(balance))
    m["trabajo"] = suma(m["corriente"], None if m["pasivo_corriente"] is None else -m["pasivo_corriente"])
    m["empleado"] = suma(m["activo"], None if m["pasivo_corriente"] is None else -m["pasivo_corriente"])
    m["tangible"] = None if m["patrimonio"] is None else m["patrimonio"] - (saldo("GoodwillAndOtherIntangibleAssets") or 0)
    m["devuelto"], m["ingresos_banco"] = suma(m["dividendos"], m["recompras"]), m["ventas"]
    if banco:  # su negocio es deber y prestar: estas cuentas no dicen nada
        for k in ("bruta", "ebitda", "deuda", "deuda_neta", "capital_prom", "caja_operativa", "libre", "inversion", "cobrar_prom", "costo"):
            m[k] = None
    else:
        for k in ("gastos", "neto_intereses", "prestamos", "depositos", "previsiones", "ingresos_banco"):
            m[k] = None
    return {k: v for k, v in m.items() if v is not None}, banco


# ---------- cuentas ----------

FALTA, PERDIDA, NEGATIVO, SIN_DEUDA, RARO = "falta", "perdida", "negativo", "sin_deuda", "raro"
# lo que no se mide en un banco, porque deber y prestar es su negocio
NO_BANCO = {r["k"] for g in LISTA["grupos"] if g["k"] in ("liquidez", "eficiencia") for r in g["ratios"]} | set("""roic roce m_bruto m_ebitda m_operativo m_libre deuda_patrimonio
deuda_ebitda cobertura caja_deuda altman piotroski caja_ganancia inversion_ventas c_libre p_libre ev_ebitda ev_operativa ev_ventas r_libre libre_accion""".split())


def cociente(m, d):
    """(valor, motivo). Sin número cuando el divisor no es positivo o la comparación pierde sentido."""
    a, b = m.get(d["num"]), m.get(d["den"])
    if m.get("deuda") == 0 and (d["k"] == "caja_deuda" or d["k"] == "cobertura" and b is None):
        return None, SIN_DEUDA
    if a is None or b is None:
        return None, FALTA
    if b <= 0:
        return None, PERDIDA if d["den"] in ("neta", "libre", "ebitda", "operativa") else NEGATIVO if d["den"] in ("patrimonio", "patrimonio_prom", "tangible", "capital_prom", "empleado") else FALTA
    if d["k"] in ("pe", "ev_ebitda", "ev_operativa", "ev_ventas") and a <= 0:
        return None, FALTA
    v = a / b * d["por"]
    if d["k"] == "caja_deuda" and v > 5000:
        return None, SIN_DEUDA
    return (None, RARO) if d["f"] == "d" and v > 1500 else (v, None)  # un bróker no tiene proveedores como los demás


def cambio(ahora, antes, con_signo=False):
    """Crecimiento en %. Con pérdidas de por medio el porcentaje no significa nada."""
    if ahora is None or antes is None:
        return None, FALTA
    if antes <= 0 or con_signo and ahora <= 0:
        return None, PERDIDA
    return (ahora / antes - 1) * 100, None


def altman(m):
    if any(m.get(k) is None for k in ("trabajo", "retenidas", "operativa", "valor", "ventas", "activo", "pasivo")) or not m["pasivo"] > 0:
        return None
    a = m["activo"]
    return 1.2 * m["trabajo"] / a + 1.4 * m["retenidas"] / a + 3.3 * m["operativa"] / a + .6 * m["valor"] / m["pasivo"] + m["ventas"] / a


def piotroski(l, f, previo):
    """Las nueve señales del último año fiscal contra el anterior: {señal: sí o no}, o nada si falta alguna."""
    (h, _), (a, _) = cantidades(l, f, "annual", f), cantidades(l, previo, "annual", previo)
    try:
        largo = [(l.saldo("LongTermDebt", d) or 0) / x["activo"] for d, x in ((f, h), (previo, a))]
        return {"Ganó plata": h["neta"] > 0, "El negocio generó caja": h["caja_operativa"] > 0, "Subió el ROA": h["neta"] / h["activo"] > a["neta"] / a["activo"],
                "Entró más caja que ganancia": h["caja_operativa"] > h["neta"], "Bajó la deuda de largo plazo": largo[0] < largo[1] or largo == [0, 0],
                "Subió la liquidez": h["corriente"] / h["pasivo_corriente"] > a["corriente"] / a["pasivo_corriente"], "No emitió acciones": h["acciones"] <= a["acciones"] * 1.001,
                "Subió el margen bruto": h["bruta"] / h["ventas"] > a["bruta"] / a["ventas"], "Subió la rotación de activos": h["ventas"] / h["activo"] > a["ventas"] / a["activo"]}
    except (KeyError, ZeroDivisionError):
        return None


def calcular(m, l=None, f=None, previo=None):
    """{ratio: (valor, motivo)} de lo que sale de los balances y, si `m` trae el valor de mercado, de la valuación."""
    r = {d["k"]: cociente(m, d) for d in DEFS if d["den"]}
    ciclo = [r[k][0] for k in ("dias_inventario", "dias_cobro", "dias_pago")]
    r["ciclo"] = (ciclo[0] + ciclo[1] - ciclo[2], None) if None not in ciclo else (None, FALTA)
    z = altman(m)
    r["altman"] = (z, None if z is not None else FALTA)
    if l and f:
        señales = piotroski(l, f, previo) if previo else None
        r["piotroski"] = (sum(señales.values()), None) if señales else (None, FALTA)
        for k in ("c_ventas", "c_neta", "c_libre"):
            r[k] = (None, "inflacion" if l.inflacion else FALTA)
        if previo and not l.inflacion:
            h, a = cantidades(l, f, "annual", f)[0], cantidades(l, previo, "annual", previo)[0]
            r |= {"c_ventas": cambio(h.get("ventas"), a.get("ventas")), "c_neta": cambio(h.get("neta"), a.get("neta"), True), "c_libre": cambio(h.get("libre"), a.get("libre"), True)}
    return r


def ultimo_trimestre(l, serie, movil):
    """Yahoo a veces ya da los doce meses y todavía no el trimestre (NVIDIA): es lo que falta para llegar a esa suma."""
    if l.modo == "trailing" and movil is not None and l.fecha not in serie:
        tres = sorted(f for f in serie if f < l.fecha)[-3:]
        if len(tres) == 3 and 80 < dias(l.fecha, tres[-1]) < 100 and 170 < dias(tres[-1], tres[0]) < 195:
            return {**serie, l.fecha: movil - sum(serie[f] for f in tres)}
    return serie


def trimestre(l):
    """Último trimestre (o semestre) contra el mismo del año anterior."""
    r = {}
    ventas = {f: ventas_de(l.serie("CostOfRevenue", "quarterly").get(f), l.serie("GrossProfit", "quarterly").get(f), l.serie("OperatingRevenue", "quarterly").get(f)) for f in l.serie("OperatingRevenue", "quarterly")}
    ventas = {f: v for f, v in ventas.items() if v is not None}
    doce = ventas_de(*(l.serie(n, "trailing").get(l.fecha) for n in ("CostOfRevenue", "GrossProfit", "OperatingRevenue")))
    for k, s, signo in (("c_ventas_t", ultimo_trimestre(l, ventas, doce), False), ("c_neta_t", ultimo_trimestre(l, l.neta("quarterly"), l.neta("trailing").get(l.fecha)), True)):
        f = max(s, default=None)
        antes = next((s[x] for x in s if 350 < dias(f, x) < 380), None) if f else None
        r[k] = (None, "inflacion") if l.inflacion else cambio(s.get(f), antes, signo) if f and f >= l.fecha else (None, FALTA)
    return r


def base(s):
    """Lo que sale solo de los balances, sin precio."""
    c, moneda = bajar(s)
    return Libro(c, moneda)


# ---------- precio ----------

def cotiza(s):
    """La cotización de Yahoo, con el precio en la moneda entera (Londres cotiza en peniques)."""
    def una():
        r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": s})["quoteResponse"]["result"]
        if not r or r[0].get("regularMarketPrice") is None:
            raise LookupError(f"Yahoo no tiene datos de {s}")
        return r[0]
    q = None
    if s in movidas.agenda.conocidas():
        try:
            q = movidas.cotizar().get(s)
        except Exception:
            q = None
    q = dict(q or movidas.recordar(("cotiza", s), 60, una))
    if q.get("currency") in fichas.ENTERA:
        q["currency"] = fichas.ENTERA[q["currency"]]
        q["regularMarketPrice"] /= 100
    return q


DE_ACCIONISTAS = {"pe", "pb", "ptb", "r_dividendo", "r_total"}


def dos_valores(m, q):
    """Si el valor de mercado no corresponde a lo que gana y tiene el accionista, según el P/E y el valor libro que da Yahoo.
    Pasa cuando la mayoría está en manos de socios sin acciones (Interactive Brokers) o cuando el dato está mal."""
    pe, pb = q.get("trailingPE"), q.get("priceToBook")
    if not (m.get("valor") and pe and pb and pb > 0 and (m.get("neta") or 0) > 0 and (m.get("patrimonio") or 0) > 0):
        return False
    a, b = m["valor"] / m["neta"] / pe, m["valor"] / m["patrimonio"] / pb
    return min(a, b) > 1.4 or max(a, b) < 1 / 1.4


def con_precio(m, cap):
    """Agrega el valor de mercado, ya en la moneda del balance."""
    if cap:
        m["valor"] = cap
        n = suma(m.get("deuda"), -m["efectivo"] if "efectivo" in m else None)
        if n is not None:
            m["empresa"] = cap + n + m.get("minoritarios", 0)
    return m


# ---------- referencias del S&P 500 ----------

candado = threading.Lock()
DE_CADA_UNA = ("pe", "m_neto", "c_ventas", "deuda_ebitda", "r_dividendo")  # lo que se guarda por empresa, para el buscador con filtros
referencia = {"t": 0, "v": None, "empresas": {}, "van": 0, "total": 0, "corre": False}


def cargar_recuerdo():
    try:
        d = json.loads(RECUERDO.read_text(encoding="utf-8"))
        if d["version"] == VERSION:
            referencia.update(t=d["t"], v=d["v"], empresas=d["empresas"])
    except (OSError, ValueError, KeyError, TypeError):
        pass


cargar_recuerdo()


def de_lista(s, q):
    """Los ratios de una empresa del S&P 500, para las medianas."""
    l = base(s)
    m, banco = cantidades(l, l.fecha, l.modo, l.corte())
    if l.moneda == q.get("currency"):
        con_precio(m, q.get("marketCap"))
        if dos_valores(m, q):
            m.pop("valor"), m.pop("empresa", None)
    a = l.anios
    r = {**calcular(m, l, a[-1] if a else None, a[-2] if len(a) > 1 else None), **trimestre(l), **tres_anios(l), **futuro(q.get("forwardPE"), q.get("epsCurrentYear"), q.get("epsForward"), q.get("currency") == q.get("financialCurrency"))}
    return {k: v for k, (v, _) in r.items() if v is not None and not (banco and k in NO_BANCO)}, banco


def tres_anios(l):
    if l.inflacion:
        return {"c_ventas_3": (None, "inflacion")}
    if len(l.anios) < 4 or not 1060 < dias(l.anios[-1], l.anios[0]) < 1130:
        return {"c_ventas_3": (None, FALTA)}
    a, h = (cantidades(l, f, "annual", f)[0].get("ventas") for f in (l.anios[0], l.anios[-1]))
    return {"c_ventas_3": ((h / a) ** (1 / 3) * 100 - 100, None) if a and h and a > 0 and h > 0 else (None, FALTA)}


def futuro(pe, este, proximo, comparables):
    """P/E futuro y PEG, con las estimaciones de los analistas."""
    if not comparables or pe is None:
        return {"pe_futuro": (None, FALTA), "peg": (None, FALTA)}
    if pe <= 0:
        return {"pe_futuro": (None, PERDIDA), "peg": (None, PERDIDA)}
    crece = (proximo / este - 1) * 100 if este and proximo and este > 0 else None
    if crece is not None and crece > 100:  # sale de una ganancia casi nula, no de crecer
        return {"pe_futuro": (pe, None), "peg": (None, "salto")}
    return {"pe_futuro": (pe, None), "peg": (pe / crece, None) if crece and crece > 0 else (None, "baja" if crece is not None else FALTA)}


def medir():
    """Recorre el S&P 500 y saca la mediana de cada ratio por sector."""
    try:
        mapa, cot = movidas.sectores(), movidas.cotizar()
        referencia.update(van=0, total=len(mapa))
        por, cada, fallan = {}, {}, 0

        def una(s):
            for intento in (0, 1):
                try:
                    return s, de_lista(s, cot.get(s, {}))
                except LookupError:
                    return s, None
                except Exception:
                    time.sleep(2 * intento + 1)
            return s, None
        with ThreadPoolExecutor(4) as p:
            for s, d in p.map(una, mapa):
                referencia["van"] += 1
                fallan += d is None
                r, banco = d or (None, False)
                if r:
                    cada[s] = {"p": cot.get(s, {}).get("regularMarketPrice"), "banco": banco, "r": {k: round(r[k], 4) for k in DE_CADA_UNA if k in r}}
                if fallan > 60:
                    raise RuntimeError("Yahoo dejó de responder")
                for k, v in (r or {}).items():
                    por.setdefault(mapa[s][0], {}).setdefault(k, []).append(v)
                    por.setdefault("todas", {}).setdefault(k, []).append(v)
        v = {sector: {k: [round(median(l), 4), len(l)] for k, l in x.items() if len(l) >= MINIMAS} for sector, x in por.items()}
        referencia.update(v=v, empresas=cada, t=time.time())
        RECUERDO.write_text(json.dumps({"version": VERSION, "t": referencia["t"], "v": v, "empresas": cada}), encoding="utf-8")
    except Exception as e:
        print("Ratios: sin referencias del sector:", repr(e)[:150], flush=True)
        referencia["fallo"] = time.time()
    finally:
        referencia["corre"] = False


def preparar():
    """Si las referencias no están o vencieron, las empieza a calcular aparte."""
    with candado:
        if time.time() - referencia["t"] > VALE and not referencia["corre"] and time.time() - referencia.get("fallo", 0) > 600:
            referencia["corre"] = True
            threading.Thread(target=medir, daemon=True).start()


def empresas():
    """Los ratios de cada empresa del S&P 500, para el buscador con filtros."""
    preparar()
    return {"v": referencia["empresas"], "listo": bool(referencia["empresas"]), "fecha": referencia["t"] or None, **{k: referencia[k] for k in ("corre", "van", "total")}}


def sector(nombre):
    """Medianas del sector; si no están o vencieron, las empieza a calcular."""
    preparar()
    v = referencia["v"] or {}
    return {"nombre": nombre, "medianas": v.get(nombre, {}), "todas": v.get("todas", {}), "listo": bool(v), "corre": referencia["corre"], "van": referencia["van"], "total": referencia["total"]}


# ---------- una empresa ----------

def perfil(s):
    """Datos generales y estimaciones, en un solo pedido."""
    def traer():
        r = YfData().get_raw_json("https://query2.finance.yahoo.com/v10/finance/quoteSummary/" + s,
                                  params={"modules": "assetProfile,defaultKeyStatistics,financialData,summaryDetail,calendarEvents,earningsTrend"})
        return (r["quoteSummary"]["result"] or [{}])[0]
    return movidas.recordar(("perfil", s), 6 * 3600, traer)


def estimado(s):
    """P/E futuro y PEG. Las argentinas y brasileñas usan su acción en Nueva York, como en vale.py."""
    u = (sec.simbolo(s) or (s if s.endswith(".SA") else None)) if s.endswith((".BA", ".SA")) else s
    for x in dict.fromkeys(k for k in (u, sec.simbolo(s)) if k):
        t = {e["period"]: e for e in (perfil(x).get("earningsTrend") or {}).get("trend") or []}
        este, prox = (movidas.crudo(t.get(k), "epsTrend", "current") for k in ("0y", "+1y"))
        q = cotiza(x)
        if prox and ((t["+1y"].get("epsTrend") or {}).get("epsTrendCurrency") or (t["+1y"].get("earningsEstimate") or {}).get("earningsCurrency")) == q["currency"]:
            return futuro(q["regularMarketPrice"] / prox, este, prox, True)
    return futuro(None, None, None, False)


def armar(s):
    """Todo lo que no cambia con el precio de cada momento."""
    l = base(s)
    q, a, fallas = cotiza(s), l.anios, []

    def parte(nombre, hacer, vacio):
        try:
            return hacer()
        except Exception as e:
            fallas.append(nombre)
            print("Ratios:", s, nombre, repr(e)[:120], flush=True)
            return vacio
    aviso = parte("moneda", lambda: fichas.moneda_cierta(l.moneda, l.moneda, q.get("currency"), q.get("marketCap"), q.get("priceToBook"), l.saldo("StockholdersEquity", l.corte())), ("", "dudosa"))[1]
    # si los resultados quedaron viejos (pasa después de una fusión), se comparan con el balance de esa fecha
    viejo = dias(l.corte(), l.fecha) > 200
    m, banco = cantidades(l, l.fecha, l.modo, l.fecha if viejo else l.corte())
    fijos = {**calcular(m, l, a[-1] if a else None, a[-2] if len(a) > 1 else None), **trimestre(l), **tres_anios(l), **parte("estimaciones", lambda: estimado(s), futuro(None, None, None, False))}
    anios = []
    for i, f in enumerate(a):
        x = calcular(cantidades(l, f, "annual", f)[0], l, f, a[i - 1] if i else None)
        anios.append({"cierra": f, "valores": {k: round(v, 4) for k, (v, _) in x.items() if v is not None and GRUPO[k] not in ("valuacion", "accion") and not (banco and k in NO_BANCO)}})
    señales = piotroski(l, a[-1], a[-2]) if len(a) > 1 else None
    p = parte("perfil", lambda: perfil(s), {})
    fechas = [*l.serie("TotalDebt", "quarterly"), *l.serie("TotalDebt", "annual")]
    deuda_de = max(fechas) if fechas and not banco and max(fechas) < l.corte() and m.get("deuda") is not None else None
    return {"m": m, "banco": banco, "fijos": fijos, "anios": anios, "piotroski": señales, "perfil": p, "moneda": l.moneda, "aviso": aviso, "deuda_de": deuda_de, "fecha": l.fecha, "modo": l.modo, "corte": l.fecha if viejo else l.corte(), "inflacion": l.inflacion, "fallas": fallas}


def valor_de(s, q, moneda):
    """El valor de mercado en la moneda del balance. Si la empresa también cotiza en Nueva York en esa moneda, se usa ese: evita elegir un dólar."""
    if q.get("currency") == moneda:
        return q.get("marketCap")
    otra = sec.simbolo(s)
    if otra and otra != s:
        try:
            o = cotiza(otra)
            if o.get("currency") == moneda and o.get("marketCap"):
                return o["marketCap"]
        except Exception:
            pass
    return q["marketCap"] * fichas.cambio(q["currency"], moneda) if q.get("marketCap") else None


def parecidas(s, rubro):
    """Las más grandes del S&P 500 en el mismo rubro, para sugerirlas al comparar."""
    try:
        mapa, cot = movidas.sectores(), movidas.cotizar()
    except Exception:
        return []
    l = [x for x, (_, r) in mapa.items() if rubro and r == rubro and x not in (s, sec.simbolo(s)) and cot.get(x, {}).get("marketCap")]
    return [[x, movidas.agenda.conocidas()[x][0] or cot[x].get("longName") or x] for x in sorted(l, key=lambda x: -cot[x]["marketCap"])[:8]]


# ---------- precio en dólares ----------

def cierres(s, rango):
    """{día: último precio}. En cinco años, uno por semana."""
    # la rueda viene fechada a la medianoche de cada bolsa: con doce horas más, el día es el mismo en todas
    return {datetime.fromtimestamp(t + 43200, timezone.utc).date().isoformat(): p for t, p, _ in fichas.historia(s, rango)}


def marcha(s, rango):
    """Precio en dólares de cada rueda, para comparar empresas que cotizan en monedas distintas."""
    u = seguidas.original(s)
    p, moneda = cierres(u, rango), cotiza(u)["currency"]
    if moneda == "ARS":  # el dólar que surge de Galicia: diez acciones de acá son una de Nueva York
        aca, alla = cierres("GGAL.BA", rango), cierres("GGAL", rango)
        cambio = {d: aca[d] * 10 / alla[d] for d in aca if alla.get(d)}
    elif moneda != "USD":
        cambio = cierres(moneda + "=X", rango)
    else:
        return sorted(p.items())
    r, dias_cambio, i = [], sorted(cambio), 0
    for d in sorted(p):  # el último cambio conocido a esa fecha
        while i + 1 < len(dias_cambio) and dias_cambio[i + 1] <= d:
            i += 1
        if dias_cambio and dias_cambio[i] <= d:
            r.append((d, p[d] / cambio[dias_cambio[i]]))
    return r


def ver(s):
    u = seguidas.original(s)  # de un CEDEAR, la empresa
    if u.endswith("D.BA") and u[:-4] + ".BA" in {x + ".BA" for x in fichas.argentinas()}:
        u = u[:-4] + ".BA"  # la misma acción, comprada con dólares
    d = movidas.recordar(("ratios", u), 6 * 3600, lambda: armar(u))
    if d["fallas"]:
        movidas.memoria.pop(("ratios", u), None)
    q, p = cotiza(u), d["perfil"]
    if not q.get("marketCap") and q.get("currency") == d["moneda"] and d["m"].get("acciones"):  # pasa con Kweichow Moutai
        q["marketCap"] = d["m"]["acciones"] * q["regularMarketPrice"]
    cap = valor_de(u, q, d["moneda"])
    m = con_precio(dict(d["m"]), cap)
    r = {**d["fijos"], **{k["k"]: cociente(m, k) for k in DEFS if k["den"]}}
    z = altman(m)
    r["altman"] = (z, None if z is not None else FALTA)
    # acciones como la que cotiza: si el balance es de otra moneda, el resultado queda en la del balance
    cuantas = q["marketCap"] / q["regularMarketPrice"] if q.get("marketCap") else None
    for x in DEFS:
        if not x["den"] and x["f"] == "p":
            r[x["k"]] = (m[x["num"]] / cuantas, None) if cuantas and x["num"] in m else (None, FALTA)
    if d["banco"]:
        r |= {x: (None, "banco") for x in NO_BANCO}
    else:
        r = {x: v for x, v in r.items() if GRUPO[x] != "banco"}
    if "depositos" not in m:  # las aseguradoras tampoco prestan
        r = {x: v for x, v in r.items() if GRUPO[x] != "banco"}
    c = movidas.crudo
    est, fin, res, per = p.get("defaultKeyStatistics") or {}, p.get("financialData") or {}, p.get("summaryDetail") or {}, p.get("assetProfile") or {}
    dolar = lambda v, mon: None if v is None or not mon else v * fichas.cambio(mon, "USD")
    meta, precio = c(fin, "targetMeanPrice"), c(fin, "currentPrice")
    proximo = ((p.get("calendarEvents") or {}).get("earnings") or {}).get("earningsDate") or []
    general = {
        "precio": q["regularMarketPrice"], "moneda": q["currency"], "pct": q.get("regularMarketChangePercent"), "valor": valor_de(u, q, "USD"),
        "ventas": dolar(m.get("ventas"), d["moneda"]), "neta": dolar(m.get("neta"), d["moneda"]), "libre": dolar(m.get("libre"), d["moneda"]), "deuda": dolar(m.get("deuda"), d["moneda"]),
        "efectivo": dolar(m.get("efectivo"), d["moneda"]), "empleados": per.get("fullTimeEmployees"), "pais": per.get("country"), "sector": per.get("sector"), "industria": per.get("industry"),
        "cambio_anio": None if q.get("fiftyTwoWeekChangePercent") is None else q["fiftyTwoWeekChangePercent"], "minimo": q.get("fiftyTwoWeekLow"), "maximo": q.get("fiftyTwoWeekHigh"), "beta": c(est, "beta") or c(res, "beta"),
        "corto": c(est, "shortPercentOfFloat"), "internos": c(est, "heldPercentInsiders"), "instituciones": c(est, "heldPercentInstitutions"), "objetivo": (meta / precio - 1) * 100 if meta and precio and (c(fin, "numberOfAnalystOpinions") or 0) >= 3 else None,
        "analistas": c(fin, "numberOfAnalystOpinions"), "recomiendan": fin.get("recommendationKey"), "proximo": (proximo[0] or {}).get("fmt") if proximo else None}
    if d["aviso"] == "dudosa":
        general["valor"] = None
    raro = d["moneda"] == q.get("currency") and dos_valores(m, q)
    if raro:  # lo que es de los accionistas se compara con lo que valen sus acciones; el resto no se puede
        propio = {**m, "valor": m["patrimonio"] * q["priceToBook"]}
        cuantas = propio["valor"] / q["regularMarketPrice"]
        r |= {x["k"]: (None, "valor") for x in DEFS if GRUPO[x["k"]] in ("valuacion", "accion") and x["k"] not in ("pe_futuro", "peg")} | {"altman": (None, "valor")}
        r |= {x["k"]: cociente(propio, x) for x in DEFS if x["k"] in DE_ACCIONISTAS} | {k: (m[n] / cuantas, None) for k, n in (("bpa", "neta"), ("libro", "patrimonio"))}
    if d["aviso"] == "dudosa":  # las cifras no cierran con el precio: nada que mezcle los dos
        for x in DEFS:
            if GRUPO[x["k"]] in ("valuacion", "accion") and x["k"] not in ("pe_futuro", "peg") or x["k"] == "altman":
                r[x["k"]] = (None, "moneda")
    return {"s": s, "de": u if u != s else None, "nombre": q.get("longName") or q.get("shortName") or u, "moneda": d["moneda"], "aviso": d["aviso"], "banco": d["banco"], "deuda_de": d["deuda_de"], "inflacion": d["inflacion"],
            "fecha": d["fecha"], "modo": "año" if d["modo"] == "annual" else "12 meses", "corte": d["corte"], "valores": {k: {"v": round(v, 4)} if v is not None else {"por": por} for k, (v, por) in r.items()},
            "cantidades": {k: v for k, v in m.items() if k in LISTA["cantidades"]}, "anios": d["anios"], "piotroski": d["piotroski"], "general": general, "parecidas": parecidas(u, per.get("industry")), "sector": sector(per.get("sector")), "fallas": d["fallas"]}
