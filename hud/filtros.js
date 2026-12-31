// Buscar con filtros: las empresas del S&P 500 que cumplen lo que se pide. Los datos los arma filtros.py; el filtro se hace acá, sin volver a consultar.
// partesComparar arma las solapas que comparten Comparar (comparar.js) y este buscador.
const partesComparar = cual => {
  const n = crear("nav", "partes"); n.setAttribute("aria-label", "Partes de Comparar");
  for (const [h, t] of [["#comparar", "Comparar empresas"], ["#filtros", "Buscar con filtros"], ["#invertido", "¿Y si hubiera invertido?"]]) { const a = crear("a", "", t); a.href = h; if (h === cual) a.setAttribute("aria-current", "page"); n.append(a); }
  return n;
};
const verFiltros = (() => {
const caja = $("#filtros"), CORTO = 25, H = hojaRatios, MIL = 1e9, POR_RATIOS = ["ventas", "margen", "deuda", "pe", "rinde"];
const mas = n => x => x > n, menos = n => x => x < n;
// cada filtro: [clave, nombre, explicación, opciones]. Cada opción: [clave, lo que se lee, qué pide, cómo se cuenta en una frase]
const GRUPOS = [
  ["Qué empresas", [
    ["sector", "Sector", "sector", []],
    ["vale", "Tamaño", "valor-mercado", [["g", "Más de US$ 200.000 millones", mas(200 * MIL), "que valen más de US$ 200.000 millones"], ["m", "De 50.000 a 200.000 millones", x => x >= 50 * MIL && x <= 200 * MIL, "que valen entre US$ 50.000 y 200.000 millones"], ["c", "Menos de 50.000 millones", menos(50 * MIL), "que valen menos de US$ 50.000 millones"]]],
    ["ced", "CEDEAR", "cedear", [["s", "Tiene CEDEAR", x => x === true, "con CEDEAR"], ["n", "No tiene CEDEAR", x => x === false, "sin CEDEAR"]]]]],
  ["Cómo viene el precio", [
    ["prom", "Contra su promedio de 200 ruedas", "media-200", [["s", "Por encima", mas(0), "por encima de su promedio"], ["n", "Por debajo", menos(0), "por debajo de su promedio"]]],
    ["anio", "En el último año", "variacion-anio", [["s", "Subió", mas(0), "que subieron en el año"], ["s20", "Subió más de 20%", mas(20), "que subieron más de 20% en el año"], ["n", "Bajó", menos(0), "que bajaron en el año"], ["n20", "Bajó más de 20%", menos(-20), "que bajaron más de 20% en el año"]]],
    ["max", "Desde su máximo del año", "desde-maximo", [["5", "Está a menos de 5%", mas(-5), "a menos de 5% de su máximo"], ["20", "Cayó más de 20%", menos(-20), "que cayeron más de 20% desde su máximo"], ["40", "Cayó más de 40%", menos(-40), "que cayeron más de 40% desde su máximo"]]]]],
  ["Cómo anda el negocio", [
    ["ventas", "Ventas, último año", "c_ventas", [["s", "Crecieron", mas(0), "con ventas en alza"], ["10", "Crecieron más de 10%", mas(10), "con ventas que crecieron más de 10%"], ["20", "Crecieron más de 20%", mas(20), "con ventas que crecieron más de 20%"], ["n", "Bajaron", menos(0), "con ventas en baja"]]],
    ["margen", "Margen neto", "m_neto", [["s", "Gana plata", mas(0), "que ganan plata"], ["10", "Más de 10%", mas(10), "con margen de más de 10%"], ["20", "Más de 20%", mas(20), "con margen de más de 20%"], ["n", "Pierde plata", menos(0), "que pierden plata"]]],
    ["deuda", "Deuda neta / EBITDA", "deuda_ebitda", [["0", "Más caja que deuda", menos(0), "con más caja que deuda"], ["2", "Menos de 2", menos(2), "con deuda de menos de 2 veces su EBITDA"], ["4", "Más de 4", mas(4), "con deuda de más de 4 veces su EBITDA"]]]]],
  ["Cuánto cuesta y qué paga", [
    ["pe", "P/E", "pe", [["15", "Menos de 15", menos(15), "con P/E de menos de 15"], ["25", "Menos de 25", menos(25), "con P/E de menos de 25"], ["40", "Más de 40", mas(40), "con P/E de más de 40"]]],
    ["rinde", "Rinde por dividendo", "r_dividendo", [["s", "Paga dividendo", mas(0), "que pagan dividendo"], ["2", "Más de 2%", mas(2), "con dividendo de más de 2%"], ["4", "Más de 4%", mas(4), "con dividendo de más de 4%"], ["n", "No paga", x => x === 0, "que no pagan dividendo"]]],
    ["corto", "Vendidas en corto", "corto", [["3", "Menos de 3%", menos(3), "con menos de 3% vendido en corto"], ["5", "Más de 5%", mas(5), "con más de 5% vendido en corto"], ["10", "Más de 10%", mas(10), "con más de 10% vendido en corto"]]]]]];
const TODOS = GRUPOS.flatMap(g => g[1]), de = k => TODOS.find(f => f[0] === k);
const EJEMPLOS = [["Salud, por encima de su promedio y con poca deuda", {sector: "Healthcare", prom: "s", deuda: "2"}], ["Con CEDEAR y dividendo de más de 2%", {ced: "s", rinde: "2"}], ["Cayeron más de 20% y sus ventas crecen", {max: "20", ventas: "s"}]];
const pct = v => (v > 0 ? "+" : v < 0 ? "−" : "") + num(Math.abs(v), 1, 1) + "%", color = v => v > 0 ? "sube-t" : v < 0 ? "baja-t" : "", sinSigno = v => (v < 0 ? "−" : "") + num(Math.abs(v), 1, 1) + "%";
// las columnas: las cinco primeras están siempre; las otras aparecen al usar su filtro
const COLUMNAS = {vale: ["Valor de mercado", "valor-mercado", v => "US$ " + H.grande(v)], p: ["Precio", "precio", v => "US$ " + num(v)], pct: ["En el día", "variacion", signo, color], anio: ["Último año", "variacion-anio", pct, color], pe: ["P/E", "pe", v => num(v, 1, 1)],
  prom: ["Contra su promedio", "media-200", pct, color], max: ["Desde su máximo", "desde-maximo", pct], ventas: ["Ventas", "c_ventas", pct, color], margen: ["Margen neto", "m_neto", sinSigno], deuda: ["Deuda / EBITDA", "deuda_ebitda", v => (v < 0 ? "−" : "") + num(Math.abs(v), 1, 1)], rinde: ["Dividendo", "r_dividendo", sinSigno], corto: ["En corto", "corto", sinSigno]};
const FIJAS = ["vale", "p", "pct", "anio", "pe"];
let info = null, abierta = false, reloj = null, turno = 0, error = "", nodos = null, cat = null, todas = false, elegido = {}, guardadas = [], orden = leer("filtros-orden", "vale"), alza = leer("filtros-alza", "") === "si";
const sano = o => o && typeof o === "object" && !Array.isArray(o) ? Object.fromEntries(Object.entries(o).filter(([k, v]) => typeof v === "string" && (k === "sector" ? /^[A-Z][A-Za-z ]{2,30}$/.test(v) : de(k)?.[3].some(x => x[0] === v)))) : {};
try { elegido = sano(JSON.parse(leer("filtros", "{}"))); guardadas = JSON.parse(leer("filtros-guardados", "[]")).map(sano).filter(o => Object.keys(o).length).slice(0, 12); } catch {}
if (!COLUMNAS[orden]) orden = "vale";
const p = (t, c = "") => crear("p", c, t), boton = (t, f, c = "enlace") => { const b = crear("button", c, t); b.type = "button"; b.onclick = f; return b; }, mayus = t => t[0].toUpperCase() + t.slice(1);
const claves = o => TODOS.map(f => f[0]).filter(k => o[k]), opcion = (k, v) => de(k)[3].find(x => x[0] === v), igual = (a, b) => claves(a).join() === claves(b).join() && claves(a).every(k => a[k] === b[k]);
const cuenta = o => mayus(claves(o).map(k => k === "sector" ? "de " + (info?.sectores[o[k]] || o[k]) : opcion(k, o[k])[3]).join(", "));
const pasa = (f, k, v) => k === "sector" ? f.sector === v : f[k] == null ? k === "pe" && f.margen < 0 ? false : null : opcion(k, v)[2](f[k]); // null: falta el dato. La que pierde plata no tiene P/E: no cumple
const explicar = k => cat?.[k] ? () => H.entrada(cat[k], []) : k;

function guardarTodo() { guardar("filtros", JSON.stringify(elegido)); guardar("filtros-guardados", JSON.stringify(guardadas)); }
function poner(o) { elegido = {...o}; todas = false; guardarTodo(); marcar(); resultados(true); }
function marcar() { for (const [k, s] of Object.entries(nodos.sel)) { s.value = elegido[k] || ""; s.parentNode.classList.toggle("puesto", !!elegido[k]); } }

// ---------- armado ----------
function armar() {
  const cab = crear("div", "cab-comparar"), filtros = crear("div", "grupos-filtro"), sel = {};
  cab.append(partesComparar("#filtros"), crear("h2", "", "Buscar con filtros"), p("Elegí qué tiene que cumplir una empresa y te mostramos cuáles quedan. Busca entre las del S&P 500, las más grandes de Estados Unidos.", "que-es-comparar"));
  for (const [t, fs] of GRUPOS) {
    const g = crear("fieldset"); g.append(crear("legend", "", t));
    for (const [k, n, ex, ops] of fs) {
      const d = crear("div", "campo-filtro"), c = crear("span", "con-flecha"), s = crear("select", "pais"); s.setAttribute("aria-label", n);
      const o = (v, x) => { const e = crear("option", "", x); e.value = v; return e; }; s.append(o("", k === "sector" ? "Todos" : "Cualquiera"), ...ops.map(x => o(x[0], x[1])));
      s.onchange = () => { if (s.value) elegido[k] = s.value; else delete elegido[k]; todas = false; guardarTodo(); marcar(); resultados(true); };
      c.append(s); d.append(termino(n, explicar(ex)), c); g.append(d); sel[k] = s;
    }
    filtros.append(g);
  }
  const ideas = crear("div", "ideas"), res = crear("section", "resultado-filtros"), op = crear("div", "barraop"), quedan = crear("h3"), ord = crear("div", "orden-filtros"), so = crear("select", "pais"), cs = crear("span", "con-flecha"), dir = boton("", () => { alza = !alza; guardar("filtros-alza", alza ? "si" : ""); resultados(true); });
  quedan.setAttribute("role", "status"); so.setAttribute("aria-label", "Ordenar por"); so.onchange = () => { orden = so.value; guardar("filtros-orden", orden); resultados(true); }; cs.append(so); ord.append("Ordenar por ", cs, dir); op.append(quedan, ord);
  const que = p("", "que-pide"), aviso = p("", "aviso"), tabla = crear("div"), nota = p("Precios y balances de Yahoo Finance; CEDEAR, de data912. Ventas, margen, deuda, P/E y dividendo son los mismos ratios de la ficha de cada empresa. Que una empresa pase los filtros no quiere decir que convenga comprarla: es información, no una recomendación.", "aviso");
  res.append(op, que, aviso, tabla, nota); caja.replaceChildren(cab, filtros, ideas, res); nodos = {sel, ideas, res, quedan, so, dir, que, aviso, tabla, ord};
}
function sectores() { const s = nodos.sel.sector; if (s.options.length > 1 || !info) return; for (const [k, n] of Object.entries(info.sectores).sort((a, b) => a[1].localeCompare(b[1], "es"))) { const o = crear("option", "", mayus(n)); o.value = k; s.append(o); de("sector")[3].push([k]); } marcar(); }

// ---------- resultados ----------
// `mueve`: lo pidió la persona. Lo que se actualiza solo no se anima.
function sugerencias() {
  const hay = claves(elegido).length, n = [];
  const fila = (t, l) => { const e = p(""); e.append(crear("span", "", t), ...l); return e; };
  if (hay) { const ya = guardadas.some(g => igual(g, elegido)); n.push(fila("", [boton("Quitar los filtros", () => { poner({}); nodos.sel.sector.focus({preventScroll: true}); }), ...(ya || guardadas.length >= 12 ? [] : [boton("Guardar esta búsqueda", () => { guardadas.push({...elegido}); guardarTodo(); sugerencias(); const e = nodos.ideas.querySelector(".guardada:last-child"); mover.aparecer(e); e.querySelector("button").focus({preventScroll: true}); })])])); }
  else n.push(fila("Por ejemplo: ", EJEMPLOS.map(([t, o]) => boton(t, () => poner(o)))));
  if (guardadas.length) n.push(fila("Tus búsquedas: ", guardadas.map((g, i) => { const e = crear("span", "guardada"), t = cuenta(g), b = boton(t, () => poner(g)), x = boton("Borrar", () => mover.irse(e, () => { guardadas = guardadas.filter(x => x !== g); guardarTodo(); sugerencias(); (nodos.ideas.querySelectorAll(".borrar")[Math.min(i, guardadas.length - 1)] || nodos.sel.sector).focus({preventScroll: true}); }), "enlace borrar"); if (igual(g, elegido)) b.setAttribute("aria-current", "true"); x.setAttribute("aria-label", "Borrar la búsqueda: " + t); e.append(b, x); return e; })));
  nodos.ideas.replaceChildren(...n);
}
function resultados(mueve) {
  const n = nodos, decia = n.quedan.textContent, filas = () => n.tabla.querySelectorAll("tbody tr"), antes = mueve ? mover.lugares(filas()) : null, habia = new Set([...n.tabla.querySelectorAll("thead [data-k]")].map(x => x.dataset.k)); ks = claves(elegido); if (info) sugerencias();
  n.ord.hidden = !info; if (!info) { n.quedan.textContent = ""; n.que.textContent = error || "Buscando los datos de las 500 empresas…"; n.que.classList.toggle("falla", !!error); n.aviso.hidden = true; n.tabla.replaceChildren(); return; }
  const r = info.ratios, c = info.cortos, esperan = [...(r.listo ? [] : POR_RATIOS), ...(c.listo ? [] : ["corto"])]; for (const [k, s] of Object.entries(n.sel)) s.disabled = esperan.includes(k) || k === "ced" && !info.cedears;
  const usa = ks.filter(k => !n.sel[k].disabled), faltan = []; let banco = 0;
  const l = info.filas.filter(f => { const v = usa.map(k => pasa(f, k, elegido[k])); if (v.includes(false)) return false; if (v.includes(null)) { faltan.push(f); if (f.banco && usa.includes("deuda") && f.deuda == null) banco++; return false; } return true; });
  const cols = [...new Set([...FIJAS, ...usa.filter(k => COLUMNAS[k])])]; if (!cols.includes(orden)) orden = "vale";
  l.sort((a, b) => a[orden] == null ? b[orden] == null ? 0 : 1 : b[orden] == null ? -1 : (a[orden] - b[orden]) * (alza ? 1 : -1));
  tablasCompletas.filtros = () => { const t = todas; todas = true; try { const x = tabla(l, cols, [])[0].querySelector("table"); x.dataset.hoja = "Buscar con filtros"; return [x]; } finally { todas = t; } };
  n.quedan.textContent = !usa.length ? `Las ${info.filas.length} acciones del S&P 500` : l.length === 1 ? "Queda una" : l.length ? `Quedan ${l.length} de ${info.filas.length}` : "No queda ninguna";
  n.que.classList.toggle("falla", !!error); n.que.textContent = error || (!usa.length ? "Todavía no elegiste ningún filtro." : l.length ? cuenta(Object.fromEntries(usa.map(k => [k, elegido[k]]))) + "." : "Ninguna cumple todo a la vez. Probá sacar un filtro o elegir uno menos exigente.");
  const av = []; if (r.corre && !r.listo) av.push(`Leyendo los balances: ${r.van} de ${r.total || "unas 500"} empresas. Tarda cerca de un minuto y después queda guardado; mientras tanto podés usar los otros filtros.`); else if (!r.listo) av.push("Yahoo no está respondiendo con los balances. Por ahora faltan los filtros del negocio, el P/E y el dividendo.");
  if (!c.listo) av.push(c.corre ? "También se están leyendo las vendidas en corto." : "Ahora no pudimos leer las vendidas en corto."); if (!info.cedears) av.push("data912 no responde, así que no se puede filtrar por CEDEAR.");
  if (faltan.length) av.push(`${faltan.length === 1 ? "Una quedó afuera porque le falta" : `${faltan.length} quedaron afuera porque les falta`} alguno de los datos que pediste${banco ? `; ${banco === faltan.length ? "" : banco === 1 ? "una es un banco o una aseguradora, donde " : `${banco} son bancos o aseguradoras, donde `}${banco === faltan.length ? "en los bancos y las aseguradoras " : ""}la deuda no se mide así` : ""}.`);
  n.aviso.hidden = !av.length; n.aviso.textContent = av.join(" ");
  n.so.replaceChildren(...cols.map(k => { const o = crear("option", "", COLUMNAS[k][0].replace(/^([A-ZÁÉÍÓÚ])(?!\/)/, x => x.toLowerCase())); o.value = k; o.selected = k === orden; return o; })); n.dir.textContent = alza ? "De menor a mayor" : "De mayor a menor"; n.ord.hidden = l.length < 2;
  const foco = n.tabla.contains(document.activeElement) ? document.activeElement.dataset.foco : null; n.tabla.replaceChildren(...(l.length ? tabla(l, cols, antes?.size ? cols.filter(k => !habia.has(k)) : []) : []));
  if (mueve) { mover.filtrar(filas(), antes); if (n.quedan.textContent !== decia) mover.aparecer(n.quedan); }
  if (foco) n.tabla.querySelector(`[data-foco="${CSS.escape(foco)}"]`)?.focus({preventScroll: true});
}
function tabla(l, cols, nuevas) {
  const c = crear("div", "tabla"), t = crear("table", "tabla-filtros"), th = crear("thead"), tr = crear("tr"), b = crear("tbody"), celda = (k, x, ex) => { const h = conTermino("th", "n", x, explicar(ex)); h.scope = "col"; h.dataset.k = k; if (nuevas.includes(k)) h.classList.add("columna-nueva"); return h; };
  const e1 = crear("th", "", "Empresa"); e1.scope = "col"; tr.append(e1, ...cols.map(k => celda(k, COLUMNAS[k][0], COLUMNAS[k][1]))); th.append(tr);
  for (const f of todas ? l : l.slice(0, CORTO)) {
    const r = crear("tr"), q = crear("th", "quien-filtro"), a = crear("a", "", f.n), d = crear("div"), s = watchList.boton(f.s, f.n); q.scope = "row"; r.dataset.id = f.s; a.href = "#" + encodeURIComponent(f.s); a.dataset.foco = f.s; s.dataset.foco = "e" + f.s;
    d.append(a, crear("small", "", `${f.s}, ${info.sectores[f.sector] || f.sector}`)); q.append(s, d); r.append(q);
    for (const k of cols) { const [t, , esc, tono] = COLUMNAS[k], v = f[k], x = crear("td", "n" + (v != null && tono ? " " + tono(v) : ""), v == null ? k === "pe" && f.margen < 0 ? "Pierde" : "—" : esc(v)); x.dataset.t = t; if (nuevas.includes(k)) x.classList.add("columna-nueva"); if (v == null) x.classList.add("sin-numero"); r.append(x); } b.append(r);
  }
  t.append(th, b); c.append(t); if (l.length <= CORTO) return [c];
  const m = boton(todas ? `Ver solo las primeras ${CORTO}` : `Ver las ${l.length}`, () => { todas = !todas; resultados(true); }); m.dataset.foco = "mas"; return [c, m];
}
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno;
  try { if (!cat) { const c = await H.catalogo(); cat = Object.fromEntries(c.grupos.flatMap(g => g.ratios.map(r => [r.k, r]))); if (mio === turno && abierta) { armar(); marcar(); } } const r = await fetch("/api/filtros"), d = await r.json(); if (mio !== turno) return; if (!r.ok) throw 0; info = d; error = ""; }
  catch (e) { if (mio !== turno) return; error = e instanceof TypeError ? SIN_HUD + "." : "Yahoo no respondió. Se vuelve a intentar solo."; }
  if (!abierta) return; if (!explica.apretado() || !info) { sectores(); resultados(); } reloj = setTimeout(vuelta, error ? 10000 : info.ratios.corre && !info.ratios.listo || info.cortos.corre && !info.cortos.listo ? 3000 : 60000);
}
return ver => { if (ver === abierta) return; abierta = ver; caja.hidden = !ver; clearTimeout(reloj); turno++; if (ver) { if (!nodos) { armar(); } marcar(); resultados(); vuelta(); } };
})();
