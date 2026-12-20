// Navegación, formularios y sesión.
import { ErrorAPI, llamar, sesion, urlDocs } from "./api.js";
import { aNumero, leerNuevas, leerTabla } from "./csv.js";
import { describirParametros, informe, TIPOS } from "./resultados.js";
import { $, $$, confirmar, conEspera, el, fecha, mostrarError, tabla } from "./util.js";

const POR_PAGINA = 20;
const form = $("#form-analisis");
const resultado = $("#resultado");
const resultadoVacio = resultado.innerHTML;
const esAdmin = () => sesion.leer()?.usuario.rol === "administrador";
const exigir = (condicion, campo, detalle) => {
  if (!condicion) throw new ErrorAPI("Revise los datos ingresados", [{ campo, detalle }]);
};

// --- Sesión ---

function mostrarAcceso(aviso) {
  $("#aplicacion").hidden = true;
  $("#acceso").hidden = false;
  $$("dialog[open]").forEach((d) => d.close());
  resultado.innerHTML = resultadoVacio;      // no dejar datos de la cuenta anterior
  form.reset();
  actualizarColumnas();
  if (aviso) mostrarError($("#form-login .mensaje"), new Error(aviso));
}

function entrar() {
  const { usuario } = sesion.leer();
  $("#acceso").hidden = true;
  $("#aplicacion").hidden = false;
  $("#cuenta-nombre").textContent = `${usuario.nombre} (${usuario.rol})`;
  $$("[data-admin]").forEach((e) => { e.hidden = !esAdmin(); });
  navegar();
}

async function iniciarSesion(usuario, contrasena) {
  const { resultados: r } = await llamar("POST", "/login", { usuario, contrasena });
  sesion.guardar({ token: r.token_acceso, usuario: r.usuario });
  history.replaceState(null, "", "#analizar");
  entrar();
}

$("#form-login").addEventListener("submit", (e) => {
  e.preventDefault();
  const f = e.target;
  conEspera(f, async () => {
    exigir(f.usuario.value.trim(), "Usuario", "Escriba su usuario");
    exigir(f.contrasena.value, "Contraseña", "Escriba su contraseña");
    await iniciarSesion(f.usuario.value, f.contrasena.value);
    f.reset();
  });
});

$("#form-registro").addEventListener("submit", (e) => {
  e.preventDefault();
  const f = e.target;
  conEspera(f, async () => {
    exigir(f.nombre.value.trim(), "Nombre", "Escriba su nombre");
    exigir(f.contrasena.value.length >= 8, "Contraseña", "Debe tener al menos 8 caracteres");
    const datos = { nombre: f.nombre.value, usuario: f.usuario.value, contrasena: f.contrasena.value };
    await llamar("POST", "/registro", datos);
    await iniciarSesion(datos.usuario, datos.contrasena);
    f.reset();
  });
});

$$("[data-mostrar]").forEach((b) => b.addEventListener("click", () => {
  $("#form-login").hidden = b.dataset.mostrar !== "form-login";
  $("#form-registro").hidden = b.dataset.mostrar !== "form-registro";
  $(`#${b.dataset.mostrar} input`).focus();
}));

$("#salir").addEventListener("click", () => { sesion.borrar(); mostrarAcceso(); });
addEventListener("sesion-terminada", (e) => mostrarAcceso(e.detail));
$("#enlace-docs").href = urlDocs;

// --- Navegación ---

function navegar() {
  if (!sesion.leer()) return mostrarAcceso();
  let [vista, id] = location.hash.slice(1).split("/");
  if (!["analizar", "historial", "usuarios"].includes(vista) || (vista === "usuarios" && !esAdmin())) vista = "analizar";
  const mostrada = vista === "historial" && id ? "detalle" : vista;
  $$(".vista").forEach((v) => { v.hidden = v.id !== `vista-${mostrada}`; });
  $$(".cabecera nav a").forEach((a) => {
    if (a.getAttribute("href") === `#${vista}`) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  if (mostrada === "historial") abrirHistorial();
  if (mostrada === "detalle") abrirDetalle(id);
  if (mostrada === "usuarios") cargarUsuarios();
  return undefined;
}
addEventListener("hashchange", navegar);

// --- Nuevo análisis ---

function actualizarColumnas(preferida) {
  const { encabezado, filas } = leerTabla(form.tabla.value);
  const select = form.objetivo;
  const anterior = preferida ?? select.value;
  select.replaceChildren(...encabezado.map((c) => el("option", { value: c }, c)));
  select.disabled = encabezado.length < 2;
  select.value = encabezado.includes(anterior) ? anterior : encabezado.at(-1) ?? "";
  $("#resumen-tabla").textContent = filas.length
    ? `${filas.length} observaciones y ${encabezado.length} columnas.`
    : "Mínimo 5 observaciones. Se aceptan comas, punto y coma o tabulaciones.";
  actualizarOrden();
}
function actualizarOrden() {
  const columnas = [...form.objetivo.options].map((o) => o.value).filter((c) => c !== form.objetivo.value);
  $("#orden-columnas").textContent = columnas.length
    ? `Orden de los valores: ${columnas.join(", ")}.`
    : "Escriba los valores en el mismo orden que las columnas de la tabla, sin la que desea predecir.";
}
form.tabla.addEventListener("input", () => actualizarColumnas());
form.objetivo.addEventListener("change", actualizarOrden);
form.metrica.addEventListener("change", () => { $("#campo-p").hidden = form.metrica.value !== "minkowski"; });
form.addEventListener("reset", () => { $("#campo-p").hidden = true; });

$$("[data-ejemplo]").forEach((b) => b.addEventListener("click", () => conEspera(form, async () => {
  const { resultados: e } = await llamar("GET", `/knn/ejemplos/${b.dataset.ejemplo}`);
  form.tabla.value = [[...e.variables, e.nombre_objetivo], ...e.datos.map((f, i) => [...f, e.objetivo[i]])].map((f) => f.join(",")).join("\n");
  form.nuevas.value = e.nuevas_observaciones.map((f) => f.join(",")).join("\n");
  form.tarea.value = e.tarea;
  form.nombre.value = e.titulo;
  actualizarColumnas(e.nombre_objetivo);
  $("#resumen-tabla").textContent += ` ${e.descripcion}`;
})));

$("#archivo").addEventListener("change", async (e) => {
  const archivo = e.target.files[0];
  if (!archivo) return;
  form.tabla.value = await archivo.text();
  form.nombre.value = archivo.name.replace(/\.[^.]+$/, "").slice(0, 100);
  e.target.value = "";
  actualizarColumnas();
});

/** Convierte el formulario en el cuerpo de la solicitud. Las reglas estadísticas las valida la API. */
function leerFormulario(conNuevas) {
  const { encabezado, filas, separador } = leerTabla(form.tabla.value);
  exigir(filas.length, "Datos conocidos", "Pegue una tabla o cargue un ejemplo");
  exigir(encabezado.length > 1, "Datos conocidos", "La tabla necesita al menos una variable y la columna por predecir");
  const j = encabezado.indexOf(form.objetivo.value);
  const variables = encabezado.filter((_, i) => i !== j);
  filas.forEach((f, i) => exigir(f.length === encabezado.length, `Datos conocidos, observación ${i + 1}`,
    `Tiene ${f.length} valores y se esperaban ${encabezado.length}`));

  const tarea = form.tarea.value;
  const cuerpo = {
    nombre: form.nombre.value.trim() || "Análisis KNN", variables,
    datos: filas.map((f, i) => f.filter((_, c) => c !== j)
      .map((v, c) => aNumero(v, separador, `Observación ${i + 1}, ${variables[c]}`))),
    metrica: form.metrica.value, ponderacion: form.ponderacion.value, estandarizar: form.estandarizar.checked,
  };
  if (tarea === "clasificacion") cuerpo.etiquetas = filas.map((f) => f[j]);
  else cuerpo.objetivo = filas.map((f, i) => aNumero(f[j], separador, `Observación ${i + 1}, ${encabezado[j]}`));
  if (cuerpo.metrica === "minkowski") cuerpo.p = aNumero(form.p.value, ",", "Exponente p");
  if (conNuevas) {
    cuerpo.k = aNumero(form.k.value, ",", "Vecinos (k)");
    const nuevas = leerNuevas(form.nuevas.value);
    exigir(nuevas.length, "Observaciones nuevas", "Escriba al menos una");
    cuerpo.nuevas_observaciones = nuevas.map(({ celdas, separador: s }, i) =>
      celdas.map((v) => aNumero(v, s, `Observación nueva ${i + 1}`)));
  } else {
    cuerpo.tarea = tarea;
    cuerpo.k_maximo = Math.max(1, Math.min(15, filas.length - 1));
  }
  return cuerpo;
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const ejecutar = e.submitter?.dataset.accion !== "mejor-k";
  conEspera(form, async () => {
    const cuerpo = leerFormulario(ejecutar);
    const ruta = ejecutar ? `/knn/${form.tarea.value}` : "/knn/mejor-k";
    const { resultados } = await llamar("POST", ruta, cuerpo);
    // Se muestra el registro guardado, igual que al abrirlo desde el historial.
    const { resultados: guardado } = await llamar("GET", `/analisis/${resultados.analisis_id}`);
    resultado.replaceChildren(informe(guardado, {
      alUsarK: (k) => { form.k.value = k; form.k.focus(); form.k.scrollIntoView({ block: "center" }); },
    }));
    if (resultado.getBoundingClientRect().top > innerHeight / 2) resultado.scrollIntoView();
  });
});

// --- Historial ---

async function abrirHistorial() {
  if (esAdmin() && !$("#filtro-usuario").options.length) {
    await conEspera($("#vista-historial"), async () => {
      const { resultados } = await llamar("GET", "/usuarios");
      $("#filtro-usuario").replaceChildren(el("option", { value: "" }, "Todos"),
        ...resultados.map((u) => el("option", { value: u.id }, u.usuario)));
    });
  }
  cargarHistorial(0);
}

function cargarHistorial(desde) {
  return conEspera($("#vista-historial"), async () => {
    const filtros = new URLSearchParams({ limite: POR_PAGINA, desde });
    if ($("#filtro-tipo").value) filtros.set("tipo", $("#filtro-tipo").value);
    if (esAdmin() && $("#filtro-usuario").value) filtros.set("usuario_id", $("#filtro-usuario").value);
    const { resultados: { total, elementos } } = await llamar("GET", `/analisis?${filtros}`);
    const lista = $("#lista-historial");
    if (!total) {
      lista.replaceChildren(el("div", { class: "vacio" }, el("h2", null, "No hay análisis"),
        el("p", null, "Los análisis que ejecute quedarán guardados aquí. ", el("a", { href: "#analizar" }, "Crear un análisis"))));
      return;
    }
    lista.replaceChildren(
      tabla(["N.º", "Nombre", "Tipo", esAdmin() && "Usuario", "Fecha", "Parámetros", "Acciones"].filter(Boolean),
        elementos.map((a) => el("tr", null, el("td", null, a.id), el("td", null, el("a", { href: `#historial/${a.id}` }, a.nombre)),
          el("td", null, TIPOS[a.tipo]), esAdmin() && el("td", null, a.usuario), el("td", null, fecha(a.ejecutado_en)),
          el("td", null, describirParametros(a.parametros)),
          el("td", null, el("button", { class: "enlace borrar", "aria-label": `Eliminar ${a.nombre}, n.º ${a.id}`, onclick: () => borrarAnalisis(a) }, "Eliminar"))))),
      el("div", { class: "acciones", style: "margin-top: 1rem; align-items: center" },
        el("span", null, `${desde + 1} a ${desde + elementos.length} de ${total}`),
        desde > 0 && el("button", { class: "secundario", onclick: () => cargarHistorial(Math.max(0, desde - POR_PAGINA)) }, "Más recientes"),
        desde + elementos.length < total && el("button", { class: "secundario", onclick: () => cargarHistorial(desde + POR_PAGINA) }, "Más antiguos")));
  });
}
$("#filtro-tipo").addEventListener("change", () => cargarHistorial(0));
$("#filtro-usuario").addEventListener("change", () => cargarHistorial(0));

async function borrarAnalisis(a) {
  if (!await confirmar("Eliminar análisis", `Se eliminará «${a.nombre}» (n.º ${a.id}) con sus datos y resultados. No se puede deshacer.`, "Eliminar análisis")) return;
  const hecho = await conEspera($("#vista-historial"), () => llamar("DELETE", `/analisis/${a.id}`));
  if (hecho) cargarHistorial(0);
}

function abrirDetalle(id) {
  $("#detalle").replaceChildren();
  conEspera($("#vista-detalle"), async () => {
    const { resultados } = await llamar("GET", `/analisis/${encodeURIComponent(id)}`);
    $("#detalle").replaceChildren(el("div", { class: "resultado" }, informe(resultados)));
  });
}

// --- Usuarios (administrador) ---

function cargarUsuarios() {
  $("#filtro-usuario").replaceChildren();      // se vuelve a llenar al abrir el historial
  return conEspera($("#vista-usuarios"), async () => {
    const { resultados } = await llamar("GET", "/usuarios");
    const yo = sesion.leer().usuario.id;
    $("#lista-usuarios").replaceChildren(tabla(["Usuario", "Nombre", "Rol", "Estado", "Creado", "Acciones"],
      resultados.map((u) => el("tr", null, el("td", null, u.usuario), el("td", null, u.nombre),
        el("td", null, u.rol === "administrador" ? "Administrador" : "Usuario"), el("td", null, u.activo ? "Activo" : "Desactivado"),
        el("td", null, fecha(u.creado_en)),
        el("td", null, el("div", { class: "acciones" },
          el("button", { class: "enlace", "aria-label": `Editar ${u.usuario}`, onclick: () => abrirUsuario(u) }, "Editar"),
          u.id !== yo && el("button", { class: "enlace borrar", "aria-label": `Eliminar ${u.usuario}`, onclick: () => borrarUsuario(u) }, "Eliminar")))))));
  });
}

const dialogo = $("#dialogo-usuario");
let enEdicion = null;

function abrirUsuario(u) {
  enEdicion = u;
  const f = $("form", dialogo);
  f.reset();
  $(".mensaje", f).hidden = true;
  $("h2", f).textContent = u ? `Editar ${u.usuario}` : "Crear usuario";
  $(".principal", f).textContent = u ? "Guardar cambios" : "Crear usuario";
  $("small", f).textContent = u ? "Déjela vacía para no cambiarla" : "Mínimo 8 caracteres";
  $("[data-crear]", f).hidden = !!u;
  $("[data-editar]", f).hidden = !u;
  if (u) { f.nombre.value = u.nombre; f.rol.value = u.rol; f.activo.checked = u.activo; }
  dialogo.showModal();
}
$("#nuevo-usuario").addEventListener("click", () => abrirUsuario(null));
$("[data-cerrar]", dialogo).addEventListener("click", () => dialogo.close());

$("form", dialogo).addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target;
  const hecho = await conEspera(f, () => {
    const datos = { nombre: f.nombre.value, rol: f.rol.value };
    if (!enEdicion || f.contrasena.value) datos.contrasena = f.contrasena.value;
    return enEdicion ? llamar("PUT", `/usuarios/${enEdicion.id}`, { ...datos, activo: f.activo.checked })
      : llamar("POST", "/usuarios", { ...datos, usuario: f.usuario.value });
  });
  if (hecho) { dialogo.close(); cargarUsuarios(); }
});

async function borrarUsuario(u) {
  if (!await confirmar("Eliminar usuario", `Se eliminará la cuenta «${u.usuario}» y todos sus análisis. No se puede deshacer.`, "Eliminar usuario")) return;
  const hecho = await conEspera($("#vista-usuarios"), () => llamar("DELETE", `/usuarios/${u.id}`));
  if (hecho) cargarUsuarios();
}

// --- Arranque ---
if (sesion.leer()) entrar(); else mostrarAcceso();
