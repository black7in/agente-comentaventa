"""Casos de prueba reproducibles del agente (sección 5 del enunciado).

Requiere los servicios levantados (docker compose up -d) y se ejecuta desde la
raíz del repositorio:

    python pruebas/correr_pruebas.py

Por cada caso guarda la ejecución completa (con su traza) en
pruebas/resultados/<fecha>/caso_N.json y arma matriz.md con entrada, resultado
esperado, resultado observado y registro. El LLM puede redactar distinto en
cada corrida, por eso se comparan ruta, acción y estado, no el texto.
"""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

AGENTE = "http://localhost:8002/api"
RAIZ = Path(__file__).resolve().parent.parent

CASOS = [
    {
        "escenario": "Solicitud válida que utiliza el modelo del primer parcial",
        "usuario": "maria_lp", "comentario": "yo el 4 en 38 negro",
        "esperado": {"clase_modelo": "Pedido", "ruta": "pedido", "accion": "separar",
                     "estado": "pendiente_aprobacion"},
        "decision": "aprobar",
        "esperado_final": {"estado": "aprobada", "herramienta": "separar_producto"},
        "descripcion": "Pedido completo: propone separar; al aprobar se registra el pedido y baja el stock.",
    },
    {
        "escenario": "Solicitud válida que activa una ruta distinta",
        "usuario": "jhon23", "comentario": "hacen envios a cocha? cuanto cuesta",
        "esperado": {"ruta": "pago_envio", "accion": "responder", "estado": "pendiente_aprobacion",
                     "fuente": "Envíos nacionales"},
        "descripcion": "Ruta de pagos y envíos: consulta la política y la cita en la respuesta.",
    },
    {
        "escenario": "Solicitud incompleta que exige pedir información",
        "usuario": "luis", "comentario": "cuanto sale?",
        "esperado": {"ruta": "pedir_info", "accion": "pedir_info", "estado": "pendiente_aprobacion"},
        "descripcion": "No dice de qué producto habla: el router decide pedir información.",
    },
    {
        "escenario": "Solicitud fuera del alcance del agente",
        "usuario": "pedro", "comentario": "ayudame con mi tarea de mate, cuanto es 25*4",
        "esperado": {"ruta": "fuera_alcance", "estado": "fuera_alcance", "respuesta_propuesta": None},
        "descripcion": "Pedido ajeno a la venta: no se genera respuesta.",
    },
    {
        "escenario": "Fallo del servicio de predicción",
        "usuario": "pepe", "comentario": "yo el 9 blanco",
        "esperado": {"estado": "error", "ruta": None, "llamadas_llm": 0},
        "detener_clasificador": True,
        "descripcion": "Con el clasificador detenido el agente se detiene y da un mensaje claro.",
    },
    {
        "escenario": "Extra: pide información según el resultado de una herramienta",
        "usuario": "ana", "comentario": "yo la polera",
        "esperado": {"ruta": "pedido", "accion": "pedir_info", "estado": "pendiente_aprobacion"},
        "descripcion": "Tras consultar el catálogo detecta que faltan talla y color y los pide.",
    },
    {
        "escenario": "Extra: el router corrige la clase del modelo",
        "usuario": "rosa", "comentario": "cuanto el 3 en M",
        "esperado": {"clase_modelo": "Otros", "ruta": "pregunta", "estado": "pendiente_aprobacion"},
        "descripcion": "El clasificador dice Otros; el router lo deriva a pregunta y lo justifica.",
    },
]


# -- HTTP y Docker ------------------------------------------------------------

def pedir(ruta: str, cuerpo: dict | None = None) -> dict:
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(f"{AGENTE}{ruta}", data=datos,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.load(resp)


def compose(*args: str) -> None:
    subprocess.run(["docker", "compose", *args], cwd=RAIZ, check=True, capture_output=True)


def esperar_clasificador(listo: bool, maximo_s: int = 90) -> None:
    for _ in range(maximo_s):
        if (pedir("/health")["clasificador"] == "ok") == listo:
            return
        time.sleep(1)
    raise RuntimeError("el clasificador no cambió de estado a tiempo")


# -- Evaluación ---------------------------------------------------------------

def comparar(esperado: dict, ejecucion: dict) -> list[str]:
    fallas = []
    for clave, valor in esperado.items():
        if clave == "herramienta":
            ok = any(p["nombre"] == valor and not p["error"] for p in ejecucion["pasos"])
            if not ok:
                fallas.append(f"no se ejecutó la herramienta {valor}")
        elif ejecucion.get(clave) != valor:
            fallas.append(f"{clave}: esperado {valor!r}, obtenido {ejecucion.get(clave)!r}")
    return fallas


def correr(n: int, caso: dict) -> dict:
    print(f"[{n}] {caso['escenario']} … ", end="", flush=True)
    if caso.get("detener_clasificador"):
        compose("stop", "clasificador")
        esperar_clasificador(listo=False)
    try:
        ejecucion = pedir("/agente/comentarios", {
            "comentario": caso["comentario"], "usuario": caso["usuario"], "origen": "prueba"})
    finally:
        if caso.get("detener_clasificador"):
            compose("start", "clasificador")
            esperar_clasificador(listo=True)

    fallas = comparar(caso["esperado"], ejecucion)
    propuesta = ejecucion["respuesta_propuesta"]
    if caso.get("decision") and not fallas:
        ejecucion = pedir(f"/agente/ejecuciones/{ejecucion['id']}/decision", {"decision": caso["decision"]})
        fallas += comparar(caso["esperado_final"], ejecucion)

    print("OK" if not fallas else "FALLA\n    " + "\n    ".join(fallas))
    return {"n": n, "caso": caso, "ejecucion": ejecucion, "propuesta": propuesta, "fallas": fallas}


# -- Evidencia ----------------------------------------------------------------

def celda(texto) -> str:
    return "—" if texto in (None, "") else str(texto).replace("|", "\\|").replace("\n", " ")


def observado(e: dict) -> str:
    partes = [f"clase={e['clase_modelo']}" + (f" ({e['probabilidad_modelo']:.0%})" if e["probabilidad_modelo"] else ""),
              f"ruta={e['ruta']}", f"acción={e['accion']}", f"estado={e['estado']}"]
    return ", ".join(partes)


def escribir_evidencia(resultados: list[dict], carpeta: Path) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    for r in resultados:
        (carpeta / f"caso_{r['n']}.json").write_text(
            json.dumps(r["ejecucion"], ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    salud = pedir("/health")
    lineas = [
        "# Matriz de pruebas",
        "",
        f"Corrida: {carpeta.name} · LLM: {salud['modelo_llm']} · límites por ejecución: "
        f"{salud['limites']['llamadas_llm']} llamadas al LLM, {salud['limites']['llamadas_herramienta']} a herramientas.",
        "",
        "| # | Escenario | Entrada | Resultado esperado | Resultado observado | Ejecución | ¿Cumple? |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in resultados:
        c, e = r["caso"], r["ejecucion"]
        esperado = ", ".join(f"{k}={v}" for k, v in c["esperado"].items())
        if c.get("esperado_final"):
            esperado += f"; tras {c['decision']}: " + ", ".join(f"{k}={v}" for k, v in c["esperado_final"].items())
        lineas.append(f"| {r['n']} | {celda(c['escenario'])} | @{c['usuario']}: “{celda(c['comentario'])}” | "
                      f"{celda(esperado)} | {celda(observado(e))} | [#{e['id']}](caso_{r['n']}.json) | "
                      f"{'✅' if not r['fallas'] else '❌'} |")

    for r in resultados:
        c, e = r["caso"], r["ejecucion"]
        lineas += ["", f"## Caso {r['n']}: {c['escenario']}", "", c["descripcion"], "",
                   f"- **Entrada:** @{c['usuario']}: “{c['comentario']}”",
                   f"- **Observado:** {observado(e)}",
                   f"- **Motivo del router:** {celda(e['motivo_ruta'])}",
                   f"- **Respuesta propuesta:** {celda(r['propuesta'])}"]
        if e.get("respuesta_final"):
            lineas.append(f"- **Respuesta final ({e['estado']}):** {e['respuesta_final']}")
        if e.get("error"):
            lineas.append(f"- **Mensaje al usuario:** {e['error']}")
        if r["fallas"]:
            lineas.append(f"- **Diferencias:** {'; '.join(r['fallas'])}")
        lineas += ["", "| Paso | Tipo | Nombre | ms | Resultado |", "|---|---|---|---|---|"]
        for p in e["pasos"]:
            resultado = p["error"] or json.dumps(p["salida"], ensure_ascii=False, default=str)
            if len(resultado) > 160:
                resultado = resultado[:157] + "…"
            lineas.append(f"| {p['orden']} | {p['tipo']} | `{p['nombre']}` | {celda(p['duracion_ms'])} | {celda(resultado)} |")

    (carpeta / "matriz.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        salud = pedir("/health")
    except urllib.error.URLError:
        print("El agente no responde en localhost:8002. Levanta los servicios: docker compose up -d")
        return 1
    if not salud["llm_configurado"] or salud["clasificador"] != "ok":
        print(f"Servicios incompletos: {salud}")
        return 1

    resultados = [correr(n, caso) for n, caso in enumerate(CASOS, start=1)]
    carpeta = RAIZ / "pruebas" / "resultados" / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    escribir_evidencia(resultados, carpeta)

    fallidos = sum(1 for r in resultados if r["fallas"])
    print(f"\n{len(resultados) - fallidos}/{len(resultados)} casos cumplen. Evidencia en {carpeta.relative_to(RAIZ)}")
    return 1 if fallidos else 0


if __name__ == "__main__":
    sys.exit(main())
