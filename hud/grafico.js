// Un gráfico de líneas en el tiempo, para la tendencia de cada ficha y el clima del mercado.
// graficoLineas(lugar, {filas: [[fecha, v1, v2…]], series: [[nombre, columna, color, clave, cortada]], fecha: f => texto, numero: v => texto, …})
const graficoLineas = (() => {
const SVG = "http://www.w3.org/2000/svg";
const svg = (tag, attrs, texto) => { const e = document.createElementNS(SVG, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (texto != null) e.textContent = texto; return e; };
const paso = (min, max, n) => { const bruto = (max - min) / n || 1, mag = 10 ** Math.floor(Math.log10(bruto)); return [1, 2, 2.5, 5, 10].find(k => k * mag >= bruto * .999) * mag; };
// `lineas`: valores donde va una referencia más marcada. `rango`: [mínimo, máximo] si es fijo. `marcas`: valores del eje si no los elige solo
return (l, {filas, series, fecha, corta, numero, lineas = [], rango, marcas, alto: H = 230, descripcion}) => {
  const vivas = series.filter(([, k]) => filas.some(q => q[k] != null)), vs = filas.flatMap(q => vivas.map(([, k]) => q[k])).filter(v => v != null);
  if (filas.length < 2 || !vs.length) return;
  const W = Math.max(280, l.clientWidth), min = Math.min(...vs), max = Math.max(...vs), aire = (max - min) * .06 || Math.abs(max) * .01 || 1, [a, b] = rango || [min - aire, max + aire], p = paso(a, b, 6), dec = Math.max(0, Math.min(6, -Math.floor(Math.log10(p) + 1e-9) + (p / 10 ** Math.floor(Math.log10(p)) % 1 ? 1 : 0)));
  const eje = marcas || Array.from({length: Math.floor(b / p + 1e-9) - Math.ceil(a / p - 1e-9) + 1}, (_, i) => (Math.ceil(a / p - 1e-9) + i) * p), menos = t => t.replace("-", "−"), rotulo = v => menos(numero ? numero(v, dec) : num(v, dec, dec));
  const der = Math.max(...eje.map(v => rotulo(v).length)) * 8 + 12, w = W - der, x = k => k / (filas.length - 1) * w, y = v => H - (v - a) / (b - a) * H;
  const g = svg("svg", {viewBox: `0 0 ${W} ${H + 24}`, height: H + 24, role: "img", "aria-label": descripcion});
  for (const v of eje) g.append(svg("line", {x1: 0, x2: w, y1: y(v), y2: y(v), class: lineas.includes(v) ? "guia marcada" : "guia"}), svg("text", {x: w + 8, y: Math.max(10, Math.min(H, y(v) + 4))}, rotulo(v)));
  const n = Math.max(1, Math.min(5, Math.floor(w / 100))); for (let k = 0; k <= n; k++) { const j = Math.round(k / n * (filas.length - 1)); g.append(svg("text", {x: x(j), y: H + 22, "text-anchor": k === 0 ? "start" : k === n ? "end" : "middle"}, corta(filas[j][0]))); }
  for (const [, k, c, , cortada] of [...vivas].reverse()) g.append(svg("path", {...(cortada ? {"stroke-dasharray": "5 4"} : {}), d: "M" + filas.map((q, i) => q[k] == null ? null : x(i).toFixed(1) + "," + y(q[k]).toFixed(1)).filter(Boolean).join("L"), fill: "none", stroke: c, "stroke-width": 2, "stroke-linejoin": "round"}));
  const cruz = svg("line", {y1: 0, y2: H, class: "cruz"}), globo = crear("div", "globo"), ley = crear("div", "leyenda"); g.append(cruz);
  if (vivas.length > 1) for (const [t, , c, clave] of vivas) { const e = crear("span"), i = crear("i"); i.style.background = c; e.append(i, clave ? termino(t, clave) : t); ley.append(e); }
  const valor = v => menos(numero ? numero(v, dec + 1) : num(v, 2, Math.abs(v) < 5 ? 4 : 2));
  const mostrar = e => {
    const r = g.getBoundingClientRect(), k = Math.max(0, Math.min(filas.length - 1, Math.round((e.clientX - r.left) / r.width * W / w * (filas.length - 1)))), q = filas[k];
    cruz.setAttribute("x1", x(k)); cruz.setAttribute("x2", x(k)); globo.replaceChildren(crear("strong", "", fecha(q[0])), ...vivas.filter(([, s]) => q[s] != null).map(([t, s]) => crear("div", "", `${t}: ${valor(q[s])}`)));
    globo.style.left = Math.max(0, Math.min(W - globo.offsetWidth, x(k) + (x(k) > w / 2 ? -globo.offsetWidth - 14 : 14))) + "px"; cruz.style.visibility = globo.style.visibility = "visible";
  };
  g.addEventListener("pointermove", mostrar); g.addEventListener("pointerdown", mostrar); g.addEventListener("pointerleave", () => { cruz.style.visibility = globo.style.visibility = "hidden"; });
  l.replaceChildren(...vivas.length > 1 ? [ley] : [], g, globo);
};
})();
