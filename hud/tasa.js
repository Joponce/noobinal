// Qué descuentan los futuros de la tasa de la Fed. La cuenta la hace el servidor (tasa.py); se muestra en Bonos y en la Agenda.
const tasaFed = (() => {
let dato = null, hasta = 0, pidiendo = null;
const p2 = n => num(n, 0, 2) + "%", dia = (d, op) => new Date(d + "T12:00").toLocaleDateString("es-AR", op || {day: "numeric", month: "long"});
const suma = (r, si) => r.prob.reduce((t, [c, p]) => t + (si(c) ? p : 0), 0);
const baja = r => suma(r, c => c < 0), igual = r => suma(r, c => c === 0), sube = r => suma(r, c => c > 0);

// se piden una vez cada 10 minutos aunque las dos pantallas las usen
function traer() {
  if (dato && Date.now() < hasta) return Promise.resolve(dato);
  return pidiendo ||= (async () => {
    try { const r = await fetch("/api/tasa"), d = await r.json(); if (!r.ok) throw new Error(d.error); dato = d; hasta = Date.now() + 6e5; return d; }
    finally { pidiendo = null; }
  })();
}
// "86% de que suba y 14% de que siga igual"
function frase(d) {
  const r = dato?.reuniones.find(x => x.dia === d); if (!r) return "";
  const l = [[sube(r), "suba"], [igual(r), "siga igual"], [baja(r), "baje"]].filter(x => x[0]).sort((a, b) => b[0] - a[0]);
  return "Los futuros descuentan " + l.map(([p, t]) => `${p}% de que ${t}`).join(" y ") + ".";
}
function pintar(caja, d) {
  const [r, ...resto] = d.reuniones, partes = [conTermino("h3", "", "Qué espera el mercado de la Fed")];
  partes.push(crear("p", "chico", `La tasa de la Reserva Federal está entre ${p2(d.tasa.desde)} y ${p2(d.tasa.hasta)}. Para la próxima reunión, el ${dia(r.dia)}, los futuros descuentan:`));
  const b = crear("div", "votos probables"), filas = new Map([[-.25, 0], [0, 0], [.25, 0], ...r.prob]);
  for (const [c, p] of [...filas].sort((x, y) => y[0] - x[0])) {
    const f = crear("div"), riel = crear("span", "riel"), barra = crear("i"); barra.style.width = p + "%"; if (p) riel.append(barra);
    f.append(crear("span", "", c ? `${c > 0 ? "Sube" : "Baja"} ${num(Math.abs(c))}` : "Sigue igual"), riel, crear("b", "", p + "%")); b.append(f);
  }
  partes.push(b);
  if (resto.length) {
    const t = crear("table", "lista-bonos"), h = crear("tr"), cabeza = crear("thead"), cuerpo = crear("tbody"), c = crear("div", "caja-tabla");
    for (const [x] of [["Reuniones siguientes"], ["Sube"], ["Sigue igual"], ["Baja"], ["Tasa esperada"], ["Desde hoy"]]) { const th = conTermino("th", "", x); th.scope = "col"; h.append(th); }
    cabeza.append(h);
    for (const x of resto) {
      const tr = crear("tr"), th = crear("th", "", dia(x.dia, {day: "numeric", month: "long", year: "numeric"})); th.scope = "row"; tr.append(th);
      const s = Math.round(x.cambio * 100); for (const v of [sube(x) + "%", igual(x) + "%", baja(x) + "%", num(x.tasa) + "%", s ? (s > 0 ? "+" : "−") + num(Math.abs(s) / 100) : "igual"]) tr.append(crear("td", "", v)); cuerpo.append(tr);
    }
    t.append(cabeza, cuerpo); c.append(t); partes.push(c);
  }
  partes.push(crear("p", "chico", `Cálculo propio con los futuros de la tasa en la Bolsa de Chicago (precios de Yahoo, al ${new Date(d.hora * 1000).toLocaleDateString("es-AR", {day: "numeric", month: "numeric"})}). Es lo que hoy se paga por apostar a cada resultado, no un pronóstico, y cambia todos los días. La tasa efectiva es de ${num(d.tasa.tasa)}%, según la Reserva Federal de Nueva York.`));
  caja.replaceChildren(...partes);
}
function seccion() {
  const s = crear("section", "grupo-bonos espera-fed");
  if (dato) pintar(s, dato); else s.append(crear("h3", "", "Qué espera el mercado de la Fed"), crear("p", "chico", "Haciendo la cuenta con los futuros…"));
  traer().then(d => pintar(s, d), () => { if (!dato) s.replaceChildren(crear("h3", "", "Qué espera el mercado de la Fed"), crear("p", "chico", "Los futuros de la tasa no responden en este momento.")); });
  return s;
}
return {traer, frase, seccion};
})();
