// Presentación de un análisis, recién ejecutado o abierto desde el historial.
import { celdaNum, el, fecha, porcentaje, tabla } from "./util.js";

const num = (texto) => ({ texto, num: true });

export const describirParametros = (p) => `k = ${p.k}`;

function seccionPredicciones({ datos, resultados }) {
  const { variables } = datos;
  const vecinos = el("div");
  let filas;

  function mostrar(i) {
    const p = resultados.predicciones[i];
    filas.forEach((f, j) => f.setAttribute("aria-selected", j === i));
    vecinos.replaceChildren(el("h3", null, `Vecinos de la observación nueva ${p.observacion}`),
      tabla(["Observación conocida", num("Distancia"), "Clase"],
        p.vecinos.map((v) => el("tr", null, el("td", null, v.observacion), celdaNum(v.distancia), el("td", null, v.clase)))));
  }

  filas = resultados.predicciones.map((p, i) => el("tr", {
    class: "elegible", tabindex: 0, "aria-selected": i === 0 ? "true" : "false",
    onclick: () => mostrar(i), onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); mostrar(i); } },
  }, el("td", null, p.observacion), p.valores.map(celdaNum), el("td", null, el("strong", null, p.prediccion)),
  el("td", { class: "num" }, `${p.votos[p.prediccion]} de ${p.vecinos.length}`)));
  mostrar(0);

  return el("section", null, el("h2", null, "Predicciones"),
    resultados.predicciones.length > 1 && el("p", { class: "ayuda" }, "Elija una fila para ver sus vecinos."),
    tabla(["N.º", ...variables.map(num), "Clase predicha", num("Votos")], filas), vecinos);
}

/** analisis: { id, nombre, parametros, datos, resultados, ejecutado_en, usuario } */
export function informe(analisis) {
  const { resultados: r } = analisis;
  return el("article", { class: "informe" },
    el("header", null, el("h2", null, analisis.nombre),
      el("p", { class: "ayuda" }, `Análisis n.º ${analisis.id}, ejecutado por ${analisis.usuario} el ${fecha(analisis.ejecutado_en)}. `,
        `${analisis.datos.datos.length} observaciones conocidas; ${describirParametros(analisis.parametros)}.`),
      el("p", { class: "conclusion" }, r.conclusion)),
    seccionPredicciones(analisis),
    el("section", null, el("h2", null, "Calidad del modelo"),
      el("p", { class: "ayuda" }, "Cada observación conocida se clasifica usando solo las demás."),
      el("dl", { class: "cifras" }, el("div", null, el("dt", null, "Exactitud"), el("dd", null, porcentaje(r.exactitud))))),
    el("details", null, el("summary", null, "Ver resultado en JSON"), el("pre", { tabindex: 0 }, JSON.stringify(r, null, 2))));
}
