"""Gestión de usuarios. Todos los endpoints exigen el rol de administrador."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errores import ErrorAPI
from app.esquemas import ActualizarUsuario, CrearUsuario, Respuesta, UsuarioSalida
from app.modelos import Usuario
from app.seguridad import Administrador, SesionBD, exigir_administrador, generar_hash

ruta = APIRouter(prefix="/usuarios", tags=["Usuarios (administrador)"],
                 dependencies=[Depends(exigir_administrador)])


def guardar_usuario(sesion: Session, usuario: str, nombre: str, contrasena: str, rol: str) -> Usuario:
    cuenta = Usuario(usuario=usuario, nombre=nombre, contrasena_hash=generar_hash(contrasena), rol=rol)
    sesion.add(cuenta)
    try:
        sesion.commit()
    except IntegrityError:
        sesion.rollback()
        raise ErrorAPI(409, "El nombre de usuario ya está registrado", "usuario",
                       "Elija otro nombre de usuario") from None
    return cuenta


def _buscar(sesion: Session, usuario_id: int) -> Usuario:
    cuenta = sesion.get(Usuario, usuario_id)
    if not cuenta:
        raise ErrorAPI(404, "El usuario solicitado no existe")
    return cuenta


@ruta.get("", response_model=Respuesta[list[UsuarioSalida]], summary="Listar usuarios")
def listar(sesion: SesionBD):
    cuentas = sesion.scalars(select(Usuario).order_by(Usuario.id)).all()
    return {"mensaje": "Usuarios obtenidos correctamente", "resultados": cuentas}


@ruta.get("/{usuario_id}", response_model=Respuesta[UsuarioSalida], summary="Consultar un usuario")
def consultar(usuario_id: int, sesion: SesionBD):
    return {"mensaje": "Usuario obtenido correctamente", "resultados": _buscar(sesion, usuario_id)}


@ruta.post("", response_model=Respuesta[UsuarioSalida], status_code=201, summary="Crear un usuario")
def crear(datos: CrearUsuario, sesion: SesionBD):
    cuenta = guardar_usuario(sesion, datos.usuario, datos.nombre, datos.contrasena, datos.rol)
    return {"mensaje": "Usuario creado correctamente", "resultados": cuenta}


@ruta.put("/{usuario_id}", response_model=Respuesta[UsuarioSalida], summary="Actualizar un usuario")
def actualizar(usuario_id: int, datos: ActualizarUsuario, sesion: SesionBD, actual: Administrador):
    cuenta = _buscar(sesion, usuario_id)
    # Evita que el sistema se quede sin nadie que pueda administrarlo.
    if cuenta.id == actual.id and (datos.rol != "administrador" or not datos.activo):
        raise ErrorAPI(409, "No puede quitarse el rol de administrador ni desactivar su propia cuenta")
    cuenta.nombre, cuenta.rol, cuenta.activo = datos.nombre, datos.rol, datos.activo
    if datos.contrasena:
        cuenta.contrasena_hash = generar_hash(datos.contrasena)
    sesion.commit()
    return {"mensaje": "Usuario actualizado correctamente", "resultados": cuenta}


@ruta.delete("/{usuario_id}", response_model=Respuesta[UsuarioSalida], summary="Eliminar un usuario")
def eliminar(usuario_id: int, sesion: SesionBD, actual: Administrador):
    """Elimina la cuenta y todos sus análisis. No se puede deshacer."""
    cuenta = _buscar(sesion, usuario_id)
    if cuenta.id == actual.id:
        raise ErrorAPI(409, "No puede eliminar su propia cuenta")
    salida = UsuarioSalida.model_validate(cuenta)
    sesion.delete(cuenta)
    sesion.commit()
    return {"mensaje": "Usuario eliminado correctamente", "resultados": salida}
