// Avisos de precio (alertas.py): «avisame si llega a tanto». El servidor mira los precios; acá se cargan, se listan en Watch list y se muestra el cartel cuando uno llega.
const avisosPrecio = (() => {
let lista = [], lugar = null, caja = null; const avisados = new Set();
const p = (t, c = "") => crear("p", c, t), M = (n, x) => (x.s.startsWith("^") || !x.moneda ? "" : (MONEDA[x.moneda] || x.moneda) + "\u00a0") + num(n, SIN_CENTAVOS.includes(x.moneda) && n >= 100 ? 0 : 2, n < 10 ? 4 : 2);
const enWindows = () => !EN_CELULAR && "Notification" in window && isSecureContext ? Notification.permission : "no";
async function mandar(d) {
  try { const r = await fetch("/api/alertas", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(d)}), x = await r.json(); if (!r.ok) return x.error; recibir(x); return ""; } catch { return "No se pudo guardar: Noobinal no responde"; }
}
function recibir(d) {
  lista = d.avisos; if (lugar?.isConnected && !explica.apretado()) pintar(lugar); cartel();
  for (const a of lista) if (a.llego && !a.visto && !avisados.has(a.id)) {
    avisados.add(a.id); if (enWindows() !== "granted" || document.hasFocus()) continue;
    try { const n = new Notification(`${a.nombre} llegó a ${M(a.a, a)}`, {body: frase(a), tag: a.id, icon: "/icono-192.png?v=3"}); n.onclick = () => { focus(); location.hash = "#" + encodeURIComponent(a.s); n.close(); }; } catch {} // Android no los admite así
  }
}
const frase = a => `Pediste que te avise si ${a.lado === "sube" ? "subía" : "bajaba"} a ${M(a.precio, a)}.`;

// ---------- el cartel, en cualquier pantalla ----------
function cartel() {
  const l = lista.filter(a => a.llego && !a.visto); let c = $("#llegaron");
  if (!l.length) { if (c) mover.irse(c, () => c.remove()); return; }
  const nuevo = !c; if (nuevo) { c = crear("div"); c.id = "llegaron"; c.setAttribute("role", "alert"); }
  const ul = crear("ul"), b = crear("button", "secundario", "Entendido"); b.type = "button"; b.onclick = () => mandar({visto: true});
  for (const a of l) { const li = crear("li"), n = crear("a", "", a.nombre); n.href = "#" + encodeURIComponent(a.s); li.append(n, ` llegó a ${M(a.a, a)} a las ${hora(new Date(a.llego * 1000))}`, new Date(a.llego * 1000).toDateString() === new Date().toDateString() ? "" : ` del ${new Date(a.llego * 1000).toLocaleDateString("es-AR", {day: "numeric", month: "numeric"})}`, ". ", crear("small", "", frase(a))); ul.append(li); }
  c.replaceChildren(ul, b); if (nuevo) { document.body.append(c); mover.llegar(c); }
}

// ---------- cargar uno ----------
function pedir(x) { // x: {s, nombre}
  if (!caja) { caja = crear("dialog"); caja.id = "aviso-precio"; caja.setAttribute("aria-labelledby", "titulo-aviso"); caja.addEventListener("keydown", e => e.stopPropagation()); document.body.append(caja); }
  const f = crear("form"), h = crear("h2", "", "Avisarme de un precio"), l = crear("label", "campo"), inp = crear("input"), dice = p(""), falla = p("", "falla"), b = crear("button", "principal", "Guardar aviso"), no = crear("button", "enlace", "Cancelar"), pie = crear("div", "botones"), ahora = () => datos[x.s]?.p, m = () => ({s: x.s, moneda: datos[x.s]?.moneda});
  h.id = "titulo-aviso"; h.tabIndex = -1; inp.inputMode = "decimal"; inp.autocomplete = "off"; no.type = "button"; no.onclick = () => caja.close(); falla.setAttribute("role", "alert"); dice.setAttribute("aria-live", "polite");
  const mirar = () => {
    const n = leerNumero(inp.value), a = ahora(); falla.textContent = ""; b.disabled = !(n > 0) || !a || n === a;
    dice.textContent = !a ? "Buscando el precio de ahora…" : !inp.value.trim() ? "" : !(n > 0) ? "Escribí un número mayor que cero." : n === a ? "Ya está en ese precio." : `Te avisamos cuando ${n > a ? "suba" : "baje"} a ${M(n, m())}: ${num(Math.abs(n / a - 1) * 100, 1, 1)}% ${n > a ? "más" : "menos"} que ahora.`;
  };
  const precio = p("", "chico"), poner = () => { precio.textContent = ahora() ? `Ahora está en ${M(ahora(), m())}.` : ""; }, sigue = e => { if (!caja.open) { document.removeEventListener("precio", sigue); return; } if (e.detail.s === x.s) { poner(); mirar(); } }; document.addEventListener("precio", sigue);
  l.append(crear("span", "", "Precio"), inp); inp.oninput = mirar; pie.append(b, no);
  f.onsubmit = async e => {
    e.preventDefault(); if (b.disabled) return; b.disabled = true;
    if (enWindows() === "default") Notification.requestPermission().then(() => { if (lugar?.isConnected) pintar(lugar); }).catch(() => {}); // el navegador pregunta; sin permiso queda el cartel de la pantalla
    const mal = await mandar({agregar: {s: x.s, nombre: x.nombre, precio: leerNumero(inp.value)}}); if (mal) { falla.textContent = mal + "."; b.disabled = false; return; } caja.close();
  };
  const a = crear("div"); a.append(h, p(x.nombre)); f.append(a, precio, l, dice, p(EN_APP ? "Solo funciona con la app abierta en la pantalla. No compra ni vende nada." : EN_CELULAR ? "Lo vas a ver con Noobinal abierto en la pantalla del celular o de la computadora." : "Solo funciona con Noobinal abierto, aunque esté minimizado. No compra ni vende nada.", "chico"), falla, pie);
  caja.replaceChildren(f); poner(); mirar(); caja.showModal(); inp.focus();
}

// ---------- en Watch list ----------
function pintar(l) {
  lugar = l; const n = [conTermino("h3", "", "Avisos de precio", "aviso-precio")];
  if (!lista.length) { l.replaceChildren(n[0], p("Te podemos avisar cuando algo llegue al precio que quieras. Entrá a la ficha de una empresa y tocá «Avisarme de un precio».")); return; }
  const u = crear("ul", "mis-avisos");
  for (const a of lista) {
    const li = crear("li"), q = crear("div"), e = crear("a", "", a.nombre), b = crear("button", "enlace", "Quitar"), v = datos[a.s]?.p; e.href = "#" + encodeURIComponent(a.s); b.type = "button"; b.setAttribute("aria-label", "Quitar el aviso de " + a.nombre); b.onclick = async () => { b.disabled = true; const mal = await mandar({quitar: a.id}); if (mal) { b.disabled = false; b.textContent = mal; } };
    q.append(e, crear("span", "", a.llego ? `Llegó a ${M(a.a, a)} el ${new Date(a.llego * 1000).toLocaleDateString("es-AR", {day: "numeric", month: "numeric"})} a las ${hora(new Date(a.llego * 1000))}. ${frase(a)}` : `Avisar si ${a.lado === "sube" ? "sube" : "baja"} a ${M(a.precio, a)}` + (v ? `. Ahora está en ${M(v, a)}: le falta ${num(Math.abs(a.precio / v - 1) * 100, 1, 1)}%` : ""))); li.append(q, b); u.append(li);
  }
  n.push(u); const w = enWindows(); n.push(p(w === "granted" ? "Funcionan con Noobinal abierto, aunque esté minimizado: te llega un aviso de Windows." : w === "denied" ? "Funcionan con Noobinal abierto. Los avisos de Windows están bloqueados: lo vas a ver solo adentro de Noobinal." : "Funcionan con Noobinal abierto: lo vas a ver en un cartel, en cualquier pantalla.", "aviso")); l.replaceChildren(...n);
}
ev.addEventListener("alertas", e => recibir(JSON.parse(e.data)));
return {pintar, pedir};
})();
