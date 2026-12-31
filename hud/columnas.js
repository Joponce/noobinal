// Personalización de las columnas: qué país muestra cada una y qué empresas. Usa las ayudas de index.html.
let borrador = null, falla = "", cola = Promise.resolve();
// los índices se editan igual que una columna, con la clave "ix"
let indices = {mios: [], todos: [], mostrar: [], tope: 8};
const listaDe = r => r === "ix" ? indices.mios : regiones[r];
const ponerLista = (r, l) => { if (r === "ix") indices.mios = l; else regiones[r] = l; };
const disponibles = r => r === "ix" ? indices.todos : paises[r].empresas;
const originales = r => r === "ix" ? indices.mostrar.map(s => indices.todos.find(x => x[0] === s)) : paises[r].empresas;
const topeDe = r => r === "ix" ? indices.tope : tope;
const plano = t => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const coincide = q => ([s, n]) => plano(n).includes(plano(q)) || plano(s).startsWith(plano(q));

const ICONOS = {subir: "M2 8l4-4 4 4", bajar: "M2 4l4 4 4-4", quitar: "M2.5 2.5l7 7M9.5 2.5l-7 7"};
const nombreCorto = n => n.replace(/,?\s+(Inc\.?|Incorporated|Corporation|Corp\.?|Company|Co\.,? ?Ltd\.?|Limited|Ltd\.?|PLC|plc|AG|SE|N\.V\.|S\.p\.A\.|A\/S|AB \(publ\)|S\.A\.B?\.?( de C\.V\.)?|SA|Aktiengesellschaft)(?= \(CEDEAR\)|$)/, "").replace(/\s*&$/, "").trim() || n;

function recibirColumnas(d) {
  const firma = () => JSON.stringify(Object.entries(regiones).filter(([k]) => k !== editando)) + Object.keys(regiones) + (editando === "ix" ? "" : JSON.stringify(indices.mios));
  const antes = firma();
  paises = d.paises; tope = d.tope;
  NOMBRES = Object.fromEntries(Object.entries(paises).map(([k, p]) => [k, p.nombre]));
  regiones = Object.fromEntries(d.columnas.map(c => [c.pais, c.empresas]));
  indices = d.indices;
  cambiadas = new Set(d.columnas.filter(c => c.cambiada).map(c => c.pais)); if (indices.cambiada) cambiadas.add("ix");
  conocidas.clear();
  for (const [k, l] of [...Object.entries(regiones), ...Object.entries(paises).map(([k, p]) => [k, p.empresas])])
    for (const [s, n] of l) if (!conocidas.has(s)) conocidas.set(s, [n, k]);
  if (editando && editando !== "ix" && !(editando in regiones)) { editando = null; borrador = null; }
  if (antes === firma() && $("#regiones").firstChild) { pintarCierre(); return; } // no redibujar sin motivo ni pisar la edición
  redibujar();
}
function redibujar() {
  armarRegiones(); armarIndices(); Object.values(datos).forEach(pintarFila); pintarCabeceras(); ordenar();
}
function enviarCambio(cuerpo) { // de a uno, para que siempre quede guardado el último
  cola = cola.then(async () => {
    try {
      const r = await fetch("/api/columnas", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(cuerpo)});
      falla = r.ok ? "" : (await r.json().catch(() => ({}))).error || "No se pudo guardar";
    } catch { falla = "No se pudo guardar: Noobinal no responde"; }
    if (editando) pintarCierre(); else if (falla) alert(falla);
  });
  return cola;
}

// ---------- encabezado ----------
function elegirPais(r) {
  const s = crear("select", "pais"); s.setAttribute("aria-label", "País de esta columna"); s.title = "Cambiar el país de esta columna";
  for (const [k, n] of Object.entries(NOMBRES)) { const o = crear("option", "", n); o.value = k; o.selected = k === r; s.append(o); }
  s.onchange = () => {
    const c = Object.keys(regiones), i = c.indexOf(r), j = c.indexOf(s.value);
    if (j >= 0) c[j] = r; // ya estaba en otra columna: se intercambian
    c[i] = s.value; editando = null; borrador = null;
    enviarCambio({columnas: c}).then(() => { if (falla) s.value = r; });
  };
  const c = crear("span", "con-flecha"); c.append(s); return c;
}
function botonEditar(r) {
  const b = crear("button", "enlace", editando === r ? "" : "Editar");
  b.hidden = editando === r; b.setAttribute("aria-label", r === "ix" ? "Elegir los índices" : "Editar las empresas de " + NOMBRES[r]);
  b.onclick = () => { editando = r; borrador = listaDe(r).map(e => [...e]); falla = ""; redibujar(); $(".agregar input").focus(); };
  return b;
}

// ---------- edición ----------
function editor(r) {
  const e = crear("div", "editor");
  e.append(agregador(r), crear("ol"), crear("div", "falla"), crear("div", "cierre"));
  e.addEventListener("keydown", ev => { if (ev.key === "Escape") { ev.stopPropagation(); terminar(); } });
  pintarEditables(e); pintarCierre(e);
  return e;
}
function terminar() {
  const r = editando; ponerLista(r, borrador); editando = null; borrador = null; redibujar();
  $("#r-" + r + " .enlace")?.focus();
}
function guardarBorrador(foco) {
  enviarCambio(editando === "ix" ? {indices: borrador} : {pais: editando, empresas: borrador}); cambiadas.add(editando); ponerLista(editando, borrador);
  pintarEditables(); pintarCierre();
  if (foco) (document.querySelector(foco) || $(".agregar input")).focus();
}
function pintarCierre(e = $(".editor")) {
  if (!e) return;
  const r = editando, c = e.querySelector(".cierre"), listo = crear("button", "principal listo", "Listo"), cosas = [listo];
  listo.onclick = terminar;
  if (cambiadas.has(r)) {
    const v = crear("button", "enlace", "Volver a la lista original");
    v.onclick = () => { borrador = originales(r).map(x => [...x]); ponerLista(r, borrador); cambiadas.delete(r); enviarCambio(r === "ix" ? {indices: null} : {pais: r, empresas: null}); pintarEditables(); pintarCierre(); $(".listo").focus(); };
    cosas.push(v);
  }
  cosas.push(crear("span", "cuenta", `${borrador.length} de ${topeDe(r)}`)); c.replaceChildren(...cosas);
  e.querySelector(".falla").textContent = falla;
}
function pintarEditables(e = $(".editor")) {
  const ol = e.querySelector("ol"), alto = ol.scrollTop;
  ol.replaceChildren(...borrador.map(([s, n], i) => {
    const li = crear("li", "editable"), nom = crear("div", "nombre", n), bs = crear("div", "botones"); li.draggable = true; li.dataset.s = s;
    nom.append(crear("small", "", s.replace(/\.BA$/, ""))); nom.title = n;
    const boton = (que, texto, activo, hacer) => {
      const b = crear("button"); b.dataset.que = que; b.title = texto; b.setAttribute("aria-label", `${texto}: ${n}`); b.disabled = !activo; b.onclick = hacer;
      b.innerHTML = `<svg viewBox="0 0 12 12" aria-hidden="true"><path d="${ICONOS[que]}"/></svg>`; bs.append(b);
    };
    const mover = (a, que) => { const [x] = borrador.splice(i, 1); borrador.splice(a, 0, x); guardarBorrador(`.editable[data-s="${CSS.escape(s)}"] [data-que=${que}]:not(:disabled)`); };
    boton("subir", "Subir", i > 0, () => mover(i - 1, "subir"));
    boton("bajar", "Bajar", i < borrador.length - 1, () => mover(i + 1, "bajar"));
    boton("quitar", "Quitar", true, () => { borrador.splice(i, 1); guardarBorrador(`.editable:nth-child(${Math.min(i + 1, borrador.length)}) [data-que=quitar]`); });
    li.append(nom, bs);
    li.ondragstart = ev => { li.classList.add("moviendo"); ev.dataTransfer.effectAllowed = "move"; ev.dataTransfer.setData("text/plain", s); };
    li.ondragend = () => {
      li.classList.remove("moviendo");
      const nuevo = [...ol.children].map(x => borrador.find(b => b[0] === x.dataset.s));
      if (nuevo.some((x, k) => x !== borrador[k])) { borrador = nuevo; guardarBorrador(); }
    };
    return li;
  }));
  ol.ondragover = ev => {
    const m = ol.querySelector(".moviendo"); if (!m) return; ev.preventDefault();
    const sig = [...ol.children].find(x => x !== m && ev.clientY < x.getBoundingClientRect().top + x.offsetHeight / 2);
    if (sig !== m.nextElementSibling) ol.insertBefore(m, sig || null);
  };
  ol.ondrop = ev => ev.preventDefault();
  ol.scrollTop = alto;
}
function agregador(r) {
  const que = r === "ix" ? "un índice" : "una empresa", ya = () => new Set(borrador.map(e => e[0]));
  const c = combo({
    id: "para-agregar", texto: "Agregar " + que, etiqueta: r === "ix" ? "Agregar un índice" : "Agregar una empresa a " + NOMBRES[r], url: "/api/buscar?pais=" + r,
    cerca: q => { const no = ya(); return disponibles(r).filter(e => coincide(q)(e) && !no.has(e[0])).map(([s, n]) => ({s, nombre: n, bolsa: "", local: true})); },
    filtro: x => !ya().has(x.s),
    vacio: q => borrador.some(coincide(q)) ? "Ya está en la lista." : "No aparece. Probá con el nombre en inglés o el símbolo.",
    alElegir: x => {
      if (borrador.length >= topeDe(r)) { falla = `Entran hasta ${topeDe(r)}. Quitá alguno para agregar otro.`; pintarCierre(); return; }
      borrador.unshift([x.s, x.nombre]); guardarBorrador(); $(".editor ol").scrollTop = 0; c.querySelector("input").focus();
    }});
  return c;
}

// buscador con sugerencias: primero lo que ya conocemos, después lo que encuentra Yahoo
function combo({id, texto, etiqueta, url, cerca, filtro = () => true, vacio, alElegir}) {
  const c = crear("div", "agregar"), inp = crear("input"), ul = crear("ul", "sugerencias"); let turno = 0, espera, res = [], sel = 0;
  inp.type = "search"; inp.placeholder = texto; inp.autocomplete = "off"; ul.hidden = true; ul.id = id; ul.setAttribute("role", "listbox");
  for (const [k, v] of [["role", "combobox"], ["aria-expanded", "false"], ["aria-controls", id], ["aria-label", etiqueta]]) inp.setAttribute(k, v);
  const ver = si => { ul.hidden = !si; inp.setAttribute("aria-expanded", si); };
  const elegir = x => { inp.value = ""; res = []; turno++; clearTimeout(espera); ver(false); alElegir(x); };
  const pintar = aviso => {
    const items = []; let otro = false;
    res.forEach((x, k) => {
      if (!x.local && !otro) { otro = true; items.push(crear("li", "aparte", "Cotizan en otros mercados")); }
      const l = crear("li"); l.setAttribute("role", "option"); l.setAttribute("aria-selected", k === sel);
      l.append(crear("span", "", x.nombre), crear("span", "", [simboloDe(x.s), x.bolsa].filter(Boolean).join(", ")));
      l.onpointerdown = ev => { ev.preventDefault(); elegir(x); }; items.push(l);
    });
    if (!res.length) items.push(crear("li", "vacio", aviso));
    ul.replaceChildren(...items); ver(true);
  };
  inp.oninput = () => {
    clearTimeout(espera); const q = inp.value.trim(), mio = ++turno; sel = 0; if (!q) { res = []; ver(false); return; }
    const propias = cerca(q); res = propias; pintar("Buscando…");
    espera = setTimeout(async () => {
      let d; try { const x = await fetch(`${url}&q=${encodeURIComponent(q)}`); if (!x.ok) throw 0; d = await x.json(); } catch { d = null; }
      if (mio !== turno) return;
      if (!d) { pintar("El buscador no responde. Probá de nuevo."); return; }
      res = [...propias, ...d.filter(x => filtro(x) && !propias.some(k => k.s === x.s)).map(x => ({...x, nombre: conocidas.get(x.s)?.[0] || (x.entero ? x.nombre : nombreCorto(x.nombre))}))].sort((a, b) => b.local - a.local).slice(0, 9);
      pintar(vacio(q));
    }, 250);
  };
  inp.onkeydown = ev => {
    if (ev.key === "Escape" && !ul.hidden) { ev.stopPropagation(); ver(false); }
    if (ev.key === "Enter" && !ul.hidden && res[sel]) { ev.preventDefault(); elegir(res[sel]); }
    if ((ev.key === "ArrowDown" || ev.key === "ArrowUp") && res.length) { ev.preventDefault(); sel = (sel + (ev.key === "ArrowDown" ? 1 : -1) + res.length) % res.length; pintar(); }
  };
  inp.onblur = () => ver(false);
  c.append(inp, ul); return c;
}

// ---------- franja de índices ----------
const celdas = {};
function armarIndices() {
  const f = $("#indices"), ed = editando === "ix"; for (const s in celdas) delete celdas[s];
  const tira = crear("div", "tira");
  for (const [s, n] of indices.mios) {
    const a = crear(s === "^MERV" ? "div" : "a", "indice"); if (a.href !== undefined) a.href = "#" + encodeURIComponent(s);
    const cab = crear("div", "quien"), est = crear("small"), val = crear("div", "valor"), v = crear("span", "var");
    cab.append(crear("span", "", n), est); const p = crear("strong", "", "—"); val.append(p, v); a.append(cab, val);
    const caja = crear("div", "celda-indice"); caja.append(a, duda(GLOSARIO["ix:" + s] ? "ix:" + s : "indice", n)); tira.append(caja);
    celdas[s] = {a, est, p, v, n};
  }
  if (!indices.mios.length) tira.append(crear("p", "sin-empresas", "No elegiste ningún índice."));
  const b = botonEditar("ix"); b.textContent = ed ? "" : "Editar"; f.replaceChildren(tira, b);
  if (ed) { const p = crear("div", "region panel"); p.append(editor("ix")); f.append(p); }
}
function avisarMerval(f) { // BYMA no publicó el Merval de hoy: lo que se ve no es el valor oficial de este momento
  const viejo = $("#aviso-merval"), clave = f.viejo ? JSON.stringify(f.est || f.dia) : ""; if ((viejo?.dataset.clave || "") === clave) return;
  viejo?.remove(); if (!clave) return; const dia = d => d.slice(8) + "/" + d.slice(5, 7), p = crear("p", "aviso"); p.id = "aviso-merval"; p.dataset.clave = clave;
  p.append(crear("strong", "", "BYMA no responde con el Merval de hoy. "), ...(f.est ? ["El que ves es un ", termino("valor estimado", "merval-estimado"), ` por Noobinal con las acciones líderes, no el oficial. En las últimas ${f.est.ruedas} ruedas le erró ${num(f.est.falla)} puntos porcentuales en promedio. El último oficial es ${num(f.est.p, 0, 0)}, del cierre del ${dia(f.est.dia)}.`] : [`El que ves es el cierre del ${dia(f.dia)}.`]));
  $("#indices").append(p);
}
function pintarIndice(s) {
  const c = celdas[s], f = datos[s]; if (!c || !f || f.p == null) return;
  const pct = f.pct ?? 0, abierta = f.estado === "REGULAR", hace = Date.now() / 1000 - (f.t || 0), rueda = f.dia ? f.dia.slice(8) + "/" + f.dia.slice(5, 7) : "";
  c.a.className = "indice " + (pct > 0 ? "sube" : pct < 0 ? "baja" : "") + (abierta ? "" : " cerrada");
  { const v = (f.est ? "≈ " : "") + num(f.p, 0, f.p >= 10000 ? 0 : 2); if (c.p.textContent !== v) c.p.replaceChildren(...mover.viva("indice " + s, v)); } if (s === "^MERV") avisarMerval(f);
  c.v.replaceChildren(crear("b", "", pct > 0 ? "▲ " : pct < 0 ? "▼ " : ""), signo(pct));
  c.est.textContent = f.est ? "estimado" : f.viejo ? "cierre del " + rueda : hace > 6 * 86400 ? "sin actualizar" : !abierta || hace < 60 ? "" : enPausa(f) ? "en pausa" : hace > 7200 ? "esperando" : Math.round(hace / 60) + " min";
  c.a.title = `${c.n}: ${num(f.p)} puntos. ` + (enPausa(f) ? "En la pausa del mediodía. " : abierta ? "" : "Mercado cerrado. ") + (f.zona ? `Allá son las ${horaEn(f.zona)}. ` : "") + (f.est ? "Es un estimado de Noobinal: BYMA no responde con el valor oficial" : f.viejo ? `Es el cierre del ${rueda}: BYMA todavía no publicó uno más nuevo` : f.via === "byma" ? "Fuente: BYMA, con 20 minutos de atraso" : "Último dato: " + new Date(f.t * 1000).toLocaleString("es-AR", {timeZone: "America/Argentina/Buenos_Aires", hour12: false, dateStyle: "short", timeStyle: "short"}));
}
document.addEventListener("precio", e => pintarIndice(e.detail.s));
setInterval(() => Object.keys(celdas).forEach(pintarIndice), 10000);
