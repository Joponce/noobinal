// La ventana que explica cada término: qué es, para qué sirve y de dónde sale. Los textos están en glosario.js y, los de los ratios, en ratios.json.
// termino(texto, clave) arma la palabra subrayada que la abre; duda(clave), el signo de pregunta para donde el texto ya es un botón o un enlace.
const explica = (() => {
const indice = new Map(); // lo que se lee en la pantalla -> su explicación
for (const [k, x] of Object.entries(GLOSARIO)) if (!/^(no-|mov:|sec:)/.test(k)) for (const t of [x.n, ...(x.alias || [])]) if (!indice.has(t)) indice.set(t, k);
const buscar = c => typeof c === "function" ? c() : typeof c === "object" ? c : GLOSARIO[c] || GLOSARIO[indice.get(c)];
const hay = c => typeof c !== "string" || c in GLOSARIO || indice.has(c);

let caja, pila = [], gatillo, apretado = false;
addEventListener("pointerdown", e => { apretado = !!e.target.closest?.(".termino,.duda"); }, true);
for (const t of ["pointerup", "pointercancel"]) addEventListener(t, () => setTimeout(() => { apretado = false; }), true);

function armar() {
  caja = crear("dialog"); caja.id = "explicacion"; caja.setAttribute("aria-labelledby", "explicacion-titulo"); document.body.append(caja);
  caja.addEventListener("keydown", e => e.stopPropagation()); // las teclas de la pantalla de atrás no responden: Escape volvería de la ficha a la lista
  caja.addEventListener("click", e => { if (e.target !== caja) return; const r = caja.getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) caja.close(); });
  caja.addEventListener("close", () => {
    if (caja.open) return; caja.inert = true;
    // si la pantalla se volvió a dibujar mientras tanto, el foco va a la misma palabra
    const {e, clave} = gatillo || {}; (e?.isConnected ? e : [...document.querySelectorAll(".termino,.duda")].find(x => x.dataset.que === clave && x.offsetParent))?.focus({preventScroll: true});
  });
}
function abrir(clave, mas, e) { // mas: lo propio del lugar desde donde se abre, como el valor de esa empresa
  const x = buscar(clave); if (!x) return;
  if (!caja) armar();
  gatillo = {e, clave: e?.dataset.que}; pila = [{...x, ...(typeof mas === "function" ? mas() : mas)}];
  pintar(); caja.inert = false; if (!caja.open) caja.showModal(); caja.scrollTop = 0; caja.querySelector("h2").focus({preventScroll: true});
}
function pasar(x) { x ? pila.push(x) : pila.pop(); pintar(); caja.scrollTop = 0; caja.querySelector("h2").focus({preventScroll: true}); }
const parrafos = t => [t].flat().filter(Boolean).map(x => typeof x === "string" ? crear("p", "", x) : x);
function pintar() {
  const x = pila.at(-1), previa = pila.at(-2), barra = crear("div", "barra-exp"), cerrar = crear("button", "cerrar-exp"), h = crear("h2", "", x.n), partes = [];
  cerrar.type = "button"; cerrar.setAttribute("aria-label", "Cerrar"); cerrar.innerHTML = "<svg viewBox='0 0 14 14' aria-hidden='true'><path d='M2 2l10 10M12 2L2 12'/></svg>"; cerrar.onclick = () => caja.close();
  if (previa) { const v = crear("button", "enlace", "Volver a " + previa.n); v.type = "button"; v.onclick = () => pasar(); barra.append(v); }
  barra.append(cerrar); h.id = "explicacion-titulo"; h.tabIndex = -1;
  const parte = (titulo, ...n) => { const l = n.flatMap(parrafos); if (!l.length) return; const s = crear("section"); s.append(crear("h3", "", titulo), ...l); partes.push(s); };
  parte("Qué es", x.que, x.aca); parte("Para qué sirve", x.sirve); parte("De dónde sale", x.sale, x.cuenta); parte("Tené en cuenta", x.ojo);
  const ver = [...new Set(x.ver || [])].map(k => GLOSARIO[k]).filter(y => y && !pila.some(z => z.n === y.n));
  if (ver.length) { const s = crear("section", "relacionadas"), d = crear("div"); for (const y of ver) { const b = crear("button", "enlace", y.n); b.type = "button"; b.onclick = () => pasar(y); d.append(b); } s.append(crear("h3", "", "Para entenderlo mejor"), d); partes.push(s); }
  caja.replaceChildren(barra, h, ...(x.largo ? [crear("p", "largo", x.largo)] : []), ...(x.valor ? [crear("p", "valor-exp", x.valor)] : []), ...partes);
}

function preparar(b, clave, mas) {
  b.type = "button"; b.setAttribute("aria-haspopup", "dialog"); b.dataset.que = typeof clave === "string" ? clave : b.textContent;
  b.onclick = e => { e.preventDefault(); e.stopPropagation(); abrir(clave, mas, b); }; return b;
}
const termino = (texto, clave = texto, mas) => hay(clave) ? preparar(crear("button", "termino", texto), clave, mas) : document.createTextNode(texto);
function duda(clave, de, mas) { const b = preparar(crear("button", "duda", "?"), clave, mas); b.setAttribute("aria-label", "Qué es: " + (de || buscar(clave).n)); return b; }
const conTermino = (tag, clase, texto, clave, mas) => { const e = crear(tag, clase); e.append(termino(texto, clave, mas)); return e; };
return {termino, duda, conTermino, hay, apretado: () => apretado}; // apretado: hay un clic a medio hacer, y redibujar esa palabra lo perdería
})();
const {termino, duda, conTermino} = explica;
