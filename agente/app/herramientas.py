"""Herramientas que el agente puede ejecutar. Todas tienen argumentos definidos
y devuelven datos simples (dict/list) que quedan registrados en la traza."""
import httpx

from .config import CONFIG
from .db import consultar, pool

TEMAS_POLITICA = ("pago", "envio", "garantia", "devolucion", "originalidad", "confianza", "precio")


class ServicioNoDisponible(Exception):
    """El servicio de predicción del primer parcial no respondió."""


class StockInsuficiente(Exception):
    """El producto ya no tiene stock para separarlo."""


# -- Modelo del primer parcial -----------------------------------------------

def clasificar_comentario(texto: str) -> dict:
    """POST /api/predict del clasificador de ComentaVenta IA (tag entrega-final)."""
    url = f"{CONFIG.clasificador_url}/api/predict"
    try:
        respuesta = httpx.post(url, json={"texto": texto}, timeout=CONFIG.timeout_clasificador_s)
    except httpx.HTTPError as exc:
        raise ServicioNoDisponible(f"sin conexión con {url} ({type(exc).__name__})") from exc
    if respuesta.status_code >= 500:
        raise ServicioNoDisponible(f"{url} respondió {respuesta.status_code}")
    if respuesta.status_code != 200:
        raise ValueError(f"el clasificador rechazó el texto: {respuesta.text[:200]}")
    datos = respuesta.json()
    return {
        "clase": datos["clase"],
        "probabilidad": datos["probabilidad"],
        "probabilidades": datos["probabilidades"],
        "version_modelo": datos["modelo"]["version"],
    }


# -- Catálogo y políticas -----------------------------------------------------

def _producto(fila: dict | None) -> dict | None:
    if fila is None:
        return None
    return {**fila, "precio_bs": float(fila["precio_bs"])}


def listar_catalogo() -> list[dict]:
    filas = consultar(
        "SELECT numero, nombre, categoria, precio_bs, tallas, colores, material, stock "
        "FROM productos WHERE activo ORDER BY numero")
    return [_producto(f) for f in filas]


def buscar_producto(numero: int) -> dict | None:
    fila = consultar(
        "SELECT numero, nombre, categoria, precio_bs, tallas, colores, material, stock "
        "FROM productos WHERE numero = %s AND activo", (numero,), uno=True)
    return _producto(fila)


def buscar_politica(tema: str) -> dict | None:
    if tema not in TEMAS_POLITICA:
        raise ValueError(f"tema desconocido: {tema}")
    return consultar("SELECT tema, seccion, contenido FROM politicas WHERE tema = %s",
                     (tema,), uno=True)


# -- Operación con efecto (solo tras aprobación humana) ---------------------

def separar_producto(ejecucion_id: int, numero: int, cantidad: int, talla: str | None,
                     color: str | None, usuario: str | None) -> dict:
    """Descuenta stock y registra el pedido en una sola transacción."""
    with pool.connection() as conn, conn.transaction():
        producto = conn.execute(
            "UPDATE productos SET stock = stock - %s "
            "WHERE numero = %s AND activo AND stock >= %s "
            "RETURNING id, nombre, precio_bs, stock",
            (cantidad, numero, cantidad)).fetchone()
        if producto is None:
            raise StockInsuficiente(f"el producto {numero} ya no tiene {cantidad} unidad(es) en stock")
        pedido = conn.execute(
            "INSERT INTO pedidos (ejecucion_id, producto_id, usuario, talla, color, cantidad, precio_unitario) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (ejecucion_id, producto["id"], usuario, talla, color, cantidad, producto["precio_bs"])).fetchone()
    return {
        "pedido_id": pedido["id"],
        "producto": producto["nombre"],
        "cantidad": cantidad,
        "total_bs": float(producto["precio_bs"]) * cantidad,
        "stock_restante": producto["stock"],
    }
