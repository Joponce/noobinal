// La watch list: los datos y la estrella que agrega y quita, comunes a todas las secciones. La guarda el servidor (seguidas.py); la pantalla está en watch.js.
const watchList = (() => {
let empresas = [], lista = [], error = ""; // empresas: una vez cada una, con la acción original, para filtrar. lista: cada instrumento como se eligió
const ESTRELLA = "<svg viewBox='0 0 16 16' aria-hidden='true'><path d='M8 1.7l1.9 4 4.4.6-3.2 3 .8 4.4L8 11.6l-3.9 2.1.8-4.4-3.2-3 4.4-.6z'/></svg>";
const de = s => empresas.find(x => x.s === s || x.como.includes(s));
const tiene = s => lista.some(x => x.s === s);
function recibir(d) { empresas = d.mias; lista = d.lista; document.dispatchEvent(new CustomEvent("watch-list")); }

async function cargar() { try { const r = await fetch("/api/watch"); if (r.ok) recibir(await r.json()); } catch {} }
async function cambiar(d) { // devuelve si se pudo
  error = "";
  try {
    const r = await fetch("/api/watch", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(d)}), x = await r.json();
    if (r.ok) { recibir(x); return true; } error = x.error;
  } catch { error = "No se pudo guardar: Noobinal no responde"; }
  document.dispatchEvent(new CustomEvent("watch-list")); return false;
}

// La estrella. `texto`: lleva las palabras al lado. `exacto`: mira ese instrumento y no la empresa, que puede estar por su CEDEAR
function boton(s, nombre, {texto = false, exacto = false} = {}) {
  const b = crear("button", "seguir" + (texto ? " enlace" : "")), esta = () => exacto ? tiene(s) : !!de(s); b.type = "button"; b.innerHTML = ESTRELLA;
  const t = crear("span"); if (texto) b.append(t);
  b.repintar = () => {
    const x = esta(); b.setAttribute("aria-pressed", x);
    t.textContent = x ? "En tu watch list" : "Agregar a la watch list"; b.title = x ? "Quitar de la watch list" : "Agregar a la watch list";
    if (!texto) b.setAttribute("aria-label", nombre + ": " + t.textContent.toLowerCase());
  };
  b.onclick = async () => { const suma = !esta(); if (!await cambiar(suma ? {agregar: [[s, nombre]]} : {quitar: [s], exacto})) { b.title = error; if (texto) t.textContent = error; } else if (suma) mover.saltar(b.querySelector("svg")); };
  b.repintar(); return b;
}
document.addEventListener("watch-list", () => document.querySelectorAll(".seguir").forEach(b => b.repintar()));
// lleva a la sección, desde las otras que la usan de filtro
function enlace(clase = "") { const a = crear("a", ("enlace " + clase).trim()); a.href = "#watchlist"; a.repintar = () => { a.textContent = empresas.length ? "Ver la watch list" : "Armar la watch list"; }; a.repintar(); return a; }
return {cargar, cambiar, recibir, boton, enlace, ESTRELLA, de, tiene, get error() { return error; }, get lista() { return lista; }, get cantidad() { return empresas.length; }, get empresas() { return empresas; }};
})();
watchList.cargar();
