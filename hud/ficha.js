// Ficha de una empresa o de un fondo, y navegación. Usa las ayudas de index.html: $, crear, num, signo, hora, MONEDA, datos.
(() => {
const cont = $("#ficha"), SVG = "http://www.w3.org/2000/svg";
const svg = (tag, attrs, texto) => { const e = document.createElementNS(SVG, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (texto != null) e.textContent = texto; return e; };
const pedir = async url => { const r = await fetch(url), d = await r.json(); if (!r.ok) throw new Error(d.error || "No se pudo cargar"); return d; };

const SECTOR = window.SECTORES = {"Technology": "Tecnología", "Financial Services": "Servicios financieros", "Healthcare": "Salud", "Consumer Cyclical": "Consumo cíclico", "Consumer Defensive": "Consumo básico", "Communication Services": "Comunicaciones", "Energy": "Energía", "Industrials": "Industria", "Basic Materials": "Materiales básicos", "Utilities": "Servicios públicos", "Real Estate": "Inmobiliario"};
const INDUSTRIA = window.RUBROS = {"Aerospace & Defense": "Aeroespacial y defensa", "Agricultural Inputs": "Insumos agrícolas", "Airlines": "Aerolíneas", "Aluminum": "Aluminio", "Apparel Manufacturing": "Fabricación de ropa", "Apparel Retail": "Tiendas de ropa", "Asset Management": "Administración de activos", "Auto Manufacturers": "Automotrices", "Auto Parts": "Autopartes", "Banks - Diversified": "Bancos", "Banks - Regional": "Bancos regionales", "Beverages - Brewers": "Cervecerías", "Beverages - Non-Alcoholic": "Bebidas sin alcohol", "Beverages - Wineries & Distilleries": "Vinos y licores", "Biotechnology": "Biotecnología", "Building Materials": "Materiales de construcción", "Building Products & Equipment": "Productos para la construcción", "Capital Markets": "Mercado de capitales", "Chemicals": "Química", "Communication Equipment": "Equipos de comunicación", "Computer Hardware": "Hardware", "Confectioners": "Golosinas", "Conglomerates": "Conglomerado", "Consumer Electronics": "Electrónica de consumo", "Copper": "Cobre", "Credit Services": "Tarjetas y crédito", "Diagnostics & Research": "Diagnóstico e investigación", "Discount Stores": "Supermercados y descuento", "Drug Manufacturers - General": "Laboratorios", "Drug Manufacturers - Specialty & Generic": "Laboratorios de genéricos y especialidades", "Electrical Equipment & Parts": "Equipos eléctricos", "Electronic Components": "Componentes electrónicos", "Electronic Gaming & Multimedia": "Videojuegos", "Engineering & Construction": "Ingeniería y construcción", "Entertainment": "Entretenimiento", "Farm & Heavy Construction Machinery": "Maquinaria agrícola y pesada", "Farm Products": "Productos agropecuarios", "Financial Data & Stock Exchanges": "Bolsas y datos financieros", "Furnishings, Fixtures & Appliances": "Muebles y electrodomésticos", "Gold": "Oro", "Grocery Stores": "Supermercados", "Healthcare Plans": "Seguros de salud", "Home Improvement Retail": "Artículos para el hogar", "Household & Personal Products": "Higiene y cosmética", "Information Technology Services": "Servicios informáticos", "Infrastructure Operations": "Infraestructura y autopistas", "Insurance - Diversified": "Seguros", "Insurance - Life": "Seguros de vida", "Insurance - Property & Casualty": "Seguros generales", "Integrated Freight & Logistics": "Logística", "Internet Content & Information": "Contenidos e internet", "Internet Retail": "Comercio en línea", "Lodging": "Hoteles", "Luxury Goods": "Lujo", "Medical Devices": "Equipos médicos", "Medical Instruments & Supplies": "Insumos médicos", "Oil & Gas Drilling": "Perforación petrolera", "Oil & Gas E&P": "Exploración y producción de petróleo y gas", "Oil & Gas Equipment & Services": "Servicios petroleros", "Oil & Gas Integrated": "Petróleo y gas integrada", "Oil & Gas Midstream": "Transporte de petróleo y gas", "Oil & Gas Refining & Marketing": "Refinación y combustibles", "Other Industrial Metals & Mining": "Minería", "Packaged Foods": "Alimentos", "Railroads": "Ferrocarriles", "REIT - Industrial": "Fondo inmobiliario de depósitos y logística", "REIT - Retail": "Fondo inmobiliario de comercios", "REIT - Specialty": "Fondo inmobiliario especializado", "Real Estate - Development": "Desarrollo inmobiliario", "Real Estate - Diversified": "Inmobiliaria", "Real Estate Services": "Servicios inmobiliarios", "Restaurants": "Restaurantes", "Semiconductor Equipment & Materials": "Equipos para fabricar chips", "Semiconductors": "Semiconductores", "Software - Application": "Software de aplicación", "Software - Infrastructure": "Software de infraestructura", "Solar": "Energía solar", "Specialty Chemicals": "Química especializada", "Specialty Industrial Machinery": "Maquinaria industrial", "Steel": "Acero", "Telecom Services": "Telecomunicaciones", "Tobacco": "Tabaco", "Travel Services": "Turismo", "Utilities - Diversified": "Servicios públicos diversificados", "Utilities - Independent Power Producers": "Generación eléctrica", "Utilities - Regulated Electric": "Electricidad", "Utilities - Regulated Gas": "Gas", "Utilities - Renewable": "Energía renovable"};
const PAIS = window.NOMBRE_PAIS = {"United States": "Estados Unidos", "Netherlands": "Países Bajos", "France": "Francia", "Germany": "Alemania", "Spain": "España", "Denmark": "Dinamarca", "Belgium": "Bélgica", "Italy": "Italia", "Brazil": "Brasil", "United Kingdom": "Reino Unido", "Switzerland": "Suiza", "Japan": "Japón", "South Korea": "Corea del Sur", "Taiwan": "Taiwán", "Sweden": "Suecia", "Ireland": "Irlanda", "Canada": "Canadá", "Mexico": "México", "Hong Kong": "Hong Kong", "Peru": "Perú", "Luxembourg": "Luxemburgo"};
const PLURAL = {ARS: "pesos argentinos", USD: "dólares", EUR: "euros", CNY: "yuanes", HKD: "dólares de Hong Kong", DKK: "coronas danesas", GBP: "libras", BRL: "reales", JPY: "yenes", CHF: "francos suizos", CLP: "pesos chilenos", COP: "pesos colombianos", INR: "rupias", TWD: "dólares taiwaneses", AUD: "dólares australianos", KRW: "wones", SEK: "coronas suecas", CAD: "dólares canadienses", MXN: "pesos mexicanos"};
const plural = m => PLURAL[m] || m || "su moneda";
const RANGOS = [["1d", "1 día"], ["5d", "5 días"], ["1mo", "1 mes"], ["6mo", "6 meses"], ["1y", "1 año"], ["5y", "5 años"]];
const SOLAPAS = [["resumen", "Resumen"], ["interior", "Por dentro"], ["tendencia", "Tendencia"], ["dividendos", "Dividendos"], ["vale", "¿Vale lo que cuesta?"], ["ratios", "Ratios"], ["balances", "Balances"], ["negocio", "Negocio y proveedores"], ["duenos", "Accionistas y analistas"], ["documentos", "Documentos"], ["noticias", "Noticias"]];
const RECO = window.CONSENSO = {strong_buy: "Compra fuerte", buy: "Compra", hold: "Mantener", underperform: "Venta", sell: "Venta fuerte", strong_sell: "Venta fuerte"};

let actual = null, ficha = null, solapa = "resumen", rango = "1y", trimestral = false;

// ---------- formatos ----------
const sim = m => MONEDA[m] || m || "";
const grande = n => { // 4.970.000.000.000 -> 4,97 billones
  if (n == null) return null;
  const a = Math.abs(n);
  return a >= 1e12 ? num(n / 1e12) + " billones" : a >= 1e9 ? num(n / 1e6, 0, 0) + " millones" : a >= 1e6 ? num(n / 1e6, 1, 1) + " millones" : num(n, 0, 0);
};
const plata = (n, m) => n == null ? null : sim(m) + " " + num(n);
const plataG = window.plataGrande = (n, m) => n == null ? null : sim(m) + " " + grande(n);
const porc = (n, dec = 2) => n == null ? null : num(n, 0, dec) + "%";
const veces = n => n == null ? null : num(n, 1, 1);
const fecha = (v, op = {day: "numeric", month: "short", year: "numeric"}) => {
  if (v == null) return null;
  const d = typeof v === "number" ? new Date(v * 1000) : new Date(v);
  return isNaN(d) ? null : d.toLocaleDateString("es-AR", {timeZone: typeof v === "string" && v.length > 19 ? "America/Argentina/Buenos_Aires" : "UTC", ...op});
};
const parrafo = (t, clase) => crear("p", clase || "", t);
const enlace = (t, url) => { const a = crear("a", "", t); if (/^https?:\/\//.test(url)) a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer"; return a; };

const deEsta = v => ({valor: `${conocidas.get(actual)?.[0] || nombreCorto(ficha.info.longName || ficha.info.shortName || actual)}: ${v}`});
function lista(pares) { // [nombre, valor]; lo que no está publicado se omite. El nombre abre su explicación
  const dl = crear("dl", "datos");
  for (const [n, v] of pares) {
    if (v == null) continue;
    const d = crear("div"), dt = conTermino("dt", "", n, n, deEsta(v));
    d.append(dt, crear("dd", "", v)); dl.append(d);
  }
  return dl;
}
function botones(opciones, elegido, alElegir, etiqueta) {
  const g = crear("div", "grupo"); g.setAttribute("role", "group"); g.setAttribute("aria-label", etiqueta);
  for (const [v, t] of opciones) {
    const b = crear("button", "", t); b.setAttribute("aria-pressed", v === elegido);
    b.onclick = () => { g.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); alElegir(v); };
    g.append(b);
  }
  return g;
}

let desde = "#";
const enlaceVolver = () => { const a = crear("a", "volver", {"#portafolio": "Volver al portafolio", "#analisis": "Volver al análisis", "#dividendos": "Volver a los dividendos", "#economia": "Volver a la economía por país", "#invertido": "Volver a «¿Y si hubiera invertido?»", "#iol": "Volver a la cuenta de IOL", "#bonos": "Volver a los bonos", "#noticias": "Volver a las noticias", "#agenda": "Volver a la agenda", "#salidas": "Volver a las salidas a la bolsa", "#monedas": "Volver a las monedas", "#movidas": "Volver a qué se mueve", "#mapa": "Volver al mapa", "#volumen": "Volver al volumen inusual", "#clima": "Volver al clima del mercado", "#grandes": "Volver a directivos y fondos", "#cortos": "Volver a las apuestas a la baja", "#filtros": "Volver al buscador con filtros", "#comparar": "Volver a comparar", "#watchlist": "Volver a la watch list", "#derivados": "Volver a derivados"}[desde] || "Volver a los mercados"); a.href = desde; return a; };
const esAccion = () => !ficha.fondo && (ficha.info.quoteType || "EQUITY") === "EQUITY"; // los índices y fondos no tienen balances ni proveedores

// ---------- encabezado ----------
function pintarPrecio(f) {
  const v = cont.querySelector(".vivo"); if (!v || f.s !== actual) return;
  const pct = f.pct ?? 0, abierta = f.estado === "REGULAR";
  v.className = "vivo " + (pct > 0 ? "sube" : pct < 0 ? "baja" : "");
  const g = crear("div", "grande"); if (explica.apretado() && v.firstChild) return;
  g.append(crear("i", "", sim(f.moneda)), ...mover.viva("ficha " + f.s, num(f.p)));
  const c = crear("div", "cambio"), s = crear("strong", "", signo(pct));
  c.append(crear("b", "", pct > 0 ? "▲ " : pct < 0 ? "▼ " : ""), s, " ", ...(abierta ? [termino("hoy", "variacion"), ", mercado abierto" + (f.via === "cboe" ? ", precio de Cboe Europe" : "")] : ["en la ", termino("última rueda", "rueda"), ", mercado cerrado"]));
  const x = deNoche(f), n = noche(f, "ficha"); // con la luna, debajo del cierre
  if (n && !x) n.replaceChildren(luna(), crear("span", "", "Todavía sin operaciones"), termino(`en Nueva York (${f.ny.s})`, "en-nueva-york"), crear("span", "", "con la bolsa cerrada"));
  else if (n) { n.querySelector(".solo-lector").remove(); n.append(termino(enNY(x), x.s ? "en-nueva-york" : "fuera-de-hora"), crear("span", "", horaNoche(x))); }
  // lo que daría acá el mismo movimiento: vale si las dos bolsas cerraron el mismo día, y casi a la misma hora solo cierra Buenos Aires
  const dia = t => new Date(t * 1000).toLocaleDateString("en-CA", {timeZone: "America/Argentina/Buenos_Aires"}), ba = x?.s && f.s.endsWith(".BA") && f.t && x.del;
  if (ba && dia(f.t) === dia(x.del) && Math.abs(x.pct) >= .005) { const e = crear("span", "aca-daria"); e.append(`Si acá se moviera igual, pasaría de ${sim(f.moneda)} ${num(f.p, 0)} a unos ${sim(f.moneda)} ${num(f.p * (1 + x.pct / 100), 0, f.p < 100 ? 2 : 0)}. Es una cuenta, no un precio.`); n.append(e); }
  else if (ba && dia(f.t) < dia(x.del)) n.append(crear("span", "aca-daria", `Nueva York operó después del último precio de acá: el ${dia(x.del).slice(8)}/${dia(x.del).slice(5, 7)} cerró a US$ ${num(x.cierre)}.`));
  v.replaceChildren(g, c, ...(n ? [n] : []));
}
document.addEventListener("precio", e => { if (ficha) pintarPrecio(e.detail); });

function armar() {
  const i = ficha.info, propio = conocidas.has(actual) ? [actual, conocidas.get(actual)[0]] : null;
  const cab = crear("div", "titular"), volver = enlaceVolver();
  const n = crear("div"); n.append(crear("h2", "", propio ? propio[1] : i.longName || i.shortName || actual));
  n.append(crear("div", "donde", [actual.replace(/\.BA$/, ""), i.fullExchangeName, (ficha.propia?.sector || SECTOR[i.sector] || i.sector)].filter(Boolean).join(", ")));
  const acc = crear("div", "acciones-ficha"), corto = propio ? propio[1] : watchList.lista.find(x => x.s === actual)?.nombre || nombreCorto(i.longName || i.shortName || actual);
  const accion = (t, f) => { const b = crear("button", "enlace", t); b.onclick = f; acc.append(b); };
  if (esAccion()) accion("Comparar con otras", () => { comparar.agregar(actual, corto); location.hash = "#comparar"; });
  acc.append(watchList.boton(actual, corto, {texto: true, exacto: true}));
  if (!["INDEX", "FUTURE"].includes(i.quoteType)) accion("Agregar a mi portafolio", () => { cargarCompra({s: actual, nombre: corto, moneda: i.currency}); location.hash = "#portafolio"; });
  if (["EQUITY", "ETF", "CRYPTOCURRENCY"].includes(i.quoteType)) accion("¿Y si hubiera invertido?", () => { suponerCon({s: actual, nombre: corto}); location.hash = "#invertido"; });
  accion("Avisarme de un precio", () => avisosPrecio.pedir({s: actual, nombre: corto}));
  n.append(acc);
  cab.append(volver, n, crear("div", "vivo"));
  if (ficha.operable) {
    const cv = crear("div", "comprar-vender"), cedear = !actual.endsWith(".BA"), o = {s: ficha.operable, nombre: propio ? propio[1] : i.longName || actual};
    for (const [lado, t, clase] of [["buy", "Comprar", "principal"], ["sell", "Vender", "secundario"]]) {
      const b = crear("button", clase, t + (cedear ? " CEDEAR" : "")); b.title = "En pesos, con tu cuenta de IOL. Antes de enviar vas a ver el resumen"; b.onclick = () => operar({...o, lado}); cv.append(b);
    }
    cab.append(cv);
  }
  const sol = crear("div", "solapas"); sol.setAttribute("role", "tablist");
  for (const [k, t] of SOLAPAS.filter(([k]) => k === "interior" ? ficha.fondo : esAccion() || ["resumen", "tendencia", "noticias"].includes(k) || (k === "dividendos" && (ficha.fondo || ["ETF", "MUTUALFUND"].includes(i.quoteType))))) {
    const b = crear("button", "", t); b.setAttribute("role", "tab"); b.dataset.k = k;
    b.onclick = () => { solapa = k; pintarHoja(); };
    sol.append(b);
  }
  const hoja = crear("div", "hoja"); hoja.setAttribute("role", "tabpanel"); hoja.tabIndex = -1;
  cont.replaceChildren(cab, sol, hoja);
  document.title = (propio ? propio[1] : i.longName || i.shortName || actual) + " | Noobinal";
  pintarPrecio(datos[actual] || {s: actual, p: i.regularMarketPrice, pct: i.regularMarketChangePercent, moneda: i.currency, estado: i.marketState});
  pintarHoja();
}
function pintarHoja() {
  cont.querySelectorAll(".solapas button").forEach(b => b.setAttribute("aria-selected", b.dataset.k === solapa));
  const h = cont.querySelector(".hoja"); h.className = "hoja"; h.replaceChildren();
  ({resumen, interior: h => hojaInterior.pintar(h, actual, () => h.isConnected && solapa === "interior"), tendencia: h => hojaTendencia.pintar(h, actual, () => h.isConnected && solapa === "tendencia"), dividendos: h => hojaDividendos.pintar(h, actual, () => h.isConnected && solapa === "dividendos"), vale, ratios: h => hojaRatios.pintar(h, actual, () => h.isConnected && solapa === "ratios"), balances, negocio, duenos, documentos, noticias})[solapa](h);
}

// ---------- resumen ----------
function resumen(h) {
  const i = ficha.info, m = i.currency, caja = crear("div", "dos"), izq = crear("div"), der = crear("div");
  const op = crear("div", "barraop"), lienzo = crear("div", "lienzo");
  op.append(conTermino("h3", "", "Precio y volumen", "grafico-precio"), botones(RANGOS, rango, r => { rango = r; cargarGrafico(lienzo, true); }, "Período del gráfico"));
  izq.append(op, lienzo);
  const cd = crear("section"); izq.append(cd); precioJusto(cd);
  if (ficha.propia?.hace) izq.append(crear("h3", "otro", "A qué se dedica"), parrafo(ficha.propia.hace));

  if (i.fiftyTwoWeekLow != null && i.fiftyTwoWeekHigh > i.fiftyTwoWeekLow) {
    const p = datos[actual]?.p ?? i.regularMarketPrice, t = crear("div", "tramo"), via = crear("div", "via"), pos = crear("span");
    pos.style.left = Math.max(0, Math.min(1, (p - i.fiftyTwoWeekLow) / (i.fiftyTwoWeekHigh - i.fiftyTwoWeekLow))) * 100 + "%"; via.append(pos);
    const pu = crear("div", "puntas"); pu.append(crear("span", "", "Mínimo " + num(i.fiftyTwoWeekLow)), crear("span", "", "Máximo " + num(i.fiftyTwoWeekHigh)));
    t.append(conTermino("h3", "", "Dónde está el precio en el último año"), via, pu); der.append(t);
  }
  der.append(i.quoteType === "INDEX" ? conTermino("h3", "", "El índice", GLOSARIO["ix:" + actual] ? "ix:" + actual : "indice") : crear("h3", "", esAccion() ? "La acción" : "El instrumento"), lista([
    ["Apertura", plata(i.open, m)], ["Cierre anterior", plata(i.previousClose, m)],
    ["Mínimo del día", plata(i.dayLow, m)], ["Máximo del día", plata(i.dayHigh, m)],
    ["Volumen", i.quoteType === "MUTUALFUND" ? null : grande(i.volume)], ["Volumen medio", i.quoteType === "MUTUALFUND" ? null : grande(i.averageVolume)],
    ["Valor de mercado", plataG(i.marketCap, m)], ["Variación 1 año", i["52WeekChange"] == null ? null : signo(i["52WeekChange"] * (actual.startsWith("^") ? 1 : 100))],
    ["Acciones emitidas", grande(i.sharesOutstanding)], ["En circulación libre", grande(i.floatShares)],
    ["Beta", i.beta == null ? null : num(i.beta)], ["Vendidas en corto", i.sharesPercentSharesOut == null ? null : porc(i.sharesPercentSharesOut * 100)]]));
  if (!["INDEX", "FUTURE", "CRYPTOCURRENCY"].includes(i.quoteType) && !(ficha.fondo && actual.endsWith(".BA"))) der.append(crear("h3", "otro", "Valuación y dividendos"), lista([
    ["P/E", veces(i.trailingPE)], ["P/E futuro", veces(i.forwardPE)],
    ["Ganancia por acción", plata(i.trailingEps, m)], ["Precio / valor libro", ficha.fondo ? null : veces(i.priceToBook)],
    ["EV/EBITDA", i.enterpriseToEbitda > 0 ? veces(i.enterpriseToEbitda) : null], ["Dividendo anual", i.dividendRate ? plata(i.dividendRate, m) : i.dividendYield === 0 ? "No paga" : null],
    ["Rinde por dividendo", i.dividendYield ? porc(i.dividendYield) : null], ["Último corte de dividendo", i.dividendRate ? fecha(i.exDividendDate) : null],
    ["Próximo balance", fecha(ficha.proximo_balance)]]));
  if (actual.endsWith(".BA") && !ficha.fondo) der.append(parrafo("El P/E futuro no se muestra: Yahoo mezcla pesos y dólares en las acciones argentinas.", "aviso"));
  caja.append(izq, der); h.append(caja); cargarGrafico(lienzo);
}

// cuánto debería costar el CEDEAR (cedear.py): solo si la acción tiene uno. Compara el papel con la acción, no dice si la empresa conviene
async function precioJusto(lugar) {
  const s = actual; let d; try { d = await pedir("/api/cedear?s=" + encodeURIComponent(s)); } catch { d = null; }
  if (!lugar.isConnected || s !== actual) return;
  if (d && !explica.apretado()) {
    const n = [];
    if (d.codigo) n.push(conTermino("h3", "otro", "Precio justo del CEDEAR", "precio-justo"));
    if (d.falta) n.push(parrafo("No se puede calcular ahora. " + d.falta));
    else if (d.codigo) {
      const [a, b] = d.ratio, p = parrafo("Debería costar ", "precio-justo"), q = Math.abs(d.dif), $$ = v => "$ " + num(v, v < 100 ? 2 : 0, v < 100 ? 2 : 0), fuerte = t => crear("strong", "", t);
      p.append(fuerte($$(d.justo)), d.ultimo ? " y ahora se consigue cerca de " : " y cuesta ", fuerte($$(d.real)), ": ", q < 2 ? "está casi igual." : `está ${num(q, 1, 1)}% por ${d.dif > 0 ? "encima" : "debajo"}.`);
      const t = crear("table", "cuenta-cedear"), fila = (n, v, k) => { const r = crear("tr"), th = k ? conTermino("th", "", n, k) : crear("th", "", n); th.scope = "row"; r.append(th, crear("td", "", v)); t.append(r); };
      fila(`Precio de la acción original (${d.original})`, plata(d.accion, d.moneda) + (d.moneda === "USD" ? "" : `, o US$ ${num(d.usd)}`));
      fila("Por el dólar CCL", $$(d.ccl), "dolar-contadoconliqui");
      if (b > 1) fila("Por las acciones que hay en cada CEDEAR", String(b), "ratio-cedear"); else fila("Dividido por los CEDEAR que forman una acción", String(a), "ratio-cedear");
      fila("Precio justo", $$(d.justo));
      const avisos = [];
      if (d.ultimo) avisos.push(`La última operación fue a ${$$(d.ultimo)}, lejos de lo que ahora piden y ofrecen; por eso se usa ese precio.`);
      if (d.poco) avisos.push("Hoy casi no se operó, así que el precio en Buenos Aires puede ser viejo.");
      if (d.abierta !== d.abierta_ba) avisos.push(d.abierta_ba ? "La bolsa donde cotiza la acción está cerrada: se usa su último cierre, y parte de la diferencia puede ser por eso." : "La bolsa de Buenos Aires está cerrada y la otra sigue abierta: parte de la diferencia puede ser por eso.");
      if (d.cambio) avisos.push(`El ratio cambió el ${fecha(d.cambio + "T12:00:00Z", {day: "numeric", month: "numeric"})}, según el salto del precio.`);
      if (q >= 2) avisos.push(d.dif > 0 ? "Que esté por encima quiere decir que por este camino la acción sale más cara, no que la empresa esté cara." : "Que esté por debajo no quiere decir que la empresa sea una ganga: solo que el papel vale menos que la parte de la acción que representa.");
      n.push(p, t, ...(avisos.length ? [parrafo(avisos.join(" "), "aviso")] : []));
    }
    lugar.replaceChildren(...n);
  }
  if (!d || d.codigo) setTimeout(() => { if (lugar.isConnected && s === actual) precioJusto(lugar); }, 60000);
}

let turno = 0;
async function cargarGrafico(lienzo, trazar) {
  const mio = ++turno, s = actual; lienzo.classList.add("espera");
  if (!lienzo.firstChild) lienzo.append(parrafo("Cargando el gráfico…", "cargando"));
  let d; try { d = await pedir(`/api/historia?s=${encodeURIComponent(s)}&r=${rango}`); } catch (e) { d = e; }
  if (mio !== turno || !lienzo.isConnected) return;
  lienzo.classList.remove("espera");
  if (d instanceof Error || d.length < 2) { lienzo.replaceChildren(parrafo(d instanceof Error ? d.message : "Todavía no hay precios para este período.", "cargando")); return; }
  dibujar(lienzo, d); if (trazar) mover.trazar(lienzo);
}
function pasos(min, max, n) {
  const bruto = (max - min) / n || 1, mag = 10 ** Math.floor(Math.log10(bruto)), p = [1, 2, 2.5, 5, 10].find(k => k * mag >= bruto) * mag, r = [];
  for (let v = Math.ceil(min / p) * p; v <= max + p * 1e-6; v += p) r.push(v);
  return r;
}
function dibujar(lienzo, d) {
  const W = Math.max(300, lienzo.clientWidth), H = 270, HV = 60, sep = 26, der = 66, w = W - der, alto = H + sep + HV + 22;
  const c = d.map(x => x[1]), min = Math.min(...c), max = Math.max(...c), aire = (max - min) * .06 || 1, a = min - aire, b = max + aire;
  const x = k => k / (d.length - 1) * w, y = v => H - (v - a) / (b - a) * H, mv = Math.max(...d.map(q => q[2])) || 1;
  const g = svg("svg", {viewBox: `0 0 ${W} ${alto}`, height: alto, role: "img", "aria-label": `Precio de ${actual}: de ${num(c[0])} a ${num(c.at(-1))}, mínimo ${num(min)}, máximo ${num(max)}`});
  const dec = b - a < 5 ? 2 : b - a < 50 ? 1 : 0;
  for (const v of pasos(a, b, 5)) g.append(svg("line", {x1: 0, x2: w, y1: y(v), y2: y(v), class: "guia"}), svg("text", {x: w + 8, y: y(v) + 4}, num(v, dec, dec)));
  const intra = rango === "1d", corto = rango === "5d", largo = rango === "5y";
  const zona = "America/Argentina/Buenos_Aires", f = t => { const q = new Date(t * 1000); return intra ? hora(q) : q.toLocaleDateString("es-AR", {timeZone: zona, ...(largo ? {year: "numeric"} : rango === "1y" || rango === "6mo" ? {month: "short", year: "2-digit"} : {day: "numeric", month: "short"})}); };
  const marcas = Math.min(6, Math.floor(W / 110)); let previa = "";
  for (let k = 0; k <= marcas; k++) {
    const j = Math.round(k / marcas * (d.length - 1)), t = f(d[j][0]); if (t === previa) continue; previa = t;
    g.append(svg("text", {x: x(j), y: alto - 2, "text-anchor": k === 0 ? "start" : k === marcas ? "end" : "middle"}, t));
  }
  const rumbo = k => k ? Math.sign(c[k] - c[k - 1]) : 0; // contra el precio anterior: pinta el volumen
  const base = H + sep + HV, an = Math.max(1, Math.min(24, w / d.length - (w / d.length > 4 ? 2 : .4)));
  g.append(svg("text", {x: 0, y: H + sep - 8}, "Volumen"), svg("text", {x: w + 8, y: H + sep + 6}, mv >= 1e6 ? num(mv / 1e6, 0, 0) + " M" : num(mv / 1e3, 0, 0) + " mil"));
  d.forEach((q, k) => { const hv = q[2] / mv * HV; if (hv) g.append(svg("rect", {x: Math.max(0, Math.min(w - an, x(k) - an / 2)), y: base - hv, width: an, height: hv, fill: `var(--${{"1": "sube", "-1": "baja"}[rumbo(k)] || "volumen"})`, opacity: rumbo(k) ? .75 : 1})); });
  g.append(svg("line", {x1: 0, x2: w, y1: base, y2: base, stroke: "var(--borde)"}));
  g.append(svg("path", {d: "M" + d.map((q, k) => x(k).toFixed(1) + "," + y(q[1]).toFixed(1)).join("L"), fill: "none", stroke: "var(--serie1)", "stroke-width": 2, "stroke-linejoin": "round"}));
  const cruz = svg("line", {y1: 0, y2: base, class: "cruz"}), punto = svg("circle", {r: 5, fill: "var(--serie1)", stroke: "var(--fondo)", "stroke-width": 2, visibility: "hidden"}), globo = crear("div", "globo");
  g.append(cruz, punto);
  const mostrar = e => {
    const r = g.getBoundingClientRect(), k = Math.max(0, Math.min(d.length - 1, Math.round((e.clientX - r.left) / r.width * W / w * (d.length - 1)))), q = d[k], t = new Date(q[0] * 1000);
    cruz.setAttribute("x1", x(k)); cruz.setAttribute("x2", x(k)); punto.setAttribute("cx", x(k)); punto.setAttribute("cy", y(q[1]));
    globo.replaceChildren(crear("strong", "", plata(q[1], ficha.info.currency)), t.toLocaleDateString("es-AR", {timeZone: zona, day: "numeric", month: "short", year: "numeric"}) + (intra || corto ? " " + hora(t) : largo ? " (semana)" : ""), crear("br"), ...(k ? [crear("span", rumbo(k) > 0 ? "sube" : rumbo(k) < 0 ? "baja" : "", signo((q[1] / c[k - 1] - 1) * 100)), crear("br")] : []), "Volumen " + grande(q[2]));
    globo.style.left = Math.max(0, Math.min(W - globo.offsetWidth, x(k) + (x(k) > w / 2 ? -globo.offsetWidth - 14 : 14))) + "px";
    for (const n of [cruz, punto, globo]) n.style.visibility = "visible";
  };
  g.addEventListener("pointermove", mostrar); g.addEventListener("pointerdown", mostrar);
  g.addEventListener("pointerleave", () => { for (const n of [cruz, punto, globo]) n.style.visibility = "hidden"; });
  const cambio = (c.at(-1) / c[0] - 1) * 100;
  lienzo.replaceChildren(g, globo, parrafo(`En el período: ${signo(cambio)}, de ${num(c[0])} a ${num(c.at(-1))}. No incluye dividendos.${mv > 1 ? " El volumen va en verde si el precio subió y en rojo si bajó." : ""}`, "aviso"));
}

// ---------- ¿vale lo que cuesta? ----------
// Cuatro comparaciones armadas por vale.py. Se dice lo que muestran los números, sin recomendar nada.
let comparado = null;
async function vale(h) {
  const s = actual; if (comparado?.s === s) { pintarVale(h, comparado); return; }
  h.append(parrafo("Juntando precios, estimaciones y las empresas de su sector…", "cargando"));
  let d; try { d = await pedir("/api/vale?s=" + encodeURIComponent(s)); } catch (e) { d = e; }
  if (s !== actual || solapa !== "vale" || !h.isConnected) return;
  if (d instanceof Error) { h.replaceChildren(parrafo("No se pudieron traer los datos para comparar. Probá de nuevo en un rato.", "cargando")); return; }
  if (!d.fallas.length) comparado = d;
  pintarVale(h, d);
}
const lejos = (p, de) => { const c = Math.round((p / de - 1) * 100); return c ? `${num(Math.abs(c), 0, 0)}% ${c < 0 ? "por debajo" : "por encima"}` : "casi igual"; };
const cierre = f => { const t = fecha(f, {month: "long", year: "numeric"}); return t; };
function pintarVale(h, d) {
  const nombre = conocidas.get(actual)?.[0] || nombreCorto(ficha.info.longName || ficha.info.shortName || actual), arriba = crear("div", "dos"), abajo = crear("div", "mitades vale-abajo");
  const bloque = titulo => { const b = crear("section", "comparacion"); b.append(conTermino("h3", "", titulo)); return b; };
  const m = d.moneda_estimada, falta = "Yahoo no tiene estimaciones de analistas para esta empresa.";

  // 1. su propia historia
  const uno = bloque("Contra su propia historia"), ps = d.precios, u = ps.at(-1);
  if (ps.length < 20) uno.append(parrafo("Todavía no hay suficientes precios para comparar."));
  else {
    const p = datos[actual]?.p ?? u[1], tope = Math.max(p, ...ps.map(x => x[1])), partes = [];
    if (u[3]) partes.push(`${lejos(p, u[3])} de su promedio de 200 ruedas`.replace("casi igual de", "casi igual que")); if (u[2]) partes.push(`${lejos(p, u[2])} del de 50`.replace("casi igual del", "casi igual que el"));
    uno.append(parrafo((partes.length ? `Está ${partes.join(" y ")}. ` : "") + (tope > p * 1.005 ? `Desde su cierre más alto del último año bajó ${num((1 - p / tope) * 100, 0, 0)}%.` : "Está en su precio más alto del último año.")));
    const l = crear("div", "lienzo"); uno.append(l);
    uno.append(parrafo("Una rueda es un día de bolsa. Los promedios suavizan el ruido de cada día: el de 50 ruedas muestra los últimos dos meses y medio, y el de 200, unos diez. No anticipan lo que viene." + (actual.endsWith(".BA") ? " El precio está en pesos, así que también refleja lo que subió o bajó el dólar." : ""), "aviso"));
  }

  // 2. su sector
  const dos = bloque("Contra su sector"), c = d.comparacion, v = d.veces?.valor, sector = (SECTOR[d.sector] || "").toLowerCase();
  if (v) dos.append(parrafo(`Se paga ${veces(v)} veces la ganancia que se espera para el ejercicio que cierra en ${cierre(d.veces.cierra)}.` + (c?.mediana && c.mas_baratas != null ? ` De ${c.n} empresas de ${sector} del S&P 500, ${c.mas_baratas ? num(c.mas_baratas, 0, 0) : "ninguna"} se ${c.mas_baratas > 1 ? "pagan" : "paga"} menos.` : "")));
  else dos.append(parrafo(d.veces ? "Los analistas esperan que pierda plata en su próximo ejercicio, así que no hay cuántas veces comparar." : d.estimaciones.length ? `El precio está en ${plural(d.moneda)} y las estimaciones, en ${plural(d.estimaciones.at(-1).moneda)}: no se pueden comparar.` : falta));
  if (c) {
    const barras = [[nombre, v, true], ...(c.mediana ? [["Mitad del sector", c.mediana]] : []), ["Mitad del S&P 500", c.sp]].filter(x => x[1]), mayor = Math.max(...barras.map(x => x[1])), b = crear("div", "votos barras-veces");
    for (const [t, n, propia] of barras) { const f = crear("div", propia ? "propia" : ""), r = crear("span", "riel"), i = crear("i"); i.style.width = n / mayor * 100 + "%"; r.append(i); f.append(propia ? crear("span", "", t) : conTermino("span", "", t), r, crear("b", "", veces(n))); b.append(f); }
    dos.append(b, parrafo("«Mitad del sector»: la mitad de esas empresas se paga menos y la otra mitad, más. Que se pague menos no quiere decir que sea una ganga: puede ser que se dude de esas ganancias, o que estén en su mejor momento y vayan a bajar.", "aviso"));
  }

  // 3. lo que ganó contra lo que se esperaba
  const tres = bloque("Lo que ganó y lo que se esperaba"), ts = d.trimestres;
  if (ts.length) {
    const mas = ts.filter(t => t.gano > t.espera).length, dec = Math.max(...ts.map(t => Math.abs(t.gano))) >= 1000 ? 0 : 2, k = n => (n < 0 ? "−" : "") + num(Math.abs(n), dec, dec);
    tres.append(parrafo(`Ganó más de lo esperado en ${mas === ts.length ? `los ${mas} últimos trimestres` : `${mas || "ninguno"} de los últimos ${ts.length} trimestres`}.`), tabla(["Trimestre hasta", "Se esperaba", "Ganó", "Diferencia"], ts.map(t => [cierre(t.cierra), k(t.espera), k(t.gano), (t.gano > t.espera ? "+" : "") + k(t.gano - t.espera)])),
      parrafo(`Ganancia por acción, en ${plural(ts[0].moneda)}, según Yahoo.`, "aviso"));
  } else tres.append(parrafo("Yahoo no tiene los últimos trimestres comparados con lo que se esperaba."));

  // 4. lo que se espera ahora
  const cuatro = bloque("Lo que se espera que gane"), es = d.estimaciones;
  if (es.length) {
    const e = es.at(-1), con = e.hace90 > 0 && e.hoy > 0, x = con ? Math.round((e.hoy / e.hace90 - 1) * 100) : 0, dec = Math.max(...es.map(q => Math.abs(q.hoy))) >= 1000 ? 0 : 2, k = n => n == null ? "—" : (n < 0 ? "−" : "") + num(Math.abs(n), dec, dec);
    let t = con ? (x ? `En 90 días la estimación para el ejercicio que cierra en ${cierre(e.cierra)} ${x > 0 ? "subió" : "bajó"} ${num(Math.abs(x), 0, 0)}%.` : `La estimación para el ejercicio que cierra en ${cierre(e.cierra)} casi no cambió en 90 días.`) : "";
    if (e.suben || e.bajan) t += ` En el último mes, ${e.suben ? `${e.suben} ${e.suben > 1 ? "analistas la subieron" : "analista la subió"}` : "ninguno la subió"} y ${e.bajan ? `${e.bajan} la ${e.bajan > 1 ? "bajaron" : "bajó"}` : "ninguno la bajó"}.`;
    cuatro.append(parrafo(t.trim()), tabla(["Ejercicio hasta", "Hace 90 días", "Hace 30 días", ["Hoy", "estimacion"], "En 90 días"], es.map(q => [cierre(q.cierra), k(q.hace90), k(q.hace30), k(q.hoy), q.hace90 > 0 && q.hoy > 0 ? signo((q.hoy / q.hace90 - 1) * 100) : "—"])),
      parrafo(`Ganancia por acción, en ${plural(e.moneda)}: promedio de ${e.analistas || "los"} analistas que sigue Yahoo.`, "aviso"));
    const o = d.metas;
    if (o) { const q = parrafo(` es ${plata(o.media, m)}, ${lejos(o.precio, o.media) === "casi igual" ? "casi igual que el de hoy" : `${num(Math.abs((o.media / o.precio - 1) * 100), 0, 0)}% ${o.media > o.precio ? "más" : "menos"} que el de hoy`}; ${o.baja && o.alta ? `van de ${num(o.baja)} a ${num(o.alta)}. ` : ""}Los analistas suelen tardar en bajarlo después de una caída, y ahí el margen parece mayor de lo que es.`, "otro-dato"); q.prepend("Su ", termino("precio objetivo promedio", "objetivo")); cuatro.append(q); }
  } else cuatro.append(parrafo(falta));

  const pie = parrafo("Esta hoja ayuda a comparar, pero no dice si conviene comprar: no mira la deuda, la competencia ni lo que puede cambiar en la empresa. Es informativa, no una recomendación." + (d.de ? ` Las ganancias y las estimaciones son las de ${d.de}, ${d.de === actual.replace(/\.BA$/, "") && !conocidasArg(actual) ? "la acción original" : "su acción en Nueva York"}, en ${plural(m)}.` : ""), "aviso");
  arriba.append(uno, dos); abajo.append(tres, cuatro); h.replaceChildren(arriba, abajo, pie);
  const l = uno.querySelector(".lienzo"); if (l) lineas(l, ps); // recién ahora tiene ancho
}
const conocidasArg = s => conocidas.get(s)?.[1] === "ar" || ficha.info.country === "Argentina";
function tabla(titulos, filas) {
  const c = crear("div", "tabla"), t = crear("table"), h = crear("thead"), r = crear("tr"), b = crear("tbody"); for (const x of titulos) { const th = conTermino("th", "", ...[x].flat()); th.scope = "col"; r.append(th); } h.append(r);
  for (const f of filas) { const tr = crear("tr"); f.forEach((x, i) => { const e = crear(i ? "td" : "th", "", x); if (!i) e.scope = "row"; tr.append(e); }); b.append(tr); }
  t.append(h, b); c.append(t); return c;
}
function lineas(l, d) { // el precio y sus dos promedios
  const W = Math.max(300, l.clientWidth), H = 250, der = 66, w = W - der, alto = H + 24, series = [["Precio", 1], ["Promedio de 50 ruedas", 2], ["Promedio de 200 ruedas", 3]].filter(([, k]) => d.some(q => q[k] != null));
  const vs = d.flatMap(q => [q[1], q[2], q[3]]).filter(v => v != null), min = Math.min(...vs), max = Math.max(...vs), aire = (max - min) * .06 || 1, a = min - aire, b = max + aire, x = k => k / (d.length - 1) * w, y = v => H - (v - a) / (b - a) * H;
  const g = svg("svg", {viewBox: `0 0 ${W} ${alto}`, height: alto, role: "img", "aria-label": `Precio de ${actual} del último año con sus promedios de 50 y 200 ruedas`}), dec = b - a < 5 ? 2 : b - a < 50 ? 1 : 0;
  for (const v of pasos(a, b, 5)) g.append(svg("line", {x1: 0, x2: w, y1: y(v), y2: y(v), class: "guia"}), svg("text", {x: w + 8, y: y(v) + 4}, num(v, dec, dec)));
  const marcas = Math.min(5, Math.floor(W / 120)); for (let k = 0; k <= marcas; k++) { const j = Math.round(k / marcas * (d.length - 1)); g.append(svg("text", {x: x(j), y: alto - 2, "text-anchor": k === 0 ? "start" : k === marcas ? "end" : "middle"}, fecha(d[j][0], {month: "short", year: "2-digit"}))); }
  for (const [, k] of [...series].reverse()) g.append(svg("path", {d: "M" + d.map((q, i) => q[k] == null ? null : x(i).toFixed(1) + "," + y(q[k]).toFixed(1)).filter(Boolean).join("L"), fill: "none", stroke: `var(--serie${k})`, "stroke-width": 2, "stroke-linejoin": "round"}));
  const cruz = svg("line", {y1: 0, y2: H, class: "cruz"}), globo = crear("div", "globo"), ley = crear("div", "leyenda"); g.append(cruz);
  for (const [t, k] of series) { const e = crear("span"), i = crear("i"); i.style.background = `var(--serie${k})`; e.append(i, termino(t)); ley.append(e); }
  const mostrar = e => {
    const r = g.getBoundingClientRect(), k = Math.max(0, Math.min(d.length - 1, Math.round((e.clientX - r.left) / r.width * W / w * (d.length - 1)))), q = d[k];
    cruz.setAttribute("x1", x(k)); cruz.setAttribute("x2", x(k)); globo.replaceChildren(crear("strong", "", plata(q[1], ficha.info.currency)), fecha(q[0]), ...series.slice(1).filter(([, s]) => q[s] != null).map(([t, s]) => crear("div", "", `${t}: ${num(q[s])}`)));
    globo.style.left = Math.max(0, Math.min(W - globo.offsetWidth, x(k) + (x(k) > w / 2 ? -globo.offsetWidth - 14 : 14))) + "px"; cruz.style.visibility = globo.style.visibility = "visible";
  };
  g.addEventListener("pointermove", mostrar); g.addEventListener("pointerdown", mostrar); g.addEventListener("pointerleave", () => { cruz.style.visibility = globo.style.visibility = "hidden"; });
  l.replaceChildren(ley, g, globo);
}

// ---------- balances ----------
function balances(h) {
  const e = trimestral ? ficha.trimestral : ficha.anual, m = ficha.info.financialCurrency || ficha.info.currency;
  const op = crear("div", "barraop");
  op.append(crear("h3", "", `En millones de ${plural(m)}`), botones([[false, "Anual"], [true, trimestralNombre()]], trimestral, v => { trimestral = v; pintarHoja(); }, "Frecuencia"));
  h.append(op);
  if (!e || !e.periodos.length) { h.append(parrafo("Yahoo no publica estos balances para esta empresa.", "aviso")); return; }
  const per = e.periodos, fila = n => e.grupos.flatMap(g => g.filas).find(f => f.nombre === n), ing = fila("Ingresos"), gan = fila("Ganancia neta");
  const caja = crear("div", "dos"), tab = crear("div", "tabla"), t = crear("table"), th = crear("thead"), tr = crear("tr");
  tr.append(conTermino("th", "", "Cierre", "cierre"), ...per.map(p => crear("th", "", fecha(p, {month: "short", year: "numeric"})))); th.append(tr);
  const tb = crear("tbody");
  for (const g of e.grupos) {
    const r = crear("tr", "grupo-t"), c = conTermino("th", "", g.nombre, g.nombre === "Balance" ? "bal-balance" : g.nombre); c.colSpan = per.length + 1; r.append(c); tb.append(r);
    for (const f of g.filas) {
      const r = crear("tr"), u = f.valores[per[0]], n = conTermino("th", "", f.nombre, f.nombre, u == null ? null : {valor: `${fecha(per[0], {month: "long", year: "numeric"})}: ${plataG(u, m)}`}); n.scope = "row"; r.append(n);
      for (const p of per) { const v = f.valores[p]; r.append(crear("td", v < 0 ? "negativo" : "", v == null ? "—" : num(v / 1e6, 0, Math.abs(v) < 1e7 ? 1 : 0))); }
      tb.append(r);
    }
  }
  t.append(th, tb); tab.append(t);
  const lado = crear("div");
  if (ing || gan) { lado.append(crear("h3", "", "Ingresos y ganancia neta")); barras(lado, per.filter(p => ing?.valores[p] != null || gan?.valores[p] != null).reverse(), ing, gan, m); }
  if (m === "ARS") lado.append(parrafo("Cuidado al comparar años: los balances argentinos están en pesos de cada momento y la inflación infla el crecimiento. Usalos para ver proporciones, no para medir cuánto creció.", "aviso"));
  if (m !== ficha.info.currency) lado.append(parrafo(`Los balances están en ${plural(m)}, pero la acción cotiza en ${plural(ficha.info.currency)}.`, "aviso"));
  if (ficha.info.monedaBalance === "corregida") lado.append(parrafo("Yahoo declara otra moneda para estos balances. Usamos la que figura en cada cifra, que es la que cierra con el valor de la acción.", "aviso"));
  if (ficha.info.monedaBalance === "dudosa") lado.append(parrafo("Atención: estas cifras no cierran con el valor de la acción. Yahoo puede tener mal la moneda o la escala; verificalas en el sitio de la empresa.", "aviso"));
  lado.append(parrafo("Los balances y sus nombres los estandariza Yahoo Finance: pueden diferir de los que presenta la empresa.", "aviso"));
  caja.append(tab, lado); h.append(caja);
}
function trimestralNombre() { // en Europa muchas presentan cada 6 meses
  const p = ficha.trimestral?.periodos || [];
  return p.length > 1 && (new Date(p[0]) - new Date(p[1])) / 864e5 > 150 ? "Semestral" : "Trimestral";
}
function barras(lado, per, ing, gan, m) {
  const series = [["Ingresos", ing, "var(--serie1)"], ["Ganancia neta", gan, "var(--serie2)"]].filter(s => s[1]);
  const ley = crear("div", "leyenda"); for (const [n, , col] of series) { const s = crear("span"), i = crear("i"); i.style.background = col; s.append(i, n); ley.append(s); }
  const lienzo = crear("div", "lienzo"), W = 440, H = 200, izq = 0, vals = per.flatMap(p => series.map(s => s[1].valores[p] ?? 0));
  const max = Math.max(0, ...vals), min = Math.min(0, ...vals), y = v => 12 + (max - v) / (max - min || 1) * (H - 12), paso = (W - izq) / per.length, an = Math.min(24, paso / series.length - 8);
  const g = svg("svg", {viewBox: `0 0 ${W} ${H + 26}`, role: "img", "aria-label": "Ingresos y ganancia neta por período; las cifras están en la tabla"}), globo = crear("div", "globo");
  per.forEach((p, k) => {
    const cx = izq + paso * (k + .5), grupo = svg("g", {tabindex: 0, "aria-label": fecha(p, {month: "short", year: "numeric"}) + ": " + series.map(s => s[0] + " " + (plataG(s[1].valores[p], m) || "sin dato")).join(", ")});
    grupo.append(svg("rect", {x: cx - paso / 2, y: 0, width: paso, height: H + 20, fill: "transparent"}));
    series.forEach(([, s, col], j) => {
      const v = s.valores[p]; if (v == null) return;
      const alto = Math.max(1, Math.abs(y(v) - y(0))), x0 = cx + (j - series.length / 2) * (an + 2) + 1, r = Math.min(4, alto), arriba = v >= 0, y0 = y(0), y1 = arriba ? y0 - alto : y0 + alto, q = arriba ? r : -r;
      grupo.append(svg("path", {d: `M${x0},${y0}V${y1 + q}Q${x0},${y1} ${x0 + r},${y1}H${x0 + an - r}Q${x0 + an},${y1} ${x0 + an},${y1 + q}V${y0}Z`, fill: col}));
    });
    grupo.append(svg("text", {x: cx, y: H + 20, "text-anchor": "middle"}, fecha(p, {month: "short", year: "2-digit"})));
    const ver = () => {
      globo.replaceChildren(...series.flatMap(([n, s]) => [crear("strong", "", plataG(s.valores[p], m) || "sin dato"), n + " " + fecha(p, {month: "short", year: "numeric"})]));
      const esc = lienzo.clientWidth / W; globo.style.left = Math.max(0, Math.min(lienzo.clientWidth - globo.offsetWidth, cx * esc - globo.offsetWidth / 2)) + "px"; globo.style.top = "-8px"; globo.style.visibility = "visible";
    };
    grupo.addEventListener("pointerenter", ver); grupo.addEventListener("focus", ver);
    for (const x of ["pointerleave", "blur"]) grupo.addEventListener(x, () => { globo.style.visibility = "hidden"; });
    g.append(grupo);
  });
  g.append(svg("line", {x1: izq, x2: W, y1: y(0), y2: y(0), stroke: "var(--borde)"}));
  lienzo.append(g, globo); lado.append(ley, lienzo);
}

// ---------- negocio y proveedores ----------
function negocio(h) {
  const i = ficha.info, p = ficha.propia, caja = crear("div", "mitades"), izq = crear("div"), der = crear("div");
  izq.append(crear("h3", "", "A qué se dedica"));
  if (p?.hace) izq.append(parrafo(p.hace));
  if (i.longBusinessSummary) {
    if (p?.hace) { const d = crear("details"); d.append(crear("summary", "", "Descripción completa (en inglés)"), parrafo(i.longBusinessSummary)); izq.append(d); }
    else izq.append(parrafo(i.longBusinessSummary), parrafo("Descripción de Yahoo Finance, disponible solo en inglés.", "aviso"));
  } else if (!p?.hace) izq.append(parrafo("No hay una descripción publicada.", "aviso"));
  izq.append(crear("h3", "otro", "Datos de la empresa"), lista([
    ["Sector", ficha.propia?.sector || SECTOR[i.sector] || i.sector], ["Rubro", INDUSTRIA[i.industry] || i.industry], ["Sede", [i.city, PAIS[i.country] || i.country].filter(Boolean).join(", ") || null],
    ["Empleados", i.fullTimeEmployees == null ? null : num(i.fullTimeEmployees, 0, 0)],
    ["Margen neto", i.profitMargins == null ? null : porc(i.profitMargins * 100, 1)], ["Margen operativo", i.operatingMargins == null ? null : porc(i.operatingMargins * 100, 1)],
    ["Retorno sobre patrimonio", i.returnOnEquity == null ? null : porc(i.returnOnEquity * 100, 1)], ["Deuda / patrimonio", i.debtToEquity == null ? null : porc(i.debtToEquity, 0)]]));
  izq.lastChild.style.gridTemplateColumns = "minmax(0,1fr)";
  if (i.website) { const w = parrafo("Sitio oficial: ", "aviso"); w.append(enlace(i.website.replace(/^https?:\/\/(www\.)?/, ""), i.website)); izq.append(w); }
  if (i.directivos?.length) {
    izq.append(conTermino("h3", "otro", "Directivos")); const u = crear("ul", "prov");
    for (const d of i.directivos) { const l = crear("li"); l.append(crear("b", "", d.nombre), crear("span", "", d.cargo)); u.append(l); } izq.append(u);
  }
  der.append(conTermino("h3", "", "Proveedores"));
  if (p?.prov) {
    der.append(crear("div", "sello", p.tipo === "oficial" ? "Según un documento oficial" : "Según prensa o análisis de terceros"));
    const u = crear("ul", "prov"); for (const [n, q] of p.prov) { const l = crear("li"); l.append(crear("b", "", n), crear("span", "", q)); u.append(l); } der.append(u);
    if (p.nota) der.append(parrafo(p.nota));
  } else {
    der.append(parrafo(p ? "No tenemos nombres de proveedores confirmados con una fuente para esta empresa." : "Todavía no cargamos los proveedores de esta empresa. Por ahora están solo los de las 60 empresas con las que arrancó Noobinal."));
    if (p?.compra) { der.append(crear("h3", "otro", p.fuentes ? "Qué compra" : "Qué suele comprar por su rubro"), parrafo(p.compra)); }
  }
  if (p?.fuentes) { const f = parrafo("Fuentes: ", "aviso"); p.fuentes.forEach(([t, u], k) => f.append(k ? ", " : "", enlace(t, u))); der.append(f); }
  der.append(parrafo("Las empresas casi nunca publican todos sus proveedores." + (p ? " Esta parte se cargó a mano el 22/12/2026 y no se actualiza sola." : ""), "aviso"));
  caja.append(izq, der); h.append(caja);
}

// ---------- accionistas y analistas ----------
function duenos(h) {
  const i = ficha.info, m = i.currency, caja = crear("div", "mitades"), izq = crear("div"), der = crear("div");
  izq.append(conTermino("h3", "", "Quiénes tienen las acciones", "instituciones"), lista([
    ["Fondos e instituciones", i.heldPercentInstitutions == null ? null : porc(i.heldPercentInstitutions * 100, 1)],
    ["Directivos y controlantes", i.heldPercentInsiders == null ? null : porc(i.heldPercentInsiders * 100, 1)]]));
  if (ficha.accionistas?.length) {
    izq.append(conTermino("h3", "otro", "Mayores fondos accionistas")); const tab = crear("div", "tabla"), t = crear("table"), th = crear("thead"), r = crear("tr"), tb = crear("tbody");
    r.append(...["Fondo", "Parte", "Acciones", "Informado"].map(x => conTermino("th", "", x))); th.append(r);
    for (const a of ficha.accionistas) { const r = crear("tr"); r.append(crear("td", "", a.nombre), crear("td", "", a.pct == null ? "—" : porc(a.pct * 100)), crear("td", "", grande(a.acciones) || "—"), crear("td", "", fecha(a.fecha) || "—")); tb.append(r); }
    t.append(th, tb); tab.append(t); izq.append(tab);
  } else izq.append(parrafo("Yahoo no publica el detalle de fondos accionistas para esta empresa.", "aviso"));

  der.append(conTermino("h3", "", "Qué opinan los analistas"));
  const v = ficha.votos, total = v ? Object.values(v).reduce((a, b) => a + b, 0) : 0;
  if (total) {
    const max = Math.max(...Object.values(v)), c = crear("div", "votos");
    for (const [k, n] of [["strongBuy", "Compra fuerte"], ["buy", "Compra"], ["hold", "Mantener"], ["sell", "Venta"], ["strongSell", "Venta fuerte"]]) {
      const d = crear("div"), r = crear("span", "riel"), b = crear("i"); b.style.width = v[k] / max * 100 + "%"; r.append(b); d.append(crear("span", "", n), r, crear("b", "", v[k])); c.append(d);
    } der.append(c);
  }
  const p = datos[actual]?.p ?? i.regularMarketPrice, dif = i.targetMeanPrice ? (i.targetMeanPrice / p - 1) * 100 : null;
  der.append(lista([["Consenso", RECO[i.recommendationKey] || null], ["Analistas", i.numberOfAnalystOpinions == null ? null : num(i.numberOfAnalystOpinions, 0, 0)],
    ["Precio objetivo medio", plata(i.targetMeanPrice, m)], ["Diferencia con hoy", dif == null ? null : signo(dif)],
    ["Objetivo más bajo", plata(i.targetLowPrice, m)], ["Objetivo más alto", plata(i.targetHighPrice, m)]]));
  if (!total && i.targetMeanPrice == null) der.append(parrafo("No hay opiniones de analistas publicadas.", "aviso"));
  else der.append(parrafo("Son opiniones de terceros y suelen ajustarse tarde después de una caída. No son una recomendación.", "aviso"));
  caja.append(izq, der); h.append(caja);
}

// ---------- documentos presentados ante la SEC ----------
const DE_A = 20, GRUPOS_SEC = [["empresa", "Empresa"], ["informes", "Informes"], ["avisos", "Avisos"], ["otros", "Otros"], ["directivos", "Directivos"]];
async function documentos(h) {
  const f = ficha, s = actual, espera = parrafo("Buscando los documentos…", "cargando"); h.append(espera);
  const sigue = () => ficha === f && solapa === "documentos" && h.contains(espera);
  try { f.sec = f.sec || await pedir("/api/sec?s=" + encodeURIComponent(s)); }
  catch (e) {
    if (!sigue()) return;
    const b = crear("button", "principal", "Reintentar"); b.onclick = pintarHoja;
    h.replaceChildren(parrafo(e instanceof TypeError ? SIN_HUD + "." : "No se pudo cargar la lista de documentos.", "cargando"), b); return;
  }
  if (!sigue()) return;
  const {en_eeuu: ahi, docs, listas, de_yahoo: deYahoo, sin_correo: sinCorreo, desde, sin_emisiones: sinEmisiones, baja} = f.sec, propio = f.info.longName || s;
  if (!docs.length) {
    h.replaceChildren(crear("h3", "", "No encontramos documentos de " + propio), parrafo(ahi ? "No tenemos la lista de documentos de esta empresa. Puede haber en la SEC, el organismo que controla la bolsa en Estados Unidos."
      : "Acá van los que las empresas presentan ante la SEC, el organismo que controla la bolsa en Estados Unidos. Esta cotiza en otra bolsa y no figura entre las que también cotizan ahí."));
    const p = crear("p", "aviso"); p.append(ahi ? enlace("Ver su lista en la SEC", listas.at(-1)[1]) : s.endsWith(".BA") ? enlace("Buscarla en la CNV, el organismo argentino", "https://www.argentina.gob.ar/cnv") : enlace("Buscarla en la SEC", "https://www.sec.gov/edgar/search/")); h.append(p); return;
  }
  const mostrar = {grupo: "empresa", hasta: DE_A}, ul = crear("ul", "noticias papeles"), pie = crear("div"), sobre = crear("p", "sobre");
  function fila(d) {
    const l = crear("li"), chico = crear("small"), titulo = d.titulo ? crear("q", "", d.titulo) : null;
    if (titulo) titulo.lang = "en";
    const motivo = d.temas?.join(", "); // el motivo adelante: es lo que se busca al recorrer la lista
    l.append(enlace(motivo ? motivo[0].toUpperCase() + motivo.slice(1) : d.nombre, d.url));
    if (titulo) l.append(titulo);
    if (d.quien) l.append(crear("p", "", d.quien));
    const deDirectivo = d.grupo === "directivos";
    chico.append(`${deDirectivo ? "Informado el " : ""}${fecha(d.fecha)}, ${motivo && !deDirectivo ? d.nombre.toLowerCase() + ", " : ""}`, termino("formulario " + d.tipo, "sec:" + d.tipo.replace("/A", "")));
    // la fecha que importa es la de la operación: a veces se informa meses después
    if (d.al && d.al !== d.fecha) chico.prepend(d.del === d.al ? `Hecho el ${fecha(d.al)}. ` : `Hecho entre el ${fecha(d.del)} y el ${fecha(d.al)}. `);
    if (d.nota) chico.append(`. ${d.nota}`);
    if (d.ademas) chico.append(`. También ${d.ademas}`);
    if (d.anexo) chico.append(". ", enlace("Ver el comunicado adjunto", d.anexo));
    l.append(chico); return l;
  }
  function pintar() {
    const elegidos = docs.filter(d => !d.ajeno && (mostrar.grupo === "empresa" ? d.grupo !== "directivos" : d.grupo === mostrar.grupo)), vista = elegidos.slice(0, mostrar.hasta), faltan = elegidos.length - vista.length;
    sobre.textContent = mostrar.grupo === "directivos" && elegidos.length ? "Lo que directores, gerentes y grandes accionistas tienen que informar cuando compran o venden acciones de la empresa. Recibir acciones como pago o entregarlas por impuestos no es una decisión de compra o venta." : "";
    ul.replaceChildren(...vista.map(fila)); pie.replaceChildren();
    if (!elegidos.length) pie.append(parrafo(mostrar.grupo !== "directivos" ? "No hay documentos de este tipo." : deYahoo ? sinCorreo ? "Las operaciones de los directivos salen de la SEC: para verlas, cargá el correo de contacto." : "Las operaciones de los directivos salen de la SEC, y ahora no se pudo consultar." : "Los directivos de esta empresa no informaron operaciones a la SEC.", "aviso"));
    if (faltan) { const b = crear("button", "enlace", `Ver ${Math.min(faltan, DE_A)} más, de ${num(faltan, 0, 0)} anteriores`); b.onclick = () => { const n = vista.length; mostrar.hasta += DE_A; pintar(); ul.children[n]?.querySelector("a").focus({preventScroll: true}); }; pie.append(b); }
    const sinTema = vista.filter(d => d.falta && !d.pedido);
    if (!sinTema.length) return;
    sinTema.forEach(d => { d.pedido = true; });
    pedir(`/api/sec?s=${encodeURIComponent(s)}&ids=${sinTema.map(d => d.id).join(",")}`).then(r => {
      for (const d of sinTema) if (r.temas[d.id]) Object.assign(d, r.temas[d.id], {falta: false});
      if (!ul.isConnected) return;
      const foco = [...ul.querySelectorAll("a")].indexOf(document.activeElement);
      if (foco < 0) return pintar();
      const url = document.activeElement.href; pintar(); [...ul.querySelectorAll("a")].find(a => a.href === url)?.focus({preventScroll: true});
    }, () => sinTema.forEach(d => { d.pedido = false; })); // quedan sin motivo; se vuelve a intentar al cambiar el filtro
  }
  // con la lista de la SEC se puede decir «último»; a la de Yahoo le faltan documentos
  const completas = crear("p", "completas"), anual = docs.find(d => /^(10-KT?|20-F|40-F)$/.test(d.tipo)), trimestral = docs.find(d => d.tipo === "10-Q");
  if (deYahoo) completas.append(crear("span", "", "A esta lista le faltan documentos. La completa está en la SEC:"), ...listas.map(([n, u]) => enlace(n, u)));
  else for (const [n, d] of [["Último informe anual", anual], ["Último informe trimestral", trimestral]]) if (d) { const x = crear("span"); x.append(enlace(n, d.url), ` ${fecha(d.fecha)}`); completas.append(x); }
  const op = crear("div", "barraop angosta"); op.append(conTermino("h3", "", "Presentados ante la SEC", "sec"), duda("tipos-sec"), botones(GRUPOS_SEC, mostrar.grupo, g => { mostrar.grupo = g; mostrar.hasta = DE_A; pintar(); }, "Tipo de documento"));
  const nota = crear("p", "aviso");
  nota.append(deYahoo ? `Lista de Yahoo Finance, desde 2022, porque ${sinCorreo ? "para consultar a la SEC falta el correo" : "no se pudo consultar a la SEC"}. ` : `Lista de la SEC${desde ? ", desde el " + fecha(desde) : ""}. `,
    sinEmisiones ? "No mostramos las notas que emite para inversores, que son miles. " : "", docs.some(d => d.tipo === "6-K") ? "El motivo de cada aviso se reconoce por las palabras del título y puede fallar. " : "",
    deYahoo ? "" : enlace("Ver la lista completa en la SEC", listas.at(-1)[1]));
  h.replaceChildren(op, parrafo("La SEC es el organismo que controla la bolsa en Estados Unidos. " + (baja ? `${propio} informaba ahí como ${ahi}, y avisó que dejaba de hacerlo el ${fecha(baja)}. ` : s.includes(".") ? `${propio} también cotiza ahí, como ${ahi}. ` : "") + "Los enlaces abren el documento original, en inglés."), ...(completas.childNodes.length ? [completas] : []), sobre, ul, pie, nota);
  if (sinCorreo) op.nextSibling.after(pedirCorreo(() => { f.sec = null; if (ficha === f && solapa === "documentos") pintarHoja(); }));
  pintar();
}

// ---------- noticias ----------
function noticias(h) {
  if (!ficha.noticias?.length) { h.append(parrafo("No hay noticias recientes.", "aviso")); return; }
  const u = crear("ul", "noticias");
  for (const n of ficha.noticias) { const l = crear("li"); l.append(enlace(n.titulo, n.url), crear("small", "", [n.medio, fecha(n.fecha)].filter(Boolean).join(", "))); u.append(l); }
  h.append(u, parrafo("Noticias que Yahoo Finance relaciona con la empresa, en inglés. A veces incluye algunas que solo la mencionan.", "aviso"));
}

// ---------- navegación ----------
const alturas = {}; history.scrollRestoration = "manual"; // al volver de una ficha se queda donde estaba
document.addEventListener("click", () => { if (!actual) alturas[desde] = scrollY; }, true);
// dirección: [clase del cuerpo, quién la muestra, botón del menú, título de la pestaña]
const SECCIONES = {"#watchlist": ["en-watch", verWatch, "irWatch", "Watch list"], "#movidas": ["en-movidas", verMovidas, "irMovidas", "Qué se mueve"], "#mapa": ["en-mapa", verMapa, "irMovidas", "Mapa de calor"], "#volumen": ["en-volumen", verVolumen, "irMovidas", "Volumen inusual"], "#clima": ["en-clima", verClima, "irMovidas", "Clima del mercado"], "#grandes": ["en-grandes", verGrandes, "irMovidas", "Directivos y fondos"], "#cortos": ["en-cortos", verCortos, "irMovidas", "Apuestas a la baja"], "#filtros": ["en-filtros", verFiltros, "irComparar", "Buscar con filtros"], "#noticias": ["en-noticias", verNoticias, "irNoticias", "Noticias"],
  "#agenda": ["en-agenda", verAgenda, "irAgenda", "Agenda"], "#salidas": ["en-salidas", verSalidas, "irAgenda", "Salidas a la bolsa"], "#monedas": ["en-monedas", verMonedas, "irBonos", "Monedas del mundo"], "#comparar": ["en-comparar", comparar.ver, "irComparar", "Comparar empresas"], "#bonos": ["en-bonos", verBonos, "irBonos", "Bonos"], "#economia": ["en-economia", verEconomia, "irBonos", "Economía por país"], "#invertido": ["en-invertido", verInvertido, "irComparar", "¿Y si hubiera invertido?"],
  "#derivados": ["en-derivados", verDerivados, "irDerivados", "Derivados"], "#portafolio": ["en-cartera", verPortafolio, "irPortafolio", "Portafolio"], "#analisis": ["en-analisis", verAnalisis, "irPortafolio", "Análisis de tu cartera"], "#dividendos": ["en-dividendos", verDividendos, "irPortafolio", "Dividendos de tu cartera"], "#iol": ["en-cuenta", verCuenta, "irPortafolio", "Cuenta de IOL"], "#celular": ["en-celular", verCelular, "irCelular", "Usar en el celular"], "#google": ["en-nube", verNube, "irCelular", "Cuenta de Google"]};
async function navegar() {
  const seccion = SECCIONES[location.hash], s = seccion ? "" : decodeURIComponent(location.hash.slice(1)).toUpperCase();
  if (!s) desde = location.hash || "#"; // para volver de la ficha al lugar de donde se vino
  for (const x of Object.values(SECCIONES)) { document.body.classList.toggle(x[0], x === seccion); x[1](x === seccion); }
  document.querySelectorAll("header a[id]").forEach(a => a.removeAttribute("aria-current"));
  if (!s) $("#" + (seccion ? seccion[2] : "irMercados")).setAttribute("aria-current", "page");
  const vuelve = actual && !s; actual = s || null; ficha = null; turno++;
  document.body.classList.toggle("en-ficha", !!s); cont.hidden = !s; scrollTo(0, vuelve ? alturas[desde] || 0 : 0);
  if (!s) { cont.replaceChildren(); document.title = (seccion ? seccion[3] + " | " : "") + "Noobinal"; return; }
  solapa = "resumen"; const otro = /^(BONO|FCI)\/([A-Z0-9]{1,12})$/.exec(s), mio = turno; // los bonos y los fondos argentinos tienen su propia ficha
  if (otro) { (otro[1] === "BONO" ? hojaBono : hojaFci).pintar(cont, otro[2], () => actual === s && turno === mio, enlaceVolver()); return; }
  const v = enlaceVolver(); const c = crear("div", "titular"); c.append(v);
  cont.replaceChildren(c, parrafo(`Buscando la información de ${s}…`, "cargando"));
  try { const d = await pedir("/api/ficha?s=" + encodeURIComponent(s)); if (actual !== s) return; ficha = d; armar(); }
  catch (e) {
    if (actual !== s) return;
    const b = crear("button", "principal", "Reintentar"); b.onclick = navegar;
    cont.replaceChildren(c, parrafo(e instanceof TypeError ? SIN_HUD + "." : e.message + ".", "cargando"), b);
  }
}
addEventListener("hashchange", navegar);
addEventListener("keydown", e => {
  if (e.key === "Escape" && actual && $("#panel-busca").hidden) location.hash = desde;
  if (e.key === "/" && !/INPUT|SELECT/.test(document.activeElement.tagName)) { e.preventDefault(); $("#busca").focus(); }
});
let anchoPrevio = innerWidth;
addEventListener("resize", () => { if (innerWidth !== anchoPrevio) { anchoPrevio = innerWidth; const l = cont.querySelector(".hoja .lienzo"); if (l && solapa === "resumen") cargarGrafico(l); else if (l && solapa === "vale" && comparado) lineas(l, comparado.precios); else if (l && solapa === "tendencia") hojaTendencia.ajustar(cont.querySelector(".hoja")); } });

if (location.hash.length > 1) { // si se entra directo a una ficha, espera a tener la lista de empresas
  const t = setInterval(() => { if (Object.keys(regiones).length) { clearInterval(t); navegar(); } }, 50);
}
})();
