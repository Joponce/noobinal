// Cuenta de Google: lo mismo en la computadora y en el celular. Las reglas de cómo se junta, en nube.py; en la app de Android, la ventana de Google la abre NoobinalApp.entrarGoogle.
function partesAparatos(cual) { // en la app no hay otro celular que vincular
  if (EN_APP) return ""; const n = crear("nav", "partes"); n.setAttribute("aria-label", "Partes de tu cuenta y tu celular");
  for (const [h, t] of [["#google", "Cuenta de Google"], ["#celular", "Usar en el celular"]]) { const a = crear("a", "", t); a.href = h; if (h === cual) a.setAttribute("aria-current", "page"); n.append(a); }
  return n;
}
const verNube = (() => {
const caja = $("#nube"), p = (t, c = "") => crear("p", c, t); let info = null, antes = null, abierta = false, reloj = null, turno = 0, error = "", escrito = "", ocupado = false, cartel = "", url = "";
const boton = (t, f, c = "enlace") => { const b = crear("button", c, t); b.type = "button"; b.onclick = f; b.dataset.foco = t; b.disabled = ocupado; return b; };
const PUENTE = window.NoobinalApp?.entrarGoogle;
async function hacer(que, mas) {
  if (ocupado) return; ocupado = true; error = ""; pintar(true);
  try { const r = await fetch("/api/google", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({que, ...mas})}), d = await r.json(); if (!r.ok) throw new Error(d.error); if (d.url) { url = d.url; info = {...info, esperando: true, no_entro: null}; } else { info = d; url = ""; } }
  catch (e) { error = (e instanceof TypeError ? SIN_HUD : e.message) + "."; }
  ocupado = false; pintar(true);
}
function conectar() {
  if (!EN_APP) { hacer("entrar"); return; }
  error = ""; window.volvioGoogle = (bien, que) => { if (bien) hacer("conectar"); else { error = que; pintar(true); } }; window.NoobinalApp.entrarGoogle(); // la ventana de Android avisa por acá
}
function pedirCodigo() { // solo en la computadora y una sola vez: en la app, Google reconoce a Noobinal por su firma
  const f = crear("form", "correo-sec"), fila = crear("div", "fila-correo"), l = crear("label", "", "Código"), i = crear("input"), b = crear("button", "principal", ocupado ? "Probando…" : "Guardar"), que = crear("p");
  que.append("Para conectar esta computadora hace falta un ", termino("código de conexión", "codigo-google"), ". Te lo pasa quien te compartió Noobinal y se carga una sola vez."); i.required = true; i.maxLength = 600; i.autocomplete = "off"; i.spellcheck = false; i.id = "codigo-google"; i.dataset.foco = "codigo"; i.value = escrito; i.oninput = () => escrito = i.value; l.htmlFor = i.id; b.disabled = ocupado;
  fila.append(l, i, b); f.append(que, fila); f.onsubmit = async e => { e.preventDefault(); await hacer("codigo", {codigo: i.value}); if (!error) escrito = ""; }; return f;
}
const hace = s => s < 60 ? "hace un momento" : s < 120 ? "hace un minuto" : s < 3600 ? `hace ${Math.floor(s / 60)} minutos` : "hace más de una hora";
const cuanto = (n, uno, varios) => n === 1 ? "1 " + uno : `${n} ${varios}`;
function estado() {
  if (info.falla === "volver") return "";
  if (info.falla === "red") return "Sin conexión con Google. Podés seguir usando Noobinal: los cambios se mandan solos cuando vuelva.";
  if (info.falla) return "Google no responde bien en este momento. Seguimos probando; tus datos de este aparato están bien.";
  return info.al_dia == null ? "Buscando lo que guardaste en tus otros aparatos…" : `Todo al día, revisado ${hace(info.al_dia)}.`;
}
function pintar(seguro) {
  if (!seguro && explica.apretado()) return; const v = JSON.stringify([info && {...info, al_dia: info.al_dia == null ? null : hace(info.al_dia)}, error, ocupado, url]); if (v === cartel) return; cartel = v;
  const foco = caja.contains(document.activeElement) ? document.activeElement.dataset.foco : null, cab = crear("div", "cab-movidas"), n = [cab];
  cab.append(partesAparatos("#google"), conTermino("h2", "", "Cuenta de Google", "cuenta-google"), p("El mismo portafolio, la misma watch list, los mismos avisos de precio y las mismas columnas en la computadora y en el celular. Lo que cambiás en uno aparece en el otro."));
  const mal = t => { const e = p(t, "falla"); e.setAttribute("role", "alert"); n.push(e); };
  if (error) mal(error);
  if (!info) { if (!error) n.push(p("Un momento…", "cargando")); }
  else if (!info.lista || EN_APP && !PUENTE) n.push(p(EN_APP ? "Para usar tu cuenta hace falta la versión nueva de la app." : "Todavía no está disponible en esta versión."));
  else if (!info.activa || info.falla === "volver") {
    if (info.activa) mal(`Google pide que vuelvas a entrar con ${info.correo}. Tus datos de este aparato están bien.`);
    if (info.no_entro && !info.esperando) mal(info.no_entro + ".");
    if (info.falta_codigo) n.push(pedirCodigo());
    else if (info.esperando && !EN_APP) { const q = p("Se abrió tu navegador. Elegí ahí tu cuenta y aceptá el permiso: esta pantalla sigue sola. "); q.setAttribute("role", "status"); if (url) { const a = crear("a", "enlace", "¿No se abrió? Tocá acá"); a.href = url; a.target = "_blank"; a.rel = "noopener"; q.append(a); } n.push(q, boton("Empezar de nuevo", conectar)); }
    else n.push(boton(info.activa ? "Volver a entrar" : "Conectar con Google", conectar, "principal"));
    if (!info.activa) n.push(p("Tu contraseña la escribís solo en la página de Google: Noobinal no la ve. Al conectar no se borra nada: lo que ya cargaste acá se suma a lo que haya en la cuenta.", "aviso"));
  } else {
    // la tilde se dibuja solo al conectar
    const c = p("", "conectado" + (antes === false ? " recien-conectado" : "")), e = p(estado()); c.innerHTML = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 10.5l4 4 8-9"/></svg>'; c.append("Conectado con ", crear("strong", "", info.correo), "."); e.setAttribute("role", "status"); n.push(c, e);
    const l = info.cuantas; n.push(p(`Se comparten ${cuanto(l.compras, "compra", "compras")}, ${cuanto(l.watch, "instrumento", "instrumentos")} de la watch list y ${cuanto(l.avisos, "aviso de precio", "avisos de precio")}.`));
    const pie = crear("p", "acciones-celular"); pie.append(boton("Revisar ahora", () => hacer("ya")), boton("Desconectar este aparato", () => hacer("salir"))); n.push(pie, p("Si lo desconectás, no se borra nada: ni acá, ni en la cuenta, ni en tus otros aparatos.", "aviso"));
  }
  if (info?.lista) {
    const s = crear("section"), d = crear("a", "enlace", "los permisos de tu cuenta"); d.href = "https://myaccount.google.com/connections"; d.target = "_blank"; d.rel = "noopener";
    const q = p("Tus datos van de este aparato a tu propio Google Drive, a una carpeta oculta que usa solo Noobinal. No puede ver tus otros archivos, y quien hizo Noobinal no recibe nada. Podés quitarle el permiso cuando quieras en "); q.append(d, ".");
    s.append(crear("h3", "", "Qué se guarda en Google"), q, p(EN_APP ? "El correo que cargaste para la SEC queda solo en este celular." : "La cuenta de IOL, el correo de la SEC y los celulares vinculados quedan solo en esta computadora.")); n.push(s);
  }
  if (info?.lista) antes = info.activa; caja.replaceChildren(...n); if (foco) (caja.querySelector(`[data-foco="${CSS.escape(foco)}"]`) || caja.querySelector("button"))?.focus({preventScroll: true});
}
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno;
  try { const r = await fetch("/api/google"), d = await r.json(); if (mio !== turno || ocupado) return; if (!r.ok) throw 0; info = d; if (!d.esperando) url = ""; if (error === SIN_HUD + ".") error = ""; } catch { if (mio !== turno) return; error = SIN_HUD + "."; }
  finally { if (abierta && mio === turno) { pintar(); reloj = setTimeout(vuelta, 2000); } }
}
ev.addEventListener("google", () => { watchList.cargar(); repasarPortafolio(); }); // llegaron cambios de otro aparato; las columnas y los avisos llegan solos
return ver => {
  if (ver === abierta) return; abierta = ver; caja.hidden = !ver; clearTimeout(reloj); turno++; if (!ver) return;
  if (EN_CELULAR && !EN_APP) { caja.replaceChildren(crear("h2", "", "Cuenta de Google"), p("Este celular muestra lo de tu computadora, así que ya ves lo mismo en los dos. La cuenta de Google se maneja desde la computadora.")); return; }
  error = ""; cartel = ""; antes = null; pintar(true); vuelta();
};
})();
