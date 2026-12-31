// El buscador de arriba: empresas, ETF y fondos, bonos y fondos argentinos (buscador.py). Usa las ayudas de index.html.
(() => {
const busca = $("#busca"), panel = $("#panel-busca"), hall = $("#hallazgos"), chips = $("#tipos-busca");
const TIPOS = [["", "Todo"], ["acciones", "Empresas"], ["etf", "ETF y fondos"], ["bonos", "Bonos"], ["fci", "Fondos argentinos"]], TITULO = {acciones: "Empresas", etf: "ETF y fondos de afuera", bonos: "Bonos", fci: "Fondos comunes argentinos"};
const EJEMPLOS = [["oro", "un ETF"], ["AL30", "un bono del Estado"], ["bono YPF", "bonos de una empresa"], ["Fima", "fondos de un banco"]];
let espera, orden = 0, grupos = [], tipo = "", sel = 0, opciones = [];

const cerrar = () => { panel.hidden = true; busca.setAttribute("aria-expanded", "false"); busca.removeAttribute("aria-activedescendant"); };
const mostrarPanel = () => { panel.hidden = false; busca.setAttribute("aria-expanded", "true"); };
function abrir(x) {
  if (x.escribe) { busca.value = x.escribe; buscar(); return; }
  if (x.filtra) { elegir(x.filtra); return; }
  busca.value = ""; tipo = ""; grupos = []; cerrar(); busca.blur(); if (x.pais) elegirPaisBonos(x.pais); else location.hash = x.ir.startsWith("#bono/") || x.ir.startsWith("#fci/") ? x.ir : "#" + encodeURIComponent(x.ir.slice(1));
}
function elegir(t) { tipo = t; busca.focus(); if (busca.value.trim()) buscar(); else { grupos = []; pintar(); } }
for (const [k, t] of TIPOS) { const b = crear("button", "", t); b.type = "button"; b.dataset.v = k; b.tabIndex = -1; b.onpointerdown = e => { e.preventDefault(); elegir(k); }; chips.append(b); }

function opcion(x, partes) {
  const l = crear("li"), k = opciones.push(x) - 1; l.id = "hallazgo-" + k; l.setAttribute("role", "option"); l.append(...partes); l.onpointerdown = e => { if (e.button) return; e.preventDefault(); abrir(x); }; return l;
}
function pintar(nota) {
  opciones = []; const l = []; chips.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === tipo));
  if (!busca.value.trim()) { l.push(crear("li", "aparte", "Buscá por nombre o símbolo. Por ejemplo:")); for (const [t, q] of EJEMPLOS) l.push(opcion({escribe: t}, [crear("span", "", t), crear("span", "", q)])); }
  for (const g of grupos) {
    l.push(crear("li", "aparte grupo-busca", TITULO[g.t]));
    for (const x of g.filas) l.push(opcion(x, [crear("span", "", x.nombre), crear("span", "", x.detalle)]));
    if (!tipo && g.total > g.filas.length) l.push(opcion({filtra: g.t}, [crear("span", "mas-busca", `Ver ${g.total > 40 ? "más" : "los " + g.total}`), crear("span")]));
    else if (tipo && g.total > g.filas.length) l.push(crear("li", "aparte", `Hay ${num(g.total, 0, 0)}. Escribí algo más para achicar la lista.`));
  }
  if (nota) l.push(crear("li", "aparte", nota)); sel = Math.min(sel, Math.max(0, opciones.length - 1)); hall.replaceChildren(...l); marcar(); mostrarPanel();
}
function marcar(ver) { hall.querySelectorAll("[role=option]").forEach((e, k) => { e.setAttribute("aria-selected", k === sel); if (k === sel) { busca.setAttribute("aria-activedescendant", e.id); if (ver) e.scrollIntoView({block: "nearest"}); } }); }
const cerca = q => tipo && tipo !== "acciones" ? [] : [...conocidas].filter(([s, [n]]) => plano(n).includes(plano(q)) || plano(s).startsWith(plano(q))).map(([s, [n, r]]) => ({nombre: n, detalle: s.replace(/\.BA$/, "") + ", " + paises[r].nombre, ir: "#" + s})).slice(0, tipo ? 12 : 4);

function buscar(otra) {
  clearTimeout(espera); const q = busca.value.trim(), mio = ++orden; sel = otra === true ? sel : 0; hall.parentElement.scrollTop = 0;
  if (!q) { grupos = []; pintar(); return; }
  const mias = cerca(q); if (otra !== true) { grupos = mias.length ? [{t: "acciones", filas: mias, total: mias.length}] : []; pintar("Buscando…"); }
  espera = setTimeout(async () => {
    let d; try { const r = await fetch(`/api/todo?q=${encodeURIComponent(q)}&tipo=${tipo}`); d = await r.json(); if (!r.ok) throw 0; } catch { if (mio === orden) pintar("El buscador no responde. Probá de nuevo."); return; }
    if (mio !== orden) return; let g = d.grupos;
    if (mias.length) { // las de las listas de Mercados, con el nombre de siempre, antes que las que encuentra Yahoo
      const a = g.find(x => x.t === "acciones"), ya = new Set(mias.map(x => x.ir)), otras = (a?.filas || []).filter(x => !ya.has(x.ir)), filas = [...mias, ...otras].slice(0, tipo ? 40 : 5);
      const nuevo = {t: "acciones", filas, total: Math.max(filas.length, (a?.total || 0) + mias.length - ((a?.filas.length || 0) - otras.length))};
      g = a ? g.map(x => x === a ? nuevo : x) : [nuevo, ...g]; if (plano(mias[0].nombre).startsWith(plano(q)) && !/^(bonos?|etfs?|fondos?|fci)\b/i.test(q) && !(g[0].filas[0].detalle || "").toLowerCase().startsWith(q.toLowerCase() + ",")) g = [nuevo, ...g.filter(x => x !== nuevo)];
    }
    grupos = g; pintar(d.falta && (!tipo || tipo === "fci") ? "Buscando también los fondos argentinos…" : d.falla ? "Yahoo no responde: faltan empresas y fondos de afuera." : g.length ? "" : tipo ? "No hay nada así en esta lista. Probá en «Todo»." : "No encontramos nada. Probá con otra palabra, con el nombre en inglés o con el símbolo.");
    if (d.falta) espera = setTimeout(() => { if (mio === orden && !panel.hidden) buscar(true); }, 2000);
  }, otra === true ? 0 : 250);
}
busca.addEventListener("input", () => buscar());
busca.addEventListener("focus", () => { if (panel.hidden) { if (busca.value.trim()) buscar(); else pintar(); } });
busca.addEventListener("keydown", e => {
  if (e.key === "Escape") { e.stopPropagation(); cerrar(); busca.blur(); }
  if ((e.key === "ArrowDown" || e.key === "ArrowUp") && opciones.length) { e.preventDefault(); sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + opciones.length) % opciones.length; marcar(true); }
});
const rotulo = () => { busca.placeholder = busca.clientWidth < 250 ? "Buscar" : "Empresas, ETF, fondos o bonos"; }; rotulo(); addEventListener("resize", rotulo); // en pantallas medianas el texto largo no entra
addEventListener("hashchange", cerrar);
busca.addEventListener("blur", () => { tipo = ""; cerrar(); });
panel.addEventListener("pointerdown", e => e.preventDefault()); // tocar un título o la barra no cierra la lista
$("#buscador").addEventListener("submit", e => { e.preventDefault(); if (busca.value.trim() && opciones[sel]) abrir(opciones[sel]); });
})();
