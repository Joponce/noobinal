// Comparar empresas: una columna por empresa, con sus datos y todos sus ratios. Usa las piezas de ratios.js; los números salen de ratios.py.
const comparar = (() => {
const caja = $("#comparar"), TOPE_C = 6, SVG = "http://www.w3.org/2000/svg", H = hojaRatios;
const svg = (tag, attrs, texto) => { const e = document.createElementNS(SVG, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (texto != null) e.textContent = texto; return e; };
const PERIODOS = [["1mo", "1 mes"], ["6mo", "6 meses"], ["1y", "1 año"], ["5y", "5 años"]];
let elegidas = [], abierta = false, nodos = null, cat = null, rango = leer("comparar-rango", "1y"), aviso = "", vivas = {}, celdasRef = [], consulta = 0;
try { elegidas = JSON.parse(leer("comparar", "[]")).filter(x => x && typeof x.s === "string" && typeof x.nombre === "string" && x.c >= 1 && x.c <= TOPE_C).slice(0, TOPE_C); } catch {}
const CAIDO = SIN_HUD + ".";
const info = new Map(), precios = new Map(); // lo que contestó el servidor, por símbolo
const guardarLista = () => guardar("comparar", JSON.stringify(elegidas));

function agregar(s, nombre) {
  aviso = "";
  if (elegidas.some(x => x.s === s)) aviso = `${elegidas.find(x => x.s === s).nombre} ya está en la comparación.`;
  else if (elegidas.length >= TOPE_C) aviso = `Entran hasta ${TOPE_C} empresas. Quitá una para agregar ${nombre}.`;
  else { let c = 1; while (elegidas.some(x => x.c === c)) c++; elegidas.push({s, nombre, c}); guardarLista(); } // el color queda con la empresa aunque se quite otra
  if (abierta) { pintar(); cargar(); }
}
function quitar(s) { const i = elegidas.findIndex(x => x.s === s); if (i < 0) return; elegidas.splice(i, 1); aviso = ""; guardarLista(); pintar(); (nodos.tabla.querySelectorAll(".quitar")[Math.min(i, elegidas.length - 1)] || nodos.buscar.querySelector("input")).focus({preventScroll: true}); }

// ---------- datos ----------
async function cargar() {
  try { cat ??= await H.catalogo(); if (aviso === CAIDO) { aviso = ""; graficadas = ""; } }
  catch { aviso = CAIDO; if (abierta) { pintar(); setTimeout(() => { if (abierta && !cat) cargar(); }, 5000); } return; }
  await Promise.all(elegidas.filter(x => { const d = info.get(x.s); return !d || d.error || Date.now() - d.t > 600000; }).map(async x => {
    const antes = info.get(x.s); if (antes?.pidiendo) return;
    if (!antes || antes.error) info.set(x.s, {pidiendo: true});
    let d; try { d = await H.traer("/api/ratios?s=" + encodeURIComponent(x.s)); } catch (e) { d = {error: /no tiene/.test(e.message) ? "Yahoo no tiene sus balances." : "No se pudo cargar.", definitivo: /no tiene/.test(e.message)}; }
    info.set(x.s, {...d, t: Date.now()}); if (abierta) pintar();
  }));
  if (abierta) { pintar(); esperarReferencia(); }
}
async function esperarReferencia() { // las medianas se calculan aparte; mientras tanto se vuelve a preguntar
  const mio = ++consulta;
  for (;;) {
    const x = elegidas.find(x => info.get(x.s)?.valores), d = x && info.get(x.s);
    if (!d || !d.sector.corre || d.sector.listo) return;
    await new Promise(r => setTimeout(r, 3000)); if (mio !== consulta || !abierta) return;
    try { const n = await H.traer("/api/ratios?s=" + encodeURIComponent(x.s)); d.sector = n.sector; if (n.sector.listo) for (const y of elegidas) if (y !== x && info.get(y.s)?.valores) info.get(y.s).sector = (await H.traer("/api/ratios?s=" + encodeURIComponent(y.s))).sector; } catch { return; }
    if (mio !== consulta || !abierta) return; pintarReferencia();
  }
}

// ---------- tabla ----------
const dolares = n => n == null ? null : "US$ " + H.grande(n), por1 = n => n == null ? null : (n < 0 ? "−" : "") + num(Math.abs(n), 1, 1) + "%";
const GENERAL = [ // nombre, lo propio de esta tabla, cómo se lee. El resto de la explicación está en glosario.js
  ["Precio", "En la moneda en que cotiza. El de un CEDEAR es el de la acción original.", d => `${MONEDA[d.general.moneda] || d.general.moneda} ${num(d.general.precio)}`],
  ["Última rueda", "Cuánto cambió el precio en el último día de bolsa.", d => d.general.pct == null ? null : signo(d.general.pct), true],
  ["Último año", "Cuánto cambió el precio en doce meses, en la moneda en que cotiza y sin contar dividendos. En dólares, está en el gráfico.", d => d.general.cambio_anio == null ? null : signo(d.general.cambio_anio), true],
  ["Mínimo y máximo del año", "Entre qué precios se movió en doce meses.", d => d.general.minimo == null ? null : `${num(d.general.minimo)} a ${num(d.general.maximo)}`],
  ["Valor de mercado", "Lo que vale la empresa entera en la bolsa: el precio por todas sus acciones.", d => dolares(d.general.valor)],
  ["Ventas", "De los últimos doce meses, pasadas a dólares al cambio oficial de hoy.", d => dolares(d.general.ventas)],
  ["Ganancia neta", "Lo que le quedó en los últimos doce meses, después de pagar todo.", d => dolares(d.general.neta)],
  ["Caja libre", "La plata que quedó en los últimos doce meses, después de invertir.", d => dolares(d.general.libre)],
  ["Deuda", "Lo que debe a bancos e inversores, según su último balance.", d => dolares(d.general.deuda)],
  ["Caja", "La plata y las inversiones de corto plazo que tiene, según su último balance.", d => dolares(d.general.efectivo)],
  ["Empleados", "Los de tiempo completo.", d => d.general.empleados == null ? null : num(d.general.empleados, 0, 0)],
  ["País", "Donde tiene su sede.", d => NOMBRE_PAIS[d.general.pais] || d.general.pais],
  ["Sector", "Según la clasificación de Yahoo.", d => SECTORES[d.general.sector] || d.general.sector],
  ["Rubro", "Según la clasificación de Yahoo.", d => RUBROS[d.general.industria] || d.general.industria],
  ["Beta", "Cuánto se mueve respecto de su mercado: 1 es igual, más de 1 es más movida.", d => d.general.beta == null ? null : num(d.general.beta)],
  ["Opinión de los analistas", "La que más se repite, y cuántos analistas la siguen.", d => d.general.analistas ? `${CONSENSO[d.general.recomiendan] || "Sin consenso"}, ${d.general.analistas}` : null],
  ["Precio objetivo", "Cuánto falta para el precio que esperan en promedio los analistas a doce meses. Suelen corregirlo tarde después de una caída.", d => d.general.objetivo == null ? null : signo(d.general.objetivo)],
  ["En manos de fondos", "Parte de las acciones que tienen fondos e instituciones.", d => d.general.instituciones == null ? null : por1(d.general.instituciones * 100)],
  ["Próximo balance", "Fecha estimada.", d => d.general.proximo && d.general.proximo >= new Date().toISOString().slice(0, 10) ? H.larga(d.general.proximo) : null],
  ["Datos hasta", "El último período que publicó, con el que se calculan los ratios.", d => H.larga(d.fecha)],
  ["Moneda del balance", "Los ratios no dependen de la moneda; los datos por acción, sí.", d => d.moneda]];
const APARTE = ["roa", "m_neto", "pasivo_activo"]; // entre un banco y otra empresa, estos no se comparan
function mejores(r, ds) { // en qué columnas está el mejor número; en la valuación, más barato no es mejor
  if (!r.mejor) return [];
  if (APARTE.includes(r.k) && new Set(ds.filter(d => d.valores).map(d => d.banco)).size > 1) return [];
  if (r.k === "m_intereses" && new Set(ds.filter(d => d.valores).map(d => d.inflacion)).size > 1) return []; // con mucha inflación las tasas son otras
  const v = ds.map(d => d.valores?.[r.k]?.v), hay = v.filter(x => x != null).map(x => H.escribir(r, x)), tope = Math.max(...v.map(x => x == null ? -Infinity : x * r.mejor));
  if (hay.length < 2 || new Set(hay).size < 2) return [];
  const t = H.escribir(r, tope * r.mejor); return v.map(x => x != null && H.escribir(r, x) === t);
}
function referencia() { // el sector, si es el mismo en todas; si no, el S&P 500 entero
  const ds = elegidas.map(x => info.get(x.s)).filter(d => d?.valores), s = new Set(ds.map(d => d.sector.nombre)), uno = s.size === 1 && ds[0]?.sector.nombre;
  const x = ds.map(d => d.sector).find(x => x.listo) || ds[0]?.sector;
  return {x, uno, m: !x ? {} : uno ? x.medianas : x.todas, titulo: uno && SECTORES[uno] ? `${SECTORES[uno]}, S&P 500` : "S&P 500"};
}
function pintarReferencia() {
  const {x, m, titulo, uno} = referencia(), n = Math.max(0, ...Object.values(m).map(y => y[1]));
  for (const [r, td] of celdasRef) td.textContent = m[r.k] && r.f !== "p" ? H.escribir(r, m[r.k][0]) : "";
  const th = nodos.tabla.querySelector(".ref small"); if (th) th.textContent = titulo;
  nodos.nota.replaceChildren(...notas(x, n, uno).map(t => crear("p", "aviso", t)));
}
function notas(x, n, uno) {
  const ds = elegidas.map(y => [y.nombre, info.get(y.s)]).filter(([, d]) => d?.valores), r = [];
  if (ds.length > 1) r.push("Está resaltado el mejor número de cada fila. En la valuación no marcamos ninguno: que una empresa sea más barata no quiere decir que sea mejor.");
  if (x) r.push(n ? `«La del medio» es el valor del medio entre ${n} empresas del S&P 500${uno ? " del mismo sector" : ""}: la mitad está por encima y la otra mitad, por debajo.` : x.corre ? `Calculando los números del S&P 500: ${x.van} de ${x.total || "unas 500"} empresas. Tarda cerca de un minuto y después queda guardado.` : "Ahora no pudimos calcular los números del S&P 500.");
  const lista = f => { const l = ds.filter(([, d]) => f(d)).map(([t]) => t); return l.length > 1 ? l.slice(0, -1).join(", ") + " y " + l.at(-1) : l[0]; };
  const inf = lista(d => d.inflacion), ban = lista(d => d.banco), dud = lista(d => d.aviso === "dudosa"), fechas = ds.map(([, d]) => Date.parse(d.fecha)), sec = new Set(ds.map(([, d]) => d.general.sector));
  if (inf) r.push(`${inf}: la inflación argentina distorsiona las cuentas. No mostramos crecimiento, y los demás ratios son aproximados.`);
  if (ban && ds.some(([, d]) => !d.banco)) r.push(`${ban}: es un banco o una aseguradora y se mide distinto. No conviene comparar su deuda ni su rentabilidad sobre activos con la de las otras.`.replace(/^(.* y .*): es un banco o una aseguradora y se mide/, "$1: son bancos o aseguradoras y se miden").replace(/comparar su deuda ni su/, ban.includes(" y ") ? "comparar su deuda ni su" : "comparar su deuda ni su"));
  if (dud) r.push(`${dud}: las cifras de Yahoo no cierran con el valor de la acción, así que faltan los ratios de precio.`);
  if (Math.max(...fechas) - Math.min(...fechas) > 200 * 864e5) r.push("Los balances no son todos de la misma época: mirá la fila «Datos hasta».");
  if (sec.size > 1) r.push("Son empresas de sectores distintos, y cada rubro tiene sus números normales: un supermercado gana poco por venta y una de software, mucho.");
  r.push("El crecimiento está en la moneda de cada balance. Datos de Yahoo Finance; las cuentas las hace Noobinal. Es información, no una recomendación de compra o venta.");
  return r;
}
function encabezado(x, d) {
  const th = crear("th", "col-empresa"), a = crear("a", "", x.nombre), q = crear("button", "enlace quitar", "Quitar"), i = crear("i", "punto"); th.scope = "col";
  a.href = "#" + encodeURIComponent(x.s); i.style.background = `var(--serie${x.c})`; q.type = "button"; q.setAttribute("aria-label", "Quitar " + x.nombre); q.onclick = () => quitar(x.s);
  const n = crear("div", "quien-es"); n.append(i, a); th.append(n, crear("small", "", x.s.replace(/\.BA$/, "") + (d?.de && d.de !== x.s.replace(/\.BA$/, "") ? `, datos de ${d.de}` : "")), q); return th;
}
function tabla() {
  const ds = elegidas.map(x => info.get(x.s) || {}), listas = ds.some(d => d.valores), cols = elegidas.length + 1 + (listas ? 1 : 0), t = crear("table"), th = crear("thead"), tr = crear("tr"), tb = crear("tbody");
  vivas = {}; celdasRef = [];
  const esquina = crear("td", "esquina"); tr.append(esquina, ...elegidas.map((x, i) => encabezado(x, ds[i]))); if (listas) { const e = conTermino("th", "ref", "La del medio"); e.scope = "col"; e.append(crear("small", "", "")); tr.append(e); } th.append(tr); t.append(th, tb);
  if (!listas) { const f = crear("tr"), e = crear("th", "", ""); f.append(e, ...ds.map(d => falta(d))); tb.append(f); return t; }
  const saltos = [["Datos generales", tb.appendChild(H.rotulo({nombre: "Datos generales", que: "Las cifras de la empresa, en dólares para poder compararlas."}, cols))]];
  for (const [nombre, que, leerDato, color] of GENERAL) {
    if (!ds.some(d => d.valores && leerDato(d) != null)) continue;
    const celdas = ds.map((d, i) => {
      if (!d.valores) return nombre === "Precio" ? falta(d) : crear("td", "sin-numero", "");
      const v = leerDato(d), td = crear("td", v == null ? "sin-numero" : "", v ?? "—");
      if (color && v != null) td.className = v[0] === "+" ? "sube-t" : v[0] === "−" ? "baja-t" : "";
      if (nombre === "Precio" || nombre === "Última rueda") (vivas[d.de || elegidas[i].s] ??= {})[nombre] = td; return td;
    });
    tb.append(H.fila(nombre, [...celdas, crear("td")], nombre, {aca: "En esta tabla: " + que[0].toLowerCase() + que.slice(1)}));
  }
  for (const g of cat.grupos) {
    const rs = g.ratios.filter(r => ds.some(d => d.valores?.[r.k] && d.valores[r.k].por !== "banco")); if (!rs.length) continue;
    saltos.push([g.nombre, tb.appendChild(H.rotulo(g, cols))]);
    for (const r of rs) {
      const m = mejores(r, ds), ref = crear("td", "su-sector"); celdasRef.push([r, ref]);
      tb.append(H.fila(r.nombre, [...ds.map((d, i) => { if (!d.valores) return crear("td", "sin-numero", ""); const c = H.celda(r, d.valores[r.k] || {por: g.k === "banco" ? "no" : "falta"}, d.moneda); if (m[i]) { c.classList.add("mejor"); c.append(crear("span", "oculto", ", el mejor")); } return c; }), ref],
        () => H.entrada(r, elegidas.map(x => [x.nombre, info.get(x.s)]).filter(([, d]) => d?.valores))));
    }
  }
  nodos.saltos.replaceChildren("Ir a: ", ...saltos.flatMap(([n, f], i) => { const b = crear("button", "enlace", n); b.type = "button"; b.onclick = () => { const c = nodos.tabla; c.scrollTo({top: f.offsetTop - c.querySelector("thead").offsetHeight, behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth"}); }; return [b]; }));
  return t;
}
function falta(d) {
  const td = crear("td", "sin-numero"); if (!d.error) { td.textContent = "Calculando…"; return td; }
  td.append(d.error); if (!d.definitivo) { const b = crear("button", "enlace", "Reintentar"); b.type = "button"; b.onclick = cargar; td.append(" ", b); } return td;
}

// ---------- gráfico: cuánto rindió cada una, en dólares ----------
let turno = 0;
async function grafico(trazar) {
  const mio = ++turno, l = nodos.lienzo, r = rango; if (!elegidas.length) return;
  l.classList.add("espera"); if (!l.firstChild) l.append(crear("p", "cargando", "Cargando el gráfico…"));
  const series = await Promise.all(elegidas.map(async x => {
    const k = x.s + "|" + r; let p = precios.get(k);
    if (!p || Date.now() - p.t > 1800000) { try { p = {d: await H.traer(`/api/marcha?s=${encodeURIComponent(x.s)}&r=${r}`), t: Date.now()}; if (p.d.length > 1) precios.set(k, p); } catch { p = {d: []}; } }
    return {...x, d: p.d};
  }));
  if (mio !== turno || !abierta) return;
  l.classList.remove("espera"); dibujar(l, series); if (trazar) mover.trazar(l);
}
const dia = f => Date.parse(f + "T12:00Z");
function dibujar(l, todas) {
  const con = todas.filter(x => x.d.length > 1), sin = todas.filter(x => x.d.length < 2);
  if (!con.length) { l.replaceChildren(crear("p", "cargando", "No pudimos traer los precios. Probá de nuevo en un rato.")); return; }
  const desde = con.map(x => x.d[0][0]).sort().at(-1), nueva = con.find(x => x.d[0][0] === desde), primera = con.map(x => x.d[0][0]).sort()[0];
  const series = con.map(x => { const d = x.d.filter(q => q[0] >= desde); return {...x, p: d.map(([f, v]) => [dia(f), (v / d[0][1] - 1) * 100])}; }).filter(x => x.p.length > 1);
  if (!series.length) { l.replaceChildren(crear("p", "cargando", "Todavía no hay precios suficientes para comparar en este período.")); return; }
  const W = Math.max(300, l.clientWidth), alto = 280, Hh = 250, der = 56, w = W - der, vs = series.flatMap(x => x.p.map(q => q[1])), mn = Math.min(0, ...vs), mx = Math.max(0, ...vs), aire = (mx - mn) * .06 || 1, a = mn - aire, b = mx + aire;
  const t0 = Math.min(...series.map(x => x.p[0][0])), t1 = Math.max(...series.map(x => x.p.at(-1)[0])), x = t => (t - t0) / (t1 - t0 || 1) * w, y = v => Hh - (v - a) / (b - a) * Hh;
  const g = svg("svg", {viewBox: `0 0 ${W} ${alto}`, height: alto, role: "img", "aria-label": "Cuánto cambió cada una en dólares: " + series.map(q => `${q.nombre} ${signo(q.p.at(-1)[1])}`).join(", ")});
  const bruto = (b - a) / 5, mag = 10 ** Math.floor(Math.log10(bruto)), paso = [1, 2, 2.5, 5, 10].find(k => k * mag >= bruto) * mag;
  for (let v = Math.ceil(a / paso) * paso; v <= b; v += paso) g.append(svg("line", {x1: 0, x2: w, y1: y(v), y2: y(v), class: "guia", ...(Math.abs(v) < paso / 1e3 ? {style: "stroke:var(--borde)"} : {})}), svg("text", {x: w + 8, y: y(v) + 4}, (v < -paso / 1e3 ? "−" : "") + num(Math.abs(v), 0, paso < 1 ? 1 : 0) + "%"));
  const marcas = Math.min(6, Math.floor(W / 110)), escribe = t => new Date(t).toLocaleDateString("es-AR", {timeZone: "UTC", ...(rango === "5y" ? {month: "short", year: "numeric"} : rango === "1mo" ? {day: "numeric", month: "short"} : {month: "short", year: "2-digit"})}); let previa = "";
  for (let k = 0; k <= marcas; k++) { const t = t0 + (t1 - t0) * k / marcas, s = escribe(t); if (s === previa) continue; previa = s; g.append(svg("text", {x: x(t), y: alto - 2, "text-anchor": k === 0 ? "start" : k === marcas ? "end" : "middle"}, s)); }
  for (const s of series) g.append(svg("path", {d: "M" + s.p.map(q => x(q[0]).toFixed(1) + "," + y(q[1]).toFixed(1)).join("L"), fill: "none", stroke: `var(--serie${s.c})`, "stroke-width": 2, "stroke-linejoin": "round"}));
  const cruz = svg("line", {y1: 0, y2: Hh, class: "cruz"}), globo = crear("div", "globo"), ley = crear("div", "leyenda"); g.append(cruz);
  const renglon = (s, v) => { const e = crear("span"), i = crear("i"); i.style.background = `var(--serie${s.c})`; e.append(i, s.nombre + " ", crear("b", "", signo(v))); return e; };
  ley.append(...series.map(s => renglon(s, s.p.at(-1)[1])));
  const mostrar = e => {
    const r = g.getBoundingClientRect(), t = t0 + Math.max(0, Math.min(1, (e.clientX - r.left) / r.width * W / w)) * (t1 - t0), cerca = s => s.p.reduce((m, q) => Math.abs(q[0] - t) < Math.abs(m[0] - t) ? q : m);
    const v = series.map(s => [s, cerca(s)]).sort((m, n) => n[1][1] - m[1][1]), px = x(v[0][1][0]);
    cruz.setAttribute("x1", px); cruz.setAttribute("x2", px); globo.replaceChildren(crear("div", "", new Date(v[0][1][0]).toLocaleDateString("es-AR", {timeZone: "UTC", day: "numeric", month: "short", year: "numeric"})), ...v.map(([s, q]) => renglon(s, q[1])));
    globo.style.left = Math.max(0, Math.min(W - globo.offsetWidth, px + (px > w / 2 ? -globo.offsetWidth - 14 : 14))) + "px"; cruz.style.visibility = globo.style.visibility = "visible";
  };
  g.addEventListener("pointermove", mostrar); g.addEventListener("pointerdown", mostrar); g.addEventListener("pointerleave", () => { cruz.style.visibility = globo.style.visibility = "hidden"; });
  const pie = `Cambio del precio desde el ${H.larga(desde)}, pasado a dólares y sin contar dividendos.` + (elegidas.some(q => q.s.endsWith(".BA") && (conocidas.get(q.s)?.[1] === "ar" || info.get(q.s)?.general?.moneda === "ARS")) ? " Los pesos se pasan al contado con liquidación, según el precio de Galicia en las dos bolsas." : "") + ((dia(desde) - dia(primera)) > 12 * 864e5 ? ` Arranca el ${H.larga(desde)}, desde cuando hay precios de ${nueva.nombre}.` : "") + (sin.length ? ` Sin precios: ${sin.map(q => q.nombre).join(", ")}.` : "");
  l.replaceChildren(ley, g, globo, crear("p", "aviso", pie));
}

// ---------- pantalla ----------
function armar() {
  const cab = crear("div", "cab-comparar"), estado = crear("p", "estado-noticias"), buscar = combo({id: "para-comparar", texto: "Agregar una empresa", etiqueta: "Agregar una empresa a la comparación", url: "/api/buscar?",
    cerca: q => [...conocidas].map(([s, [n]]) => [s, n]).filter(coincide(q)).filter(([s]) => !elegidas.some(x => x.s === s)).slice(0, 6).map(([s, n]) => ({s, nombre: n, bolsa: paises[conocidas.get(s)[1]]?.nombre || "", local: true})),
    filtro: x => !elegidas.some(y => y.s === x.s) && !x.s.startsWith("^"), vacio: () => "No aparece. Probá con el nombre en inglés o el símbolo.", alElegir: x => agregar(x.s, x.nombre)});
  const ideas = crear("p", "ideas"), graf = crear("section", "rindieron"), op = crear("div", "barraop"), g = crear("div", "grupo"), lienzo = crear("div", "lienzo"), datosSec = crear("section"), saltos = crear("p", "saltos"), t = crear("div", "tabla-comparar"), nota = crear("div", "notas-comparar");
  cab.append(partesComparar("#comparar"), crear("h2", "", "Comparar empresas"), crear("p", "que-es-comparar", "Elegí hasta seis, de cualquier país, y mirá sus datos y ratios lado a lado."));
  g.setAttribute("role", "group"); g.setAttribute("aria-label", "Período del gráfico");
  for (const [v, n] of PERIODOS) { const b = crear("button", "", n); b.type = "button"; b.setAttribute("aria-pressed", v === rango); b.onclick = () => { rango = v; guardar("comparar-rango", v); g.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); grafico(true); }; g.append(b); }
  op.append(conTermino("h3", "", "Cuánto rindieron en dólares"), g); graf.append(op, lienzo);
  t.tabIndex = 0; t.setAttribute("role", "region"); t.setAttribute("aria-label", "Tabla de comparación"); estado.setAttribute("role", "status");
  datosSec.append(crear("h3", "", "Sus datos y ratios"), saltos, t, nota); caja.replaceChildren(cab, buscar, estado, ideas, graf, datosSec);
  nodos = {estado, buscar, ideas, graf, lienzo, datosSec, saltos, tabla: t, nota};
}
function sugerir() { // del mismo rubro que la primera; sin ninguna elegida, las del usuario
  const ya = new Set(elegidas.flatMap(x => [x.s, info.get(x.s)?.de])), base = elegidas.map(x => info.get(x.s)).find(d => d?.parecidas?.length);
  const l = base ? base.parecidas.map(([s, n]) => [s, conocidas.get(s)?.[0] || nombreCorto(n)]) : elegidas.length ? [] : watchList.empresas.length ? watchList.empresas.map(x => [x.s, x.nombre]) : [["KO", "Coca-Cola"], ["PEP", "PepsiCo"], ["GGAL.BA", "Galicia"], ["BMA.BA", "Banco Macro"]];
  const libres = l.filter(([s]) => !ya.has(s)).slice(0, 6); nodos.ideas.hidden = !libres.length || elegidas.length >= TOPE_C; if (nodos.ideas.hidden) return;
  nodos.ideas.replaceChildren(base ? "Del mismo rubro: " : watchList.empresas.length ? "De tu watch list: " : "Por ejemplo: ", ...libres.map(([s, n]) => { const b = crear("button", "enlace", n); b.type = "button"; b.setAttribute("aria-label", "Agregar " + n); b.onclick = () => agregar(s, n); return b; }));
}
let graficadas = "";
function pintar() {
  if (!nodos) armar();
  const hay = elegidas.length > 0; nodos.estado.textContent = aviso; nodos.estado.hidden = !aviso; nodos.graf.hidden = nodos.datosSec.hidden = !hay; sugerir();
  if (!hay) { graficadas = ""; nodos.lienzo.replaceChildren(); nodos.tabla.replaceChildren(); return; }
  const {scrollTop: st, scrollLeft: sl} = nodos.tabla, quien = e => e.getAttribute("aria-label") || e.textContent, foco = nodos.tabla !== document.activeElement && nodos.tabla.contains(document.activeElement) ? quien(document.activeElement) : null;
  if (cat) {
    nodos.tabla.replaceChildren(tabla());
    if (foco) [...nodos.tabla.querySelectorAll("button,a")].find(b => quien(b) === foco)?.focus({preventScroll: true});
    nodos.tabla.scrollTo(sl, st); nodos.saltos.hidden = !elegidas.some(x => info.get(x.s)?.valores); pintarReferencia();
  }
  const k = elegidas.map(x => x.s).join() + rango; if (k !== graficadas) { graficadas = k; grafico(); }
}
document.addEventListener("precio", ({detail: f}) => {
  const v = abierta && vivas[f.s]; if (!v || f.p == null) return;
  if (v.Precio) v.Precio.textContent = `${MONEDA[f.moneda] || f.moneda} ${num(f.p)}`;
  if (v["Última rueda"] && f.pct != null) { v["Última rueda"].textContent = signo(f.pct); v["Última rueda"].className = f.pct > 0 ? "sube-t" : f.pct < 0 ? "baja-t" : ""; }
});
document.addEventListener("watch-list", () => { if (abierta && nodos) sugerir(); });
let ancho = innerWidth; addEventListener("resize", () => { if (abierta && innerWidth !== ancho) { ancho = innerWidth; grafico(); } });

return {agregar, ver: si => {
  if (si === abierta) return;
  abierta = si; caja.hidden = !si; turno++; consulta++; if (!si) { graficadas = ""; return; }
  pintar(); cargar();
}};
})();
