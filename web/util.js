// Ayudas para construir la página. Todo texto entra como nodo de texto, nunca como HTML.

export const $ = (selector, raiz = document) => raiz.querySelector(selector);
export const $$ = (selector, raiz = document) => [...raiz.querySelectorAll(selector)];

function armar(elemento, atributos, hijos) {
  for (const [clave, valor] of Object.entries(atributos || {})) {
    if (clave.startsWith("on")) elemento.addEventListener(clave.slice(2), valor);
    else if (valor === true) elemento.setAttribute(clave, "");
    else if (valor !== false && valor != null) elemento.setAttribute(clave, valor);
  }
  elemento.append(...hijos.flat(Infinity).filter((h) => h != null && h !== false));
  return elemento;
}
export const el = (nombre, atributos, ...hijos) => armar(document.createElement(nombre), atributos, hijos);
export const svg = (nombre, atributos, ...hijos) =>
  armar(document.createElementNS("http://www.w3.org/2000/svg", nombre), atributos, hijos);

export const numero = (v) => v == null ? "No definido"
  : typeof v === "number" ? v.toLocaleString("es-PE", { maximumSignificantDigits: Math.abs(v) >= 1000 ? 7 : 4 }) : v;
export const porcentaje = (v) => `${(v * 100).toLocaleString("es-PE", { maximumFractionDigits: 1 })} %`;
export const fecha = (texto) => new Date(texto).toLocaleString("es-PE", { dateStyle: "medium", timeStyle: "short" });

export function tabla(encabezados, filas, clase = "") {
  return el("div", { class: "tabla" }, el("table", { class: clase },
    el("thead", null, el("tr", null, encabezados.map((h) =>
      h instanceof Node ? h : el("th", { scope: "col", class: h.num && "num" }, h.texto ?? h)))),
    el("tbody", null, filas)));
}
export const celdaNum = (v) => el("td", { class: "num" }, numero(v));

export function mostrarError(caja, error) {
  caja.className = "mensaje";
  caja.replaceChildren(error.message);
  if (error.errores?.length) {
    caja.append(el("ul", null, error.errores.map((e) => el("li", null, el("strong", null, e.campo), ": ", e.detalle))));
  }
  caja.hidden = false;
}

/** Ejecuta una acción bloqueando los botones y mostrando el error donde corresponde. */
export async function conEspera(contenedor, accion) {
  const caja = $(".mensaje", contenedor);
  const botones = $$("button", contenedor);
  caja.hidden = true;
  botones.forEach((b) => { b.disabled = true; });
  const aviso = setTimeout(() => {
    caja.className = "mensaje espera";
    caja.textContent = "El servidor está tardando. Si estaba inactivo, puede demorar cerca de un minuto en responder.";
    caja.hidden = false;
  }, 5000);
  try {
    const salida = await accion();
    caja.hidden = true;
    return salida;
  } catch (error) {
    mostrarError(caja, error);
    return undefined;
  } finally {
    clearTimeout(aviso);
    botones.forEach((b) => { b.disabled = false; });
  }
}

export function confirmar(titulo, texto, accion) {
  const dialogo = $("#dialogo-confirmar");
  $("h2", dialogo).textContent = titulo;
  $("p", dialogo).textContent = texto;
  $(".peligro", dialogo).textContent = accion;
  dialogo.returnValue = "no";
  dialogo.showModal();
  return new Promise((listo) => {
    dialogo.addEventListener("close", () => listo(dialogo.returnValue === "si"), { once: true });
  });
}
