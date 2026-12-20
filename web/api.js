// Único punto de contacto con la API: agrega el token y unifica los errores.

const BASE = (window.URL_API || "").replace(/\/$/, "");
const CLAVE = "sesion-knn";

export const urlDocs = `${BASE}/docs`;

export class ErrorAPI extends Error {
  constructor(mensaje, errores = [], codigo = 0) {
    super(mensaje);
    this.errores = errores;
    this.codigo = codigo;
  }
}

// sessionStorage: la sesión termina al cerrar la pestaña.
export const sesion = {
  leer() { try { return JSON.parse(sessionStorage.getItem(CLAVE)); } catch { return null; } },
  guardar(datos) { sessionStorage.setItem(CLAVE, JSON.stringify(datos)); },
  borrar() { sessionStorage.removeItem(CLAVE); },
};

export async function llamar(metodo, ruta, cuerpo) {
  const cabeceras = {};
  const token = sesion.leer()?.token;
  if (token) cabeceras.Authorization = `Bearer ${token}`;
  if (cuerpo !== undefined) cabeceras["Content-Type"] = "application/json";

  let respuesta, datos;
  try {
    respuesta = await fetch(BASE + ruta, {
      method: metodo, headers: cabeceras, body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
    });
    datos = await respuesta.json();
  } catch {
    throw new ErrorAPI("No se pudo conectar con la API. Revise su conexión e intente de nuevo.");
  }
  if (!respuesta.ok) {
    if (respuesta.status === 401 && token) {
      sesion.borrar();
      dispatchEvent(new CustomEvent("sesion-terminada", { detail: datos.mensaje }));
    }
    throw new ErrorAPI(datos.mensaje, datos.errores, respuesta.status);
  }
  return datos;
}
