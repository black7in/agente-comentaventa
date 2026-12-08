# Clasificador (proyecto base)

Servicio de predicción del primer parcial, reutilizado **sin modificaciones** como herramienta del agente.

| Dato | Valor |
|---|---|
| Repositorio | https://github.com/JOVAS45/comentaVentaAI |
| Versión | tag `entrega-final` (commit `92509d1f7012cc07421f557aa52181dd1ad235df`) |
| Endpoint usado | `POST /api/predict` con `{"texto": "..."}` |
| Clases | Pedido, Pregunta, PagoEnvio, Objeción, Otros |

`artifacts/model.joblib` y `artifacts/metrics.json` son el modelo entrenado en el primer parcial.
Se montan en el contenedor en modo solo lectura; no se reentrena.
