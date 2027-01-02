// El buscador de arriba: empresas, ETF y fondos, bonos y commodities (buscador.py). Cada sección, sin escribir nada, muestra todo lo que tiene. Usa las ayudas de index.html.
(() => {
const busca = $("#busca"), panel = $("#panel-busca"), hall = $("#hallazgos"), chips = $("#tipos-busca"), trozos = $("#partes-busca");
const TIPOS = [["", "Todo"], ["acciones", "Empresas"], ["etf", "ETF y fondos"], ["bonos", "Bonos"], ["commodities", "Commodities"]], TITULO = {acciones: "Empresas", etf: "ETF y fondos de afuera", bonos: "Bonos", fci: "Fondos comunes argentinos", commodities: "Commodities"};
const EJEMPLOS = [["oro", "un commodity"], ["AL30", "un bono del Estado"], ["bono YPF", "bonos de una empresa"], ["Fima", "fondos de un banco"]];
let espera, orden = 0, grupos = [], tipo = "", sel = 0, opciones = [];
const listas = {}; let entera = null, parte = "", cola = []; // la sección completa que se está mirando y lo que falta dibujar

const cerrar = () => { panel.hidden = true; busca.setAttribute("aria-expanded", "false"); busca.removeAttribute("aria-activedescendant"); };
const mostrarPanel = () => { panel.hidden = false; busca.setAttribute("aria-expanded", "true"); };
function abrir(x) {
  if (x.escribe) { busca.value = x.escribe; buscar(); return; }
  if (x.filtra) { elegir(x.filtra === "fci" ? "etf" : x.filtra); return; }
  busca.value = ""; tipo = ""; grupos = []; cerrar(); busca.blur(); if (x.pais) elegirPaisBonos(x.pais); else if (x.futuro) elegirFuturo(x.futuro, x.nombre); else location.hash = x.ir.startsWith("#bono/") || x.ir.startsWith("#fci/") ? x.ir : "#" + encodeURIComponent(x.ir.slice(1));
}
function elegir(t) { tipo = t; parte = ""; sel = 0; busca.focus(); buscar(); }

// ---------- una sección entera, sin escribir ----------
async function verTodo(mio, otra) {
  const g = listas[tipo], t = tipo; grupos = []; entera = g?.grupos || null; pintar(g ? "" : "Buscando…");
  if (g && Date.now() - g.t < 6e5) return; let d;
  try { const r = await fetch("/api/todo?q=&tipo=" + t); d = await r.json(); if (!r.ok) throw 0; } catch { if (mio === orden && !g) pintar("El buscador no responde. Probá de nuevo."); return; }
  if (!d.falta) listas[t] = {t: Date.now(), grupos: d.grupos}; if (mio !== orden || g) return;
  if (!otra || !d.falta) { entera = d.grupos; pintar(d.falta ? "Buscando lo que falta…" : ""); }
  if (d.falta) espera = setTimeout(() => { if (mio === orden && !panel.hidden) verTodo(mio, true); }, 2000);
}
function partes() {
  const ps = entera ? [...new Set(entera.map(g => g.parte))] : []; trozos.hidden = ps.length < 2; if (trozos.hidden) { trozos.replaceChildren(); return; }
  trozos.replaceChildren(...["", ...ps].map(k => { const b = crear("button", "", k || "Todos"); b.type = "button"; b.tabIndex = -1; b.setAttribute("aria-pressed", k === parte); b.onpointerdown = e => e.preventDefault(); b.onclick = () => { parte = k; sel = 0; pintar(); hall.scrollTop = 0; }; return b; }));
}
function sumar(cuantas) { // las listas largas se dibujan de a poco, a medida que se baja
  const l = []; let n = 0; while (cola.length && n < cuantas) { const x = cola.shift(); if (x.titulo) l.push(crear("li", "aparte grupo-busca fijo", x.titulo)); else { l.push(opcion(x, [crear("span", "", x.nombre), crear("span", "", x.detalle)])); n++; } }
  hall.append(...l); return n;
}
hall.addEventListener("scroll", () => { if (cola.length && hall.scrollTop + hall.clientHeight > hall.scrollHeight - 300) { sumar(60); marcar(); } }, {passive: true});
for (const [k, t] of TIPOS) { const b = crear("button", "", t); b.type = "button"; b.dataset.v = k; b.tabIndex = -1; b.onpointerdown = e => e.preventDefault(); b.onclick = () => elegir(k); chips.append(b); }

function opcion(x, partes) {
  const l = crear("li"), k = opciones.push(x) - 1; l.id = "hallazgo-" + k; l.setAttribute("role", "option"); l.append(...partes); l.onclick = () => abrir(x); return l; // con el clic y no al apoyar: en el celular hay que poder bajar la lista con el dedo
}
function pintar(nota) {
  opciones = []; const l = []; chips.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === tipo));
  if (busca.value.trim() || !tipo) entera = null; partes(); cola = [];
  if (entera) for (const g of entera) if (!parte || g.parte === parte) cola.push({titulo: `${g.titulo} (${num(g.filas.length, 0, 0)})`}, ...g.filas);
  if (!busca.value.trim() && !tipo) { l.push(crear("li", "aparte", "Tocá una sección para ver todo lo que hay, o escribí. Por ejemplo:")); for (const [t, q] of EJEMPLOS) l.push(opcion({escribe: t}, [crear("span", "", t), crear("span", "", q)])); }
  for (const g of grupos) {
    l.push(crear("li", "aparte grupo-busca", TITULO[g.t]));
    for (const x of g.filas) l.push(opcion(x, [crear("span", "", x.nombre), crear("span", "", x.detalle)]));
    if (!tipo && g.total > g.filas.length) l.push(opcion({filtra: g.t}, [crear("span", "mas-busca", `Ver ${g.total > 40 ? "más" : "los " + g.total}`), crear("span")]));
    else if (tipo && g.total > g.filas.length) l.push(crear("li", "aparte", `Hay ${num(g.total, 0, 0)}. Escribí algo más para achicar la lista.`));
  }
  if (nota) l.push(crear("li", "aparte", nota)); sel = Math.min(sel, Math.max(0, opciones.length - 1)); hall.replaceChildren(...(entera ? [] : l)); if (entera) { sumar(60); if (nota) hall.prepend(...l); } marcar(); mostrarPanel();
}
function marcar(ver) { hall.querySelectorAll("[role=option]").forEach((e, k) => { e.setAttribute("aria-selected", k === sel); if (k === sel) { busca.setAttribute("aria-activedescendant", e.id); if (ver) e.scrollIntoView({block: "nearest"}); } }); }
const cerca = q => tipo && tipo !== "acciones" ? [] : [...conocidas].filter(([s, [n]]) => plano(n).includes(plano(q)) || plano(s).startsWith(plano(q))).map(([s, [n, r]]) => ({nombre: n, detalle: s.replace(/\.BA$/, "") + ", " + paises[r].nombre, ir: "#" + s})).slice(0, tipo ? 12 : 4);

function buscar(otra) {
  clearTimeout(espera); const q = busca.value.trim(), mio = ++orden; sel = otra === true ? sel : 0; hall.scrollTop = 0;
  if (!q) { if (tipo) verTodo(mio); else { grupos = []; pintar(); } return; }
  const mias = cerca(q); if (otra !== true) { grupos = mias.length ? [{t: "acciones", filas: mias, total: mias.length}] : []; pintar("Buscando…"); }
  espera = setTimeout(async () => {
    let d; try { const r = await fetch(`/api/todo?q=${encodeURIComponent(q)}&tipo=${tipo}`); d = await r.json(); if (!r.ok) throw 0; } catch { if (mio === orden) pintar("El buscador no responde. Probá de nuevo."); return; }
    if (mio !== orden) return; let g = d.grupos;
    if (mias.length) { // las de las listas de Mercados, con el nombre de siempre, antes que las que encuentra Yahoo
      const a = g.find(x => x.t === "acciones"), ya = new Set(mias.map(x => x.ir)), otras = (a?.filas || []).filter(x => !ya.has(x.ir)), filas = [...mias, ...otras].slice(0, tipo ? 40 : 5);
      const nuevo = {t: "acciones", filas, total: Math.max(filas.length, (a?.total || 0) + mias.length - ((a?.filas.length || 0) - otras.length))};
      g = a ? g.map(x => x === a ? nuevo : x) : [nuevo, ...g]; if (plano(mias[0].nombre).startsWith(plano(q)) && !/^(bonos?|etfs?|fondos?|fci)\b/i.test(q) && !(g[0].filas[0].detalle || "").toLowerCase().startsWith(q.toLowerCase() + ",")) g = [nuevo, ...g.filter(x => x !== nuevo)];
    }
    grupos = g; pintar(d.falta && (!tipo || tipo === "etf") ? "Buscando también los fondos argentinos…" : d.falla ? "Yahoo no responde: faltan empresas y fondos de afuera." : g.length ? "" : tipo ? "No hay nada así en esta lista. Probá en «Todo»." : "No encontramos nada. Probá con otra palabra, con el nombre en inglés o con el símbolo.");
    if (d.falta) espera = setTimeout(() => { if (mio === orden && !panel.hidden) buscar(true); }, 2000);
  }, otra === true ? 0 : 250);
}
busca.addEventListener("input", () => buscar());
busca.addEventListener("focus", () => { if (panel.hidden) { if (busca.value.trim()) buscar(); else pintar(); } });
busca.addEventListener("keydown", e => {
  if (e.key === "Escape") { e.stopPropagation(); cerrar(); busca.blur(); }
  if ((e.key === "ArrowDown" || e.key === "ArrowUp") && opciones.length) { e.preventDefault(); if (e.key === "ArrowDown" && sel > opciones.length - 3) sumar(60); sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + opciones.length) % opciones.length; marcar(true); }
});
const rotulo = () => { busca.placeholder = busca.clientWidth < 250 ? "Buscar" : busca.clientWidth < 330 ? "Empresas, fondos o bonos" : "Empresas, fondos, bonos o commodities"; }; rotulo(); addEventListener("resize", rotulo); // en pantallas medianas el texto largo no entra
addEventListener("hashchange", cerrar);
busca.addEventListener("blur", () => { tipo = parte = ""; cerrar(); });
panel.addEventListener("pointerdown", e => e.preventDefault()); // tocar un título o la barra no cierra la lista
$("#buscador").addEventListener("submit", e => { e.preventDefault(); if ((busca.value.trim() || tipo) && opciones[sel]) abrir(opciones[sel]); });
})();
