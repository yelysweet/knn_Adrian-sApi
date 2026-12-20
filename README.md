# KNN de Adrián: API REST para K vecinos más cercanos

Clasifica observaciones o predice valores numéricos a partir de sus vecinos más cercanos.
Incluye API en FastAPI, base de datos, autenticación JWT con dos roles e interfaz web.

## Ejecutar en su equipo (Windows, XAMPP y Visual Studio Code)

Requiere Python 3.12 o superior y XAMPP.

1. En el panel de XAMPP inicie **Apache** y **MySQL**.
2. En http://localhost/phpmyadmin pulse **Nueva**, escriba `knn`, elija `utf8mb4_unicode_ci` y pulse **Crear**.
   No cree tablas: la aplicación lo hace al arrancar.
3. Abra esta carpeta en Visual Studio Code y, en **Terminal > Nuevo terminal**, ejecute:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(48))"
```

4. Abra `.env`. Pegue en `SECRET_KEY` el texto que mostró el último comando y escriba `ADMIN_CONTRASENA` y
   `DEMO_CONTRASENA` (8 caracteres o más). Guarde. Las cuentas iniciales son `adrian` (administrador)
   y `jhair` (usuario).
5. Inicie la aplicación:

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload
```

- Interfaz: http://127.0.0.1:8000/
- Documentación Swagger: http://127.0.0.1:8000/docs
- Datos guardados: phpMyAdmin, base `knn`, tablas `usuarios` y `analisis`

Para detenerla pulse `Ctrl + C`. En Linux o macOS use `python3` y `.venv/bin/python`.

| Mensaje | Solución |
|---|---|
| `Can't connect to MySQL server` | Inicie MySQL en XAMPP. Si usa otro puerto, cámbielo en `DATABASE_URL` |
| `Unknown database 'knn'` | Falta crear la base en phpMyAdmin (paso 2) |
| `Access denied for user 'root'` | Su MySQL tiene contraseña: `mysql://root:CONTRASENA@127.0.0.1:3306/knn?charset=utf8mb4` |
| `Falta la variable de entorno SECRET_KEY` | Complete y guarde `.env` (paso 4) |
| `No matching distribution found for numpy` | Su Python es anterior a 3.12 |

Si un análisis muy grande falla al guardarse, aumente `max_allowed_packet` a `64M` en el `my.ini` de MySQL y reinícielo.

## Publicar (Render y Neon, planes gratuitos)

1. **Código.** Cree un repositorio en GitHub y suba el contenido de esta carpeta. No suba `.env`.
2. **Base de datos.** En https://neon.com cree un proyecto y copie la cadena de conexión (`postgresql://...`).
3. **Servidor.** En https://render.com elija *New > Blueprint* y conecte el repositorio. Render lee `render.yaml`,
   genera `SECRET_KEY` y le pide `DATABASE_URL`, `ADMIN_CONTRASENA` y `DEMO_CONTRASENA`.
4. **Comprobación.** Abra `https://SU-SERVICIO.onrender.com/salud` desde otro dispositivo: debe decir
   `"base_datos": "conectada"`.

La interfaz queda en `/` y la API en la misma dirección, documentada en `/docs`.

El plan gratuito de Render apaga el servicio tras 15 minutos sin visitas y tarda cerca de un minuto
en despertar. Ábralo unos minutos antes de una demostración. Los datos están en Neon, así que no se pierden.

**Base de datos:** en el equipo local se usa MySQL (XAMPP); en el servidor, PostgreSQL. `DATABASE_URL` es obligatoria
para que la aplicación nunca guarde los datos en un archivo que Render borraría.

**Por qué PostgreSQL en el servidor:** el disco del plan gratuito de Render se borra en cada reinicio, por lo que SQLite perdería
los registros. PostgreSQL vive fuera del servidor web, garantiza transacciones y guarda en columnas JSON los
resultados, cuya forma cambia según el tipo de análisis.

Las cuentas iniciales se crean solo si no existen. Cambiar `ADMIN_CONTRASENA` después no modifica la cuenta:
hágalo desde la pantalla Usuarios.

## Organización

```
app/
  main.py            Arma la aplicación: rutas, CORS, manejo de errores
  config.py          Variables de entorno
  basedatos.py       Conexión y sesión por solicitud
  modelos.py         Tablas usuarios y analisis
  esquemas.py        Modelos Pydantic de entrada y salida
  seguridad.py       bcrypt, JWT y roles
  errores.py         Excepciones y respuesta de error uniforme
  inicio.py          Crea las tablas y las cuentas iniciales
  rutas/             Endpoints: autenticacion, usuarios, knn, analisis
  servicios/knn.py   Algoritmo KNN
  ejemplos/          iris.csv y viviendas.csv (datos ficticios)
web/                 Interfaz en HTML, CSS y JavaScript
pruebas/             Pruebas automáticas
render.yaml          Configuración del despliegue
```

## Endpoints

| Método | Ruta | Acceso | Función |
|---|---|---|---|
| POST | `/login` | Público | Iniciar sesión y obtener el token |
| POST | `/registro` | Público | Crear una cuenta con rol usuario |
| GET | `/perfil` | Con sesión | Ver la cuenta propia |
| POST | `/knn/clasificacion` | Con sesión | Clasificar observaciones |
| POST | `/knn/regresion` | Con sesión | Predecir valores numéricos |
| POST | `/knn/mejor-k` | Con sesión | Comparar valores de k |
| GET | `/knn/ejemplos/{nombre}` | Con sesión | Datos de ejemplo: `iris`, `viviendas` |
| GET | `/analisis` | Con sesión | Historial propio; el administrador ve todo |
| GET, DELETE | `/analisis/{id}` | Dueño o administrador | Consultar o eliminar |
| GET, POST | `/usuarios` | Administrador | Listar o crear |
| GET, PUT, DELETE | `/usuarios/{id}` | Administrador | Consultar, actualizar o eliminar |
| GET | `/salud` | Público | Comprobar API y base de datos |

Ejemplo desde otro programa:

```python
import requests

URL = "https://SU-SERVICIO.onrender.com"
r = requests.post(f"{URL}/login", json={"usuario": "jhair", "contrasena": "..."})
token = r.json()["resultados"]["token_acceso"]
r = requests.post(f"{URL}/knn/clasificacion", headers={"Authorization": f"Bearer {token}"}, json={
    "variables": ["horas_estudio", "asistencia"],
    "datos": [[2, 55], [3, 60], [4, 58], [8, 90], [9, 85], [7, 95]],
    "etiquetas": ["desaprobado"] * 3 + ["aprobado"] * 3,
    "nuevas_observaciones": [[8, 88]], "k": 3,
})
print(r.json()["resultados"]["resultado"]["predicciones"][0]["prediccion"])   # aprobado
```

## Límites

De 5 a 1000 observaciones, hasta 30 variables numéricas y hasta 200 observaciones nuevas por solicitud.

## Pruebas

```bash
pip install -r requirements-dev.txt
python -m pytest pruebas
```

Comprueban permisos, validaciones y errores, y que el algoritmo propio dé los mismos resultados que scikit-learn
con las cuatro métricas de distancia.
