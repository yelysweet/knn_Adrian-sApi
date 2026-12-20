// Presentación de un análisis, recién ejecutado o abierto desde el historial.
import { curvaK, dispersion, leyendaDispersion } from "./graficos.js";
import { celdaNum, el, fecha, numero, porcentaje, tabla } from "./util.js";

export const TIPOS = { clasificacion: "Clasificación", regresion: "Regresión", mejor_k: "Mejor k" };
const num = (texto) => ({ texto, num: true });

const cifras = (pares) => el("dl", { class: "cifras" },
  pares.map(([nombre, valor]) => el("div", null, el("dt", null, nombre), el("dd", null, valor))));

export function describirParametros(p) {
  return [p.k ? `k = ${p.k}` : `k de 1 a ${p.k_maximo}`,
    `distancia ${p.metrica}${p.p ? ` (p = ${numero(p.p)})` : ""}`,
    p.ponderacion === "distancia" ? "más peso a los cercanos" : "pesos iguales",
    p.estandarizar ? "variables estandarizadas" : "sin estandarizar"].join(", ");
}

function seccionPredicciones({ tipo, datos, resultados }) {
  const clases = tipo === "clasificacion" ? resultados.evaluacion.clases : null;
  const objetivo = datos.etiquetas ?? datos.objetivo;
  const { variables } = datos;
  const figura = el("div"), vecinos = el("div");
  let elegida = 0, ejeX = variables.length > 2 ? variables.length - 2 : 0, ejeY = variables.length - 1;

  const filas = resultados.predicciones.map((p, i) => el("tr", {
    class: "elegible", tabindex: 0, "aria-selected": i === 0 ? "true" : "false",
    onclick: () => elegir(i), onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); elegir(i); } },
  }, el("td", null, p.observacion), p.valores.map(celdaNum), el("td", { class: clases ? null : "num" }, el("strong", null, numero(p.prediccion))),
    clases && el("td", { class: "num" }, porcentaje(p.proporciones[p.prediccion]))));

  function pintar() {
    const p = resultados.predicciones[elegida];
    figura.replaceChildren(dispersion({ variables, datos: datos.datos, objetivo, clases, prediccion: p, ejeX, ejeY }));
    vecinos.replaceChildren(el("h3", null, `Vecinos de la observación nueva ${p.observacion}`),
      tabla(["Observación", num("Distancia"), num(clases ? "Peso del voto" : "Peso en el promedio"), clases ? "Clase" : num("Valor")],
        p.vecinos.map((v) => el("tr", null, el("td", null, v.observacion), celdaNum(v.distancia),
          el("td", { class: "num" }, porcentaje(v.peso)), clases ? el("td", null, v.valor) : celdaNum(v.valor)))));
  }
  function elegir(i) {
    elegida = i;
    filas.forEach((f, j) => f.setAttribute("aria-selected", j === i));
    pintar();
  }
  const selector = (texto, inicial, cambiar) => el("label", null, texto,
    el("select", { onchange: (e) => { cambiar(+e.target.value); pintar(); } },
      variables.map((v, j) => el("option", { value: j, selected: j === inicial }, v))));
  pintar();

  return [
    el("section", null, el("h2", null, "Predicciones"),
      resultados.predicciones.length > 1 && el("p", { class: "ayuda" }, "Elija una fila para ver sus vecinos."),
      tabla(["N.º", ...variables.map(num), clases ? "Predicción" : num("Predicción"), clases && num("Votos a favor")].filter(Boolean), filas)),
    el("section", null, el("h2", null, "Vecinos más cercanos"),
      el("p", { class: "ayuda" }, variables.length > 2
        ? `La distancia usa las ${variables.length} variables; el gráfico muestra dos, por eso un vecino puede verse lejos.`
        : "Los puntos grandes son los vecinos elegidos."),
      variables.length > 1 && el("div", { class: "ejes" }, selector("Eje horizontal", ejeX, (j) => { ejeX = j; }), selector("Eje vertical", ejeY, (j) => { ejeY = j; })),
      leyendaDispersion(clases, objetivo, "Valor conocido"), figura, vecinos),
  ];
}

function seccionEvaluacion(tipo, e) {
  const titulo = [el("h2", null, "Calidad del modelo"), el("p", { class: "ayuda" }, `${e.metodo}: cada observación conocida se predice usando solo las demás.`)];
  if (tipo === "regresion") {
    return el("section", null, titulo, cifras([["Error absoluto medio (MAE)", numero(e.mae)],
      ["Raíz del error cuadrático medio (RMSE)", numero(e.rmse)], ["R²", numero(e.r2)]]));
  }
  const maximo = Math.max(...e.matriz_confusion.flat());
  const celda = (v) => {
    const fuerza = v / maximo;
    return el("td", { class: "celda", style: `background: color-mix(in srgb, #1757ac ${Math.round(fuerza * 90)}%, #f2f4f9); color: ${fuerza > .5 ? "#fff" : "#1b2440"}` }, v);
  };
  return el("section", null, titulo,
    cifras([["Exactitud", porcentaje(e.exactitud)], ["Respondiendo siempre la clase más frecuente", porcentaje(e.exactitud_referencia)]]),
    el("h3", null, "Matriz de confusión"),
    tabla(["Clase real", ...e.clases.map((c) => `Predicha: ${c}`)],
      e.clases.map((c, i) => el("tr", null, el("th", { scope: "row" }, c), e.matriz_confusion[i].map(celda))), "matriz"),
    el("h3", { style: "margin-top: 1.4rem" }, "Desempeño por clase"),
    tabla(["Clase", num("Precisión"), num("Sensibilidad"), num("F1"), num("Observaciones")],
      e.por_clase.map((c) => el("tr", null, el("td", null, c.clase),
        [c.precision, c.sensibilidad, c.f1].map((v) => el("td", { class: "num" }, porcentaje(v))), celdaNum(c.cantidad)))));
}

function seccionMejorK(r, alUsarK) {
  const formato = r.criterio === "exactitud" ? porcentaje : numero;
  return el("section", null, el("h2", null, r.criterio === "exactitud" ? "Exactitud según k (más alto es mejor)" : "Error según k (más bajo es mejor)"),
    curvaK(r), alUsarK && el("p", { style: "margin: 1rem 0" }, el("button", { class: "principal", type: "button", onclick: () => alUsarK(r.mejor_k) }, `Usar k = ${r.mejor_k}`)),
    el("details", null, el("summary", null, "Ver valores"),
      tabla([num("k"), num(r.criterio === "exactitud" ? "Exactitud" : "RMSE")],
        r.puntajes.map((p) => el("tr", null, celdaNum(p.k), el("td", { class: "num" }, formato(p.puntaje)))))));
}

/** analisis: { id, nombre, tipo, parametros, datos, resultados, ejecutado_en, usuario } */
export function informe(analisis, { alUsarK } = {}) {
  const { tipo, resultados: r } = analisis;
  return el("article", { class: "informe" },
    el("header", null, el("h2", null, analisis.nombre),
      el("p", { class: "ayuda" }, `${TIPOS[tipo]}. Análisis n.º ${analisis.id}, ejecutado por ${analisis.usuario} el ${fecha(analisis.ejecutado_en)}. `,
        `${r.modelo.observaciones} observaciones; ${describirParametros(analisis.parametros)}.`),
      el("p", { class: "conclusion" }, r.conclusion),
      r.advertencias.map((a) => el("p", { class: "advertencia" }, a))),
    tipo === "mejor_k" ? seccionMejorK(r, alUsarK) : [seccionPredicciones(analisis), seccionEvaluacion(tipo, r.evaluacion)],
    el("details", null, el("summary", null, "Ver resultado en JSON"), el("pre", { tabindex: 0 }, JSON.stringify(r, null, 2))));
}
