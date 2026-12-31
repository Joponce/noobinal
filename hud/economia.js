// Economía por país (economia.py): inflación, crecimiento, desempleo y deuda, con historia y proyección del FMI. A la izquierda los países, a la derecha el elegido.
// partesEconomia arma las solapas que comparten esta sección y Bonos (bonos.js).
const partesEconomia = cual => {
  const n = crear("nav", "partes"); n.setAttribute("aria-label", "Partes de Economía y bonos");
  for (const [h, t] of [["#economia", "Economía por país"], ["#bonos", "Bonos"], ["#monedas", "Monedas"]]) { const a = crear("a", "", t); a.href = h; if (h === cual) a.setAttribute("aria-current", "page"); n.append(a); }
  return n;
};
const verEconomia = (() => {
const cont = $("#economia"), MESES = {day: "numeric", month: "long", year: "numeric"};
const QUE = {inflacion: ["Inflación", "inflacion-pais"], crecimiento: ["Crecimiento", "crecimiento-pais"], desempleo: ["Desempleo", "desempleo"], deuda: ["Deuda pública", "deuda-pais"]};
const pc = (n, d = 1) => n == null ? "—" : num(n, d, d).replace(/^-(?=0,?0*$)/, "").replace("-", "−") + "%", fuerte = t => crear("strong", "", t), parrafo = (t, c = "") => crear("p", c, t);
const deDia = (f, op = MESES) => new Date(f + "T12:00:00Z").toLocaleDateString("es-AR", {timeZone: "UTC", ...op}), deMes = m => deDia(m.slice(0, 7) + "-15", {month: "long", year: "numeric"});
let lista = null, dato = null, pais = leer("economia-pais", "ar"), por = leer("economia-por", "inflacion"), orden = leer("economia-orden", "region"), busca = "", serieAr = leer("economia-ar", "mes"), turno = 0, reloj = 0, armado = false;

async function pedir(url) {
  let r, d; try { r = await fetch(url); d = await r.json(); } catch { throw new Error(SIN_HUD); }
  if (!r.ok) throw new Error(r.status === 404 ? d.error : "El Fondo Monetario no responde en este momento"); return d;
}
function ver(si) {
  clearTimeout(reloj); cont.hidden = !si; if (!si) { turno++; return; }
  if (!armado) armar(); traerLista(); traerPais();
}
async function traerLista() {
  try { lista = await pedir("/api/economia"); } catch (e) { if (!lista) $("#paises-eco").replaceChildren(crear("li", "nada", e.message + ".")); return; }
  if (!cont.hidden) pintarLista();
}
async function traerPais() {
  clearTimeout(reloj); const mio = ++turno, p = pais;
  try { const d = await pedir("/api/economia?p=" + p); if (mio !== turno) return; dato = d; pintarPais(); }
  catch (e) {
    if (mio !== turno) return; if (dato?.id === p) return; // queda lo anterior
    dato = null; $("#pais-eco").replaceChildren(parrafo(e.message + ". Vuelvo a probar en unos segundos.", "cargando")); reloj = setTimeout(() => { traerLista(); traerPais(); }, 15000);
  }
}

// ---------- lista de países ----------
function armar() {
  armado = true;
  const izq = crear("section", "mundo"), cab = crear("div", "cab-mundo"), g = crear("div", "grupo"), inp = crear("input"), ord = crear("select", "pais"), ul = crear("ul"), der = crear("section");
  izq.setAttribute("aria-label", "Países"); g.setAttribute("role", "group"); g.setAttribute("aria-label", "Qué mirar en la lista");
  for (const k of ["inflacion", "crecimiento", "desempleo"]) {
    const b = crear("button", "", QUE[k][0]); b.setAttribute("aria-pressed", k === por);
    b.onclick = () => { por = k; guardar("economia-por", k); g.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); pintarLista(); }; g.append(b);
  }
  inp.type = "search"; inp.placeholder = "Filtrar países"; inp.setAttribute("aria-label", "Filtrar países"); inp.oninput = () => { busca = inp.value.trim(); pintarLista(); };
  const ordc = crear("span", "con-flecha"); ordc.append(ord); ord.setAttribute("aria-label", "Orden de los países");
  for (const [k, t] of [["region", "Por región"], ["mayor", "De más a menos"], ["menor", "De menos a más"]]) { const o = crear("option", "", t); o.value = k; o.selected = k === orden; ord.append(o); }
  ord.onchange = () => { orden = ord.value; guardar("economia-orden", orden); pintarLista(); };
  ul.id = "paises-eco"; ul.append(crear("li", "nada", "Buscando los datos de cada país…"));
  const fila = crear("div", "filtros"), nota = crear("p", "chico"); nota.id = "nota-eco"; fila.append(inp, ordc); cab.append(g, fila, nota); izq.append(cab, ul);
  der.id = "pais-eco"; der.setAttribute("aria-label", "Economía del país elegido"); der.append(parrafo("Buscando los datos…", "cargando"));
  cont.replaceChildren(partesEconomia("#economia"), izq, der);
}
function pintarLista() {
  if (!lista) return;
  const ul = $("#paises-eco"), alto = ul.scrollTop, foco = ul.contains(document.activeElement), items = []; let region = "";
  let ps = lista.paises.filter(p => !busca || plano(p.n).includes(plano(busca)));
  if (orden !== "region") ps = ps.filter(p => p[por] != null).sort((a, b) => orden === "mayor" ? b[por] - a[por] : a[por] - b[por]);
  for (const p of ps) {
    if (orden === "region" && p.region !== region) { region = p.region; items.push(crear("li", "region-bonos", region)); }
    const li = crear("li"), b = crear("button", "un-pais"); if (p.id === pais) b.setAttribute("aria-current", "true"); b.append(crear("span", "q", p.n), crear("span", "r", pc(p[por])));
    b.onclick = () => {
      if (pais !== p.id) { pais = p.id; guardar("economia-pais", pais); dato = null; $("#pais-eco").replaceChildren(parrafo("Buscando los datos de " + p.n + "…", "cargando")); const y = $("#pais-eco").getBoundingClientRect().top; if (innerWidth <= 900) scrollBy(0, y - 12); else scrollTo(0, 0); }
      pintarLista(); traerPais();
    };
    li.append(b); items.push(li);
  }
  if (!ps.length) items.push(crear("li", "nada", "Ningún país coincide."));
  $("#nota-eco").replaceChildren(`Todo el ${lista.anio}, `, termino("estimado por el FMI", "proyeccion-fmi"), ".");
  ul.replaceChildren(...items); ul.scrollTop = alto; if (foco) ul.querySelector("[aria-current]")?.focus({preventScroll: true});
}

// ---------- el país elegido ----------
function pintarPais() {
  const d = dato, x = d.datos, a = String(d.anio), cab = crear("div", "cab-pais"), h = crear("span", "hora-local", horaEn(d.zona)), refs = crear("div", "refs"), partes = [cab]; h.title = "Hora local";
  const ref = (v, texto, clave) => { const r = crear("div", "ref"), s = crear("span", "", texto + " "); s.append(duda(clave)); r.append(fuerte(v), s); refs.append(r); };
  const {inflacion: im, desempleo: dm} = d.mes;
  if (im) ref(pc(im.v), `inflación en los 12 meses hasta ${deMes(im.mes)}`, "inflacion-pais"); else if (x.inflacion?.[a] != null) ref(pc(x.inflacion[a]), `inflación de ${a}, estimada`, "inflacion-pais");
  if (dm) ref(pc(dm.v), `desempleo en ${deMes(dm.mes)}`, "desempleo"); else if (x.desempleo?.[a] != null) ref(pc(x.desempleo[a]), `desempleo de ${a}, estimado`, "desempleo");
  if (x.crecimiento?.[a] != null) ref(pc(x.crecimiento[a]), x.crecimiento[a] < 0 ? `crecimiento de ${a}, estimado: se achica` : `crecimiento de ${a}, estimado`, "crecimiento-pais");
  if (x.persona?.[a]) ref("US$ " + num(x.persona[a], 0, 0), `producidos por persona en ${a}, estimado`, "pbi-persona");
  cab.append(crear("h2", "", d.n), h, refs);
  if (d.argentina) partes.push(argentina(d.argentina));
  const g = crear("div", "graficos-eco"), dibujar = [];
  for (const k in QUE) if (x[k] && Object.keys(x[k]).length > 2) { const [s, f] = grafico(k, x[k], d.anio); g.append(s); dibujar.push(f); }
  partes.push(g, tabla(x, d.anio));
  const mensuales = [...new Set([im?.fuente, dm?.fuente].filter(Boolean))].join(" y ");
  partes.push(parrafo(`Fuente: Fondo Monetario Internacional, World Economic Outlook Database, publicada el ${deDia(d.publicado)}. ` + (mensuales ? `El último dato mensual, ${mensuales}. ` : "") + (d.argentina ? "Los datos diarios de la Argentina, BCRA; el riesgo país, argentinadatos. " : "") + "Las estimaciones pueden fallar: muestran lo que el FMI espera, no lo que va a pasar.", "aviso"));
  $("#pais-eco").replaceChildren(...partes); redibujar = () => { dibujar.forEach(f => f()); if (d.argentina) dibujarAr(); }; redibujar();
}
let redibujar = () => {};
const FRASE = {
  inflacion: v => v < 0 ? ["los precios bajaron ", pc(-v)] : ["los precios subieron ", pc(v)],
  crecimiento: v => Math.abs(v) < .05 ? ["la economía quedó ", "igual"] : v < 0 ? ["la economía se achicó ", pc(-v)] : ["la economía creció ", pc(v)],
  desempleo: v => ["buscaba trabajo sin encontrarlo el ", pc(v)],
  deuda: v => ["el Estado debía el equivalente al ", pc(v, 0), " de lo que el país produce en un año"]};
function grafico(k, serie, anio) {
  const s = crear("section", "un-grafico"), p = parrafo(""), l = crear("div", "lienzo"), dec = k === "deuda" ? 0 : 1, antes = serie[anio - 1], [ahora, despues] = [serie[anio], serie[anio + 1]];
  if (antes != null) { const [t, v, fin = ""] = FRASE[k](antes); p.append(`En ${anio - 1} ${t}`, fuerte(v), fin + ". "); }
  if (ahora != null) p.append(`El FMI calcula ${pc(ahora, dec)} para ${anio}` + (despues != null ? ` y ${pc(despues, dec)} para ${anio + 1}.` : "."));
  const anios = Object.keys(serie).map(Number), filas = []; for (let a = Math.min(...anios); a <= Math.max(...anios); a++) filas.push([a, a < anio ? serie[a] ?? null : null, a >= anio - 1 ? serie[a] ?? null : null]);
  const huecos = filas.filter(([a, v]) => a < anio && v == null).map(f => f[0]);
  s.append(conTermino("h3", "", ...QUE[k]), p, l); if (huecos.length) s.append(parrafo(`Sin datos de ${huecos.length > 1 ? huecos[0] + (huecos.length > 2 ? " a " : " y ") + huecos.at(-1) : huecos[0]}: el FMI no los publica, y la línea los saltea.`, "chico"));
  return [s, () => graficoLineas(l, {filas, series: [["Dato", 1, "var(--serie1)"], ["Estimado por el FMI", 2, "var(--medio)", "proyeccion-fmi", true]], fecha: a => String(a), corta: a => String(a), numero: (v, n) => num(v, Math.min(n, 1), Math.min(n, 1)) + "%", lineas: [0], alto: 180, descripcion: `${QUE[k][0]} de ${dato.n}, de ${filas[0][0]} a ${filas.at(-1)[0]}`})];
}
function tabla(x, anio) {
  const s = crear("section", "anios-eco"), t = crear("table"), h = crear("tr"), cab = crear("thead"), cuerpo = crear("tbody"), caja = crear("div", "tabla"), anios = [-3, -2, -1, 0, 1, 2, 3].map(n => anio + n);
  h.append(crear("td", "")); for (const a of anios) { const th = crear("th", a >= anio ? "estimado" : "", String(a)); th.scope = "col"; if (a === anio) th.append(crear("small", "", "estimado")); h.append(th); } cab.append(h);
  const fila = (n, clave, serie, f) => { if (!serie) return; const tr = crear("tr"), th = conTermino("th", "", n, clave); th.scope = "row"; tr.append(th, ...anios.map(a => crear("td", a >= anio ? "estimado" : "", serie[a] == null ? "—" : f(serie[a])))); cuerpo.append(tr); };
  for (const k in QUE) fila(...QUE[k], x[k], v => pc(v, k === "deuda" ? 0 : 1));
  fila("PBI por persona", "pbi-persona", x.persona, v => "US$ " + num(v, 0, 0)); fila("PBI", "pbi-total", x.pbi, v => v >= 1e12 ? `US$ ${num(v / 1e12, 1, 1)} billones` : `US$ ${num(v / 1e6, 0, 0)} M`);
  t.append(cab, cuerpo); caja.append(t); s.append(crear("h3", "", "Año por año"), caja); return s;
}

// ---------- la Argentina, con datos de cada día o de cada mes ----------
const AR = {
  mes: ["Inflación del mes", "inflacion-pais", v => pc(v), x => [["En ", deMes(x.at(-1)[0]), " los precios subieron "], pc(x.at(-1)[1]), `. Un año antes, en el mismo mes, ${pc(hace(x))}.`]],
  esperada: ["Inflación esperada", "inflacion-esperada", v => pc(v), x => [["Los economistas que consulta el Banco Central esperan, para los próximos doce meses, "], pc(x.at(-1)[1]), `. Hace un año esperaban ${pc(hace(x))}.`]],
  reservas: ["Reservas", "reservas", v => "US$ " + num(v, 0, 0) + " M", x => [["El Banco Central tiene "], `US$ ${num(x.at(-1)[1], 0, 0)} millones`, ` al ${deDia(x.at(-1)[0])}. Hace un año tenía US$ ${num(hace(x), 0, 0)} millones.`]],
  plazo: ["Plazo fijo", "plazo-fijo", v => pc(v), x => [["Un plazo fijo a 30 días paga en promedio "], pc(x.at(-1)[1]) + " anual", `, que son ${pc(x.at(-1)[1] * 30 / 365)} por mes.` + (dato.argentina.mes ? ` La inflación de ${deMes(dato.argentina.mes.at(-1)[0])} fue ${pc(dato.argentina.mes.at(-1)[1])}.` : "")]],
  riesgo: ["Riesgo país", "riesgo-pais", v => num(v, 0, 0), x => [["Está en "], num(x.at(-1)[1], 0, 0) + " puntos", ` al ${deDia(x.at(-1)[0])}: la Argentina paga ${num(x.at(-1)[1] / 100, 1, 1)} puntos de tasa más que Estados Unidos. Hace un año estaba en ${num(hace(x), 0, 0)}.`]]};
const hace = x => { const f = new Date(x.at(-1)[0] + "T12:00:00Z"); f.setUTCFullYear(f.getUTCFullYear() - 1); const t = f.toISOString().slice(0, 10); return x.filter(q => q[0].slice(0, 7) <= t.slice(0, 7) && (q[0] <= t || q[0].slice(0, 7) === t.slice(0, 7))).at(-1)?.[1]; };
function argentina(x) {
  const s = crear("section", "ar-eco"), g = crear("div", "grupo"), cab = crear("div", "barraop"); g.setAttribute("role", "group"); g.setAttribute("aria-label", "Dato de la Argentina");
  if (!x[serieAr]) serieAr = Object.keys(AR).find(k => x[k]);
  for (const k in AR) if (x[k]?.length) { const b = crear("button", "", AR[k][0]); b.setAttribute("aria-pressed", k === serieAr); b.onclick = () => { serieAr = k; guardar("economia-ar", k); g.querySelectorAll("button").forEach(z => z.setAttribute("aria-pressed", z === b)); dibujarAr(); }; g.append(b); }
  cab.append(crear("h3", "", "Argentina, lo más reciente"), g); s.append(cab, crear("p"), crear("div", "lienzo")); return s;
}
function dibujarAr() {
  const s = cont.querySelector(".ar-eco"), x = dato.argentina[serieAr], [n, clave, f, frase] = AR[serieAr], [a, v, fin] = frase(x); if (!s) return;
  s.querySelector("p").replaceChildren(...a, fuerte(v), fin + " ", duda(clave, n));
  const mensual = serieAr === "mes" || serieAr === "esperada";
  graficoLineas(s.querySelector(".lienzo"), {filas: x, series: [[n, 1, "var(--serie1)"]], fecha: q => mensual ? deMes(q) : deDia(q), corta: q => deDia(q, {month: "short", year: "2-digit"}), numero: serieAr === "reservas" || serieAr === "riesgo" ? q => num(q, 0, 0) : (q, d) => num(q, Math.min(d, 1), Math.min(d, 1)) + "%", alto: 210, descripcion: `${n} en la Argentina, de ${deDia(x[0][0])} a ${deDia(x.at(-1)[0])}`});
}
setInterval(() => { const h = cont.querySelector(".hora-local"); if (h && dato) h.textContent = horaEn(dato.zona); }, 5000);
let ancho = 0; new ResizeObserver(() => { const w = $("#pais-eco")?.clientWidth; if (w && dato && Math.abs(w - ancho) > 4) { ancho = w; redibujar(); } }).observe(cont);
return ver;
})();
