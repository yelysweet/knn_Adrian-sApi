// Lectura de tablas pegadas o abiertas desde un archivo CSV.
import { ErrorAPI } from "./api.js";

function separadorDe(linea) {
  const cuenta = (c) => linea.split(c).length;
  return ["\t", ";", ","].reduce((a, b) => (cuenta(b) > cuenta(a) ? b : a));
}

function partir(linea, separador) {
  const celdas = [];
  let actual = "", comillas = false;
  for (let i = 0; i < linea.length; i++) {
    const c = linea[i];
    if (c === '"') {
      if (comillas && linea[i + 1] === '"') { actual += '"'; i++; } else comillas = !comillas;
    } else if (c === separador && !comillas) { celdas.push(actual.trim()); actual = ""; } else actual += c;
  }
  celdas.push(actual.trim());
  return celdas;
}

export function leerTabla(texto) {
  const lineas = texto.replace(/^﻿/, "").split(/\r?\n/).filter((l) => l.trim());
  if (!lineas.length) return { encabezado: [], filas: [], separador: "," };
  const separador = separadorDe(lineas[0]);
  const [encabezado, ...filas] = lineas.map((l) => partir(l, separador));
  return { encabezado, filas, separador };
}

export function leerNuevas(texto) {
  return texto.split(/\r?\n/).filter((l) => l.trim()).map((l) => {
    const separador = separadorDe(l);
    return { celdas: partir(l, separador), separador };
  });
}

/** Convierte a número; con ';' o tabulación también entiende la coma decimal. */
export function aNumero(texto, separador, donde) {
  const limpio = separador === "," ? texto : texto.replace(",", ".");
  const valor = Number(limpio);
  if (limpio === "" || !Number.isFinite(valor)) {
    throw new ErrorAPI("Revise los datos ingresados", [{
      campo: donde, detalle: texto === "" ? "Falta un valor" : `«${texto}» no es un número`,
    }]);
  }
  return valor;
}
