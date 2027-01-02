// Portafolio: compras cargadas a mano y cuánto variaron. Usa las ayudas de index.html y el buscador de columnas.js.
const {verPortafolio, repasarPortafolio, cargarCompra, leerNumero} = (() => {
const cont = $("#portafolio");
let compras = null, enDolar = {}, hoy = "", form = null, borrada = null, sumada = "", nodosC = [], error = "";
// form: {id, empresa: {s, nombre, moneda}, cantidad, fecha, precio, cierre}

const cent = m => SIN_CENTAVOS.includes(m) ? 0 : 2;
const moneda = m => MONEDA[m] || m || "";
const plata = (n, m) => (n < 0 ? "−" : "") + moneda(m) + " " + num(Math.abs(n), cent(m), 2);
const total = (n, m) => plata(SIN_CENTAVOS.includes(m) && Math.abs(n) >= 100 ? Math.round(n) : n, m); // montos en pesos, sin centavos
const conSigno = (n, m) => (n > 0 ? "+" : "") + total(n, m);
const dia = f => f.split("-").reverse().map(Number).join("/");
// un bono se cotiza por cada 100 de deuda; el valor de un fondo chico necesita más decimales
const por = s => esBono(s) ? .01 : 1, precioDe = (n, c) => esFci(c.s) && Math.abs(n) < 10 ? moneda(datos[c.s]?.moneda) + " " + num(n, 2, 4) : plata(n, datos[c.s]?.moneda);
const UNIDAD = s => esBono(s) ? ["de deuda", "de deuda"] : esFci(s) ? ["cuotaparte", "cuotapartes"] : ["unidad", "unidades"];
const color = n => n > 0 ? "sube" : n < 0 ? "baja" : "";
const flecha = n => crear("b", "", n > 0 ? "▲ " : n < 0 ? "▼ " : "");
const leerNumero = t => { // 1.234,56 y 1234.56 son lo mismo; 1.234 es mil doscientos treinta y cuatro
  t = t.trim().replace(/[\s$]/g, ""); if (!t) return null;
  const punto = !t.includes(",") && (t.match(/\./g) || []).length === 1 && (/^0?\./.test(t) || !/\.\d{3}$/.test(t));
  const n = Number(punto ? t : t.replace(/\./g, "").replace(",", ".")); return isFinite(n) ? n : NaN;
};
const punto = t => /[.?]$/.test(t) ? t : t + ".";
const escribir = n => n == null ? "" : n.toLocaleString("es-AR", {maximumFractionDigits: 6, useGrouping: false});

async function pedir(url, cuerpo) {
  let r, d; try { r = await fetch(url, cuerpo && {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(cuerpo)}); d = await r.json(); }
  catch { throw new Error(SIN_HUD); }
  if (!r.ok) throw new Error(d.error || "No se pudo guardar"); return d;
}
const recibir = d => { compras = d.compras; enDolar = d.dolar; hoy = d.hoy; if (d.watch) { sumada = d.sumada ? d.compra.nombre : ""; watchList.recibir(d.watch); } };

async function verPortafolio(si) {
  cont.hidden = !si; if (!si) { sumada = ""; return; }
  if (!compras) cont.replaceChildren(crear("p", "cargando", "Abriendo el portafolio…"));
  try { recibir(await pedir("/api/portafolio")); error = ""; } catch (e) { if (!compras) { cont.replaceChildren(crear("p", "cargando", e.message + ".")); return; } }
  if (!cont.hidden) pintar();
}
const repasarPortafolio = () => { if (!cont.hidden && !form?.empresa && !explica.apretado()) verPortafolio(true); }; // cambió desde otro aparato; con una compra a medio cargar, espera
function cargarCompra(empresa) { form = {empresa}; }

// ---------- pantalla ----------
function pintar() {
  if (!compras.length && !form) form = {};
  const cab = crear("div", "cab-cartera"), b = crear("button", "principal", "Agregar una compra");
  cab.append(partesCartera("#portafolio"), crear("h2", "", "Mi portafolio"));
  b.onclick = () => { form = {}; error = ""; pintar(); cont.querySelector("form input").focus(); };
  if (!form) cab.append(b);
  cab.append(crear("div", "totales"));
  const partes = [cab]; if (form) partes.push(formulario());
  if (sumada) { const p = crear("p", "deshacer", `Agregamos ${sumada} también a tu `), a = crear("a", "enlace", "watch list"); a.href = "#watchlist"; p.append(a, "."); p.setAttribute("role", "status"); partes.push(p); }
  if (borrada) {
    const p = crear("p", "deshacer", `Quitaste la compra de ${borrada.nombre}. `), d = crear("button", "enlace", "Deshacer");
    d.onclick = () => guardarCompra({agregar: borrada}); p.append(d); p.setAttribute("role", "status"); partes.push(p);
  }
  partes.push(compras.length ? tabla() : crear("p", "vacia", "Todavía no cargaste ninguna compra. Elegí una empresa, un bono o un fondo y poné la fecha, el precio o los dos: acá vas a ver cuánto varió desde entonces."));
  partes.push(crear("p", "aviso", "Las variaciones no incluyen comisiones, impuestos, dividendos ni lo que pagó cada bono, y en pesos no descuentan la inflación. " + (EN_APP ? "Tus compras se guardan en este celular" : "Tus compras se guardan en la carpeta de Noobinal, en mi_portafolio.json") + " y, si conectás la cuenta de Google, también en tu Drive. Cada instrumento que cargás se suma solo a tu watch list."));
  cont.replaceChildren(...partes); actualizar();
}

function tabla() {
  const caja = crear("div", "caja-tabla"), t = crear("table"), h = crear("tr"), cuerpo = crear("tbody"); nodosC = []; t.dataset.hoja = "Portafolio";
  for (const [x, c, k] of [["Inversión", ""], ["Precio", "n"], ["Variación del día", "n"], ["Compra", "n", "compra"], ["Desde la compra", "n"], ["Valor", "n", "valor-tenencia"], ["", ""]]) { const th = conTermino("th", c, x, k); th.scope = "col"; h.append(th); }
  if (!compras.some(c => c.cantidad)) t.className = "sin-valor";
  const porEmpresa = new Map(); for (const c of compras) porEmpresa.set(c.s, [...(porEmpresa.get(c.s) || []), c]);
  for (const [s, lista] of porEmpresa) {
    if (lista.length > 1) { // varias compras de la misma: primero el total con el costo promedio
      const con = lista.filter(c => c.cantidad), cant = con.reduce((a, c) => a + c.cantidad, 0);
      const junto = con.length === lista.length ? {s, nombre: lista[0].nombre, cantidad: cant, costo: con.reduce((a, c) => a + c.cantidad * c.costo, 0) / cant, lista} : {s, nombre: lista[0].nombre, lista};
      cuerpo.append(fila(junto, "junto"), ...lista.map(c => fila(c, "parte")));
    } else cuerpo.append(fila(lista[0], ""));
  }
  const th = crear("thead"); th.append(h); t.append(th, cuerpo); caja.append(t); return caja;
}
function fila(c, clase) {
  const tr = crear("tr", clase), td = () => { const x = crear("td", "n"); tr.append(x); return x; };
  const n = crear("td", "empresa"), a = crear("a", "", c.nombre); a.href = irA(c.s); a.title = "Ver la ficha de " + c.nombre;
  if (clase === "parte") n.append(crear("span", "", c.fecha ? "Compra del " + dia(c.fecha) : "Compra sin fecha")); else n.append(a, crear("small", "", esBono(c.s) ? simboloDe(c.s) + ", por cada 100 de deuda" : esFci(c.s) ? "fondo común argentino" : simboloDe(c.s)));
  tr.append(n); const x = {c, clase, tr, precio: td(), diaria: td(), compra: td(), desde: td(), valor: td()};
  const m = () => datos[c.s]?.moneda;
  x.pintarCompra = () => {
    if (c.costo == null) { x.compra.replaceChildren(crear("small", "", "falta la cantidad en alguna")); return; }
    x.compra.replaceChildren(crear("span", "", precioDe(c.costo, c)), crear("small", "", c.lista ? "promedio de " + c.lista.length : c.dia && c.dia !== c.fecha ? "cierre del " + dia(c.dia) : clase === "parte" ? (c.dia ? "cierre de ese día" : "") : c.fecha ? dia(c.fecha) + (c.dia && !esFci(c.s) ? ", al cierre" : "") : "sin fecha"));
    if (c.cambios?.length) {
      const f = c.cambios.reduce((a, y) => a * y[1], 1), s = conTermino("small", "ajuste", "ajustado por división", "ajuste-division", {aca: `Desde tu compra hubo: ${c.cambios.map(([d, k, tipo]) => `${tipo} de ${num(k, 0)} a 1 (${dia(d)})`).join("; ")}. Pagaste ${plata(c.costo * f, m())} por cada acción de entonces, que equivale a ${plata(c.costo, m())} por cada una de hoy.`});
      x.compra.append(s);
    }
  };
  const acc = crear("td", "acciones");
  if (!c.lista) {
    const e = crear("button", "enlace", "Editar"), q = crear("button", "enlace", "Quitar"), de = c.nombre + (c.fecha ? " del " + dia(c.fecha) : "");
    e.setAttribute("aria-label", "Editar la compra de " + de); q.setAttribute("aria-label", "Quitar la compra de " + de);
    e.onclick = () => { form = {id: c.id, empresa: {s: c.s, nombre: c.nombre, moneda: m()}, cantidad: escribir(c.cantidad), fecha: c.fecha || "", precio: c.dia ? "" : escribir(c.costo)}; error = ""; pintar(); scrollTo(0, 0); cont.querySelector("form input").focus(); };
    q.onclick = async () => { try { const d = await pedir("/api/portafolio", {quitar: c.id}); recibir(d); borrada = {...c, precio: c.dia ? null : c.costo}; if (form?.id === c.id) form = null; pintar(); cont.querySelector(".deshacer button")?.focus(); } catch (y) { alert(y.message); } };
    acc.append(e, q);
  }
  tr.append(acc); nodosC.push(x); return tr;
}

// lo que un bono ya pagó desde la compra: baja su precio, así que sin esto parecería una pérdida
function pagado(c, f) {
  const linea = (t, v, d) => { const e = conTermino("small", "ajuste", t, "bono-pago", d); e.dataset.columna = "Lo que te pagó"; e.dataset.valor = v; return [e]; }; // en el Excel va en su columna
  if (c.lista) return []; const p = c.cobrado; if (p && !p.veces) return [];
  if (!p) return linea("sin contar lo que pagó", "no se puede calcular");
  const monto = c.cantidad ? total(p.p * c.cantidad / 100, p.m) : plata(p.p, p.m) + " cada 100", r = p.m === f.moneda ? ((f.p + p.p) / c.costo - 1) * 100 : null;
  return linea("y te pagó " + monto, monto, {aca: `Desde tu compra pagó ${p.veces === 1 ? "una vez" : p.veces + " veces"}: en total ${plata(p.p, p.m)} por cada 100 de deuda.` + (r == null ? "" : ` Sumándolo, vas ${r < 0 ? "perdiendo" : "ganando"} ${num(Math.abs(r), 1, 1)}%.`)});
}
// cuánto cambió hoy en plata: lo comprado hoy cuenta desde lo que se pagó
const cambioDia = (c, f) => c.lista ? c.lista.reduce((a, y) => a + cambioDia(y, f), 0)
  : !c.cantidad ? 0 : c.fecha === hoy ? (f.p - c.costo) * c.cantidad * por(c.s) : f.pct == null || f.pct <= -100 ? 0 : c.cantidad * por(c.s) * f.p * (1 - 1 / (1 + f.pct / 100));

function actualizar(solo) {
  for (const x of nodosC) {
    const {c, clase} = x; if (solo && c.s !== solo) continue;
    const f = datos[c.s], m = f?.moneda; if (!explica.apretado()) x.pintarCompra();
    if (!f || f.p == null) { x.precio.replaceChildren(crear("small", "", f?.falta || "buscando…")); continue; }
    if (clase !== "parte") {
      const pr = crear("strong"); pr.append(...mover.viva("compra " + c.s, precioDe(f.p, c)));
      x.precio.replaceChildren(pr, crear("small", "", f.nota ?? (f.estado === "REGULAR" ? "" : "mercado cerrado")), ...nocheEnTabla(f, "compra"));
      const d = cambioDia(c, f); x.diaria.className = "n " + color(f.pct);
      x.diaria.replaceChildren(flecha(f.pct), signo(f.pct ?? 0), crear("small", "", c.cantidad ? conSigno(d, m) : ""));
    }
    if (c.costo != null) {
      const r = (f.p / c.costo - 1) * 100; x.desde.className = "n desde " + color(r);
      x.desde.replaceChildren(flecha(r), crear("strong", "", signo(r)), crear("small", "", c.cantidad ? conSigno((f.p - c.costo) * c.cantidad * por(c.s), m) : ""));
      if (esBono(c.s) && !explica.apretado()) x.desde.append(...pagado(c, f));
    }
    if (c.cantidad) x.valor.replaceChildren(crear("span", "", total(f.p * c.cantidad * por(c.s), m)), crear("small", "", num(c.cantidad, 0, esFci(c.s) ? 2 : 6) + " " + UNIDAD(c.s)[+(c.cantidad !== 1)]));
    else if (!c.lista) x.valor.replaceChildren(crear("small", "", "sin cantidad"));
  }
  pintarTotales();
}
function pintarTotales() {
  const caja = cont.querySelector(".totales"); if (!caja || !compras || explica.apretado()) return;
  const t = {}; let faltan = 0;
  for (const c of compras) {
    const f = datos[c.s]; if (!c.cantidad) continue; if (!f?.p || !f.moneda) { faltan++; continue; }
    const x = t[f.moneda] ??= {valor: 0, costo: 0, dia: 0}; x.valor += f.p * c.cantidad * por(c.s); x.costo += c.costo * c.cantidad * por(c.s); x.dia += cambioDia(c, f);
  }
  const uno = (titulo, m, x) => {
    const d = crear("div", "total"), r = (x.valor / x.costo - 1) * 100, dd = crear("p", color(x.dia)), dt = crear("p", color(r)), ayer = x.valor - x.dia;
    dt.append(termino("Desde la compra"), " ", flecha(r), crear("strong", "", signo(r)), ` (${conSigno(x.valor - x.costo, m)})`);
    dd.append(termino("En el día"), " ", flecha(x.dia), crear("strong", "", signo(ayer ? x.dia / ayer * 100 : 0)), ` (${conSigno(x.dia, m)})`);
    const mt = crear("div", "monto-total"); mt.append(...mover.viva("total " + titulo, total(x.valor, m)));
    d.append(conTermino("h3", "", titulo), mt, dt, dd); return d;
  };
  const ms = Object.keys(t), partes = ms.map(m => uno({ARS: "En pesos", USD: "En dólares", EUR: "En euros"}[m] || "En " + m, m, t[m]));
  if (ms.length > 1) { // todo junto, a los cambios de hoy
    const mep = dolares.find(d => d.casa === "bolsa")?.venta, k = m => m === "USD" ? 1 : m === "ARS" ? mep && 1 / mep : enDolar[m];
    if (ms.every(k)) {
      const s = {valor: 0, costo: 0, dia: 0}; for (const m of ms) for (const q in s) s[q] += t[m][q] * k(m);
      const d = uno("Todo junto, en dólares", "USD", s); partes.unshift(d);
    }
  }
  if (faltan) partes.push(crear("p", "faltan", faltan === 1 ? "Falta el precio de 1 compra" : `Faltan los precios de ${faltan} compras`));
  const cobro = {}; let sinSaber = 0;
  for (const c of compras) if (esBono(c.s) && c.cantidad) { if (!c.cobrado) sinSaber++; else if (c.cobrado.veces) cobro[c.cobrado.m] = (cobro[c.cobrado.m] || 0) + c.cobrado.p * c.cantidad / 100; }
  const mc = Object.keys(cobro).sort().reverse();
  if (mc.length) { // el precio de un bono baja con cada pago: sin esto, el total parece una pérdida
    const p = crear("p", "faltan pagos-b", "Además, tus bonos te "); p.append(termino("pagaron", "bono-pago"), " ", crear("strong", "", mc.map(m => total(cobro[m], m).replace(/ /g, "\u00a0")).join(" y ")), ` desde que los compraste. No está sumado arriba.${sinSaber ? " Falta lo que pagó alguno: no se puede calcular." : ""}`); partes.push(p);
  }
  partes[0]?.classList.add("primero"); caja.replaceChildren(...partes);
}
let pendientes = new Set(), reloj = 0;
document.addEventListener("precio", e => { // agrupa los cambios para no redibujar de más
  if (cont.hidden || !compras) return; pendientes.add(e.detail.s);
  reloj ||= setTimeout(() => { reloj = 0; const p = pendientes; pendientes = new Set(); for (const s of p) if (nodosC.some(x => x.c.s === s)) actualizar(s); }, 200);
});

// ---------- formulario ----------
function formulario() {
  const f = crear("form", "compra"), e = form.empresa; f.autocomplete = "off"; let turno = 0;
  const campo = (nombre, nodo) => { const l = crear("label", "campo"); l.append(crear("span", "", nombre), nodo); return l; };
  const texto = (k, ej) => { const i = crear("input"); i.inputMode = "decimal"; i.value = form[k] || ""; i.placeholder = ej; i.oninput = () => { form[k] = i.value; }; return i; };
  const quien = crear("div", "campo quien"); quien.append(conTermino("span", "", "Empresa, CEDEAR, bono o fondo", "cedear"));
  if (e) {
    const c = crear("div", "elegida"); c.append(crear("strong", "", e.nombre), crear("small", "", simboloDe(e.s)));
    if (!form.id) { const o = crear("button", "enlace", "Cambiar"); o.type = "button"; o.onclick = () => { form.empresa = null; pintar(); cont.querySelector("form input").focus(); }; c.append(o); }
    quien.append(c);
  } else quien.append(combo({
    id: "para-comprar", texto: "Buscar por nombre o símbolo", etiqueta: "Empresa, CEDEAR, bono o fondo", url: "/api/buscar?pais=tenencias",
    cerca: q => [...conocidas].filter(([s, [n]]) => coincide(q)([s, n])).slice(0, 4).map(([s, [n, r]]) => ({s, nombre: n, bolsa: paises[r]?.nombre || "", local: true})),
    vacio: () => "No aparece. Probá con el nombre en inglés o el símbolo.",
    alElegir: async x => {
      form.empresa = {s: x.s, nombre: x.completo || x.nombre, clases: x.clases, moneda: datos[x.s]?.moneda || (x.s.endsWith(".BA") ? "ARS" : x.monedas?.find(q => q[0] === x.s)?.[1] || ""), monedas: x.monedas}; form.monto = ""; error = ""; pintar(); cont.querySelector("#cantidad").focus();
    }}));
  const cant = texto("cantidad", e && esFci(e.s) ? "cuántas son" : "opcional"), fecha = crear("input"), precio = texto("precio", "opcional"); cant.id = "cantidad";
  fecha.type = "date"; fecha.max = hoy; fecha.min = "1990-01-01"; fecha.value = form.fecha || "";
  const m = e?.moneda || datos[e?.s]?.moneda, pre = crear("div", "con-moneda"); pre.append(crear("i", "", moneda(m)), precio);
  const pago = crear("div", "campo"); const bono = e && esBono(e.s), fondo = e && esFci(e.s), queprecio = bono ? "Precio, por cada 100 de deuda" : fondo ? "Valor de la cuotaparte al comprar" : "Precio de compra, por acción"; precio.setAttribute("aria-label", queprecio); pago.append(conTermino("span", "", queprecio, bono ? "precio-bono" : fondo ? "cuotaparte" : "compra"), pre); // no es <label>: el botón de la explicación le sacaría el campo
  const pista = crear("p", "pista");
  const verPista = async () => {
    const mio = ++turno, base = fondo ? "Poné las cuotapartes y la plata que pusiste: con eso sale cuánto ganaste. Si te falta una de las dos, poné la fecha y buscamos cuánto valía ese día." : "Poné la fecha, el precio o los dos. Con la fecha sola se usa el cierre de ese día.";
    const ahora = datos[form.empresa?.s]?.p, tuyas = leerNumero(cant.value), puesta = leerNumero(monto.value), pagada = leerNumero(precio.value), corta = n => moneda(m) + " " + num(n, 2, n < 10 ? 4 : 2);
    if (fondo && tuyas > 0 && puesta > 0) {
      const r = (ahora * tuyas / puesta - 1) * 100; pista.textContent = `Pagaste ${corta(puesta / tuyas)} por cada cuotaparte.` + (ahora ? ` Ahora vale ${corta(ahora)}: vas ${r < 0 ? "perdiendo" : "ganando"} ${num(Math.abs(r), 1, 1)}%.` : ""); return;
    }
    if (fondo && pagada > 0 && Math.abs(pagada / ahora - 1) < 5e-5 && fecha.value && new Date(hoy) - new Date(fecha.value) > 6 * 864e5) { pista.textContent = `Ojo: ${corta(pagada)} es lo que vale ahora, no lo que valía el día que compraste. Poné la plata que pusiste y lo calculamos.`; return; }
    if (!form.empresa || !fecha.value || fecha.value.length !== 10 || fecha.value < fecha.min) { pista.textContent = base; return; }
    pista.textContent = "Buscando el precio de ese día…";
    try {
      const d = await pedir(`/api/cierre?s=${encodeURIComponent(form.empresa.s)}&f=${fecha.value}`); if (mio !== turno || !f.isConnected) return;
      form.empresa.moneda ||= d.moneda; pre.firstChild.textContent = moneda(d.moneda);
      const f1 = d.cambios.length ? ` Después se dividió ${d.cambios.map(x => num(x[1], 0) + " a 1").join(" y ")}: en acciones de hoy son ${plata(d.hoy, d.moneda)}.` : "";
      pista.textContent = (fondo ? (d.dia === fecha.value ? "Ese día valía " : `El valor anterior que encontramos es del ${dia(d.dia)}: `) : d.dia === fecha.value ? "Ese día cerró a " : `Ese día no hubo rueda; el ${dia(d.dia)} cerró a `) + (fondo && d.entonces < 10 ? moneda(d.moneda) + " " + num(d.entonces, 2, 4) : plata(d.entonces, d.moneda)) + "." + f1 + " Si pagaste otro precio, ponelo.";
    } catch (y) { if (mio === turno) pista.textContent = y.message + "."; }
  };
  fecha.oninput = () => { form.fecha = fecha.value; clearTimeout(fecha.espera); fecha.espera = setTimeout(verPista, 350); };
  const ok = crear("button", "principal", form.id ? "Guardar cambios" : "Agregar"), no = crear("button", "enlace", "Cancelar"); no.type = "button";
  no.onclick = () => { form = null; error = ""; pintar(); cont.querySelector(".cab-cartera button")?.focus(); };
  const botones = crear("div", "campo botones"); botones.append(ok); if (compras.length) botones.append(no);
  const falla = crear("p", "falla", error && punto(error)); falla.setAttribute("role", "alert");
  const cuanto = crear("div", "campo"), nombreCant = bono ? "Valor nominal que tenés" : "Cuotapartes que tenés"; cant.setAttribute("aria-label", nombreCant);
  if (bono || fondo) cuanto.append(conTermino("span", "", nombreCant, bono ? "valor-nominal" : "cuotaparte"), cant);
  const monto = texto("monto", "lo que invertiste"), preM = crear("div", "con-moneda"); preM.append(crear("i", "", moneda(m)), monto);
  let conQue = null; if (bono || fondo) f.classList.add("con-mas");
  if (bono && e.monedas?.length > 1 && !form.id) { // el mismo bono se compra con pesos o con dólares, y el precio es otro
    const g = crear("div", "grupo"); g.setAttribute("role", "group"); g.setAttribute("aria-label", "Con qué lo compraste");
    for (const [s, mm, afuera] of e.monedas) { const b = crear("button", "", mm === "ARS" ? "Pesos" : afuera ? "Dólares de afuera" : "Dólares"); b.type = "button"; b.setAttribute("aria-pressed", s === e.s); b.onclick = () => { form.empresa = {...e, s, moneda: mm}; form.precio = ""; error = ""; pintar(); [...cont.querySelectorAll(".con-que button")].find(x => x.getAttribute("aria-pressed") === "true")?.focus(); }; g.append(b); }
    conQue = crear("div", "campo con-que"); conQue.append(conTermino("span", "", "Con qué lo compraste", "letras-bono"), g);
  }
  if (fondo && e.clases?.length > 1 && !form.id) { // cada clase del fondo tiene su propio valor
    const s = crear("select"); s.setAttribute("aria-label", "Clase del fondo"); for (const [v, t] of e.clases) { const o = crear("option", "", t); o.value = v; s.append(o); } s.value = e.s;
    s.onchange = () => { form.empresa = {...e, s: s.value, nombre: e.clases.find(x => x[0] === s.value)[2]}; form.precio = ""; error = ""; pintar(); cont.querySelector(".con-que select")?.focus(); };
    conQue = crear("div", "campo con-que"); conQue.append(conTermino("span", "", "Clase", "clases-fondo"), s);
  }
  f.append(quien, ...(conQue ? [conQue] : []), bono || fondo ? cuanto : campo("Cantidad que tenés hoy", cant), ...(fondo ? [campo("Plata que pusiste", preM)] : []), campo("Fecha de compra", fecha), pago, botones, pista, falla);
  if (fondo) for (const i of [cant, monto, precio]) i.addEventListener("input", () => { // con las cuotapartes y la plata, el valor sale solo
    if (i !== cant && i.value.trim() && cant.value.trim()) { const otro = i === monto ? precio : monto; otro.value = ""; form[i === monto ? "precio" : "monto"] = ""; }
    clearTimeout(fecha.espera); fecha.espera = setTimeout(verPista, 350);
  });
  f.onkeydown = ev => { if (ev.key === "Escape" && compras.length) { ev.stopPropagation(); no.click(); } };
  f.onsubmit = async ev => {
    ev.preventDefault(); const c = leerNumero(cant.value), p = leerNumero(precio.value), plataPuesta = fondo ? leerNumero(monto.value) : null;
    const mal = !form.empresa ? "Elegí una empresa, un bono o un fondo de la lista" : Number.isNaN(plataPuesta) || plataPuesta <= 0 && plataPuesta !== null ? "La plata que pusiste tiene que ser un número mayor que cero" : Number.isNaN(c) || c <= 0 && c !== null ? "La cantidad tiene que ser un número mayor que cero" : Number.isNaN(p) || p <= 0 && p !== null ? "El precio tiene que ser un número mayor que cero"
      : fecha.validity.badInput || fecha.value > hoy ? "Revisá la fecha: no puede ser futura" : !fecha.value && p == null && !(c && plataPuesta) ? (fondo ? "Poné las cuotapartes y la plata que pusiste, o la fecha de compra" : "Poné la fecha de compra, el precio o los dos") : "";
    if (mal) { falla.textContent = mal + "."; return; }
    ok.disabled = true; ok.textContent = "Guardando…"; falla.textContent = "";
    const compra = {id: form.id, s: form.empresa.s, nombre: form.empresa.nombre, cantidad: c, fecha: fecha.value || null, precio: p, monto: plataPuesta};
    if (!await guardarCompra(form.id ? {editar: compra} : {agregar: compra})) { ok.disabled = false; ok.textContent = form.id ? "Guardar cambios" : "Agregar"; falla.textContent = punto(error); }
  };
  queueMicrotask(verPista); return f;
}
async function guardarCompra(cuerpo) {
  try { recibir(await pedir("/api/portafolio", cuerpo)); form = null; borrada = null; error = ""; pintar(); cont.querySelector(".cab-cartera button")?.focus(); return true; }
  catch (e) { error = e.message; return false; }
}
return {verPortafolio, repasarPortafolio, cargarCompra, leerNumero};
})();
