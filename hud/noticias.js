// Noticias: filtros a la izquierda, lo último a la derecha. Las etiquetas las pone el servidor (etiquetas.py).
const verNoticias = (() => {
const caja = $("#noticias");
const NIVEL = {alta: "Importancia alta", media: "Importancia intermedia", baja: "Importancia baja"}; // "Alta" y "Baja" sueltas se leerían como suba y caída
const TANDA = 50, CADA = 10000;
const notas = new Map();
let info = null, version = 0, arranque = "", abierta = false, reloj = null, cuantas = TANDA, error = "", nodos = null;
let enEspera = new Set(); // llegaron mientras se leía más abajo: se muestran al tocar el aviso
let recien = new Set();   // las que se pintan resaltadas una vez
const VACIO = {nivel: "todas", zona: "", pais: "", sector: "", castellano: false, mias: false};
let filtro = (() => { try { return {...VACIO, ...JSON.parse(leer("noticias", "{}"))}; } catch { return {...VACIO}; } })();

const deZona = (n, z) => z === "mundo" ? n.mundo : n.zonas.includes(z) || n.paises.some(p => info.paises[p][1] === z);
const pasa = {
  nivel: n => filtro.nivel === "todas" || n.nivel === "alta" || filtro.nivel === "media" && n.nivel === "media",
  zona: n => !filtro.zona || deZona(n, filtro.zona),
  pais: n => !filtro.pais || n.paises.includes(filtro.pais),
  sector: n => !filtro.sector || n.sectores.includes(filtro.sector),
  castellano: n => !filtro.castellano || n.idioma === "es",
  mias: n => !filtro.mias || n.mias.length > 0};
// las que cumplen todos los filtros menos los nombrados, para contar cuántas daría cada opción
const quedan = (...menos) => [...notas.values()].filter(n => Object.keys(pasa).every(k => menos.includes(k) || pasa[k](n)));

function elegir(cambios) {
  Object.assign(filtro, cambios);
  if (filtro.pais && filtro.zona && info.paises[filtro.pais][1] !== filtro.zona) filtro.pais = "";
  guardar("noticias", JSON.stringify(filtro)); cuantas = TANDA; soltar(); pintar();
  const arriba = caja.querySelector(".lista-noticias").getBoundingClientRect().top;
  if (arriba < 0) scrollTo(0, 0);
}
const soltar = () => { enEspera.forEach(id => recien.add(id)); enEspera.clear(); };

// ---------- armado ----------
function campo(texto, control, clave) { const l = crear("div", "campo-filtro"); control.select.setAttribute("aria-label", texto); l.append(conTermino("span", "", texto, clave), control); return l; } // no es <label>: el botón de la explicación le sacaría la lista
function lista(alCambiar) { const c = crear("span", "con-flecha"), s = crear("select", "pais"); s.onchange = () => alCambiar(s.value); c.append(s); c.select = s; return c; }
function armar() {
  const filtros = crear("aside", "filtros-noticias"), nivel = crear("div", "grupo"); filtros.setAttribute("aria-label", "Filtros");
  nivel.setAttribute("role", "group"); nivel.setAttribute("aria-label", "Importancia");
  for (const [v, t] of [["todas", "Todas"], ["media", "Intermedia y alta"], ["alta", "Alta"]]) { const b = crear("button", "", t); b.type = "button"; b.dataset.v = v; b.onclick = () => elegir({nivel: v}); nivel.append(b); }
  const zona = lista(v => elegir({zona: v})), pais = lista(v => elegir({pais: v})), sectores = crear("div", "lista-sectores"); sectores.setAttribute("role", "group"); sectores.setAttribute("aria-label", "Sector");
  const idioma = crear("label", "solo-castellano"), tilde = crear("input"); tilde.type = "checkbox"; tilde.onchange = () => elegir({castellano: tilde.checked}); idioma.append(tilde, "Solo en castellano");
  const cabNivel = crear("div", "campo-nivel"); cabNivel.append(conTermino("span", "", "Importancia", "importancia"), nivel);
  const sector = lista(v => elegir({sector: v})), campoSector = campo("Sector", sector, "sector-noticia"); campoSector.classList.add("sector-angosto");
  const zonas = crear("div", "zonas"); zonas.append(campo("Continente", zona, "zona-noticia"), campo("País", pais, "zona-noticia"), campoSector);
  const cabSector = crear("div", "sector-ancho"); cabSector.append(conTermino("span", "", "Sector", "sector-noticia"), sectores);
  const empresas = crear("div", "grupo"), cabEmpresas = crear("div", "campo-nivel"), elegirlas = watchList.enlace("elegirlas"); empresas.setAttribute("role", "group"); empresas.setAttribute("aria-label", "Empresas");
  for (const [v, t] of [[false, "Todas"], [true, "Watch list"]]) { const b = crear("button", "", t); b.type = "button"; b.dataset.v = v; b.onclick = () => { elegir({mias: v}); }; empresas.append(b); }
  cabEmpresas.append(conTermino("span", "", "Empresas", "watch-list"), empresas, elegirlas);
  filtros.append(cabEmpresas, cabNivel, zonas, idioma, cabSector);

  const cuerpo = crear("section", "cuerpo-noticias"), cab = crear("div", "cab-noticias"), titulo = crear("h2"), quitar = crear("button", "enlace", "Quitar filtros"), linea = crear("div", "estado-noticias"), estado = crear("span"); linea.append(estado, " ", duda("medios"));
  quitar.type = "button"; quitar.onclick = () => elegir({...VACIO});
  cab.append(titulo, quitar, linea);
  const aviso = crear("button", "principal aviso-nuevas"); aviso.type = "button"; aviso.hidden = true; aviso.onclick = () => { scrollTo(0, 0); soltar(); pintar(true); };
  const vivo = crear("span", "solo-lector"); vivo.setAttribute("aria-live", "polite");
  const feed = crear("div", "lista-noticias"), mas = crear("button", "enlace ver-mas", "Ver más noticias"); mas.type = "button"; mas.onclick = () => { cuantas += TANDA; pintar(); };
  const nota = crear("p", "nota-noticias", "La importancia, el sector y la zona se asignan automáticamente según las palabras del título y del resumen, así que pueden equivocarse. Al pasar el mouse por la importancia se ve el motivo. «Watch list» busca el nombre de cada una en el título.");
  cuerpo.append(cab, aviso, vivo, feed, mas, nota);
  caja.replaceChildren(filtros, cuerpo);
  nodos = {empresas, elegirlas, nivel, zona: zona.select, pais: pais.select, sector: sector.select, sectores, tilde, titulo, quitar, estado, aviso, vivo, feed, mas, nota};
}

// ---------- pintado ----------
const opcion = (v, t, sel) => { const o = crear("option", "", t); o.value = v; o.selected = v === sel; return o; };
const contar = (ns, f) => { const c = {}; for (const n of ns) for (const k of new Set(f(n))) c[k] = (c[k] || 0) + 1; return c; };
function pintarFiltros() {
  nodos.nivel.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === filtro.nivel));
  nodos.tilde.checked = filtro.castellano;
  nodos.empresas.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === String(filtro.mias)));
  nodos.empresas.lastChild.textContent = `Watch list (${watchList.cantidad ? quedan("mias").filter(n => n.mias.length).length : 0})`;
  if (document.activeElement !== nodos.zona) { // con la lista abierta no se la toca
    const z = contar(quedan("zona", "pais"), n => [...(n.mundo ? ["mundo"] : []), ...n.zonas, ...n.paises.map(p => info.paises[p][1])]);
    nodos.zona.replaceChildren(opcion("", "Todos", filtro.zona), opcion("mundo", `Alcance global (${z.mundo || 0})`, filtro.zona), ...Object.entries(info.continentes).map(([k, t]) => opcion(k, `${t} (${z[k] || 0})`, filtro.zona)));
  }
  if (document.activeElement !== nodos.pais) {
    const p = contar(quedan("zona", "pais"), n => n.paises), opciones = [opcion("", "Todos", filtro.pais)];
    for (const [c, nombre] of Object.entries(info.continentes)) {
      if (filtro.zona && filtro.zona !== "mundo" && filtro.zona !== c) continue;
      const g = crear("optgroup"); g.label = nombre;
      g.append(...Object.entries(info.paises).filter(([k, x]) => x[1] === c && (p[k] || k === filtro.pais)).sort((a, b) => a[1][0].localeCompare(b[1][0], "es")).map(([k, x]) => opcion(k, `${x[0]} (${p[k] || 0})`, filtro.pais)));
      if (g.children.length) opciones.push(g);
    }
    nodos.pais.replaceChildren(...opciones);
  }
  const base = quedan("sector"), s = contar(base, n => n.sectores), filas = [["", "Todos", base.length], ...Object.entries(info.sectores).map(([k, t]) => [k, t, s[k] || 0])];
  if (document.activeElement !== nodos.sector) nodos.sector.replaceChildren(...filas.map(([k, t, c]) => opcion(k, `${t} (${c})`, filtro.sector)));
  if (!nodos.sectores.children.length) nodos.sectores.append(...filas.map(([k, t]) => { const b = crear("button", "un-sector"); b.type = "button"; b.dataset.k = k; b.append(crear("span", "", t), crear("small")); b.onclick = () => elegir({sector: k}); return b; }));
  filas.forEach(([k,, c], i) => { const b = nodos.sectores.children[i]; b.lastChild.textContent = num(c, 0, 0); b.setAttribute("aria-pressed", k === filtro.sector); b.classList.toggle("sin-notas", !c); });
}
const MUNDO = "<svg viewBox='0 0 16 16' aria-hidden='true'><circle cx='8' cy='8' r='6.2'/><path d='M1.8 8h12.4M8 1.8c4.2 3.6 4.2 8.8 0 12.4M8 1.8c-4.2 3.6-4.2 8.8 0 12.4'/></svg>";
function etiqueta(clase, texto, ayuda, alTocar) {
  const b = crear("button", "etiqueta " + clase, texto); b.type = "button"; b.title = ayuda; b.onclick = alTocar; return b;
}
function cuandoFue(t) {
  const m = Math.floor((Date.now() / 1000 - t) / 60);
  return m < 1 ? "recién" : m < 60 ? `hace ${m} min` : new Date(t * 1000).toLocaleTimeString("es-AR", {hour: "2-digit", minute: "2-digit", hour12: false});
}
function enlaceNota(url, texto, clase) { const a = crear("a", clase, texto); a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer"; return a; }
function fila(n) {
  const li = crear("li", "noticia nivel-" + n.nivel + (recien.has(n.id) ? " recien" : "")), hora = crear("time", "", cuandoFue(n.t)), cuerpo = crear("div");
  li.dataset.id = n.id; hora.dateTime = new Date(n.t * 1000).toISOString(); hora.title = new Date(n.t * 1000).toLocaleString("es-AR", {dateStyle: "long", timeStyle: "short"}); hora.dataset.t = n.t;
  const h = crear("h4"), a = enlaceNota(n.url, n.titulo); if (n.idioma !== "es") a.lang = n.idioma; h.append(a);
  const medio = crear("p", "medio", n.medio + ({en: ", en inglés", pt: ", en portugués"}[n.idioma] || ""));
  if (n.otros.length) { medio.append(". También en "); n.otros.forEach((o, i) => medio.append(i ? (i === n.otros.length - 1 ? " y " : ", ") : "", enlaceNota(o.url, o.medio))); }
  const et = crear("div", "etiquetas");
  for (const [, e] of n.mias) { const b = etiqueta("mia", e, "Está en tu watch list. Ver solo las noticias de tu lista", () => elegir({mias: true})); b.insertAdjacentHTML("afterbegin", watchList.ESTRELLA); et.append(b); }
  et.append(etiqueta("nivel", NIVEL[n.nivel], (n.motivos.length ? "Motivo: " + n.motivos.join(", ") : "Sin señales de gran alcance"), () => elegir({nivel: n.nivel === "baja" ? "todas" : n.nivel})));
  if (n.mundo) { const g = etiqueta("zona", "Global", "Afecta a todo el mundo. Ver solo las de alcance global", () => elegir({zona: "mundo", pais: ""})); g.insertAdjacentHTML("afterbegin", MUNDO); et.append(g); }
  for (const z of n.zonas) et.append(etiqueta("zona", info.continentes[z], "Continente. Ver solo " + info.continentes[z], () => elegir({zona: z, pais: ""})));
  for (const p of n.paises) et.append(etiqueta("zona", info.paises[p][0], `País de ${info.continentes[info.paises[p][1]]}. Ver solo ${info.paises[p][0]}`, () => elegir({zona: "", pais: p})));
  for (const s of n.sectores) et.append(etiqueta("sector", info.sectores[s], "Sector. Ver solo " + info.sectores[s], () => elegir({sector: s})));
  cuerpo.append(h, medio, et); li.append(hora, cuerpo); return li;
}
const dia = t => new Date(t * 1000).toDateString();
function nombreDia(t) {
  const d = new Date(t * 1000), ayer = new Date(); ayer.setDate(ayer.getDate() - 1);
  const x = d.toDateString() === new Date().toDateString() ? "Hoy" : d.toDateString() === ayer.toDateString() ? "Ayer" : d.toLocaleDateString("es-AR", {weekday: "long", day: "numeric", month: "long"});
  return x[0].toUpperCase() + x.slice(1);
}
document.addEventListener("watch-list", () => { if (abierta) { if (nodos) pintar(); vuelta(); } });
function titulo() {
  const z = filtro.pais ? info.paises[filtro.pais][0] : filtro.zona === "mundo" ? "alcance global" : filtro.zona ? info.continentes[filtro.zona] : "";
  if (filtro.mias && !filtro.sector) return "Noticias de tu watch list" + (z ? (z === "alcance global" ? ", " : " en ") + z : "");
  return (filtro.sector ? info.sectores[filtro.sector] : z ? "Noticias" : "Últimas noticias") + (z ? (z === "alcance global" ? " de " : " en ") + z : "");
}
function pintar(llegan) {
  if (!nodos) armar();
  nodos.elegirlas.repintar();
  if (!info || !notas.size) {
    nodos.titulo.textContent = "Últimas noticias"; nodos.quitar.hidden = nodos.mas.hidden = nodos.nota.hidden = true; nodos.estado.textContent = "";
    nodos.feed.replaceChildren(crear("p", "cargando", error || "Buscando las últimas noticias. La primera vez tarda unos segundos…"));
    if (info) pintarFiltros(); return;
  }
  pintarFiltros(); pintarEstado();
  const todas = quedan().filter(n => !enEspera.has(n.id)).sort((a, b) => b.t - a.t);
  nodos.titulo.textContent = titulo();
  nodos.quitar.hidden = Object.keys(VACIO).every(k => filtro[k] === VACIO[k]); nodos.nota.hidden = false;
  nodos.mas.hidden = todas.length <= cuantas;
  const partes = []; let ol, previo;
  for (const n of todas.slice(0, cuantas)) {
    if (dia(n.t) !== previo) { previo = dia(n.t); ol = crear("ol"); partes.push(crear("h3", "", nombreDia(n.t)), ol); }
    ol.append(fila(n));
  }
  if (!partes.length && filtro.mias) partes.push(crear("p", "cargando", watchList.cantidad ? "Ningún titular de los últimos tres días nombra a las empresas de tu watch list con estos filtros." : "Tu watch list todavía no tiene empresas. Armala para ver solo las noticias que las nombran."));
  else if (!partes.length) partes.push(crear("p", "cargando", "Ninguna noticia de los últimos tres días cumple todos los filtros. Probá con una importancia más baja u otra zona."));
  const foco = nodos.feed.contains(document.activeElement) ? document.activeElement.href : null;
  const lis = () => nodos.feed.querySelectorAll(".noticia"), antes = llegan && recien.size ? mover.lugares(lis()) : null;
  nodos.feed.replaceChildren(...partes); mover.entrar(lis(), antes, new Set([...recien].map(String))); recien.clear();
  if (foco) [...nodos.feed.querySelectorAll("a")].find(a => a.href === foco)?.focus({preventScroll: true});
  pintarAviso();
}
function pintarAviso() {
  const k = quedan().filter(n => enEspera.has(n.id)).length, t = k === 1 ? "Ver 1 noticia nueva" : `Ver ${k} noticias nuevas`;
  nodos.aviso.hidden = !k; if (nodos.aviso.textContent !== t) { nodos.aviso.textContent = t; nodos.vivo.textContent = k ? t.replace("Ver ", "Hay ") : ""; }
}
function pintarEstado() {
  const e = info.estado, faltan = e.caidos.length; nodos.estado.classList.toggle("mal", !!error);
  nodos.estado.textContent = error || (e.hace == null ? "Consultando los medios…" : `${e.medios - faltan} de ${e.medios} medios consultados, el último hace ${e.hace < 60 ? e.hace + " s" : Math.round(e.hace / 60) + " min"}`);
  nodos.estado.title = faltan ? "Sin responder: " + e.caidos.join(", ") : "Cada medio se consulta cada 1 a 10 minutos, según lo que permite";
}

// ---------- datos ----------
async function traer() {
  let cambio = false;
  try {
    const r = await fetch(`/api/noticias?v=${version}&de=${arranque}`), d = await r.json(); if (!r.ok) throw new Error();
    const primera = !!d.sectores; // vino todo: es la primera vez o se reabrió Noobinal
    if (primera) { info = d; arranque = d.arranque; notas.clear(); enEspera.clear(); if (!info.paises[filtro.pais]) filtro.pais = ""; if (!info.sectores[filtro.sector]) filtro.sector = ""; }
    info.estado = d.estado; version = d.v; cambio = primera || d.notas.length > 0 || !!error; error = "";
    const leyendo = caja.getBoundingClientRect().top < -150;
    for (const n of d.notas) { if (!primera && !notas.has(n.id)) (leyendo ? enEspera : recien).add(n.id); notas.set(n.id, n); }
    const limite = Date.now() / 1000 - 72 * 3600;
    for (const [id, n] of notas) if (n.t < limite) { notas.delete(id); enEspera.delete(id); cambio = true; }
    if (abierta && cambio && leyendo && !primera && nodos) { pintarEstado(); pintarAviso(); return; } // no se mueve lo que se está leyendo
  } catch { cambio = cambio || !error; error = SIN_HUD + "."; }
  if (!abierta) return;
  if (cambio) pintar(true);
  else if (info) { pintarEstado(); nodos.feed.querySelectorAll("time").forEach(h => { h.textContent = cuandoFue(+h.dataset.t); }); }
}
async function vuelta() { clearTimeout(reloj); await traer(); clearTimeout(reloj); if (abierta) reloj = setTimeout(vuelta, notas.size ? CADA : 2000); }

return ver => {
  if (ver === abierta) return;
  abierta = ver; caja.hidden = !ver; clearTimeout(reloj);
  if (ver) { soltar(); pintar(); vuelta(); }
};
})();
