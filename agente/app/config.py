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
)
