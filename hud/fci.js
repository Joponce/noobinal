// Ficha de un fondo común argentino (fci.py): cuánto ganó, cuánto cobra y cómo se entra y se sale. Dirección: #fci/575
const hojaFci = (() => {
const p = (t, c = "") => crear("p", c, t), fuerte = t => crear("strong", "", t), pc = n => signo(n), M = m => (MONEDA[m === "USB" ? "USD" : m] || m) + "\u00a0", dia = (t, op = {day: "numeric", month: "long", year: "numeric"}) => new Date(t + "T12:00Z").toLocaleDateString("es-AR", {timeZone: "UTC", ...op});
const TIPO = { // [cómo se nombra, qué hace con la plata]
  acciones: ["de acciones", "Compra sobre todo acciones. Puede subir o bajar mucho en poco tiempo."], bonos: ["de bonos", "Compra sobre todo bonos y letras (renta fija). Suele moverse menos que uno de acciones, pero también puede bajar."],
  mixto: ["mixto", "Mezcla acciones, bonos y plazos fijos, según lo que decida quien lo administra."], dinero: ["de mercado de dinero", "Pone la plata en plazos fijos y cuentas que pagan interés (money market). Es el tipo que menos se mueve, y muchas billeteras usan uno para pagar por el saldo."],
  pymes: ["pyme", "Compra sobre todo deuda de empresas chicas y medianas: cheques, pagarés y bonos."], infraestructura: ["de infraestructura", "Financia obras y empresas de energía, transporte y construcción."], total: ["de retorno total", "Puede cambiar de tipo de inversión cuando quien lo administra lo decida, buscando un resultado y no un sector."],
  asg: ["sustentable", "Compra bonos y acciones elegidos por su efecto ambiental y social."], rg900: ["de un régimen especial", "Está hecho según una regla particular de la Comisión Nacional de Valores (RG 900)."], cerrado: ["cerrado", "Tiene una cantidad fija de partes: por lo general no se puede retirar la plata cuando uno quiere."]};
const PLAZO = {Cor: "Corto plazo", Med: "Mediano plazo", Lar: "Largo plazo", Flex: "Flexible"}, REGION = {Arg: "Argentina", Glo: "Todo el mundo", Latam: "América Latina", Bra: "Brasil", Eeuu: "Estados Unidos", Eur: "Europa"};

async function pintar(cont, id, vive, volver) {
  const cab = crear("div", "titular"); cab.append(volver); cont.replaceChildren(cab, p("Buscando el fondo…", "cargando")); let d, falla = "", no = false;
  try { const r = await fetch("/api/fci?id=" + encodeURIComponent(id)); d = await r.json(); if (!r.ok) { falla = d.error; no = r.status === 404; d = null; } } catch { falla = SIN_HUD; }
  if (!vive()) return; if (d) { armar(cont, cab, d); return; }
  const b = crear("button", "principal", "Reintentar"); b.onclick = () => pintar(cont, id, vive, volver); cont.replaceChildren(cab, p(falla + ".", "cargando"), ...(no ? [] : [b]));
}
function lista(pares) { const dl = crear("dl", "datos una"); for (const [n, v, k] of pares) if (v) { const x = crear("div"); x.append(k ? conTermino("dt", "", n, k) : crear("dt", "", n), crear("dd", "", v)); dl.append(x); } return dl; }
function armar(cont, cab, d) {
  const pesos = d.m === "ARS", mon = pesos ? "en pesos" : "en dólares", [de, hace] = TIPO[d.tipo] || ["común", ""], n = crear("div"), v = crear("div", "vivo " + (d.dia > 0 ? "sube" : d.dia < 0 ? "baja" : "")), g = crear("div", "grande"), c = crear("div", "cambio");
  n.append(crear("h2", "", d.n), crear("div", "donde", `Fondo común argentino ${de}, ${mon}`)); const acc = crear("div", "acciones-ficha"), s0 = "FCI:" + d.id, ap = crear("a", "enlace", "Agregar a mi portafolio"); ap.href = "#portafolio"; ap.onclick = () => cargarCompra({s: s0, nombre: d.n, moneda: pesos ? "ARS" : "USD", clases: d.clases.map(x => ["FCI:" + x.id, x.n.replace(d.base, "").replace(/^[\s–-]+/, "") || "Única", x.n])}); acc.append(watchList.boton(s0, d.n, {texto: true, exacto: true}), ap); n.append(acc); g.append(crear("i", "", M(d.m).trim()), num(d.valor, 2, Math.abs(d.valor) < 10 ? 4 : 2));
  if (d.dia != null) c.append(crear("b", "", d.dia > 0 ? "▲ " : d.dia < 0 ? "▼ " : ""), crear("strong", "", pc(d.dia)), " en el último día, "); c.append(termino("valor de una parte", "cuotaparte"), ` al ${dia(d.fecha, {day: "numeric", month: "numeric", year: "numeric"})}`); v.append(g, c); cab.append(n, v);
  const h = crear("div", "hoja bono"), f = p("", "frase-dividendo"), vieja = Date.now() - new Date(d.fecha) > 12 * 864e5;
  if (d.doce != null) {
    f.append("En los últimos doce meses ", fuerte(d.doce >= 0 ? `ganó ${num(d.doce, 1, 1)}%` : `perdió ${num(-d.doce, 1, 1)}%`), ` ${mon}.`);
    if (d.inflacion) f.append(" La inflación de los doce meses hasta " + dia(d.inflacion.hasta + "-15", {month: "long"}) + " fue de ", fuerte(num(d.inflacion.p, 1, 1) + "%"), d.doce >= d.inflacion.p ? ": le ganó." : ": quien lo tuvo perdió poder de compra.");
  } else f.append("Este fondo todavía no tiene doce meses de historia."); if (hace) f.append(" " + hace);
  const otro = d.venta ? p(`Se vende como «${d.venta}». En el registro oficial se llama «${d.oficial}».`, "chico") : null;
  const dos = crear("div", "dos"), izq = crear("div"), der = crear("div"), a = crear("section", "comparacion"), filas = [["Este mes", "mes"], ["En " + dia(d.fecha, {year: "numeric"}), "anio"], ["En doce meses", "doce"]].filter(([, k]) => d[k] != null);
  a.append(conTermino("h3", "", "Cuánto ganó", "gano-fondo"));
  if (filas.length) a.append(DIV.tabla([["Plazo"], ["Este fondo"], ...(d.medio.doce != null || d.medio.mes != null ? [["El del medio", "medio-fondos"]] : [])], filas.map(([t, k]) => [t, crear("span", d[k] > 0 ? "sube" : d[k] < 0 ? "baja" : "", pc(d[k])), ...(d.medio.doce != null || d.medio.mes != null ? [d.medio[k] == null ? "—" : pc(d.medio[k])] : [])])),
    p((d.medio.mes != null ? `El del medio sale de ${num(d.pares, 0, 0)} fondos argentinos del mismo tipo y moneda. ` : "") + "Ya están descontados los costos del fondo. Lo que ganó antes no dice lo que va a ganar.", "aviso")); else a.append(p("La planilla no trae sus resultados."));
  izq.append(a);
  if (d.clases.length > 1) {
    const s = crear("section", "comparacion"); s.append(conTermino("h3", "", "Las clases de este fondo", "clases-fondo"), DIV.tabla([["Clase"], ["Cobra por año", "costo-fci"], ["Doce meses"], ["Mínimo"]], d.clases.map(x => { const t = x.n.replace(d.base, "").replace(/^[\s–-]+/, "") || x.n; let q = fuerte(t + " (esta)"); if (x.id !== d.id) { q = crear("a", "", t); q.href = "#fci/" + x.id; }
      return [q, x.cuesta == null ? "—" : num(x.cuesta, 2, 2) + "%", x.doce == null ? "—" : pc(x.doce), x.minimo > 1 ? M(x.m) + num(x.minimo, 0, 0) : "—"]; })), p("Todas invierten en lo mismo. Las que cobran menos suelen pedir más plata o ser solo para empresas.", "aviso")); izq.append(s);
  }
  const s = crear("section"); s.append(conTermino("h3", "", "Cuánto cobra", "costo-fci"));
  if (d.cuesta != null) { const t = p(""); t.append(fuerte(num(d.cuesta, 2, 2) + "% por año"), `: ${M(d.m)}${num(d.cuesta * (pesos ? 1000 : 10), pesos ? 0 : 2, 2)} por cada ${M(d.m)}${pesos ? "100.000" : "1.000"}. Ya está descontado del valor.`); if (d.medio.cuesta != null) t.append(` El del medio de su tipo cobra ${num(d.medio.cuesta, 2, 2)}%.`); if (d.exito) t.append(" Además cobra una parte de lo que gana si supera una meta."); s.append(t); } else s.append(p("La planilla no dice cuánto cobra."));
  if (d.entrar > 0 || d.salir > 0) s.append(p([d.entrar > 0 ? `Cobra ${num(d.entrar, 2, 2)}% al entrar` : "", d.salir > 0 ? `${d.entrar > 0 ? "c" : "C"}obra ${num(d.salir, 2, 2)}% al salir` : ""].filter(Boolean).join(" y ") + ".", "chico")); der.append(s);
  const o = crear("section"), retiro = d.plazo == null || d.plazo > 90 ? null : d.plazo === 0 ? "En el día" : d.plazo === 1 ? "Al día hábil siguiente" : `A los ${num(d.plazo, 0, 0)} días hábiles`;
  o.append(conTermino("h3", "", "El fondo", "fondo-comun"), lista([["Cobrás al retirar", retiro, "rescate"], ["Compra mínima", d.minimo > 1 ? M(d.m) + num(d.minimo, 0, 0) : null], ["Plata que maneja", plataGrande(d.patrimonio, d.m === "USB" ? "USD" : d.m), "patrimonio-fondo"], ["Invierte en", REGION[d.region]], ["Pensado para", PLAZO[d.horizonte]], ["Calificación", d.nota && d.nota !== "NA" ? d.nota : null, "nota-fondo"], ["Lo administra", d.gerente], ["Guarda la plata", d.depositaria, "depositaria"]])); der.append(o);
  dos.append(izq, der); h.append(f, ...(otro ? [otro] : []), ...(vieja ? [p(`Atención: el último valor informado es del ${dia(d.fecha)}.`, "chico")] : []), dos, p("Datos de la planilla diaria de la Cámara Argentina de Fondos (CAFCI), que no dice qué compró cada fondo: eso lo publica quien lo administra. Es informativo, no una recomendación de compra o venta.", "aviso"));
  cont.replaceChildren(cab, h); document.title = d.n + " | Noobinal";
}
return {pintar};
})();
