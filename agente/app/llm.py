"""Cliente mínimo del modelo de lenguaje (OpenAI) que siempre devuelve JSON."""
import json

import openai

from .config import CONFIG


class ErrorLLM(Exception):
    """El modelo de lenguaje no respondió o devolvió algo inválido."""


class FormatoInvalido(ErrorLLM):
    """El modelo respondió, pero su salida no cumple el esquema esperado."""


_cliente = (openai.OpenAI(api_key=CONFIG.openai_api_key, timeout=CONFIG.timeout_llm_s, max_retries=1)
            if CONFIG.openai_api_key else None)


def configurado() -> bool:
    return _cliente is not None


def pedir_json(sistema: str, usuario: str) -> dict:
    if _cliente is None:
        raise ErrorLLM("falta OPENAI_API_KEY en el archivo .env")
    try:
        respuesta = _cliente.chat.completions.create(
            model=CONFIG.openai_model,
            temperature=0,  # decisiones lo más reproducibles posible
            seed=7,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": sistema},
                      {"role": "user", "content": usuario}],
        )
    except openai.OpenAIError as exc:
        raise ErrorLLM(f"{type(exc).__name__}: {exc}") from exc
    contenido = respuesta.choices[0].message.content or ""
    try:
        return json.loads(contenido)
    except json.JSONDecodeError as exc:
        raise ErrorLLM(f"la respuesta no es JSON: {contenido[:200]}") from exc
