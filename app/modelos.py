"""Tablas de la base de datos."""

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.basedatos import Base


def ahora_utc() -> datetime:
    return datetime.now(timezone.utc)


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    nombre: Mapped[str] = mapped_column(String(100))
    contrasena_hash: Mapped[str] = mapped_column(String(100))
    rol: Mapped[str] = mapped_column(String(20), default="usuario")
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora_utc)

    analisis: Mapped[list["Analisis"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )


class Analisis(Base):
    __tablename__ = "analisis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(100))
    tipo: Mapped[str] = mapped_column(String(30), index=True)
    parametros: Mapped[dict] = mapped_column(JSON)
    datos: Mapped[dict] = mapped_column(JSON)
    resultados: Mapped[dict] = mapped_column(JSON)
    ejecutado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=ahora_utc, index=True
    )

    usuario: Mapped[Usuario] = relationship(back_populates="analisis")
