// Gráficos en SVG. Solo dibujan valores que ya calculó la API.
import { $, el, numero, porcentaje, svg } from "./util.js";

const COLORES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
const RAMPA = ["#84b9f3", "#6aabf1", "#519ced", "#338ced", "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"];
const OTRAS = "#8a90a0";
const ANCHO = 720, ALTO = 430, M = { arriba: 14, derecha: 22, abajo: 46, izquierda: 60 };

/** Marca con forma propia por clase, para no depender solo del color. */
function marca(indice, x, y, r, atributos) {
  const t = (puntos) => svg("polygon", { points: puntos.map(([a, b]) => `${x + a * r},${y + b * r}`).join(" "), ...atributos });
  switch (indice % 4) {
    case 1: return t([[-.9, -.9], [.9, -.9], [.9, .9], [-.9, .9]]);
    case 2: return t([[0, -1.2], [1.15, .85], [-1.15, .85]]);
    case 3: return t([[0, -1.3], [1.3, 0], [0, 1.3], [-1.3, 0]]);
    default: return svg("circle", { cx: x, cy: y, r, ...atributos });
  }
}
const colorClase = (i) => COLORES[i] ?? OTRAS;

function escala(valores, desde, hasta) {
  let min = Math.min(...valores), max = Math.max(...valores);
  if (min === max) { min -= 1; max += 1; }
  const bruto = (max - min) / 5, base = 10 ** Math.floor(Math.log10(bruto));
  const paso = [1, 2, 5, 10].map((m) => m * base).find((p) => p >= bruto);
  min = Math.floor(min / paso) * paso; max = Math.ceil(max / paso) * paso;
  const marcas = [];
  for (let i = 0; i <= Math.round((max - min) / paso); i++) marcas.push(+(min + i * paso).toPrecision(10));
  const f = (v) => desde + (v - min) / (max - min) * (hasta - desde);
  f.marcas = marcas;
  return f;
}

function ejes(x, y, tituloX, tituloY, formatoY = numero) {
  const abajo = ALTO - M.abajo, derecha = ANCHO - M.derecha;
  return svg("g", null,
    y.marcas.map((v) => [
      svg("line", { x1: M.izquierda, x2: derecha, y1: y(v), y2: y(v), stroke: "#e4e7ef" }),
      svg("text", { x: M.izquierda - 8, y: y(v) + 4, "text-anchor": "end" }, formatoY(v))]),
    x.marcas.map((v) => svg("text", { x: x(v), y: abajo + 18, "text-anchor": "middle" }, numero(v))),
    svg("line", { x1: M.izquierda, x2: derecha, y1: abajo, y2: abajo, stroke: "#b5bccd" }),
    svg("text", { x: (M.izquierda + derecha) / 2, y: ALTO - 6, "text-anchor": "middle", class: "fuerte" }, tituloX),
    svg("text", { transform: `translate(13 ${(M.arriba + abajo) / 2}) rotate(-90)`, "text-anchor": "middle", class: "fuerte" }, tituloY));
}

function conGlobo(nodo, texto) {
  const globo = $("#globo");
  nodo.addEventListener("pointerenter", () => { globo.textContent = texto; globo.hidden = false; });
  nodo.addEventListener("pointermove", (e) => {
    globo.style.left = `${Math.min(e.clientX + 14, innerWidth - globo.offsetWidth - 8)}px`;
    globo.style.top = `${Math.max(8, e.clientY - globo.offsetHeight - 10)}px`;
  });
  nodo.addEventListener("pointerleave", () => { globo.hidden = true; });
  return nodo;
}

/** Dispersión de los datos conocidos, con la observación nueva unida a sus vecinos. */
export function dispersion({ variables, datos, objetivo, clases, prediccion, ejeX, ejeY }) {
  const nuevo = prediccion.valores;
  const columna = (j) => [...datos.map((f) => f[j]), nuevo[j]];
  const x = escala(columna(ejeX), M.izquierda, ANCHO - M.derecha);
  const y = escala(columna(ejeY), ALTO - M.abajo, M.arriba);
  const punto = (f) => [x(f[ejeX]), y(f[ejeY])];
  const vecinos = new Map(prediccion.vecinos.map((v) => [v.observacion - 1, v]));

  const min = clases ? 0 : Math.min(...objetivo), max = clases ? 0 : Math.max(...objetivo);
  const estilo = (i) => {
    if (clases) { const c = clases.indexOf(objetivo[i]); return [c, colorClase(c)]; }
    return [0, RAMPA[max === min ? 4 : Math.round((objetivo[i] - min) / (max - min) * 9)]];
  };
  const dibujar = (i) => {
    const [forma, color] = estilo(i), v = vecinos.get(i), [cx, cy] = punto(datos[i]);
    return conGlobo(svg("g", null,
      svg("circle", { cx, cy, r: 12, fill: "transparent" }),
      marca(forma, cx, cy, v ? 7.5 : 4.5, { fill: color, stroke: v ? "#1b2440" : "#fff", "stroke-width": v ? 2 : 1, opacity: v ? 1 : .6 })),
      `Observación ${i + 1}: ${numero(objetivo[i])}\n${variables[ejeX]}: ${numero(datos[i][ejeX])}\n${variables[ejeY]}: ${numero(datos[i][ejeY])}`
        + (v ? `\nDistancia: ${numero(v.distancia)}` : ""));
  };
  const indices = datos.map((_, i) => i);
  const [nx, ny] = punto(nuevo);
  return svg("svg", { viewBox: `0 0 ${ANCHO} ${ALTO}`, class: "grafico", role: "img",
      "aria-label": `Observación nueva ${prediccion.observacion} y sus ${vecinos.size} vecinos. La tabla siguiente tiene los valores.` },
    ejes(x, y, variables[ejeX], variables[ejeY]),
    indices.filter((i) => !vecinos.has(i)).map(dibujar),
    [...vecinos.keys()].map((i) => { const [a, b] = punto(datos[i]); return svg("line", { x1: nx, y1: ny, x2: a, y2: b, stroke: "#1b2440", "stroke-width": 1.5 }); }),
    [...vecinos.keys()].map(dibujar),
    conGlobo(svg("g", null, svg("circle", { cx: nx, cy: ny, r: 9, fill: "#fff", stroke: "#1b2440", "stroke-width": 3 }),
      svg("circle", { cx: nx, cy: ny, r: 3, fill: "#1b2440" })), `Observación nueva\nPredicción: ${numero(prediccion.prediccion)}`));
}

export function leyendaDispersion(clases, objetivo, nombreObjetivo) {
  const muestra = (hijo) => svg("svg", { width: 16, height: 16, "aria-hidden": "true" }, hijo);
  return el("div", { class: "leyenda" },
    el("span", null, muestra(svg("circle", { cx: 8, cy: 8, r: 5.5, fill: "#fff", stroke: "#1b2440", "stroke-width": 3 })), "Observación nueva"),
    clases ? clases.map((c, i) => el("span", null, muestra(marca(i, 8, 8, 5, { fill: colorClase(i) })), c))
      : el("span", null, `${nombreObjetivo}: ${numero(Math.min(...objetivo))}`, el("i", { class: "rampa" }), numero(Math.max(...objetivo))));
}

/** Puntaje obtenido con cada valor de k. */
export function curvaK({ puntajes, mejor_k: mejor, criterio }) {
  const esExactitud = criterio === "exactitud";
  const formato = esExactitud ? porcentaje : numero;
  const x = escala(puntajes.map((p) => p.k), M.izquierda + 14, ANCHO - M.derecha - 14);
  x.marcas = puntajes.map((p) => p.k).filter((k) => puntajes.length <= 20 || k === 1 || k % 5 === 0);
  const n = puntajes.length;
  const px = (k) => n === 1 ? ANCHO / 2 : M.izquierda + 14 + (k - 1) / (n - 1) * (ANCHO - M.derecha - M.izquierda - 28);
  px.marcas = x.marcas;
  const y = escala(puntajes.map((p) => p.puntaje), ALTO - M.abajo, M.arriba + 26);
  const optimo = puntajes.find((p) => p.k === mejor);
  const ancla = px(mejor) < 150 ? "start" : px(mejor) > ANCHO - 150 ? "end" : "middle";
  return svg("svg", { viewBox: `0 0 ${ANCHO} ${ALTO}`, class: "grafico", role: "img",
      "aria-label": `${criterio} para cada k. El mejor es k = ${mejor}. La tabla siguiente tiene los valores.` },
    ejes(px, y, "Cantidad de vecinos (k)", esExactitud ? "Exactitud" : "Error (RMSE)", formato),
    svg("polyline", { points: puntajes.map((p) => `${px(p.k)},${y(p.puntaje)}`).join(" "), fill: "none", stroke: COLORES[0], "stroke-width": 2, "stroke-linejoin": "round" }),
    puntajes.map((p) => conGlobo(svg("g", null,
      svg("circle", { cx: px(p.k), cy: y(p.puntaje), r: 13, fill: "transparent" }),
      svg("circle", { cx: px(p.k), cy: y(p.puntaje), r: p.k === mejor ? 7 : 4, fill: COLORES[0], stroke: p.k === mejor ? "#1b2440" : "#fff", "stroke-width": 2 })),
      `k = ${p.k}\n${esExactitud ? "Exactitud" : "RMSE"}: ${formato(p.puntaje)}`)),
    svg("text", { x: px(mejor), y: y(optimo.puntaje) - 14, "text-anchor": ancla, class: "fuerte" }, `k = ${mejor}: ${formato(optimo.puntaje)}`));
}
