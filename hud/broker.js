// Cuenta de IOL: ingreso, saldos, tenencias y órdenes. Nada se envía sin que la persona confirme el resumen que arma broker.py.
const {verCuenta, operar, partesCartera} = (() => {
const cont = $("#cuenta"), caja = $("#orden-iol");
const recordada = () => { try { return sessionStorage.getItem("hud-iol"); } catch { return null; } }; // solo esta pestaña, y solo hasta cerrarla
let clave = recordada(), cuenta = null, error = "", espera = null, cambiandoTope = false, enviando = false, vence = 0, turno = 0;
const recordar = c => { clave = c; try { c ? sessionStorage.setItem("hud-iol", c) : sessionStorage.removeItem("hud-iol"); } catch {} };

const plata = (n, m = "ARS") => (n < 0 ? "−" : "") + (MONEDA[m] || m) + " " + num(Math.abs(n));
const redondo = n => (n < 0 ? "−" : "") + "$ " + num(Math.abs(n), 0, 0);
const color = n => n > 0 ? "sube" : n < 0 ? "baja" : "";
const numero = t => { t = t.trim().replace(/[\s$]/g, ""); // 1.234,56 y 1234.56 son lo mismo
  const punto = !t.includes(",") && (t.match(/\./g) || []).length === 1 && !/\.\d{3}$/.test(t);
  const n = t ? Number(punto ? t : t.replace(/\./g, "").replace(",", ".")) : NaN; return isFinite(n) && n > 0 ? n : null; };
const escribir = n => n.toLocaleString("es-AR", {maximumFractionDigits: 4, useGrouping: false});
const boton = (clase, texto, hacer) => { const b = crear("button", clase, texto); b.type = "button"; b.onclick = hacer; return b; };
const campo = (nombre, nodo, clave) => { // con explicación no puede ser <label>: el botón le sacaría el campo
  const l = crear(clave ? "div" : "label", "campo"); if (clave) nodo.setAttribute("aria-label", nombre); l.append(clave ? conTermino("span", "", nombre, clave) : crear("span", "", nombre), nodo); return l; };
const aviso = (clase, texto, rol) => { const p = crear("p", clase, texto); if (rol) p.setAttribute("role", rol); return p; };

async function pedir(que, cuerpo = {}) {
  let r, d;
  try { r = await fetch("/api/broker/" + que, {method: "POST", headers: {"Content-Type": "application/json", "X-Sesion": clave || ""}, body: JSON.stringify(cuerpo)}); d = await r.json(); }
  catch { throw Object.assign(new Error(SIN_HUD), {corte: true}); }
  if (!r.ok) {
    if (r.status === 401) { recordar(null); cuenta = null; if (caja.open && !enviando) caja.close(); if (!cont.hidden) queueMicrotask(pintar); }
    throw Object.assign(new Error(d.error || "No se pudo completar"), {codigo: r.status});
  }
  return d;
}

// las partes del portafolio
function partesCartera(cual) {
  const n = crear("nav", "partes"); n.setAttribute("aria-label", "Partes del portafolio");
  for (const [h, t] of [["#portafolio", "Mis compras"], ["#analisis", "Análisis"], ["#dividendos", "Dividendos"], ...(EN_CELULAR ? [] : [["#iol", "Cuenta de IOL"]])]) { const a = crear("a", "", t); a.href = h; if (h === cual) a.setAttribute("aria-current", "page"); n.append(a); }
  return n;
}

async function verCuenta(si) {
  cont.hidden = !si; if (!si) return;
  if (EN_CELULAR) { cont.replaceChildren(crear("h2", "", "Cuenta de IOL"), crear("p", "", "Por seguridad, la cuenta de IOL se usa solo desde la computadora.")); return; }
  error = ""; pintar(); if (clave) await traer();
}
async function traer() {
  const mio = ++turno;
  try { const d = await pedir("cuenta"); if (mio !== turno) return; cuenta = d; error = ""; }
  catch (e) { if (mio !== turno) return; error = e.message + "."; }
  if (!cont.hidden && !cont.contains(document.activeElement?.closest("form"))) pintar();
}
setInterval(() => { if (clave && !cont.hidden && !document.hidden && !caja.open) traer(); }, 120000);

// ---------- pantalla ----------
function pintar() {
  const cab = crear("div", "cab-cartera"); cab.append(partesCartera("#iol"));
  if (!clave) { cont.replaceChildren(cab, ingreso()); return; }
  if (!cuenta) {
    cont.replaceChildren(cab, aviso(error ? "falla" : "cargando", error || "Buscando tus saldos y tenencias…", "status"));
    if (error) cont.append(boton("principal", "Reintentar", () => { error = ""; pintar(); traer(); })); return;
  }
  const op = crear("div", "opciones-cuenta");
  op.append(boton("enlace", "Actualizar", ev => { ev.target.textContent = "Actualizando…"; ev.target.disabled = true; traer(); }), boton("enlace", "Salir de la cuenta", salir));
  cab.append(op, totales());
  const partes = [cab]; if (error) partes.push(aviso("falla", error + " Lo que ves es de la consulta anterior.", "alert"));
  partes.push(modos(), crear("h2", "", "Tus tenencias"), tenencias(), crear("h2", "", "Órdenes de los últimos siete días"), ordenes(),
    aviso("aviso", "Los datos son los que informa IOL. Para comprar algo que no tenés, buscalo arriba y tocá «Comprar» en su ficha. Es información, no una recomendación de compra o venta."));
  cont.replaceChildren(...partes);
}

function ingreso() {
  const f = crear("form", "ingreso"), u = crear("input"), c = crear("input"), ok = crear("button", "principal", "Ingresar"), falla = aviso("falla", error, "alert");
  u.autocomplete = "username"; u.name = "username"; u.spellcheck = false; u.autocapitalize = "off"; c.type = "password"; c.autocomplete = "current-password"; c.name = "password";
  f.append(crear("h2", "", espera ? `Ingresá a IOL para ${espera.lado === "buy" ? "comprar" : "vender"}` : "Ingresá a tu cuenta de IOL"),
    crear("p", "", "Usá el mismo usuario y contraseña que en la página de IOL. Vas a ver tus saldos y tenencias, y vas a poder operar acciones argentinas y CEDEAR en pesos."),
    campo("Usuario de IOL", u), campo("Contraseña", c), falla, ok,
    crear("p", "chico", "Noobinal manda la contraseña a IOL y no la guarda. Al cerrar Noobinal hay que ingresar de nuevo. Arranca en modo práctica: las órdenes no se envían."));
  f.onsubmit = async ev => {
    ev.preventDefault(); if (!u.value.trim() || !c.value) { falla.textContent = "Poné tu usuario y tu contraseña."; return; }
    ok.disabled = true; ok.textContent = "Ingresando…"; falla.textContent = "";
    try {
      const d = await pedir("ingresar", {usuario: u.value, contrasena: c.value}); c.value = ""; recordar(d.clave); cuenta = null; error = ""; pintar(); await traer();
      if (espera && cuenta) { const x = espera; espera = null; operar(x); }
    } catch (e) { c.value = ""; ok.disabled = false; ok.textContent = "Ingresar"; falla.textContent = e.message + "."; c.focus(); }
  };
  return f;
}
async function salir() { try { await pedir("salir"); } catch {} recordar(null); cuenta = null; error = ""; espera = null; pintar(); }

function totales() {
  const t = crear("div", "totales"), {ars, usd} = cuenta.saldos;
  const uno = (titulo, valor, mas, clase = "") => { const d = crear("div", "total " + clase); d.append(conTermino("h3", "", titulo, clase ? "iol-valor" : "iol-disponible"), crear("div", "monto-total", valor)); if (mas) d.append(crear("p", "", mas)); return d; };
  t.append(uno("Valor de tus tenencias", redondo(cuenta.total), "", "primero"));
  if (ars) t.append(uno("Pesos disponibles", plata(ars.t0), ars.t1 !== ars.t0 ? plata(ars.t1) + " en 24 horas" : ""));
  if (usd) t.append(uno("Dólares disponibles", plata(usd.t0, "USD"), usd.t1 !== usd.t0 ? plata(usd.t1, "USD") + " en 24 horas" : ""));
  return t;
}

function modos() {
  const real = cuenta.modo === "real", s = crear("section", "modo"), g = crear("div", "grupo"), p = crear("p"); g.setAttribute("role", "group"); g.setAttribute("aria-label", "Cómo se envían las órdenes");
  const falla = aviso("falla", "", "alert");
  const poner = async (modo, tope) => {
    try { Object.assign(cuenta, await pedir("ajustes", {modo, tope})); cambiandoTope = false; pintar(); cont.querySelector(".modo [aria-pressed=true]")?.focus(); } catch (e) { falla.textContent = e.message + "."; }
  };
  const a = boton("", "Práctica", () => { cambiandoTope = false; poner("practica"); }), b = boton("", "Real", () => { if (cuenta.tope) poner("real"); else { cambiandoTope = "real"; pintar(); cont.querySelector(".modo input").focus(); } });
  a.setAttribute("aria-pressed", !real); b.setAttribute("aria-pressed", real); g.append(a, b);
  p.append(crear("strong", "", real ? "Las órdenes van a IOL. " : "Las órdenes no se envían. "),
    real ? "Cada una sale solo después de que la confirmes." : "Usa los precios, las comisiones y los saldos verdaderos para que pruebes cómo funciona.");
  if (cuenta.tope && !cambiandoTope) p.append(" ", termino("Máximo por orden"), `: ${plata(cuenta.tope)}. `, boton("enlace", "Cambiar", () => { cambiandoTope = cuenta.modo; pintar(); cont.querySelector(".modo input").focus(); }));
  const gs = crear("div", "con-duda"); gs.append(g, duda("iol-modo")); s.append(gs, p);
  if (cambiandoTope) {
    const f = crear("form", "tope"), i = crear("input"), aReal = cambiandoTope === "real" && !real; i.inputMode = "decimal"; i.value = cuenta.tope ? escribir(cuenta.tope) : ""; i.placeholder = "por ejemplo, 100.000";
    f.append(campo("Monto máximo por orden, en pesos", i, "iol-tope"), crear("button", "principal", aReal ? "Guardar y pasar a modo real" : "Guardar"), boton("enlace", "Cancelar", () => { cambiandoTope = false; pintar(); }));
    f.onsubmit = ev => { ev.preventDefault(); const n = numero(i.value); if (!n) { falla.textContent = "Poné un monto mayor que cero."; return; } poner(cambiandoTope, n); };
    s.append(f, crear("p", "chico", "Noobinal rechaza cualquier orden más grande que este monto, por si se te va un cero de más."));
  }
  s.append(falla); return s;
}

function tabla(titulos, filas) {
  const d = crear("div", "caja-tabla"), t = crear("table"), h = crear("thead"), r = crear("tr"), b = crear("tbody");
  for (const [x, c, k] of titulos) { const th = conTermino("th", c, x, k); th.scope = "col"; r.append(th); }
  h.append(r); b.append(...filas); t.append(h, b); d.append(t); return d;
}
const celda = (nombre, clase, ...n) => { const td = crear("td", clase); td.dataset.n = nombre; td.append(...n.filter(x => x != null)); return td; };
function tenencias() {
  if (!cuenta.tenencias.length) return crear("p", "vacia", "IOL no informa tenencias en tu cuenta argentina.");
  return tabla([["Título", ""], ["Precio", "n"], ["Variación del día", "n"], ["Costo promedio", "n"], ["Ganancia", "n", "iol-ganancia"], ["Valor", "n", "valor-tenencia"], ["", ""]], cuenta.tenencias.map(x => {
    const tr = crear("tr"), n = celda("", "empresa"), acc = celda("", "acciones");
    if (x.operable) { const a = crear("a", "", x.nombre); a.href = "#" + encodeURIComponent(x.simbolo + ".BA"); n.append(a); } else n.append(crear("span", "", x.nombre));
    n.append(crear("small", "", x.simbolo));
    if (x.operable) for (const [lado, t] of [["buy", "Comprar"], ["sell", "Vender"]]) {
      const b = boton("enlace", t, () => operar({s: x.simbolo + ".BA", nombre: x.nombre, lado})); b.setAttribute("aria-label", `${t} ${x.simbolo}`); acc.append(b);
    } else acc.append(crear("small", "", "se opera en IOL"));
    tr.append(n, celda("Precio", "n", crear("strong", "", plata(x.precio))), celda("Hoy", "n " + color(x.dia), signo(x.dia)), celda("Costo", "n", plata(x.costo)),
      celda("Ganancia", "n " + color(x.ganancia), crear("strong", "", signo(x.ganancia_pct)), crear("small", "", (x.ganancia > 0 ? "+" : "") + redondo(x.ganancia))),
      celda("Valor", "n", crear("span", "", redondo(x.valor)), crear("small", "", num(x.cantidad, 0, 4) + (x.cantidad === 1 ? " unidad" : " unidades"))), acc);
    return tr;
  }));
}

const ESTADO = {completed: "Cumplida", finished: "Terminada", pending: "Pendiente", cancelled: "Cancelada", rejected: "Rechazada", practica: "Práctica, no enviada"};
const cuando = f => { const d = new Date(f); return isNaN(d) ? String(f) : d.toLocaleDateString("es-AR", {day: "numeric", month: "numeric", timeZone: "America/Argentina/Buenos_Aires"}) + " " + hora(d); };
function ordenes() {
  const lista = [...cuenta.practicas.map(o => ({id: o.id, fecha: o.hora * 1000, que: `${o.lado === "buy" ? "Compra" : "Venta"} de ${o.simbolo}`, cantidad: o.cantidad, precio: o.precio, hecha: 0, estado: "practica", moneda: "ARS"})),
    ...cuenta.ordenes.map(o => ({...o, que: o.que.includes(o.simbolo) ? o.que : `${o.que} ${o.simbolo}`}))].sort((a, b) => new Date(b.fecha) - new Date(a.fecha));
  if (!lista.length) return crear("p", "vacia", "No hay órdenes en estos días.");
  return tabla([["Fecha", ""], ["Orden", ""], ["Cantidad", "n"], ["Precio", "n", "precio-limite"], ["Estado", "", "estado-orden"], ["", ""]], lista.map(o => {
    const tr = crear("tr"), acc = celda("", "acciones"), practica = o.estado === "practica";
    if (practica || !["completed", "finished", "cancelled", "rejected"].includes(o.estado)) {
      const b = boton("enlace", practica ? "Quitar" : "Cancelar la orden", async () => {
        if (!practica && !b.dataset.seguro) { b.dataset.seguro = 1; b.textContent = "Confirmar cancelación"; setTimeout(() => { if (b.isConnected && !b.disabled) { delete b.dataset.seguro; b.textContent = "Cancelar la orden"; } }, 6000); return; }
        b.disabled = true;
        try { const d = await pedir("cancelar", {orden: o.id}); if (!d.cancelada) throw new Error("IOL no pudo cancelar esa orden"); await traer(); }
        catch (e) { error = ""; await traer(); if (cuenta) { error = e.message + "."; pintar(); } }
      });
      b.setAttribute("aria-label", b.textContent + ": " + o.que); b.addEventListener("click", () => b.removeAttribute("aria-label")); acc.append(b);
    }
    tr.append(celda("", "", cuando(o.fecha)), celda("", "", crear("strong", "", o.que)),
      celda("Cantidad", "n", num(o.cantidad, 0, 4), o.hecha && o.hecha !== o.cantidad ? crear("small", "", num(o.hecha, 0, 4) + " cumplidas") : null),
      celda("Precio", "n", o.precio ? plata(o.precio, o.moneda) : "de mercado"), celda("", "", ESTADO[o.estado] || o.estado), acc);
    return tr;
  }));
}

// ---------- la orden: cargar, revisar, confirmar ----------
caja.addEventListener("cancel", e => { if (enviando) e.preventDefault(); });
let limpieza;
caja.addEventListener("close", () => { // el contenido se saca cuando terminó de irse; mientras tanto no responde a nada
  if (caja.open) return; vence = 0; caja.inert = true; clearTimeout(limpieza); limpieza = setTimeout(() => { if (!caja.open) caja.replaceChildren(); }, 220); if (!cont.hidden && clave) traer();
});
const mostrar = () => { clearTimeout(limpieza); caja.inert = false; if (!caja.open) caja.showModal(); };
const verbo = o => o.lado === "buy" ? "Comprar" : "Vender";

async function operar(o) {
  if (enviando) return;
  if (!clave) { espera = o; location.hash = "#iol"; return; }
  o = {plazo: "T1", ...o}; const simbolo = o.s.replace(/\.BA$/, "");
  caja.replaceChildren(crear("h2", "", `${verbo(o)} ${simbolo}`), aviso("cargando", "Buscando el precio en IOL…", "status")); caja.setAttribute("aria-label", `${verbo(o)} ${simbolo}`);
  mostrar();
  try { const [q, a] = await Promise.all([pedir("precio", {s: o.s}), pedir("estado")]); if (caja.open) cargar({...o, ...q, ...a, precio: o.precio ?? q.precio, ultimo: q.precio}); }
  catch (e) {
    if (e.codigo === 401) { espera = o; location.hash = "#iol"; return; }
    if (caja.open) caja.replaceChildren(crear("h2", "", `${verbo(o)} ${simbolo}`), aviso("falla", e.message + ".", "alert"), boton("principal", "Cerrar", () => caja.close()));
  }
}

function lema(modo) {
  const p = crear("p", "lema"), m = conTermino("strong", "", modo === "real" ? "Modo real" : "Modo práctica", "iol-modo"); m.append(". "); p.append(m, modo === "real" ? "Si confirmás, la orden va a IOL y usa tu dinero." : "La orden no se envía a IOL."); return p;
}
function cargar(o, falla = "") {
  const f = crear("form"), compra = o.lado === "buy", simbolo = o.s.replace(/\.BA$/, ""), cant = crear("input"), precio = crear("input"), cuentaP = crear("p", "chico"), mal = aviso("falla", falla, "alert"), ok = crear("button", "principal", "Revisar la orden");
  cant.inputMode = "numeric"; precio.inputMode = "decimal"; cant.value = o.cantidad || ""; precio.value = o.precio ? escribir(o.precio) : "";
  const sacar = () => { const c = numero(cant.value), p = numero(precio.value); cuentaP.textContent = c && p ? `${c === 1 ? "1 unidad" : num(c, 0, 4) + " unidades"} a ${plata(p)}: ${plata(c * p)}, sin comisiones.` : compra ? "Se compra a ese precio o más barato." : "Se vende a ese precio o más caro."; };
  cant.oninput = precio.oninput = sacar; sacar();
  const g = crear("div", "grupo"); g.setAttribute("role", "group"); g.setAttribute("aria-label", "Plazo");
  for (const [k, t] of [["T1", "24 horas"], ["T0", "Inmediato"]]) { const b = boton("", t, () => { o.plazo = k; g.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); }); b.setAttribute("aria-pressed", o.plazo === k); g.append(b); }
  const plazo = crear("div", "campo"); plazo.append(conTermino("span", "", "Cuándo se liquida"), g);
  const quien = crear("p", "quien"); quien.append(crear("strong", "", o.titulo), o.ultimo ? `, último precio ${plata(o.ultimo)}` : ", sin último precio");
  const pie = crear("div", "botones"); pie.append(ok, boton("enlace", "Cancelar", () => caja.close()));
  const tengo = !compra && cuenta?.tenencias.find(x => x.simbolo === simbolo), c = campo("Cantidad", cant);
  if (tengo) { const t = crear("p", "chico", `Tenés ${num(tengo.disponible, 0, 4)} disponibles. `); t.append(boton("enlace", "Vender todas", () => { cant.value = escribir(tengo.disponible); sacar(); })); f.append(t); }
  f.prepend(crear("h2", "", `${verbo(o)} ${simbolo}`), quien, lema(o.modo));
  f.append(c, campo("Precio por unidad, en pesos", precio, "precio-limite"), cuentaP, plazo, mal, pie);
  f.onsubmit = async ev => {
    ev.preventDefault(); o.cantidad = numero(cant.value); o.precio = numero(precio.value);
    if (!o.cantidad || o.cantidad % 1) { mal.textContent = "La cantidad tiene que ser un número entero, mayor que cero."; cant.focus(); return; }
    if (!o.precio) { mal.textContent = "Poné el precio por unidad."; precio.focus(); return; }
    ok.disabled = true; ok.textContent = "Revisando…"; mal.textContent = "";
    try { const r = await pedir("preparar", {s: o.s, lado: o.lado, plazo: o.plazo, cantidad: o.cantidad, precio: o.precio}); if (caja.open && f.isConnected) revisar(o, r); }
    catch (e) { ok.disabled = false; ok.textContent = "Revisar la orden"; mal.textContent = e.message + "."; }
  };
  caja.replaceChildren(f); cant.focus();
}

function revisar(o, r) {
  const compra = r.lado === "buy", real = r.modo === "real", h = crear("h2", "", `Revisá la ${compra ? "compra" : "venta"} antes de confirmar`), dl = crear("dl"); h.tabIndex = -1;
  const dia = r.hasta.split("-").reverse().map(Number).slice(0, 2).join("/");
  for (const [k, v, clave] of [[compra ? "Comprás" : "Vendés", `${num(r.cantidad, 0, 0)} ${r.simbolo}, ${r.nombre}`], [compra ? "Precio máximo" : "Precio mínimo", plata(r.precio), "precio-limite"], ["Liquidación", r.plazo, "liquidacion"], ["Vale hasta", `el cierre del ${dia}`],
    ["Subtotal", plata(r.bruto)], ["Comisión de IOL", plata(r.comision)], ["IVA", plata(r.iva)], ["Derechos de mercado", plata(r.derechos)]]) dl.append(conTermino("dt", "", k, clave), crear("dd", "", v));
  dl.append(conTermino("dt", "suma", compra ? "Pagás en total" : "Recibís en total", "total-orden"), crear("dd", "suma", plata(r.total)));
  const mal = aviso("falla", "", "alert"), ok = boton("principal", real ? `Confirmar la ${compra ? "compra" : "venta"}` : "Confirmar en práctica", () => mandar(o, r, ok, no, mal)), no = boton("enlace", "Corregir", () => cargar({...o, modo: r.modo}));
  const pie = crear("div", "botones"), partes = [h, lema(r.modo), dl]; pie.append(ok, no);
  if (r.avisos.length) { const u = crear("ul", "avisos"); u.append(...r.avisos.map(a => crear("li", "", a + "."))); partes.push(u); }
  caja.replaceChildren(...partes, mal, pie); h.focus();
  const mio = vence = Date.now() + (r.vale - 2) * 1000;
  setTimeout(() => { if (vence !== mio || enviando || !ok.isConnected) return; ok.disabled = true; mal.textContent = "Pasó un minuto y el precio pudo cambiar. Tocá «Corregir» y revisala de nuevo."; }, (r.vale - 2) * 1000);
}

async function mandar(o, r, ok, no, mal) {
  if (enviando || !caja.open) return; enviando = true; ok.disabled = no.disabled = true; ok.textContent = "Enviando…"; let d;
  const lento = setTimeout(() => { mal.before(aviso("chico", "IOL está tardando en responder. Esperá: no la mandes de nuevo.", "status")); }, 4000);
  try { d = await pedir("enviar", {id: r.id}); }
  catch (e) {
    if (e.corte || !e.codigo || e.codigo >= 500) d = {resultado: "incierta", mensaje: "Se cortó la comunicación y no sabemos si la orden entró. Antes de repetirla, fijate en tus órdenes, acá o en la app de IOL"};
    else { clearTimeout(lento); enviando = false; no.disabled = false; ok.textContent = "No enviada"; mal.textContent = e.message + "."; return; }
  }
  clearTimeout(lento); enviando = false; vence = 0;
  const que = `${r.lado === "buy" ? "Compra" : "Venta"} de ${num(r.cantidad, 0, 0)} ${r.simbolo} a ${plata(r.precio)}`;
  const [t, x] = {enviada: ["La orden se envió", `${que}. IOL le dio el número ${d.orden}. Que se haya enviado no significa que ya se cumplió: seguila en «Órdenes».`],
    practica: ["Práctica terminada", `${que}. No se envió nada a IOL. La dejamos anotada en «Órdenes» como práctica.`],
    rechazada: ["La orden no se hizo", d.mensaje + "."], incierta: ["No sabemos si la orden entró", d.mensaje + "."]}[d.resultado];
  const h = crear("h2", "", t), pie = crear("div", "botones"); h.tabIndex = -1;
  pie.append(boton("principal", "Ver mis órdenes", () => { caja.close(); location.hash = "#iol"; }), boton("enlace", "Cerrar", () => caja.close()));
  caja.replaceChildren(h, crear("p", "", x)); if (d.resultado === "enviada" && d.mensaje) caja.append(crear("p", "chico", "Mensaje de IOL: " + d.mensaje)); caja.append(pie);
  mostrar(); h.focus(); // el resultado se muestra aunque hayan cerrado la ventana mientras se enviaba
}
return {verCuenta, operar, partesCartera};
})();
