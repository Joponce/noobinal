// Usar en el celular: activa la conexión, muestra el código para vincular y lista los celulares. Se maneja solo desde la computadora; las reglas, en celular.py.
const verCelular = (() => {
const caja = $("#celular"), p = (t, c = "") => crear("p", c, t); let info = null, abierta = false, reloj = null, turno = 0, error = "", ocupado = false, vinculados = null, recien = false, cartel = "";
const fecha = t => new Date(t * 1000).toLocaleDateString("es-AR", {day: "numeric", month: "long"}), boton = (t, f, c = "enlace") => { const b = crear("button", c, t); b.type = "button"; b.onclick = f; b.dataset.foco = t; return b; };
async function hacer(que, mas = {}) {
  if (ocupado) return; ocupado = true; error = "";
  try { const r = await fetch("/api/celular", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({que, ...mas})}), d = await r.json(); if (!r.ok) throw new Error(d.error); recibir(d); }
  catch (e) { error = (e instanceof TypeError ? SIN_HUD : e.message) + "."; }
  ocupado = false; pintar(true);
}
function recibir(d) { if (vinculados != null && d.aparatos.length > vinculados) recien = true; if (d.codigo) recien = false; vinculados = d.aparatos.length; info = d; }
function dibujoQR(filas) { // siempre oscuro sobre blanco, también en modo oscuro: si no, muchas cámaras no lo leen
  const n = filas.length, NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg"), f = document.createElementNS(NS, "path"); s.setAttribute("viewBox", `-4 -4 ${n + 8} ${n + 8}`); s.setAttribute("class", "qr"); s.setAttribute("role", "img"); s.setAttribute("aria-label", "Código QR para abrir Noobinal en el celular"); s.setAttribute("shape-rendering", "crispEdges");
  f.setAttribute("d", filas.flatMap((l, y) => [...l].map((c, x) => c === "1" ? `M${x} ${y}h1v1h-1z` : "")).join("")); s.append(f); return s;
}
function pasos() {
  const s = crear("section", "vincular"), d = crear("div"), o = crear("ol"), li = (...t) => { const l = crear("li"); l.append(...t); return l; };
  d.append(crear("h3", "", "Vinculá tu celular"));
  if (!info.direccion) { d.append(p("Esta computadora no está conectada a ninguna red. Conectala a la misma que tu celular y esta pantalla sigue sola.")); s.append(d); return s; }
  o.append(li("Conectá el celular al wifi de tu casa, el mismo de esta computadora."), li(info.qr ? "Abrí la cámara y apuntá a este dibujo. Tocá el enlace que aparece." : "Abrí el navegador y escribí la dirección de abajo."), li("Si te pide un código, es ", crear("strong", "codigo-celular", info.codigo), "."), li("Para que quede con su ícono, en Android tocá los tres puntos del navegador y «Agregar a la pantalla principal»; en iPhone, el botón de compartir y «Agregar a inicio»."));
  const min = Math.ceil(info.vence / 60); d.append(o, p(`También podés escribir la dirección en el navegador del celular: ${info.direccion.replace("http://", "")}. El código sirve una sola vez y vence en ${min === 1 ? "un minuto" : min + " minutos"}.`, "aviso")); if (info.qr) s.append(dibujoQR(info.qr)); s.append(d); return s;
}
function lista() {
  const s = crear("section"), u = crear("ul", "aparatos"); s.append(crear("h3", "", "Celulares vinculados"));
  for (const a of info.aparatos) { const l = crear("li"), b = boton("Desvincular", () => hacer("desvincular", {id: a.id})); b.dataset.foco = a.id; b.setAttribute("aria-label", "Desvincular " + a.nombre); l.append(crear("span", "", a.nombre), crear("small", "", `Desde el ${fecha(a.desde)}. Entró por última vez el ${fecha(a.visto)}`), b); u.append(l); }
  s.append(u); return s;
}
function pintar(seguro) {
  if (!seguro && explica.apretado()) return; const v = JSON.stringify([info, error, recien]); if (v === cartel) return; cartel = v;
  const foco = caja.contains(document.activeElement) ? document.activeElement.dataset.foco : null, cab = crear("div", "cab-movidas"), n = [cab];
  cab.append(partesAparatos("#celular"), crear("h2", "", "Usar en el celular"), p("Vas a ver lo mismo que acá, con tu watch list y tu portafolio. Los datos los sigue buscando esta computadora, así que tiene que estar prendida y con Noobinal abierto."));
  if (error) { const e = p(error, "falla"); e.setAttribute("role", "alert"); n.push(e); }
  if (!info) { if (!error) n.push(p("Un momento…", "cargando")); }
  else if (!info.activo) {
    n.push(boton("Activar", () => hacer("activar"), "principal"), p("La primera vez, Windows pregunta si permitís que Python use la red: tocá «Permitir». Solo entran los celulares que vincules con un código."), p("Activalo solo en la red de tu casa. En una red ajena, otra persona conectada podría ver lo que pasa entre tu celular y la computadora, porque ahí los datos viajan sin cifrar.", "aviso"));
  } else {
    if (recien) { const e = p("Listo: el celular quedó vinculado."); e.className = "listo"; e.setAttribute("role", "status"); n.push(e); }
    if (info.codigo) n.push(pasos()); else n.push(boton(info.aparatos.length ? "Vincular otro celular" : "Mostrar un código nuevo", () => hacer("codigo"), info.aparatos.length ? "enlace" : "principal"));
    if (info.aparatos.length) n.push(lista());
    const s = crear("section"), pie = crear("p", "acciones-celular"); pie.append(boton("Desactivar", () => hacer("desactivar")), boton("Apagar Noobinal", apagar));
    s.append(crear("h3", "", "Mientras esté activado"), p("Podés cerrar esta ventana: Noobinal sigue andando para el celular. Si la computadora se suspende o se apaga, el celular se queda sin datos."), pie); n.push(s);
    const q = crear("details", "ayuda-celular"); q.append(crear("summary", "", "¿El celular no abre la dirección?"), p("Fijate que los dos estén en la misma red: con datos móviles no entra, y las redes de invitados suelen estar separadas."), p("Si dijiste que no cuando Windows preguntó, buscá en Windows «Permitir una aplicación a través de Firewall» y marcá Python."), p("Si cambió la dirección, pedí un código nuevo y volvé a vincularlo.")); n.push(q);
  }
  n.push(p("La cuenta de IOL y las órdenes quedan solo en esta computadora: desde el celular no se ven.", "aviso"));
  const abierto = caja.querySelector("details")?.open; caja.replaceChildren(...n); if (abierto) caja.querySelector("details")?.setAttribute("open", ""); if (foco) (caja.querySelector(`[data-foco="${CSS.escape(foco)}"]`) || caja.querySelector("button"))?.focus({preventScroll: true});
}
async function apagar() {
  clearTimeout(reloj); turno++; abierta = false; try { await fetch("/api/celular", {method: "POST", headers: {"Content-Type": "application/json"}, body: '{"que": "apagar"}'}); } catch {}
  ev.close(); clearInterval(vigia); close(); caja.replaceChildren(crear("h2", "", "Noobinal se apagó"), p("Ya podés cerrar esta ventana. Para volver a usarlo, abrilo con su ícono."));
}
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno;
  try { const r = await fetch("/api/celular"), d = await r.json(); if (mio !== turno || ocupado) return; if (!r.ok) throw 0; recibir(d); if (error === SIN_HUD + ".") error = ""; } catch { if (mio !== turno) return; error = SIN_HUD + "."; }
  finally { if (abierta && mio === turno) { pintar(); reloj = setTimeout(vuelta, 2000); } }
}
return ver => {
  if (ver === abierta) return; abierta = ver; caja.hidden = !ver; clearTimeout(reloj); turno++; if (!ver) { recien = false; return; }
  if (EN_CELULAR) { caja.replaceChildren(crear("h2", "", "Usar en el celular"), p("Los celulares se vinculan y se sacan desde la computadora.")); return; }
  cartel = ""; pintar(true); vuelta();
};
})();
