# Agente ComentaVenta

Agente de IA que ayuda a un vendedor a responder los comentarios de su live de TikTok.
Cada comentario se clasifica con el **modelo del primer parcial (ComentaVenta IA)**. Después,
un modelo de lenguaje decide la ruta, consulta el catálogo o las políticas de la tienda y
redacta una respuesta. **El vendedor aprueba, corrige o rechaza** cada propuesta antes de que se use.

- **Entrada:** un comentario del live (escrito a mano o leído del chat de TikTok) y su autor.
- **Resultado verificable:** una respuesta propuesta que cita su fuente (producto o política).
  Si es un pedido aprobado, además se registra el pedido y se descuenta el stock.
- **Patrones agénticos:** Router y especialistas, Prompt chaining y Human in the loop.

El informe técnico (diagrama, justificación de patrones, matriz de pruebas y declaración de uso de IA)
está en [`docs/informe.md`](docs/informe.md).

## Proyecto base

| Dato | Valor |
|---|---|
| Repositorio | https://github.com/JOVAS45/comentaVentaAI |
| Versión | tag `entrega-final` (commit `92509d1f7012cc07421f557aa52181dd1ad235df`) |
| Uso | servicio de predicción **sin modificaciones**, expuesto al agente como la herramienta `clasificar_comentario` (`POST /api/predict`) |
| Modelo | `clasificador/artifacts/model.joblib` (versión `20261103-042035`), montado en solo lectura |

## Arquitectura

| Servicio | Puerto | Descripción |
|---|---|---|
| `clasificador` | 8001 | API del primer parcial, construida desde el tag `entrega-final` |
| `db` | 5434 | PostgreSQL 16: catálogo, políticas, pedidos y registro del agente |
| `agente` | 8002 | FastAPI + OpenAI: router, especialistas, cadena de prompts, aprobación y modo Live |
| `frontend` | 8080 | React + nginx: aplicación web del agente |

## Instalación

Requisitos: Docker Desktop (con Docker Compose) y una API key de OpenAI.

```bash
git clone https://github.com/black7in/agente-comentaventa.git
cd agente-comentaventa

# 1. Construir una sola vez la imagen del clasificador desde el tag entrega-final
sh scripts/construir_clasificador.sh

# 2. Configurar
cp .env.example .env        # y completar OPENAI_API_KEY

# 3. Levantar todo
docker compose up -d --build
```

Abre **http://localhost:8080**. La documentación interactiva de la API está en http://localhost:8002/docs.

Para reiniciar la base de datos con los datos de demostración: `docker compose down -v && docker compose up -d`.

## Configuración (`.env`)

| Variable | Por defecto | Descripción |
|---|---|---|
| `OPENAI_API_KEY` | — | Obligatoria. Sin ella el agente responde con un error claro |
| `OPENAI_MODEL` | `gpt-4o-mini` | Modelo de lenguaje del router y del redactor |
| `MAX_LLAMADAS_LLM` | `2` | Máximo de llamadas al LLM por comentario |
| `MAX_LLAMADAS_HERRAMIENTA` | `3` | Máximo de llamadas a herramientas por comentario |
| `LIVE_MAX_COMENTARIOS` | `50` | Máximo de comentarios procesados por sesión de Live |
| `CLASIFICADOR_PORT`, `DB_PORT`, `AGENTE_PORT`, `FRONTEND_PORT` | 8001, 5434, 8002, 8080 | Puertos publicados |

## Uso

- **Agente:** escribe un comentario o elige uno de los casos de prueba. Verás la clase del modelo,
  la ruta del router y su motivo, la respuesta propuesta (editable) y la traza paso a paso.
- **Live:** conecta con el @usuario o el link de un live de TikTok (solo lectura), o usa el
  **Live de demostración**, que simula un chat. A la derecha quedan las propuestas por aprobar.
- **Historial:** todas las ejecuciones con su traza; las pendientes se pueden decidir ahí.
- **Catálogo y pedidos:** stock actual y pedidos separados con aprobación del vendedor.

Para demostrar el fallo del servicio de predicción: `docker compose stop clasificador`
(y `docker compose start clasificador` para restaurarlo).

## Pruebas

Con los servicios levantados:

```bash
python pruebas/correr_pruebas.py
```

El script corre los 5 escenarios del enunciado y 2 casos extra. En el caso de fallo detiene y
restaura el clasificador por su cuenta. Compara ruta, acción y estado, no el texto, porque el LLM
puede redactar distinto en cada corrida. La evidencia queda en `pruebas/resultados/<fecha>/`:
`matriz.md` y una traza completa por caso (`caso_N.json`).

## Estructura

```
agente/app/
  main.py          API REST + WebSocket del modo Live
  agente.py        orquestación: router, especialistas, redactor, guardas y aprobación
  prompts.py       prompts del router y del redactor
  herramientas.py  clasificar_comentario, buscar_producto, buscar_politica, separar_producto
  llm.py           cliente OpenAI (salida JSON, temperatura 0)
  registro.py      traza de cada paso y límites de llamadas
  live.py          TikTokLive / live de demostración con cola acotada
  validacion.py    validación de comentarios y usuarios
db/init.sql        esquema y datos de demostración
frontend/src/      aplicación web (React)
pruebas/           script de casos reproducibles y evidencia
clasificador/      modelo entrenado del primer parcial
docs/informe.md    informe técnico
```
