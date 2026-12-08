"""Registro de cada ejecución del agente y control de límites.

Cada paso (validación, decisión del router, llamada al LLM, herramienta,
intervención humana o error) se guarda apenas ocurre en la tabla `pasos`,
así la demostración se puede reproducir aunque la ejecución falle a la mitad.
"""
import logging
import time

from .config import CONFIG
from .db import a_json, consultar, jsonb

log = logging.getLogger("agente")

_CAMPOS = {
    "clase_modelo", "probabilidad_modelo", "ruta", "motivo_ruta", "parametros", "hechos",
    "accion", "estado", "respuesta_propuesta", "fuente", "respuesta_final", "error",
}
_CAMPOS_JSON = {"parametros", "hechos"}


class LimiteExcedido(Exception):
    """Se alcanzó el máximo de llamadas permitido en una ejecución."""


class Traza:
    def __init__(self, ejecucion_id: int, orden: int = 0,
                 llamadas_llm: int = 0, llamadas_herramienta: int = 0):
        self.id = ejecucion_id
        self.orden = orden
        self.llamadas_llm = llamadas_llm
        self.llamadas_herramienta = llamadas_herramienta

    @classmethod
    def nueva(cls, comentario: str, usuario: str | None, origen: str) -> "Traza":
        fila = consultar(
            "INSERT INTO ejecuciones (comentario, usuario, origen) VALUES (%s, %s, %s) RETURNING id",
            (comentario, usuario, origen), uno=True)
        return cls(fila["id"])

    @classmethod
    def reanudar(cls, fila: dict) -> "Traza":
        """Continúa la traza de una ejecución pausada (decisión del vendedor)."""
        orden = consultar("SELECT COALESCE(MAX(orden), 0) AS n FROM pasos WHERE ejecucion_id = %s",
                          (fila["id"],), uno=True)["n"]
        return cls(fila["id"], orden, fila["llamadas_llm"], fila["llamadas_herramienta"])

    # -- pasos ---------------------------------------------------------------

    def paso(self, tipo: str, nombre: str, entrada=None, salida=None,
             error: str | None = None, duracion_ms: int | None = None) -> None:
        self.orden += 1
        consultar(
            "INSERT INTO pasos (ejecucion_id, orden, tipo, nombre, entrada, salida, error, duracion_ms) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (self.id, self.orden, tipo, nombre, jsonb(entrada), jsonb(salida), error, duracion_ms))
        log.info("ejecucion=%s paso=%s tipo=%s nombre=%s salida=%s error=%s",
                 self.id, self.orden, tipo, nombre, a_json(salida)[:300], error)

    def ejecutar(self, tipo: str, nombre: str, entrada, funcion):
        """Corre una llamada al LLM o a una herramienta respetando el límite y la registra."""
        self._consumir(tipo, nombre)
        inicio = time.perf_counter()
        try:
            salida = funcion()
        except Exception as exc:
            self.paso(tipo, nombre, entrada, error=f"{type(exc).__name__}: {exc}",
                      duracion_ms=_ms(inicio))
            raise
        self.paso(tipo, nombre, entrada, salida, duracion_ms=_ms(inicio))
        return salida

    def _consumir(self, tipo: str, nombre: str) -> None:
        if tipo == "llm":
            usadas, maximo = self.llamadas_llm, CONFIG.max_llamadas_llm
        else:
            usadas, maximo = self.llamadas_herramienta, CONFIG.max_llamadas_herramienta
        if usadas >= maximo:
            mensaje = f"límite de {maximo} llamadas de tipo '{tipo}' alcanzado antes de '{nombre}'"
            self.paso("error", nombre, error=mensaje)
            raise LimiteExcedido(mensaje)
        if tipo == "llm":
            self.llamadas_llm += 1
        else:
            self.llamadas_herramienta += 1

    # -- ejecución -----------------------------------------------------------

    def actualizar(self, finalizar: bool = False, **campos) -> None:
        desconocidos = set(campos) - _CAMPOS
        if desconocidos:
            raise ValueError(f"Campos no permitidos: {desconocidos}")
        valores = [jsonb(v) if k in _CAMPOS_JSON else v for k, v in campos.items()]
        asignaciones = [f"{k} = %s" for k in campos]
        asignaciones += ["llamadas_llm = %s", "llamadas_herramienta = %s"]
        valores += [self.llamadas_llm, self.llamadas_herramienta]
        if finalizar:
            asignaciones.append("finalizada = now()")
        consultar(f"UPDATE ejecuciones SET {', '.join(asignaciones)} WHERE id = %s",
                  (*valores, self.id))


def _ms(inicio: float) -> int:
    return round((time.perf_counter() - inicio) * 1000)
