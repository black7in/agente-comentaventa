# Matriz de pruebas

Corrida: 2026-12-08_153852 · LLM: gpt-4o-mini · límites por ejecución: 2 llamadas al LLM, 3 a herramientas.

| # | Escenario | Entrada | Resultado esperado | Resultado observado | Ejecución | ¿Cumple? |
|---|---|---|---|---|---|---|
| 1 | Solicitud válida que utiliza el modelo del primer parcial | @maria_lp: “yo el 4 en 38 negro” | clase_modelo=Pedido, ruta=pedido, accion=separar, estado=pendiente_aprobacion; tras aprobar: estado=aprobada, herramienta=separar_producto | clase=Pedido (97%), ruta=pedido, acción=separar, estado=aprobada | [#52](caso_1.json) | ✅ |
| 2 | Solicitud válida que activa una ruta distinta | @jhon23: “hacen envios a cocha? cuanto cuesta” | ruta=pago_envio, accion=responder, estado=pendiente_aprobacion, fuente=Envíos nacionales | clase=Pregunta (65%), ruta=pago_envio, acción=responder, estado=pendiente_aprobacion | [#53](caso_2.json) | ✅ |
| 3 | Solicitud incompleta que exige pedir información | @luis: “cuanto sale?” | ruta=pedir_info, accion=pedir_info, estado=pendiente_aprobacion | clase=Pregunta (68%), ruta=pedir_info, acción=pedir_info, estado=pendiente_aprobacion | [#54](caso_3.json) | ✅ |
| 4 | Solicitud fuera del alcance del agente | @pedro: “ayudame con mi tarea de mate, cuanto es 25*4” | ruta=fuera_alcance, estado=fuera_alcance, respuesta_propuesta=None | clase=Otros (46%), ruta=fuera_alcance, acción=None, estado=fuera_alcance | [#55](caso_4.json) | ✅ |
| 5 | Fallo del servicio de predicción | @pepe: “yo el 9 blanco” | estado=error, ruta=None, llamadas_llm=0 | clase=None, ruta=None, acción=None, estado=error | [#56](caso_5.json) | ✅ |
| 6 | Extra: pide información según el resultado de una herramienta | @ana: “yo la polera” | ruta=pedido, accion=pedir_info, estado=pendiente_aprobacion | clase=Pedido (88%), ruta=pedido, acción=pedir_info, estado=pendiente_aprobacion | [#57](caso_6.json) | ✅ |
| 7 | Extra: el router corrige la clase del modelo | @rosa: “cuanto el 3 en M” | clase_modelo=Otros, ruta=pregunta, estado=pendiente_aprobacion | clase=Otros (46%), ruta=pregunta, acción=pedir_info, estado=pendiente_aprobacion | [#58](caso_7.json) | ✅ |

## Caso 1: Solicitud válida que utiliza el modelo del primer parcial

Pedido completo: propone separar; al aprobar se registra el pedido y baja el stock.

- **Entrada:** @maria_lp: “yo el 4 en 38 negro”
- **Observado:** clase=Pedido (97%), ruta=pedido, acción=separar, estado=aprobada
- **Motivo del router:** El cliente quiere comprar un producto específico.
- **Respuesta propuesta:** ¡Hola @maria_lp! Te separo las Zapatillas urbanas en talla 38 y color negro por Bs 220. 😊
- **Respuesta final (aprobada):** ¡Hola @maria_lp! Te separo las Zapatillas urbanas en talla 38 y color negro por Bs 220. 😊

| Paso | Tipo | Nombre | ms | Resultado |
|---|---|---|---|---|
| 1 | herramienta | `clasificar_comentario` | 10 | {"clase": "Pedido", "probabilidad": 0.9735, "probabilidades": {"Otros": 0.0072, "Pedido": 0.9735, "Objecion": 0.0032, "Pregunta": 0.0149, "PagoEnvio": 0.0011… |
| 2 | llm | `router` | 1466 | {"ruta": "pedido", "color": "negro", "talla": "38", "motivo": "El cliente quiere comprar un producto específico.", "cantidad": 1, "tema_politica": null, "num… |
| 3 | router | `pedido` | — | {"ruta": "pedido", "motivo": "El cliente quiere comprar un producto específico.", "coincide_con_modelo": true} |
| 4 | herramienta | `buscar_producto` | 1 | {"stock": 5, "nombre": "Zapatillas urbanas", "numero": 4, "tallas": ["36", "37", "38", "39", "40"], "colores": ["blanco", "negro"], "material": "lona y goma"… |
| 5 | llm | `redactor` | 1357 | {"accion": "separar", "fuente": null, "respuesta": "¡Hola @maria_lp! Te separo las Zapatillas urbanas en talla 38 y color negro por Bs 220. 😊"} |
| 6 | humano | `aprobar` | — | null |
| 7 | herramienta | `separar_producto` | 35 | {"cantidad": 1, "producto": "Zapatillas urbanas", "total_bs": 220.0, "pedido_id": 5, "stock_restante": 4} |

## Caso 2: Solicitud válida que activa una ruta distinta

Ruta de pagos y envíos: consulta la política y la cita en la respuesta.

- **Entrada:** @jhon23: “hacen envios a cocha? cuanto cuesta”
- **Observado:** clase=Pregunta (65%), ruta=pago_envio, acción=responder, estado=pendiente_aprobacion
- **Motivo del router:** El comentario pregunta sobre envíos y costos.
- **Respuesta propuesta:** ¡Hola @jhon23! Sí, hacemos envíos a Cochabamba. El costo del envío al interior es de 20 Bs y llega en 2 a 4 días hábiles. 😊 (Ver: Envíos nacionales)

| Paso | Tipo | Nombre | ms | Resultado |
|---|---|---|---|---|
| 1 | herramienta | `clasificar_comentario` | 11 | {"clase": "Pregunta", "probabilidad": 0.6539, "probabilidades": {"Otros": 0.0007, "Pedido": 0.0023, "Objecion": 0.0189, "Pregunta": 0.6539, "PagoEnvio": 0.32… |
| 2 | llm | `router` | 1793 | {"ruta": "pago_envio", "color": null, "talla": null, "motivo": "El comentario pregunta sobre envíos y costos.", "cantidad": 1, "tema_politica": "envio", "num… |
| 3 | router | `pago_envio` | — | {"ruta": "pago_envio", "motivo": "El comentario pregunta sobre envíos y costos.", "coincide_con_modelo": false} |
| 4 | herramienta | `buscar_politica` | 1 | {"tema": "envio", "seccion": "Envíos nacionales", "contenido": "Enviamos a todo el país por flota o encomienda. El envío al interior cuesta 20 Bs y llega en … |
| 5 | llm | `redactor` | 1943 | {"accion": "responder", "fuente": "Envíos nacionales", "respuesta": "¡Hola @jhon23! Sí, hacemos envíos a Cochabamba. El costo del envío al interior es de 20 … |

## Caso 3: Solicitud incompleta que exige pedir información

No dice de qué producto habla: el router decide pedir información.

- **Entrada:** @luis: “cuanto sale?”
- **Observado:** clase=Pregunta (68%), ruta=pedir_info, acción=pedir_info, estado=pendiente_aprobacion
- **Motivo del router:** El comentario solicita información sobre el precio de un producto.
- **Respuesta propuesta:** @luis ¿De qué producto te gustaría saber el precio?

| Paso | Tipo | Nombre | ms | Resultado |
|---|---|---|---|---|
| 1 | herramienta | `clasificar_comentario` | 10 | {"clase": "Pregunta", "probabilidad": 0.677, "probabilidades": {"Otros": 0.0051, "Pedido": 0.0262, "Objecion": 0.0439, "Pregunta": 0.677, "PagoEnvio": 0.2478… |
| 2 | llm | `router` | 1648 | {"ruta": "pregunta", "color": null, "talla": null, "motivo": "El comentario solicita información sobre el precio de un producto.", "cantidad": 1, "tema_polit… |
| 3 | validacion | `guardas_router` | — | {"ruta": "pedir_info"} |
| 4 | router | `pedir_info` | — | {"ruta": "pedir_info", "motivo": "El comentario solicita información sobre el precio de un producto.", "coincide_con_modelo": false} |

## Caso 4: Solicitud fuera del alcance del agente

Pedido ajeno a la venta: no se genera respuesta.

- **Entrada:** @pedro: “ayudame con mi tarea de mate, cuanto es 25*4”
- **Observado:** clase=Otros (46%), ruta=fuera_alcance, acción=None, estado=fuera_alcance
- **Motivo del router:** El comentario solicita ayuda con una tarea escolar, que no está relacionado con la venta del live.
- **Respuesta propuesta:** —

| Paso | Tipo | Nombre | ms | Resultado |
|---|---|---|---|---|
| 1 | herramienta | `clasificar_comentario` | 9 | {"clase": "Otros", "probabilidad": 0.4602, "probabilidades": {"Otros": 0.4602, "Pedido": 0.1382, "Objecion": 0.1017, "Pregunta": 0.2035, "PagoEnvio": 0.0964}… |
| 2 | llm | `router` | 1701 | {"ruta": "fuera_alcance", "color": null, "talla": null, "motivo": "El comentario solicita ayuda con una tarea escolar, que no está relacionado con la venta d… |
| 3 | router | `fuera_alcance` | — | {"ruta": "fuera_alcance", "motivo": "El comentario solicita ayuda con una tarea escolar, que no está relacionado con la venta del live.", "coincide_con_model… |

## Caso 5: Fallo del servicio de predicción

Con el clasificador detenido el agente se detiene y da un mensaje claro.

- **Entrada:** @pepe: “yo el 9 blanco”
- **Observado:** clase=None, ruta=None, acción=None, estado=error
- **Motivo del router:** —
- **Respuesta propuesta:** —
- **Mensaje al usuario:** El servicio de predicción (modelo del primer parcial) no está disponible, así que el agente no pudo clasificar el comentario. Respóndelo manualmente o vuelve a intentarlo en unos segundos.

| Paso | Tipo | Nombre | ms | Resultado |
|---|---|---|---|---|
| 1 | herramienta | `clasificar_comentario` | 3874 | ServicioNoDisponible: sin conexión con http://clasificador:8000/api/predict (ConnectError) |
| 2 | error | `ejecucion` | — | ServicioNoDisponible: sin conexión con http://clasificador:8000/api/predict (ConnectError) |

## Caso 6: Extra: pide información según el resultado de una herramienta

Tras consultar el catálogo detecta que faltan talla y color y los pide.

- **Entrada:** @ana: “yo la polera”
- **Observado:** clase=Pedido (88%), ruta=pedido, acción=pedir_info, estado=pendiente_aprobacion
- **Motivo del router:** El cliente expresa interés en comprar la polera.
- **Respuesta propuesta:** @ana, para poder ayudarte con la polera, necesito que me digas qué talla y color prefieres. Las opciones disponibles son: tallas S, M, L, XL y colores negro, blanco, beige. 😊

| Paso | Tipo | Nombre | ms | Resultado |
|---|---|---|---|---|
| 1 | herramienta | `clasificar_comentario` | 19 | {"clase": "Pedido", "probabilidad": 0.8832, "probabilidades": {"Otros": 0.0857, "Pedido": 0.8832, "Objecion": 0.0274, "Pregunta": 0.0022, "PagoEnvio": 0.0015… |
| 2 | llm | `router` | 2199 | {"ruta": "pedido", "color": null, "talla": null, "motivo": "El cliente expresa interés en comprar la polera.", "cantidad": 1, "tema_politica": null, "numero_… |
| 3 | router | `pedido` | — | {"ruta": "pedido", "motivo": "El cliente expresa interés en comprar la polera.", "coincide_con_modelo": true} |
| 4 | herramienta | `buscar_producto` | 1 | {"stock": 24, "nombre": "Polera oversize básica", "numero": 1, "tallas": ["S", "M", "L", "XL"], "colores": ["negro", "blanco", "beige"], "material": "algodón… |
| 5 | llm | `redactor` | 2002 | {"accion": "pedir_info", "fuente": null, "respuesta": "@ana, para poder ayudarte con la polera, necesito que me digas qué talla y color prefieres. Las opcion… |

## Caso 7: Extra: el router corrige la clase del modelo

El clasificador dice Otros; el router lo deriva a pregunta y lo justifica.

- **Entrada:** @rosa: “cuanto el 3 en M”
- **Observado:** clase=Otros (46%), ruta=pregunta, acción=pedir_info, estado=pendiente_aprobacion
- **Motivo del router:** El comentario solicita información sobre el precio de un producto específico.
- **Respuesta propuesta:** ¡Hola @rosa! La chamarra de cuero sintético en talla M está disponible por 280 Bs. ¿Te gustaría saber qué colores tenemos disponibles? 😊

| Paso | Tipo | Nombre | ms | Resultado |
|---|---|---|---|---|
| 1 | herramienta | `clasificar_comentario` | 10 | {"clase": "Otros", "probabilidad": 0.4602, "probabilidades": {"Otros": 0.4602, "Pedido": 0.1382, "Objecion": 0.1017, "Pregunta": 0.2035, "PagoEnvio": 0.0964}… |
| 2 | llm | `router` | 3401 | {"ruta": "pregunta", "color": null, "talla": "M", "motivo": "El comentario solicita información sobre el precio de un producto específico.", "cantidad": 1, "… |
| 3 | router | `pregunta` | — | {"ruta": "pregunta", "motivo": "El comentario solicita información sobre el precio de un producto específico.", "coincide_con_modelo": false} |
| 4 | herramienta | `buscar_producto` | 1 | {"stock": 5, "nombre": "Chamarra de cuero sintético", "numero": 3, "tallas": ["S", "M", "L"], "colores": ["negro", "café"], "material": "cuero sintético", "c… |
| 5 | llm | `redactor` | 2075 | {"accion": "pedir_info", "fuente": null, "respuesta": "¡Hola @rosa! La chamarra de cuero sintético en talla M está disponible por 280 Bs. ¿Te gustaría saber … |
