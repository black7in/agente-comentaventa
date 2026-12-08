"""API del agente. La aplicación web (y el modo live) usan estos endpoints."""
import logging
from contextlib import asynccontextmanager
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Query, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import agente, herramientas, live, llm
from .config import CONFIG
from .db import consultar, pool
from .validacion import validar_texto

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # TikTokLive hace muchas peticiones


@asynccontextmanager
async def lifespan(_: FastAPI):
    pool.open()
    yield
    pool.close()


app = FastAPI(title="Agente ComentaVenta", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])


class ComentarioEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={
        "examples": [{"comentario": "yo el 4 en 38 negro", "usuario": "maria_lp"}]})

    comentario: str
    usuario: str | None = Field(default=None, max_length=50, pattern=r"^[\w.]+$")
    origen: Literal["manual", "live", "prueba"] = "manual"

    _comentario = field_validator("comentario")(validar_texto)


class DecisionEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["aprobar", "corregir", "rechazar"]
    respuesta: str | None = None

    @model_validator(mode="after")
    def revisar_correccion(self):
        if self.decision == "corregir":
            if self.respuesta is None:
                raise ValueError("Para corregir hay que enviar la respuesta corregida.")
            self.respuesta = validar_texto(self.respuesta)
        elif self.respuesta is not None:
            raise ValueError("Solo se envía 'respuesta' al corregir.")
        return self


@app.get("/api/health", tags=["estado"])
def health():
    try:
        httpx.get(f"{CONFIG.clasificador_url}/api/health", timeout=2).raise_for_status()
        clasificador = "ok"
    except httpx.HTTPError:
        clasificador = "no disponible"
    return {"estado": "ok", "clasificador": clasificador,
            "llm_configurado": llm.configurado(), "modelo_llm": CONFIG.openai_model,
            "limites": {"llamadas_llm": CONFIG.max_llamadas_llm,
                        "llamadas_herramienta": CONFIG.max_llamadas_herramienta,
                        "live_comentarios_por_sesion": CONFIG.live_max_comentarios}}


@app.post("/api/agente/comentarios", status_code=201, tags=["agente"])
def procesar_comentario(entrada: ComentarioEntrada):
    """Procesa un comentario y devuelve la ejecución con su traza completa."""
    ejecucion_id = agente.procesar(entrada.comentario, entrada.usuario, entrada.origen)
    return agente.obtener(ejecucion_id)


@app.post("/api/agente/ejecuciones/{ejecucion_id}/decision", tags=["agente"])
def decidir(ejecucion_id: int, entrada: DecisionEntrada):
    """El vendedor aprueba, corrige o rechaza la propuesta del agente."""
    try:
        agente.decidir(ejecucion_id, entrada.decision, entrada.respuesta)
    except agente.EjecucionNoEncontrada:
        raise HTTPException(404, "La ejecución no existe.") from None
    except agente.EstadoInvalido as exc:
        raise HTTPException(409, str(exc)) from None
    return agente.obtener(ejecucion_id)


@app.get("/api/agente/ejecuciones", tags=["agente"])
def listar_ejecuciones(limite: int = Query(50, ge=1, le=200)):
    return agente.listar(limite)


@app.get("/api/agente/ejecuciones/{ejecucion_id}", tags=["agente"])
def obtener_ejecucion(ejecucion_id: int):
    try:
        return agente.obtener(ejecucion_id)
    except agente.EjecucionNoEncontrada:
        raise HTTPException(404, "La ejecución no existe.") from None


@app.get("/api/productos", tags=["catálogo"])
def productos():
    return herramientas.listar_catalogo()


@app.get("/api/pedidos", tags=["catálogo"])
def pedidos():
    return consultar(
        "SELECT pe.id, pe.fecha, pe.ejecucion_id, pr.numero, pr.nombre, pe.usuario, pe.talla, "
        "pe.color, pe.cantidad, pe.precio_unitario, pe.estado "
        "FROM pedidos pe JOIN productos pr ON pr.id = pe.producto_id ORDER BY pe.id DESC")


@app.websocket("/api/live/{usuario}")
async def modo_live(websocket: WebSocket, usuario: str):
    """Procesa con el agente los comentarios de un live de TikTok (o de la demo
    con usuario 'demo'). Ver app/live.py para el protocolo de mensajes."""
    await live.manejar(websocket, usuario)
