// Animaciones que necesitan código; las demás están en base.css. Los criterios, en DESIGN.md, «Movimiento».
const mover = (() => {
const SALE = "cubic-bezier(.23,1,.32,1)", MUEVE = "cubic-bezier(.77,0,.175,1)", menos = matchMedia("(prefers-reduced-motion:reduce)");
const seVe = r => r.bottom > 0 && r.top < innerHeight && r.height;

// ---------- cifras que ruedan y paletas ----------
// las cifras que cambiaron ruedan hacia arriba o hacia abajo y quedan un momento pintadas; el resto del número no se mueve
const ruedas = (antes, ahora, desde) => [...ahora].slice(desde).map((c, i) => {
  if (!/\d/.test(c) || antes.length !== ahora.length || antes[desde + i] === c) return c;
  const r = crear("span", "rueda"), n = crear("span", "", c); n.dataset.a = antes[desde + i]; n.style.animationDelay = Math.min(i, 5) * 35 + "ms"; r.append(n); return r;
});
function cifras(antes, ahora, sube) {
  let k = 0; if (antes.length === ahora.length) while (k < ahora.length && antes[k] === ahora[k]) k++;
  const s = crear("span", sube ? "cifra-sube" : "cifra-baja"); s.append(...ruedas(antes, ahora, k)); return [ahora.slice(0, k), s];
}
// lo mismo, sin pintar: para el resultado de una cuenta, que no «sube» ni «baja»
function rodar(e, texto) {
  const antes = e.textContent; if (antes === texto) return;
  if (menos.matches || antes.length !== texto.length) { e.textContent = texto; return; }
  const s = crear("span", valorDe(texto) >= valorDe(antes) ? "va-arriba" : "va-abajo"); s.append(...ruedas(antes, texto, 0)); e.replaceChildren(s);
}
// un precio que la pantalla vuelve a escribir entero: recuerda el anterior por su clave y hace rodar lo que cambió
const previos = new Map();
function viva(clave, texto) { const antes = previos.get(clave); previos.set(clave, texto); return antes == null || antes === texto || menos.matches ? [texto] : cifras(antes, texto, valorDe(texto) >= valorDe(antes)); }
const valorDe = t => +t.replace(/[^\d,]/g, "").replace(",", ".");

// el precio de cada dólar, en tablitas como las de las pizarras de los aeropuertos: la mitad de arriba cae y deja ver la cifra nueva
const CAE = 95;
function girar(p, hasta, vueltas, espera) {
  clearTimeout(p.reloj); const t = p.firstChild; if (menos.matches || document.hidden || t.data === hasta) { t.data = hasta; return; }
  const una = k => {
    p.dataset.a = t.data; t.data = k ? String((+hasta + 10 - k) % 10) : hasta;
    p.animate([{opacity: 1, transform: "rotateX(0)"}, {opacity: 1, transform: "rotateX(-90deg)"}], {duration: CAE, easing: "ease-in", pseudoElement: "::before"});
    p.animate([{opacity: 1, clipPath: "inset(50% 0 0)"}, {opacity: 1, clipPath: "inset(50% 0 0)", offset: .5}, {opacity: 1, clipPath: "inset(100% 0 0)"}], {duration: CAE * 2, pseudoElement: "::after"});
    if (k) p.reloj = setTimeout(una, CAE * 1.5, k - 1);
  };
  p.reloj = setTimeout(una, espera, vueltas);
}
function paletas(e, texto, espera = 0) {
  if (e.dataset.v === texto) return; const nueva = !e.dataset.v; e.dataset.v = texto; e.classList.add("paletas");
  const viejas = [...e.children].reverse(), partes = [...texto.replace(/\s/g, "")].reverse(), n = partes.length;
  e.replaceChildren(...partes.map((c, i) => {
    const cifra = /\d/.test(c), v = viejas[i], sirve = v && v.classList.contains("paleta") === cifra; let p = sirve ? v : crear("span", cifra ? "paleta" : "seco", cifra ? "0" : c);
    if (!cifra) { p.textContent = c + (i === n - 1 ? " " : ""); return p; }
    if (!sirve) p.append(crear("i")); girar(p, c, nueva ? 2 + i % 2 : 0, espera + (n - i) * 40); return p;
  }).reverse());
}

// cada elemento viaja desde donde estaba hasta donde lo deja `cambio`
function reordenar(els, cambio) {
  if (menos.matches) return cambio();
  const antes = [...els].map(e => [e, e.getBoundingClientRect()]);
  for (const [e] of antes) for (const a of e.getAnimations()) if (a.id === "mover") a.cancel();
  cambio();
  const pasos = antes.map(([e, r]) => { const q = e.getBoundingClientRect(); return [e, r.top - q.top, seVe(r) || seVe(q)]; });
  for (const [e, d, ver] of pasos) if (d && ver) e.animate([{transform: `translateY(${d}px)`}, {transform: "none"}], {duration: 250, easing: MUEVE, id: "mover"});
}
// lista que se vuelve a armar entera: las nuevas entran desde arriba y las que ya estaban bajan a su lugar
const lugares = els => menos.matches ? null : new Map([...els].map(e => [e.dataset.id, e.getBoundingClientRect().top]));
function entrar(els, antes, nuevas) {
  if (!antes?.size) return; let n = 0;
  for (const [e, r] of [...els].map(e => [e, e.getBoundingClientRect()])) {
    const id = e.dataset.id, previo = antes.get(id); if (!seVe(r) && !(previo > -r.height && previo < innerHeight)) continue;
    if (nuevas.has(id)) e.animate([{opacity: 0, transform: "translateY(-12px)"}, {opacity: 1, transform: "none"}], {duration: 250, delay: 100 + Math.min(n++, 5) * 40, easing: SALE, fill: "backwards"});
    else if (previo != null && previo !== r.top) e.animate([{transform: `translateY(${previo - r.top}px)`}, {transform: "none"}], {duration: 250, easing: SALE}); // primero hacen lugar
  }
}
// tabla que se vuelve a armar al filtrar u ordenar: las filas cercanas viajan a su lugar; las nuevas y las que vienen de lejos aparecen, para no dejar huecos
function filtrar(els, antes) {
  if (!antes?.size) return; let n = 0;
  for (const [e, r] of [...els].map(e => [e, e.getBoundingClientRect()])) {
    if (!seVe(r)) continue; const d = antes.get(e.dataset.id) - r.top; // NaN si es nueva
    if (!(Math.abs(d) <= 320)) aparecer(e, Math.min(n++, 8) * 20);
    else if (d) e.animate([{transform: `translateY(${d}px)`}, {transform: "none"}], {duration: 250, easing: MUEVE});
  }
}
function aparecer(e, delay = 0) { if (!menos.matches) e.animate([{opacity: 0, transform: "translateY(6px)"}, {opacity: 1, transform: "none"}], {duration: 200, delay, easing: SALE, fill: "backwards"}); }
// se va y después se saca; mientras tanto no responde
function irse(e, sacar) {
  if (menos.matches) return sacar(); e.inert = true;
  e.animate([{opacity: 1}, {opacity: 0}], {duration: 130, easing: SALE, fill: "forwards"}); setTimeout(sacar, 130); // con reloj propio: si la ventana está tapada, la animación no avanza
}
// barras que crecen desde la izquierda
function crecer(els) { if (menos.matches) return; [...els].filter(e => seVe(e.getBoundingClientRect())).forEach((e, i) => e.animate([{clipPath: "inset(0 100% 0 0)"}, {clipPath: "inset(0)"}], {duration: 280, delay: Math.min(i, 10) * 20, easing: SALE, fill: "backwards"})); }
// la línea de un gráfico se dibuja de izquierda a derecha
function trazar(g) {
  if (menos.matches) return;
  for (const p of g.querySelectorAll("path")) p.animate([{clipPath: "inset(-4px 100% -4px -4px)"}, {clipPath: "inset(-4px)"}], {duration: 500, easing: MUEVE});
}
// el cartel de un aviso entra desde el borde y se frena
function llegar(e) { if (!menos.matches) e.animate([{opacity: 0, transform: "translateX(calc(100% + 24px))"}, {opacity: 1, transform: "none"}], {duration: 420, easing: SALE}); }
// una hoja nueva del calendario entra del lado hacia donde se pasó
function pasar(e, lado) { if (!menos.matches && lado) e.animate([{opacity: 0, transform: `translateX(${lado * 36}px)`}, {opacity: 1, transform: "none"}], {duration: 300, easing: SALE}); }
function saltar(e) { if (!menos.matches) e.animate([{transform: "scale(.8)"}, {transform: "scale(1.12)", offset: .55}, {transform: "none"}], {duration: 260, easing: SALE}); }
// el modo nuevo se abre en círculo desde el botón
function abrirDesde(b, cambio) {
  if (menos.matches || !document.startViewTransition) return cambio();
  const r = document.documentElement, q = b.getBoundingClientRect(), x = q.left + q.width / 2, y = q.top + q.height / 2, radio = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  document.startViewTransition(cambio).ready.then(() => r.animate([{clipPath: `circle(0 at ${x}px ${y}px)`}, {clipPath: `circle(${radio}px at ${x}px ${y}px)`}], {duration: 450, easing: MUEVE, pseudoElement: "::view-transition-new(root)"}), () => {});
}
// ---------- los gráficos se arman la primera vez que se ven ----------
// Un solo lugar para todas las secciones, también las que se agreguen: mira lo que aparece en la página y, si es una barra, una línea, un punto o una caja del mapa, la anima.
// Una vez por visita. Se repite solo si la persona tocó algo y los datos cambiaron; una actualización automática no mueve nada.
const desdeIzq = [{clipPath: "inset(0 100% 0 0)"}, {clipPath: "inset(0)"}], desdeDer = [{clipPath: "inset(0 0 0 100%)"}, {clipPath: "inset(0)"}];
const TIPOS = [ // [qué, cuadros, duración, espera entre uno y otro, tope de la espera]
  [".riel i, .peso-f i, .riel-corto i, .suben-bajan", () => desdeIzq, 520, 35, 420],
  [".via-sector i, .barra-m i", e => e.matches(".menos, .baja i") ? desdeDer : desdeIzq, 520, 30, 420],
  [".barras-anio i", () => [{clipPath: "inset(100% 0 0 0)"}, {clipPath: "inset(0)"}], 560, 45, 500],
  [".lienzo svg path:not(.cola)", e => /none/.test(e.getAttribute("fill") || getComputedStyle(e).fill) ? [{clipPath: "inset(-4px 100% -4px -4px)"}, {clipPath: "inset(-4px)"}] : [{opacity: 0}, {opacity: 0, offset: .55}, {opacity: 1}], 900, 90, 270, MUEVE],
  [".lienzo svg rect", () => [{transform: "scaleY(0)"}, {transform: "none"}], 420, 6, 420],
  [".via-w i, .tramo .via span", e => [{left: "0%", opacity: 0}, {opacity: 1, offset: .2}, {left: e.style.left, opacity: 1}], 700, 35, 420],
  [".lienzo svg circle", () => [{transform: "scale(0)"}, {transform: "none"}], 420, 28, 420],
  [".caja-mapa", () => [{opacity: 0, transform: "scale(.72)"}, {opacity: 1, transform: "none"}], 380, 0, 0]
];
const vistos = new Map(); let toco = 0, junta = 0, ojo = null;
const firma = e => e.getAttribute("style") + (e.getAttribute("d") || "") + (e.getAttribute("height") || "") + (e.dataset.que || "");
function grupoDe(e, k) { const b = e.closest("section, article"), h = b?.querySelector("h3, h2"); return k + "|" + (b?.id || "") + "|" + (h?.textContent || "") + "|" + (e.closest("[data-id], tr, li") ? "lista" : ""); }
function mostrar() {
  junta = 0; if (menos.matches || document.hidden) return;
  const cual = [...document.querySelectorAll("body>article:not([hidden])")]; if (!cual.length) return;
  ojo ||= new IntersectionObserver(l => { for (const x of l) if (x.isIntersecting) { ojo.unobserve(x.target); for (const a of x.target.getAnimations()) if (a.id === "ver") a.play(); } }, {rootMargin: "0px"});
  TIPOS.forEach(([que, cuadros, duration, paso, tope, easing = SALE], k) => {
    const grupos = new Map(); for (const a of cual) for (const e of a.querySelectorAll(que)) { const g = grupoDe(e, k); (grupos.get(g) || grupos.set(g, []).get(g)).push(e); }
    for (const [g, els] of grupos) {
      const f = els.map(firma).join(), antes = vistos.get(g); if (antes === f) continue; vistos.set(g, f);
      if (antes != null && Date.now() - toco > 6000 || els.length > 700 || els[0].getAnimations().length) continue;
      const mapa = que === ".caja-mapa";
      els.forEach((e, i) => {
        const delay = mapa ? (parseFloat(e.style.left) + parseFloat(e.style.top)) / 4 : Math.min(i * paso, tope), a = e.animate(cuadros(e), {duration, delay, easing, fill: "backwards", id: "ver"});
        a.pause(); const quien = e.closest("svg, .lienzo-mapa, .barras-anio, .via-w, .tramo") || e;
        if (quien === e) ojo.observe(e); else { (quien.esperan ||= []).push(a); if (quien.esperan.length === 1) esperar(quien); }
      });
    }
  });
}
const esperar = q => { const o = new IntersectionObserver(l => { if (l.some(x => x.isIntersecting)) { o.disconnect(); for (const a of q.esperan) a.play(); q.esperan = null; } }, {rootMargin: "0px"}); requestAnimationFrame(() => o.observe(q)); };
const juntar = () => { junta ||= requestAnimationFrame(mostrar); };

// ---------- la marca de las subsecciones viaja de una a otra ----------
let marca = null;
function partes() {
  const a = document.querySelector("body>article:not([hidden]) .partes a[aria-current]"); if (!a) { marca = null; return; }
  const r = a.getBoundingClientRect(), n = a.closest(".partes"), de = n.getAttribute("aria-label"), va = marca && marca.de === de && marca.x !== r.left && Math.abs(marca.y - r.top) < 60 && !menos.matches;
  if (va) a.animate([{transform: `translateX(${marca.x - r.left}px) scaleX(${marca.w / r.width})`}, {transform: "none"}], {duration: 320, easing: MUEVE, pseudoElement: "::after"});
  marca = {de, x: r.left, y: r.top, w: r.width};
}
// ---------- la rueda de «cargando» ----------
// 1) Al lado del texto: todo lo que empieza con una de estas palabras lleva la rueda sola, en cualquier sección. Los errores usan las mismas clases, por eso se mira el texto.
const ESPERA = /^\s*(Abriendo|Actualizando|Buscando|Calculando|Cargando|Comparando|Conectando|Consultando|Contando|Enviando|Guardando|Haciendo la cuenta|Ingresando|Juntando|Leyendo|Revisando|Un momento)(?![\p{L}])/iu;
function rueda(e) {
  if (e.nodeType !== 1 || !/^(P|SMALL|SPAN|TD|LI|BUTTON|SUMMARY|DIV|STRONG)$/.test(e.tagName) || e.closest("a, dialog#explicacion, .noticias, .un-titular")) return;
  const t = e.firstChild, si = t?.nodeType === 3 && t.data.length < 260 && ESPERA.test(t.data); if (si !== "gira" in e.dataset) si ? e.dataset.gira = "" : delete e.dataset.gira;
}
function ruedas_(l) { for (const m of l) if (m.type === "characterData") m.target.parentNode && rueda(m.target.parentNode); else if (m.type === "childList") { rueda(m.target); for (const n of m.addedNodes) if (n.nodeType === 1 && !(n instanceof SVGElement)) { rueda(n); for (const h of n.querySelectorAll("p,small,span,td,li,button,summary,div,strong")) rueda(h); } } }
// 2) Sobre el logo: mientras llega lo que la persona pidió al abrir, cambiar de sección o tocar algo. Las actualizaciones automáticas no la prenden.
let pedidos = 0, pidio = Date.now(), prende = 0, desde = 0;
function carga(n) {
  pedidos = Math.max(0, pedidos + n); clearTimeout(prende); const r = document.documentElement, ya = "carga" in r.dataset;
  if (pedidos && !ya) prende = setTimeout(() => { r.dataset.carga = ""; desde = Date.now(); const a = document.querySelector("#aviso-carga"); if (a) a.textContent = "Cargando"; }, 300);
  else if (!pedidos && ya) prende = setTimeout(() => { delete r.dataset.carga; const a = document.querySelector("#aviso-carga"); if (a) a.textContent = ""; }, Math.max(0, 500 - Date.now() + desde)); // que no parpadee
}
const pedirOriginal = window.fetch;
window.fetch = function (...a) {
  const r = pedirOriginal.apply(this, a); if (Date.now() - pidio > 1500) return r;
  carga(1); let listo = false; const fin = () => { if (!listo) { listo = true; carga(-1); } }; r.then(fin, fin); return r;
};
for (const t of ["click", "change", "hashchange"]) addEventListener(t, () => { pidio = Date.now(); }, true);
addEventListener("DOMContentLoaded", () => {
  new MutationObserver(ruedas_).observe(document.body, {childList: true, subtree: true, characterData: true}); ruedas_([{type: "childList", target: document.body, addedNodes: [...document.body.children]}]);
  new MutationObserver(juntar).observe(document.body, {childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"]});
  addEventListener("hashchange", () => { vistos.clear(); toco = 0; juntar(); requestAnimationFrame(partes); }); requestAnimationFrame(partes);
  for (const t of ["click", "change", "input"]) document.addEventListener(t, e => { if (e.target.closest?.("article")) toco = Date.now(); }, true);
});
return {carga, llegar, pasar, cifras, rodar, viva, paletas, reordenar, lugares, entrar, filtrar, aparecer, irse, crecer, trazar, saltar, abrirDesde, menos: () => menos.matches};
})();
