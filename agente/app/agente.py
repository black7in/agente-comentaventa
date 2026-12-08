"""Orquestación del agente.

Patrones agénticos:
  * Router y especialistas: el LLM (con la clase del modelo del primer parcial
    como señal) elige la ruta; cada ruta tiene un especialista con sus herramientas.
  * Prompt chaining: router -> herramienta del especialista -> redactor. La salida
    de la primera llamada al LLM decide qué se consulta y lo consultado es la
    entrada de la segunda.
  * Human in the loop: ninguna respuesta se publica ni se separa un producto sin
    que el vendedor apruebe, corrija o rechace.
"""
import logging
import unicodedata
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from . import herramientas, llm, prompts
from .db import consultar
from .herramientas import ServicioNoDisponible, StockInsuficiente
from .llm import ErrorLLM, FormatoInvalido
from .registro import LimiteExcedido, Traza

log = logging.getLogger("agente")

Ruta = Literal["pedido", "pregunta", "pago_envio", "objecion", "pedir_info", "ignorar", "fuera_alcance"]
Tema = Literal["pago", "envio", "garantia", "devolucion", "originalidad", "confianza", "precio"]

PREGUNTA_PRODUCTO = "¿De qué producto me hablas? Dime su número y te ayudo 😊"
TEMA_POR_DEFECTO = {"pago_envio": "envio", "objecion": "confianza"}

MENSAJES_ERROR = {
    ServicioNoDisponible: ("El servicio de predicción (modelo del primer parcial) no está disponible, "
                           "así que el agente no pudo clasificar el comentario. Respóndelo manualmente "
                           "o vuelve a intentarlo en unos segundos."),
    # FormatoInvalido va antes que ErrorLLM porque es su subclase.
    FormatoInvalido: ("El modelo de lenguaje devolvió una respuesta con formato inválido y no se generó "
                      "ninguna propuesta. Responde este comentario manualmente."),
    ErrorLLM: ("El modelo de lenguaje no respondió correctamente y no se generó ninguna respuesta. "
               "Revisa OPENAI_API_KEY o vuelve a intentarlo."),
    LimiteExcedido: "La ejecución se detuvo porque alcanzó el límite de llamadas permitido.",
}


class DecisionRouter(BaseModel):
    ruta: Ruta
    motivo: str = Field(max_length=300)
    numero_producto: int | None = Field(default=None, ge=1)
    talla: str | None = Field(default=None, max_length=10)
    color: str | None = Field(default=None, max_length=30)
    cantidad: int = Field(default=1, ge=1, le=5)
    tema_politica: Tema | None = None
    pregunta_aclaratoria: str | None = Field(default=None, max_length=280)


class Borrador(BaseModel):
    accion: Literal["responder", "pedir_info", "separar"]
    respuesta: str = Field(min_length=1, max_length=300)
    fuente: str | None = Field(default=None, max_length=100)


class EjecucionNoEncontrada(Exception):
    pass


class EstadoInvalido(Exception):
    pass


# -- Flujo principal ----------------------------------------------------------

def procesar(comentario: str, usuario: str | None, origen: str) -> int:
    traza = Traza.nueva(comentario, usuario, origen)
    try:
        _procesar(traza, comentario, usuario)
    except Exception as exc:
        _fallar(traza, exc)
    return traza.id


def _procesar(traza: Traza, comentario: str, usuario: str | None) -> None:
    # 1. Herramienta: modelo del primer parcial.
    clasificacion = traza.ejecutar("herramienta", "clasificar_comentario", {"texto": comentario},
                                   lambda: herramientas.clasificar_comentario(comentario))
    traza.actualizar(clase_modelo=clasificacion["clase"],
                     probabilidad_modelo=clasificacion["probabilidad"])

    # 2. Router (LLM, primera llamada de la cadena).
    catalogo = prompts.catalogo_compacto(herramientas.listar_catalogo())
    entrada = prompts.entrada_router(comentario, clasificacion)
    crudo = traza.ejecutar("llm", "router", {"mensaje": entrada},
                           lambda: llm.pedir_json(prompts.ROUTER.format(catalogo=catalogo), entrada))
    crudo = _sanear_router(crudo, traza)
    decision = _guardas_router(_validar(DecisionRouter, crudo, traza, "router"), traza)
    traza.paso("router", decision.ruta,
               entrada={"clase_modelo": clasificacion["clase"], "probabilidad": clasificacion["probabilidad"]},
               salida={"ruta": decision.ruta, "motivo": decision.motivo,
                       "coincide_con_modelo": _coincide(decision.ruta, clasificacion["clase"])})
    traza.actualizar(ruta=decision.ruta, motivo_ruta=decision.motivo,
                     parametros=decision.model_dump(exclude={"ruta", "motivo"}))

    # 3. Rutas que terminan sin especialista.
    if decision.ruta == "fuera_alcance":
        traza.actualizar(estado="fuera_alcance", finalizar=True)
        return
    if decision.ruta == "ignorar":
        traza.actualizar(estado="ignorada", finalizar=True)
        return
    if decision.ruta == "pedir_info":
        respuesta = _mencionar(usuario, decision.pregunta_aclaratoria)
        traza.actualizar(accion="pedir_info", respuesta_propuesta=respuesta, estado="pendiente_aprobacion")
        return

    # 4. Especialista: herramientas de su ruta.
    hechos = _especialista(decision, traza)

    # 5. Redactor (LLM, segunda llamada de la cadena) con los hechos obtenidos.
    entrada = prompts.entrada_redactor(comentario, usuario, decision.ruta, hechos)
    crudo = traza.ejecutar("llm", "redactor", {"mensaje": entrada},
                           lambda: llm.pedir_json(prompts.REDACTOR, entrada))
    borrador = _guardas_borrador(_validar(Borrador, crudo, traza, "redactor"), decision.ruta, hechos, traza)

    # 6. Pausa: queda esperando la decisión del vendedor.
    traza.actualizar(hechos=hechos, accion=borrador.accion, respuesta_propuesta=borrador.respuesta,
                     fuente=borrador.fuente, estado="pendiente_aprobacion")


def _especialista(decision: DecisionRouter, traza: Traza) -> dict:
    if decision.ruta in ("pedido", "pregunta"):
        numero = decision.numero_producto
        producto = traza.ejecutar("herramienta", "buscar_producto", {"numero": numero},
                                  lambda: herramientas.buscar_producto(numero))
        return evaluar_producto(producto, decision)
    tema = decision.tema_politica
    politica = traza.ejecutar("herramienta", "buscar_politica", {"tema": tema},
                              lambda: herramientas.buscar_politica(tema))
    return {"politica": politica}


def evaluar_producto(producto: dict | None, decision: DecisionRouter) -> dict:
    """Compara lo que pide el cliente con el catálogo. El resultado es lo que el
    redactor usa para decidir si separar, pedir información o solo responder."""
    if producto is None:
        return {"producto_existe": False, "numero": decision.numero_producto}
    faltan = []
    talla_valida = _opcion_valida(decision.talla, producto["tallas"], "talla", faltan)
    color_valido = _opcion_valida(decision.color, producto["colores"], "color", faltan)
    disponible = producto["stock"] >= decision.cantidad
    return {
        "producto_existe": True,
        "producto": producto,
        "solicitado": {"talla": decision.talla, "color": decision.color, "cantidad": decision.cantidad},
        "talla_valida": talla_valida,
        "color_valido": color_valido,
        "faltan": faltan,
        "disponible": disponible,
        "puede_separar": (decision.ruta == "pedido" and disponible and not faltan
                          and talla_valida is not False and color_valido is not False),
    }


def _opcion_valida(valor: str | None, opciones: list[str], nombre: str, faltan: list) -> bool | None:
    """None = no aplica (el producto no tiene esa opción o no la pidió en una pregunta)."""
    if not opciones:
        return None
    if valor is None:
        faltan.append(nombre)
        return None
    return _normalizar(valor) in {_normalizar(o) for o in opciones}


# -- Guardas: el código valida lo que decide el LLM ---------------------------

def _validar(modelo, crudo: dict, traza: Traza, nombre: str):
    try:
        return modelo.model_validate(crudo)
    except ValidationError as exc:
        traza.paso("validacion", nombre, entrada=crudo, error=str(exc)[:500])
        raise FormatoInvalido(f"la salida del {nombre} no cumple el formato esperado") from exc


def _sanear_router(crudo: dict, traza: Traza) -> dict:
    """Un tema de política inventado por el LLM no aborta la ejecución: se
    descarta y luego la guarda aplica el tema por defecto de la ruta."""
    tema = crudo.get("tema_politica")
    if tema is not None and tema not in herramientas.TEMAS_POLITICA:
        traza.paso("validacion", "tema_desconocido", entrada={"tema_politica": tema},
                   salida={"tema_politica": None}, error=f"tema '{tema}' no existe en las políticas")
        crudo = {**crudo, "tema_politica": None}
    return crudo


def _guardas_router(decision: DecisionRouter, traza: Traza) -> DecisionRouter:
    cambios = {}
    if decision.ruta in ("pedido", "pregunta") and decision.numero_producto is None:
        cambios["ruta"] = "pedir_info"
    if (cambios.get("ruta", decision.ruta) == "pedir_info") and not decision.pregunta_aclaratoria:
        cambios["pregunta_aclaratoria"] = PREGUNTA_PRODUCTO
    if decision.ruta in TEMA_POR_DEFECTO and decision.tema_politica is None:
        cambios["tema_politica"] = TEMA_POR_DEFECTO[decision.ruta]
    if cambios:
        traza.paso("validacion", "guardas_router", entrada=decision.model_dump(), salida=cambios)
        decision = decision.model_copy(update=cambios)
    return decision


def _guardas_borrador(borrador: Borrador, ruta: str, hechos: dict, traza: Traza) -> Borrador:
    if borrador.accion == "separar" and not hechos.get("puede_separar"):
        traza.paso("validacion", "guardas_redactor", entrada=borrador.model_dump(),
                   salida={"accion": "responder"},
                   error="el LLM propuso separar pero los hechos no lo permiten")
        borrador = borrador.model_copy(update={"accion": "responder"})
    if borrador.fuente is None and hechos.get("producto"):
        borrador = borrador.model_copy(update={"fuente": f"Producto {hechos['producto']['numero']}"})
    return borrador


# -- Human in the loop --------------------------------------------------------

def decidir(ejecucion_id: int, decision: str, respuesta: str | None) -> None:
    fila = consultar("SELECT * FROM ejecuciones WHERE id = %s", (ejecucion_id,), uno=True)
    if fila is None:
        raise EjecucionNoEncontrada(ejecucion_id)
    if fila["estado"] != "pendiente_aprobacion":
        raise EstadoInvalido(f"la ejecución está en estado '{fila['estado']}', no espera aprobación")

    traza = Traza.reanudar(fila)
    traza.paso("humano", decision, entrada={"respuesta_propuesta": fila["respuesta_propuesta"],
                                            "accion": fila["accion"], "respuesta_corregida": respuesta})
    if decision == "rechazar":
        traza.actualizar(estado="rechazada", finalizar=True)
        return

    if fila["accion"] == "separar":
        p = fila["parametros"]
        argumentos = {"numero": p["numero_producto"], "cantidad": p["cantidad"], "talla": p["talla"],
                      "color": p["color"], "usuario": fila["usuario"]}
        try:
            traza.ejecutar("herramienta", "separar_producto", argumentos,
                           lambda: herramientas.separar_producto(ejecucion_id, **argumentos))
        except (StockInsuficiente, LimiteExcedido) as exc:
            traza.actualizar(estado="error", error=f"No se pudo separar el producto: {exc}.", finalizar=True)
            return

    final = respuesta if decision == "corregir" else fila["respuesta_propuesta"]
    traza.actualizar(estado="aprobada" if decision == "aprobar" else "corregida",
                     respuesta_final=final, finalizar=True)


# -- Consultas ----------------------------------------------------------------

def obtener(ejecucion_id: int) -> dict:
    fila = consultar("SELECT * FROM ejecuciones WHERE id = %s", (ejecucion_id,), uno=True)
    if fila is None:
        raise EjecucionNoEncontrada(ejecucion_id)
    fila["pasos"] = consultar(
        "SELECT orden, fecha, tipo, nombre, entrada, salida, error, duracion_ms "
        "FROM pasos WHERE ejecucion_id = %s ORDER BY orden", (ejecucion_id,))
    return fila


def listar(limite: int) -> list[dict]:
    return consultar("SELECT * FROM ejecuciones ORDER BY id DESC LIMIT %s", (limite,))


# -- Utilidades ---------------------------------------------------------------

def _fallar(traza: Traza, exc: Exception) -> None:
    mensaje = next((m for tipo, m in MENSAJES_ERROR.items() if isinstance(exc, tipo)), None)
    if mensaje is None:
        log.exception("error inesperado en la ejecución %s", traza.id)
        mensaje = "Error interno del agente; revisa el registro de la ejecución."
    traza.paso("error", "ejecucion", salida={"mensaje_usuario": mensaje},
               error=f"{type(exc).__name__}: {exc}")
    traza.actualizar(estado="error", error=mensaje, finalizar=True)


_RUTA_POR_CLASE = {"Pedido": "pedido", "Pregunta": "pregunta", "PagoEnvio": "pago_envio",
                   "Objecion": "objecion", "Otros": "ignorar"}


def _coincide(ruta: str, clase: str) -> bool:
    return _RUTA_POR_CLASE.get(clase) == ruta


def _mencionar(usuario: str | None, texto: str) -> str:
    return f"@{usuario} {texto}" if usuario and not texto.startswith("@") else texto


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.strip().lower()
