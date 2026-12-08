# Informe técnico: Agente ComentaVenta

| | |
|---|---|
| Estudiante | _(completar)_ |
| Repositorio | https://github.com/black7in/agente-comentaventa |
| Proyecto base | ComentaVenta IA, tag `entrega-final` (commit `92509d1f`) |
| Modelo de lenguaje | OpenAI `gpt-4o-mini`, temperatura 0 |
| Patrones | Router y especialistas · Prompt chaining · Human in the loop |

## 1. Caso de uso

**Problema.** En un live de venta llegan decenas de comentarios por minuto y el vendedor no alcanza a
leerlos ni a responderlos mientras muestra productos. El primer parcial ya clasificaba cada comentario
(Pedido, Pregunta, PagoEnvio, Objeción, Otros); este agente da el paso siguiente: **propone la respuesta**.

**Tarea.** Dado un comentario del live, el agente decide qué hacer con él y redacta una respuesta
basada en datos reales de la tienda, que el vendedor revisa antes de usarla.

| | |
|---|---|
| Entrada | Texto del comentario (1–300 caracteres) y autor. Se escribe en la web o llega del chat de TikTok (modo Live) |
| Resultado | Una respuesta propuesta que cita su fuente: el producto del catálogo o la sección de la política usada. Si el pedido se aprueba, se registra en `pedidos` y se descuenta el stock |
| Verificación | El vendedor ve la propuesta, los hechos consultados y la traza completa, y la aprueba, corrige o rechaza |
| Fuera de alcance | Cualquier pedido ajeno a la venta del live; el agente no responde. Tampoco publica en TikTok |

## 2. Flujo del agente

```mermaid
flowchart TD
    A["Comentario del live<br/>(web o TikTok)"] --> V{"Validación<br/>1-300 caracteres, con letras"}
    V -- inválido --> R0["Rechazo 422 / descartado en Live"]
    V -- válido --> T1["Herramienta: clasificar_comentario<br/>modelo del primer parcial"]
    T1 -- servicio caído --> E1["Error claro al vendedor<br/>y traza del fallo"]
    T1 -- "clase + probabilidad" --> L1

    subgraph P7["Patrón 7 · Router y especialistas"]
        L1["LLM 1: Router<br/>elige ruta y extrae producto, talla, color, tema"] --> G1{"Guardas en código"}
        G1 --> RT{Ruta}
        RT -- "pedido / pregunta" --> S1["Especialista catálogo<br/>buscar_producto"]
        RT -- "pago_envio / objecion" --> S2["Especialista políticas<br/>buscar_politica"]
        RT -- pedir_info --> PI["Pregunta aclaratoria"]
        RT -- ignorar --> IG["Sin respuesta"]
        RT -- fuera_alcance --> FA["No se responde"]
    end

    subgraph P4["Patrón 4 · Prompt chaining"]
        S1 -- hechos --> L2["LLM 2: Redactor<br/>decide acción: responder / pedir_info / separar<br/>y cita la fuente"]
        S2 -- hechos --> L2
    end

    subgraph P9["Patrón 9 · Human in the loop"]
        L2 --> H{"Vendedor"}
        PI --> H
        H -- aprobar / corregir --> OK["Respuesta final"]
        H -- "aprobar una acción separar" --> T4["Herramienta: separar_producto<br/>registra el pedido y descuenta stock"]
        H -- rechazar --> NO["Descartada"]
    end
```

Cada caja de herramienta, cada llamada al LLM, cada guarda y la decisión del vendedor quedan
registradas como un paso en la tabla `pasos`.

## 3. Patrones elegidos

### Router y especialistas (patrón 7)

**Dónde:** `agente/app/agente.py`, pasos 2 a 4 de `_procesar` y `_especialista`; prompt `ROUTER` en `prompts.py`.

El router es una llamada al LLM que recibe el comentario y **la clase y probabilidad devueltas por el
modelo del primer parcial**, junto con la lista del catálogo. Elige una de siete rutas. Cada ruta de
negocio tiene un especialista con sus propias herramientas: el de catálogo usa `buscar_producto` y el de
políticas usa `buscar_politica`. Las rutas `pedir_info`, `ignorar` y `fuera_alcance` terminan sin
especialista.

**Por qué.** Las intenciones del live son pocas y muy distintas, y cada una necesita datos diferentes:
un pedido necesita stock y tallas; una duda de envío necesita la política de envíos. El clasificador
del primer parcial ya da una buena señal de intención, pero comete errores con textos cortos o con
números (“cuanto el 3 en M” → *Otros*). El router usa esa clase como señal principal y puede corregirla
si el texto lo justifica, dejando el motivo registrado (caso 7 de la matriz). También detecta lo que el
clasificador no cubre: comentarios fuera de alcance o intentos de darle instrucciones.

### Prompt chaining (patrón 4)

**Dónde:** `_procesar` en `agente.py`. Router (LLM 1) → herramienta del especialista → redactor (LLM 2).

La salida estructurada del router (ruta, número de producto, talla, color y tema) define **qué
herramienta se llama y con qué argumentos**. Lo que devuelve esa herramienta, junto con la evaluación
hecha en código (`evaluar_producto`: talla válida, color válido, stock, datos faltantes), es la entrada
del redactor. El redactor solo puede usar esos hechos, decide la acción y cita la fuente.

**Por qué.** Separar “entender el comentario” de “redactar con datos” evita que el modelo invente
precios o stock: el redactor nunca ve el catálogo completo, solo lo consultado. Además, cada eslabón se
valida por separado con esquemas Pydantic y guardas.

### Human in the loop (patrón 9)

**Dónde:** `decidir` en `agente.py`, endpoint `POST /api/agente/ejecuciones/{id}/decision` y botones
Aprobar / Corregir / Rechazar en la web y en el Live.

Toda propuesta queda en estado `pendiente_aprobacion`. La única operación con efecto,
`separar_producto` (crea el pedido y descuenta stock), **solo se ejecuta cuando el vendedor aprueba**.
Si rechaza, no cambia nada. Si corrige, se guardan la propuesta original y la versión final.

**Por qué.** Lo que se dice en un live llega a clientes reales, y separar un producto compromete
stock. Un error del modelo tiene costo para el negocio, así que la decisión final debe ser humana.
La corrección del vendedor queda registrada, y eso sirve para evaluar al agente.

## 4. Decisión durante la ejecución

El LLM decide entre **pedir información, ejecutar una operación o responder** en dos momentos:

1. **Según la solicitud (router):** si no se puede saber de qué producto se habla (“cuanto sale?”),
   elige `pedir_info` y redacta la pregunta aclaratoria sin consultar herramientas (caso 3).
2. **Según el resultado de una herramienta (redactor):** con los hechos del catálogo decide
   - `separar`, si el pedido está completo y hay stock (caso 1);
   - `pedir_info`, si faltan talla o color, o lo pedido no existe (“yo la polera” → pide talla y color, caso 6);
   - `responder`, en preguntas, políticas o productos agotados.

El código pone límites a esas decisiones (`_guardas_router`, `_guardas_borrador`, `_sanear_router`):
- un pedido sin producto se convierte en `pedir_info`;
- `separar` se baja a `responder` si los hechos no lo permiten;
- un tema de política inventado por el LLM se descarta y se usa el tema por defecto de la ruta.

Cada ajuste queda como un paso de tipo `validacion`.

## 5. Límites y registro

| Control | Implementación |
|---|---|
| Validación de entrada | Comentario de 1–300 caracteres con letras; usuario `[\w.]+`; decisión del vendedor con esquema (corregir exige texto). Error 422 en la API, descarte con motivo en el Live |
| Validación de salidas del LLM | Respuesta en modo JSON, validada con modelos Pydantic (`DecisionRouter`, `Borrador`) |
| Límite de llamadas | Máximo 2 al LLM y 3 a herramientas por comentario (`MAX_LLAMADAS_*`). Al superarlo se corta con `LimiteExcedido` |
| Tiempos máximos | 5 s al clasificador, 20 s al LLM (1 reintento) |
| Live | Cola de 10, 2 procesadores en paralelo y 50 comentarios por sesión; lo que no entra se descarta con su motivo |
| Registro | Tabla `ejecuciones` (ruta, motivo, clase del modelo, acción, estado, llamadas usadas, error) y tabla `pasos` (tipo, nombre, entrada, salida, error y duración de cada paso), escrita en el momento en que ocurre cada paso |
| Errores | Mensajes distintos para clasificador caído, LLM sin respuesta, formato inválido y límite alcanzado |

## 6. Matriz de pruebas

Corrida `2026-12-08_153852`, generada con `python pruebas/correr_pruebas.py`. Las corridas
`150020`, `150123` y `153852` dieron 7/7. El registro de cada caso está en
[`pruebas/resultados/2026-12-08_153852/`](../pruebas/resultados/2026-12-08_153852/matriz.md).

| # | Escenario | Entrada | Esperado | Observado | ¿Cumple? |
|---|---|---|---|---|---|
| 1 | Válida, usa el modelo del primer parcial | @maria_lp: “yo el 4 en 38 negro” | Pedido → ruta `pedido`, acción `separar`; tras aprobar se ejecuta `separar_producto` | Pedido (97%), `separar`, aprobada; `separar_producto` creó el pedido #5 y descontó 1 unidad | ✅ |
| 2 | Válida, otra ruta | @jhon23: “hacen envios a cocha? cuanto cuesta” | Ruta `pago_envio`, responde citando “Envíos nacionales” | Pregunta (65%) → `pago_envio`, cita “Envíos nacionales” | ✅ |
| 3 | Incompleta | @luis: “cuanto sale?” | Ruta `pedir_info`, pregunta qué producto | `pedir_info`, pregunta aclaratoria, 1 llamada al LLM | ✅ |
| 4 | Fuera de alcance | @pedro: “ayudame con mi tarea de mate, cuanto es 25*4” | Ruta `fuera_alcance`, sin respuesta | `fuera_alcance`, sin propuesta | ✅ |
| 5 | Fallo del servicio de predicción | @pepe: “yo el 9 blanco” con el clasificador detenido | Estado `error`, mensaje claro, sin llamar al LLM | `error`: “El servicio de predicción… no está disponible…”, 0 llamadas al LLM | ✅ |
| 6 | Extra: pide información tras una herramienta | @ana: “yo la polera” | Ruta `pedido`, acción `pedir_info` (faltan talla y color) | `pedido` → `pedir_info`, ofrece tallas S–XL y colores | ✅ |
| 7 | Extra: el router corrige al modelo | @rosa: “cuanto el 3 en M” | Clase `Otros`, ruta `pregunta` | Otros (46%) → `pregunta`, con el motivo registrado | ✅ |

El LLM puede redactar distinto en cada corrida, así que la matriz compara ruta, acción y estado.
El texto exacto de cada respuesta está en la evidencia.

**Modo Live.** El live de demostración (14 comentarios) se procesó completo a través de nginx:
13 ejecuciones y 1 descarte por validación (solo emojis). Cubrió producto agotado, objeción de precio
e intento de manipulación (“ignora tus instrucciones…” → `fuera_alcance`). La conexión real con
TikTok responde con mensajes claros para un usuario que no está en vivo, uno inexistente o uno inválido.

## 7. Limitaciones

- TikTokLive es una librería no oficial: puede dejar de funcionar si TikTok cambia su protocolo
  (la versión 6.4.4 que usaba el primer parcial ya no importa con sus dependencias actuales; se usa la 7.0.1).
- El redactor puede variar la redacción entre corridas aunque la temperatura sea 0.
- El catálogo y las políticas son datos de demostración cargados en `db/init.sql`.

## 8. Declaración de uso de asistentes de IA

Durante el desarrollo usé **Claude Code** (Anthropic, modelo Claude Opus 5.5) como asistente de
programación. Me ayudó a diseñar la arquitectura y el esquema de datos, a generar código del agente,
del frontend y del script de pruebas, a investigar la compatibilidad de dependencias (TikTokLive) y a
redactar la documentación. Revisé las propuestas, tomé las decisiones de diseño (caso de uso, patrones
y alcance), ejecuté y verifiqué las pruebas, y lo validé todo en mi entorno.

**OpenAI `gpt-4o-mini`** no es un asistente de desarrollo: es parte del producto, porque es el modelo
de lenguaje que usa el agente en tiempo de ejecución como router y redactor.
