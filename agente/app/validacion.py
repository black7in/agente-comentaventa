"""Validación de comentarios compartida por la API y el modo Live."""
import re

from .config import CONFIG

LETRAS = re.compile(r"[a-zA-ZáéíóúüñÁÉÍÓÚÜÑ]")


def validar_texto(valor: str) -> str:
    valor = (valor or "").strip()
    if not valor:
        raise ValueError("El comentario está vacío.")
    if len(valor) > CONFIG.max_caracteres:
        raise ValueError(f"El comentario tiene {len(valor)} caracteres; el máximo es {CONFIG.max_caracteres}.")
    if not LETRAS.search(valor):
        raise ValueError("El comentario no contiene palabras.")
    return valor


def limpiar_usuario(valor: str | None) -> str | None:
    """Acepta '@usuario', 'usuario' o el link del live y devuelve solo el usuario."""
    if not valor:
        return None
    encontrado = re.search(r"@([\w.]+)", valor) or re.fullmatch(r"\s*([\w.]+)\s*", valor)
    return encontrado.group(1)[:50] if encontrado else None
