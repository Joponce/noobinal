// Bonos soberanos y subsoberanos: a la izquierda los países, a la derecha los bonos del elegido. Usa las ayudas de index.html.
const verBonos = (() => {
const cont = $("#bonos"), SVG = "http://www.w3.org/2000/svg";
const svg = (tag, attrs, texto) => { const e = document.createElementNS(SVG, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (texto != null) e.textContent = texto; return e; };
let lista = null, dato = null, abiertos = null, pais = leer("bonos-pais", "ar"), ver = leer("bonos-ver", "todos"), busca = "", reloj = 0, turno = 0, armado = false, orden = leer("bonos-orden", "region");

const tasa = n => n == null ? "—" : num(n).replace("-", "−") + "%";
const pb = (v, a) => a == null ? null : Math.round((v - a) * 100); // en centésimas de punto de tasa
const cambioPb = (v, a) => { const d = pb(v, a); return d == null ? "" : d === 0 ? "sin cambios" : (d > 0 ? "+" : "−") + num(Math.abs(d) / 100); };
const cuando = (f, corta) => typeof f === "number" ? "a las " + hora(new Date(f * 1000)) : !f ? "ahora" : f.length === 7 ? (corta ? "" : "promedio de ") + new Date(f + "-15").toLocaleDateString("es-AR", {month: corta ? "short" : "long", year: corta ? "2-digit" : "numeric", timeZone: "UTC"}) : f.split("-").reverse().map(Number).slice(0, corta ? 2 : 3).join("/");
const vieja = f => typeof f === "string" && Date.now() - new Date(f) > 5 * 864e5; // un cambio de hace días no es el de hoy
const plazo = a => a < .99 ? Math.round(a * 12) + (Math.round(a * 12) === 1 ? " mes" : " meses") : num(a, 0, 1) + (a === 1 ? " año" : " años");
const dinero = (n, m) => (MONEDA[m] || m) + " " + num(n, SIN_CENTAVOS.includes(m) && n >= 1000 ? 0 : 2, 2);
async function pedir(url) {
  let r, d; try { r = await fetch(url); d = await r.json(); } catch { throw new Error(SIN_HUD); }
  if (!r.ok) throw Object.assign(new Error(d.error || "No se pudieron traer los bonos"), {buscando: d.buscando}); return d;
}

// para llegar a un país desde el buscador o desde la ficha de un bono
window.elegirPaisBonos = p => { pais = p; ver = "todos"; guardar("bonos-pais", p); dato = null; abiertos = null; armado = false; if (location.hash === "#bonos") verBonos(true); else location.hash = "#bonos"; };
async function verBonos(si) {
  clearTimeout(reloj); cont.hidden = !si; if (!si) { turno++; return; }
  if (!armado) armar();
  traerLista(); traerPais();
}
async function traerLista() {
  try { lista = await pedir("/api/bonos"); } catch (e) { if (!lista) $("#paises-bonos").replaceChildren(crear("li", "nada", e.message + ".")); return; }
  if (!cont.hidden) pintarLista();
}
async function traerPais() {
  clearTimeout(reloj); const mio = ++turno, p = pais; let espera = p === "ar" || p === "us" ? 45000 : 600000;
  try {
    const d = await pedir("/api/bonos?p=" + p); if (mio !== turno) return;
    const igual = dato?.id === p; dato = d; if (d.faltan.length) espera = 4000;
    pintarPais(igual);
  } catch (e) {
    if (mio !== turno) return; espera = e.buscando ? 3000 : 15000;
    if (dato?.id !== p) { dato = null; $("#pais-bonos").replaceChildren(crear("p", "cargando", e.buscando ? "Buscando los bonos. La primera vez tarda unos segundos…" : e.message + ". Vuelvo a probar en unos segundos.")); }
  }
  reloj = setTimeout(() => { traerLista(); traerPais(); }, espera);
}

// ---------- lista de países ----------
function armar() {
  armado = true;
  const izq = crear("section", "mundo"), cab = crear("div", "cab-mundo"), g = crear("div", "grupo"), inp = crear("input"), ord = crear("select"), ul = crear("ul");
  izq.setAttribute("aria-label", "Países"); g.setAttribute("role", "group"); g.setAttribute("aria-label", "Tipo de bono");
  const que = crear("div", "tipo-bono"); que.append(g, duda("soberano"));
  for (const [k, t, a] of [["todos", "Todos", ""], ["sob", "Soberanos", "Los que emite cada país"], ["sub", "Subsoberanos", "Los que emiten provincias, estados y ciudades"]]) {
    const b = crear("button", "", t); b.title = a; b.setAttribute("aria-pressed", k === ver);
    b.onclick = () => { ver = k; abiertos = null; guardar("bonos-ver", k); g.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); pintarLista(); if (dato) pintarPais(); }; g.append(b);
  }
  inp.type = "search"; inp.placeholder = "Filtrar países"; inp.setAttribute("aria-label", "Filtrar países"); inp.oninput = () => { busca = inp.value.trim(); pintarLista(); };
  const ordc = crear("span", "con-flecha"); ordc.append(ord); ord.className = "pais"; ord.setAttribute("aria-label", "Orden de los países");
  for (const [k, t] of [["region", "Por región"], ["mayor", "Rinden más"], ["menor", "Rinden menos"]]) { const o = crear("option", "", t); o.value = k; o.selected = k === orden; ord.append(o); }
  ord.onchange = () => { orden = ord.value; guardar("bonos-orden", orden); pintarLista(); };
  ul.id = "paises-bonos"; ul.append(crear("li", "nada", "Buscando los bonos de cada país…"));
  const fila = crear("div", "filtros"); fila.append(inp, ordc); cab.append(que, fila); izq.append(cab, ul);
  const der = crear("section"); der.id = "pais-bonos"; der.setAttribute("aria-label", "Bonos del país elegido"); der.append(crear("p", "cargando", "Buscando los bonos…"));
  cont.replaceChildren(partesEconomia("#bonos"), izq, der);
}
function pintarLista() {
  if (!lista) return;
  const ul = $("#paises-bonos"), alto = ul.scrollTop, foco = ul.contains(document.activeElement);
  let ps = lista.paises.filter(p => (ver !== "sub" || p.sub) && (!busca || plano(p.n).includes(plano(busca))));
  if (orden !== "region") ps = [...ps].sort((a, b) => (orden === "mayor" ? b.v - a.v : a.v - b.v));
  const items = []; let region = "";
  for (const p of ps) {
    if (orden === "region" && p.region !== region) { region = p.region; items.push(crear("li", "region-bonos", region)); }
    const li = crear("li"), b = crear("button", "un-pais"), q = crear("span", "q", p.n), r = crear("span", "r", tasa(p.v)), c = crear("small", "", p.id === "ar" ? "en dólares" : p.frec === "mensual" || vieja(p.fecha) ? cuando(p.fecha, true) : cambioPb(p.v, p.antes));
    b.title = `${p.plazo}, ${p.frec === "mensual" ? cuando(p.fecha) : cuando(p.fecha)}` + (p.antes == null ? "" : `. Dato anterior: ${tasa(p.antes)}`);
    if (p.id === pais) b.setAttribute("aria-current", "true"); b.append(q, r, c);
    b.onclick = () => { if (pais !== p.id) { pais = p.id; guardar("bonos-pais", pais); dato = null; abiertos = null; $("#pais-bonos").replaceChildren(crear("p", "cargando", "Buscando los bonos de " + p.n + "…")); const y = $("#pais-bonos").getBoundingClientRect().top; if (innerWidth <= 900) scrollBy(0, y - 12); else scrollTo(0, 0); } pintarLista(); traerPais(); };
    li.append(b); items.push(li);
  }
  if (!ps.length) items.push(crear("li", "nada", lista.faltan.length ? "Buscando los bonos de cada país…" : "Ningún país coincide."));
  ul.replaceChildren(...items); ul.scrollTop = alto; if (foco) ul.querySelector("[aria-current]")?.focus({preventScroll: true});
}

// ---------- detalle ----------
const horaLocal = () => { const h = cont.querySelector(".hora-local"); if (h && dato) h.textContent = horaEn(dato.zona); };
setInterval(horaLocal, 5000);

function pintarPais(conservar) {
  const caja = $("#pais-bonos"), d = dato, partes = [];
  const cab = crear("div", "cab-pais"), h = crear("span", "hora-local"), refs = crear("div", "refs"); h.title = "Hora local"; cab.append(crear("h2", "", d.n), h);
  if (d.ref && (d.id === "ar" || d.curvas.some(c => c.puntos.length > 1))) { const r = crear("div", "ref"); r.append(crear("strong", "", tasa(d.ref.v)), conRef(` ${d.ref.plazo}` + (d.ref.antes != null ? `, ${cambioPb(d.ref.v, d.ref.antes)}` : ""), "rendimiento")); refs.append(r); }
  if (d.riesgo) { const r = crear("div", "ref"); r.append(crear("strong", "", num(d.riesgo.valor, 0, 0)), conRef(` puntos de riesgo país, al ${cuando(d.riesgo.fecha, true)}`, "riesgo-pais")); refs.append(r); }
  if (refs.firstChild) cab.append(refs);
  partes.push(cab);
  const subs = ver !== "sob", sobs = ver !== "sub";
  const curvas = d.curvas.filter(c => c.puntos.length > 1 && sobs), sueltas = d.curvas.filter(c => c.puntos.length === 1 && sobs), promedios = d.curvas.filter(c => c.promedio && subs);
  if (d.id === "ar") { const x = graficoAr(d.grupos); if (x) partes.push(x); }
  else if (curvas.some(c => c.pasado?.length)) partes.push(...comparada(curvas.find(c => c.pasado?.length)));
  else if (curvas.length) { const fijas = curvas.filter(c => c.frec !== "en vivo"); partes.push(graficoCurvas(fijas.length ? fijas : curvas)); } // la de ahora pisa a la de ayer: va en la tabla
  if (curvas.length) partes.push(tablaCurvas(curvas.flatMap(c => [c, ...(c.pasado || [])])));
  if (d.id === "us" && sobs) partes.push(tasaFed.seccion());
  for (const c of sueltas) partes.push(dato1(c.nota ? "Bono de largo plazo" : c.nombre + (c.nombre.includes("10") ? "" : " a " + plazo(c.puntos[0][0])), c.puntos[0][1], c.puntos[0][2], c, c.nota));
  for (const c of promedios) partes.push(dato1(c.nombre, c.promedio[0], c.promedio[1], c, "rendimiento promedio de los que están en circulación"));
  const gs = d.grupos.filter(g => g.empresa ? ver === "todos" : g.sub ? subs : sobs); abiertos ??= new Set(gs.slice(0, 1).map(g => g.titulo));
  gs.forEach((g, i) => { const s = tablaBonos(g, d.id === "ar", gs.length > 1); if (!i && gs.length > 1) s.classList.add("primer-grupo"); partes.push(s); });
  if (d.fondos.length && subs) partes.push(tablaFondos(d.fondos));
  if (partes.length === 1) partes.push(crear("p", "nada", d.faltan.length ? "Buscando datos…" : ver === "sub" ? "No encontré una fuente gratuita de bonos de provincias o estados de este país." : "No hay datos en este momento."));
  else if (subs && !d.fondos.length && !promedios.length && !d.grupos.some(g => g.sub)) partes.push(crear("p", "nada", "De sus provincias, estados o ciudades no encontré una fuente gratuita."));
  const f = [...new Set(d.curvas.map(c => c.fuente))]; if (d.id === "ar") f.push("precios de data912", "condiciones de BYMA", "CER y dólar oficial del BCRA"); if (d.fondos.length && !f.includes("Yahoo Finance")) f.push("Yahoo Finance");
  partes.push(crear("p", "aviso", "Fuentes: " + f.join(", ").replace(/\.$/, "") + ". " + (d.id === "ar" ? "Rendimiento: tasa efectiva anual si se compra al precio de hoy, se cobra todo y se cumplen las fechas; no incluye comisiones ni impuestos. " : "") + "Al lado o debajo de cada rendimiento, cuántos puntos cambió desde el dato anterior. Cuando el rendimiento sube, el precio del bono baja."));
  caja.replaceChildren(...partes); horaLocal();
}
const conRef = (texto, clave) => { const s = crear("span", "", texto + " "); s.append(duda(clave)); return s; };
function dato1(titulo, v, antes, c, nota) {
  const s = crear("section", "suelto"); s.append(conTermino("h3", "", titulo, "rendimiento")); const p = crear("p"); p.append(crear("strong", "", tasa(v)), ` ${cambioPb(v, antes)}${antes != null && c.frec === "mensual" ? " que el mes anterior" : ""}`.replace("sin cambios que el", "igual que el"));
  s.append(p, crear("p", "chico", `${c.fuente}, ${cuando(c.fecha)}` + (nota ? `; ${nota}` : ""))); return s;
}
function cabecera(titulos) { const h = crear("thead"), tr = crear("tr"); for (const [t, a = t] of titulos) { const th = conTermino("th", "", t, a); th.scope = "col"; tr.append(th); } h.append(tr); return h; }
// de qué clase es un grupo de bonos, por su título
const claseBono = g => g.empresa ? "bono-empresa" : g.sub ? "bono-sub" : ([[/CER/, "bono-cer"], [/tasa fija/, "bono-fija"], [/dólar oficial/, "bono-linked"], [/variable|Selic/, "bono-variable"], [/PBI/, "bono-pbi"], [/Renda/, "bono-renta"], [/inflación/, "bono-inflacion"], [/en dólares/, "bono-dolar"]].find(([p]) => p.test(g.titulo)) || [, "bono"])[1];
function marco(titulo, nota, tabla, clave = titulo) { const s = crear("section", "grupo-bonos"), c = crear("div", "caja-tabla"); s.append(conTermino("h3", "", titulo, clave)); if (nota) s.append(crear("p", "chico", nota)); c.append(tabla); s.append(c); return s; }

function tablaCurvas(cs) {
  const plazos = [...new Set(cs.flatMap(c => c.puntos.map(p => +p[0].toFixed(2))))].sort((a, b) => a - b).filter((a, i, l) => l.length < 12 || [.25, .5, 1, 2, 3, 5, 7, 10, 15, 20, 30].includes(a));
  const t = crear("table", "curvas"), b = crear("tbody"); t.append(cabecera([["Plazo"], ...plazos.map(a => [plazo(a)])]));
  for (const c of cs) {
    const tr = crear("tr"), th = /inflación/.test(c.nombre) ? conTermino("th", "", c.nombre, "bono-inflacion") : crear("th", "", c.nombre); th.scope = "row"; th.append(crear("small", "", `${c.fuente}, ${cuando(c.fecha)}`)); tr.append(th);
    for (const a of plazos) { const p = c.puntos.find(p => Math.abs(p[0] - a) < .006), td = crear("td", "", p ? tasa(p[1]) : ""); if (p) td.append(crear("small", "", cambioPb(p[1], p[2]))); tr.append(td); }
    b.append(tr);
  }
  t.append(b); return marco("Rendimiento según el plazo", "", t);
}
function tablaBonos(g, ar, plegable) {
  const t = crear("table", "lista-bonos"), b = crear("tbody"), conRinde = g.filas.some(x => x.rinde != null), conDur = g.filas.some(x => x.dur != null);
  t.append(cabecera([["Bono"], ["Precio", "precio-bono"], ...(ar ? [["Día"]] : []), ...(conRinde ? [["Rinde"]] : []), ...(conDur ? [["Duración"]] : []), ["Vence"]]));
  for (const x of g.filas) {
    const tr = crear("tr", x.quieto ? "quieto" : ""), th = crear("th"); th.scope = "row"; if (x.titulo) th.title = x.titulo;
    const extra = [x.s, g.sub ? [x.emisor, x.tipo].filter(Boolean).join(", ") : x.ley && x.m === "USD" ? "ley " + x.ley : "", x.quieto ? "sin operaciones hoy" : ""].filter(Boolean).join(", ");
    if (ar) { const a = crear("a", "a-la-ficha", x.n); a.href = "#bono/" + x.s; th.append(a); } else th.append(crear("span", "", x.n)); if (extra) th.append(crear("small", "", extra)); tr.append(th, crear("td", "", dinero(x.p, x.m)));
    if (ar) { const v = crear("td", x.pct > 0 ? "sube" : x.pct < 0 ? "baja" : ""); if (x.pct != null) v.append(crear("b", "", x.pct > 0 ? "▲ " : x.pct < 0 ? "▼ " : ""), signo(x.pct)); tr.append(v); }
    if (conRinde) { const r = crear("td", "rinde", tasa(x.rinde)); if (x.antes != null) r.append(crear("small", "", cambioPb(x.rinde, x.antes))); tr.append(r); }
    if (conDur) tr.append(crear("td", "", x.dur == null ? "" : num(x.dur, 1, 1)));
    tr.append(crear("td", "", x.vence.split("-").reverse().map(Number).join("/"))); b.append(tr);
  }
  t.append(b); if (!plegable) return marco(g.titulo, g.nota, t, claseBono(g));
  const s = crear("details", "grupo-bonos"), r = crear("summary"), c = crear("div", "caja-tabla"); r.append(crear("h3", "", g.titulo), duda(claseBono(g), g.titulo), crear("span", "", g.filas.length + (g.filas.length === 1 ? " bono" : " bonos")));
  s.append(r); if (g.nota) s.append(crear("p", "chico", g.nota)); c.append(t); s.append(c); s.open = abiertos.has(g.titulo); s.ontoggle = () => abiertos?.[s.open ? "add" : "delete"](g.titulo); return s;
}
function tablaFondos(l) {
  const t = crear("table", "lista-bonos"), b = crear("tbody"); t.append(cabecera([["Fondo", "fondo-bonos"], ["Precio"], ["Día"], ["Paga por año"]]));
  for (const x of l) {
    const tr = crear("tr"), th = crear("th"), a = crear("a", "", x.n), v = crear("td", x.pct > 0 ? "sube" : x.pct < 0 ? "baja" : ""); th.scope = "row"; a.href = "#" + x.s; th.append(a, crear("small", "", x.s));
    if (x.pct != null) v.append(crear("b", "", x.pct > 0 ? "▲ " : x.pct < 0 ? "▼ " : ""), signo(x.pct));
    tr.append(th, crear("td", "", dinero(x.p, x.m)), v, crear("td", "", tasa(x.div))); b.append(tr);
  }
  t.append(b); return marco("Estados, provincias y ciudades, a través de fondos", "No hay precios gratuitos de cada bono. Estos fondos cotizan en bolsa y juntan muchos de esos bonos.", t);
}

// la curva de hoy contra la de hace un mes y la de hace un año, con lo que cambió dicho en palabras
function comparada(c) {
  const g = graficoCurvas([{...c, nombre: "Hoy"}, ...c.pasado], "Curva de rendimientos, hoy y antes"), de = (x, a) => x?.puntos.find(p => Math.abs(p[0] - a) < .006)?.[1];
  const mes = c.pasado.find(x => x.nombre === "Hace un mes"), anio = c.pasado.find(x => x.nombre === "Hace un año"), hoy10 = de(c, 10), hoy2 = de(c, 2), f = [];
  const contra = (x, t) => { const v = de(x, 10); if (v == null) return null; const d = Math.round((hoy10 - v) * 100) / 100; return d ? `${num(Math.abs(d))} puntos ${d > 0 ? "más" : "menos"} que ${t}` : `lo mismo que ${t}`; };
  if (hoy10 != null) { const l = [contra(mes, "hace un mes"), contra(anio, "hace un año")].filter(Boolean); if (l.length) f.push(`El bono a 10 años rinde ${tasa(hoy10)}: ${l.join(" y ")}.`); }
  if (hoy10 != null && hoy2 != null) {
    const d = Math.round((hoy10 - hoy2) * 100) / 100, a = de(anio, 10) == null ? null : Math.round((de(anio, 10) - de(anio, 2)) * 100) / 100;
    const entre = v => v < 0 ? `${num(-v)} puntos menos que` : v ? `${num(v)} puntos más que` : "lo mismo que";
    f.push(`Prestarle a 10 años paga ${entre(d)} a 2 años` + (a == null ? "." : `; hace un año, ${entre(a).replace(/ que$/, "")}.`) + (d < 0 ? " Cuando el plazo largo paga menos que el corto se dice que la curva está invertida, algo que suele leerse como señal de que se espera una economía más débil." : ""));
  }
  if (f.length) g.append(crear("p", "lectura", f.join(" "))); return [g];
}

// ---------- gráficos ----------
const COLORES = ["var(--serie1)", "var(--serie2)", "var(--serie3)"];
function ejes(xs, ys, alto, etiquetaX) {
  const W = Math.max(320, Math.min(980, ($("#pais-bonos").clientWidth || 700) - 14)), izq = 46, der = 14, arr = 12, H = alto - 40;
  let a = Math.min(...ys), b = Math.max(...ys); const m = Math.max((b - a) * .12, .1); a -= m; b += m;
  const paso = [.1, .2, .25, .5, 1, 2, 2.5, 5, 10].find(p => (b - a) / p <= 5) || 20, xM = Math.max(...xs) * 1.02;
  const raiz = xM > 15 ? Math.sqrt : v => v, x = v => izq + raiz(Math.max(0, v)) / raiz(xM) * (W - izq - der), y = v => arr + (b - v) / (b - a) * (H - arr);
  const g = svg("svg", {viewBox: `0 0 ${W} ${alto}`, height: alto, role: "img"});
  for (let k = Math.ceil(a / paso), v = k * paso || 0; v <= b; v = ++k * paso || 0) g.append(svg("line", {x1: izq, x2: W - der, y1: y(v), y2: y(v), class: "guia"}), svg("text", {x: izq - 8, y: y(v) + 4, "text-anchor": "end"}, num(v, paso < 1 ? 1 : 0, 2) + "%"));
  for (const v of (xM > 15 ? [1, 2, 5, 10, 20, 30] : [1, 2, 3, 4, 5, 6, 8, 10]).filter(v => v <= xM)) g.append(svg("text", {x: x(v), y: H + 18, "text-anchor": "middle"}, v));
  g.append(svg("text", {x: W - der, y: H + 36, "text-anchor": "end"}, etiquetaX));
  return {g, x, y, W, H};
}
function lienzo(titulo, leyenda, g, globo) {
  const s = crear("section", "grupo-bonos"), c = crear("div", "cab-grafico"), l = crear("div", "lienzo"); c.append(conTermino("h3", "", titulo, titulo.startsWith("Bonos en dólares") ? "bono-dolar" : titulo));
  if (leyenda.length > 1) { const d = crear("div", "leyenda"); for (const [t, col] of leyenda) { const e = crear("span"), m = crear("i"); m.style.background = col; e.append(m, termino(t)); d.append(e); } c.append(d); }
  l.append(g, globo); s.append(c, l); return s;
}
function mostrarGlobo(globo, g, W, px, py, lineas) {
  globo.replaceChildren(...lineas.map((t, i) => crear(i ? "div" : "strong", "", t))); globo.style.visibility = "visible";
  const k = g.getBoundingClientRect().width / W, an = globo.offsetWidth; globo.style.left = Math.max(0, Math.min(px * k + 12, W * k - an)) + "px"; globo.style.top = Math.max(0, py * k - globo.offsetHeight - 10) + "px";
}
function graficoCurvas(cs, titulo = "Curva de rendimientos") {
  cs = cs.slice(0, 3); const pts = cs.flatMap(c => c.puntos), {g, x, y, W, H} = ejes(pts.map(p => p[0]), pts.map(p => p[1]), 250, "años hasta el vencimiento"), globo = crear("div", "globo");
  g.setAttribute("aria-label", "Rendimiento según el plazo; las cifras están en la tabla de abajo");
  [...cs.entries()].reverse().forEach(([i, c]) => { // la primera queda arriba de las demás
    g.append(svg("path", {d: "M" + c.puntos.map(p => x(p[0]).toFixed(1) + "," + y(p[1]).toFixed(1)).join("L"), fill: "none", stroke: COLORES[i], "stroke-width": 2, "stroke-linejoin": "round"}));
    if (c.puntos.length < 16 && !(i && cs[0].pasado)) for (const p of c.puntos) g.append(svg("circle", {cx: x(p[0]), cy: y(p[1]), r: 4, fill: COLORES[i], stroke: "var(--fondo)", "stroke-width": 2}));
  });
  const cruz = svg("line", {y1: 8, y2: H, class: "cruz"}); g.append(cruz);
  g.onpointermove = e => {
    const r = g.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width, a = pts.reduce((m, p) => Math.abs(x(p[0]) - px) < Math.abs(x(m) - px) ? p[0] : m, pts[0][0]);
    const l = cs.map(c => [c, c.puntos.find(p => Math.abs(p[0] - a) < .006)]).filter(z => z[1]);
    cruz.setAttribute("x1", x(a)); cruz.setAttribute("x2", x(a)); cruz.style.visibility = "visible";
    mostrarGlobo(globo, g, W, x(a), y(l[0][1][1]), [plazo(a), ...l.map(([c, p]) => `${cs.length > 1 ? c.nombre + ": " : ""}${tasa(p[1])} ${cambioPb(p[1], p[2])}`)]);
  };
  g.onpointerleave = () => { globo.style.visibility = cruz.style.visibility = "hidden"; };
  return lienzo(titulo, cs.map((c, i) => [c.nombre, COLORES[i]]), g, globo);
}
function graficoAr(grupos) { // bonos en dólares: cada punto es un bono
  const series = [["Nación, ley extranjera", x => !x.sub && x.ley === "extranjera"], ["Nación y Banco Central, ley argentina", x => !x.sub && x.ley !== "extranjera"], ["Provincias y ciudades", x => x.sub]];
  const todos = grupos.filter(gr => !gr.empresa).flatMap(gr => gr.filas.filter(x => x.m === "USD" && x.rinde != null && x.dur > .2).map(x => ({...x, sub: gr.sub}))).filter(x => ver === "todos" || x.sub === (ver === "sub")); if (todos.length < 2) return null;
  const {g, x, y, W} = ejes(todos.map(b => b.dur), todos.map(b => b.rinde), 300, "duración, en años"), globo = crear("div", "globo"), usados = [];
  g.setAttribute("aria-label", "Rendimiento y duración de los bonos argentinos en dólares; las cifras están en las tablas de abajo");
  for (const b of [...todos].sort((p, q) => (q.s.startsWith("GD") || q.s.startsWith("AL")) - (p.s.startsWith("GD") || p.s.startsWith("AL")))) {
    const i = series.findIndex(s => s[1](b)), cx = x(b.dur), cy = y(b.rinde), grupo = svg("g", {});
    grupo.append(svg("circle", {cx, cy, r: 5, fill: COLORES[i], stroke: "var(--fondo)", "stroke-width": 2, opacity: b.quieto ? .5 : 1}));
    const an = b.s.length * 7.4, caja = lado => ({a: lado > 0 ? cx + 8 : cx - 8 - an, b: lado > 0 ? cx + 8 + an : cx - 8, y: cy}), libre = c => c.a > 46 && c.b < W && !usados.some(u => c.a < u.b && c.b > u.a && Math.abs(c.y - u.y) < 13) && !todos.some(o => o !== b && x(o.dur) > c.a - 5 && x(o.dur) < c.b + 5 && Math.abs(y(o.rinde) - cy) < 10);
    const lado = [1, -1].find(l => libre(caja(l))); if (lado) { usados.push(caja(lado)); grupo.append(svg("text", {x: cx + 8 * lado, y: cy + 4, "text-anchor": lado > 0 ? "start" : "end"}, b.s)); }
    grupo.append(svg("circle", {cx, cy, r: 13, fill: "transparent"}));
    grupo.onpointerenter = () => mostrarGlobo(globo, g, W, cx, cy, [`${b.n} (${b.s})`, `Rinde ${tasa(b.rinde)}, a ${dinero(b.p, b.m)}`, `Duración ${num(b.dur, 1, 1)} años`]); grupo.onpointerleave = () => { globo.style.visibility = "hidden"; };
    g.append(grupo);
  }
  return lienzo("Bonos en dólares: cuánto rinden y a qué plazo", series.map((s, i) => [s[0], COLORES[i], s[1]]).filter(s => todos.some(s[2])), g, globo);
}
let ancho = 0; addEventListener("resize", () => { clearTimeout(ancho); ancho = setTimeout(() => { if (!cont.hidden && dato) pintarPais(true); }, 200); });
// abre Bonos en un país, desde otra pantalla
verBonos.ir = p => { if (pais !== p) { pais = p; guardar("bonos-pais", p); dato = null; abiertos = null; if (armado) $("#pais-bonos").replaceChildren(crear("p", "cargando", "Buscando los bonos…")); } };
return verBonos;
})();
