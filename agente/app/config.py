"""Configuración leída de variables de entorno (ver .env.example)."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    openai_api_key: str
    openai_model: str
    database_url: str
    clasificador_url: str
    # Límites por ejecución (un comentario procesado).
    max_llamadas_llm: int
    max_llamadas_herramienta: int
    timeout_clasificador_s: float
    timeout_llm_s: float
    max_caracteres: int
    # Modo Live: límites por sesión para acotar el costo y la carga.
    live_max_comentarios: int
    live_max_cola: int
    live_procesadores: int
    live_demo_intervalo_s: float


def _entero(nombre: str, defecto: int) -> int:
    return int(os.getenv(nombre, defecto))


CONFIG = Config(
    openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
    openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
    database_url=os.getenv("DATABASE_URL", "postgresql://agente:agente@localhost:5434/agente"),
    clasificador_url=os.getenv("CLASIFICADOR_URL", "http://localhost:8001").rstrip("/"),
    max_llamadas_llm=_entero("MAX_LLAMADAS_LLM", 2),
    max_llamadas_herramienta=_entero("MAX_LLAMADAS_HERRAMIENTA", 3),
    timeout_clasificador_s=float(os.getenv("TIMEOUT_CLASIFICADOR_S", 5)),
    timeout_llm_s=float(os.getenv("TIMEOUT_LLM_S", 20)),
    max_caracteres=300,  # el mismo máximo que acepta el clasificador
    live_max_comentarios=_entero("LIVE_MAX_COMENTARIOS", 50),
    live_max_cola=_entero("LIVE_MAX_COLA", 10),
    live_procesadores=_entero("LIVE_PROCESADORES", 2),
    live_demo_intervalo_s=float(os.getenv("LIVE_DEMO_INTERVALO_S", 3)),
)
