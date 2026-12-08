// Cliente HTTP del agente. nginx (Docker) o Vite (desarrollo) reenvían /api.

function mensajeDeError(cuerpo, status) {
  const detalle = cuerpo?.detail;
  if (typeof detalle === "string") return detalle;
  if (Array.isArray(detalle) && detalle.length) {
    return detalle.map((d) => (d.msg || "").replace(/^Value error, /, "")).join(" ");
  }
  return `Error ${status}`;
}

async function pedir(ruta, opciones) {
  let resp;
  try {
    resp = await fetch(`/api${ruta}`, opciones);
  } catch {
    throw new Error("No se pudo conectar con el agente.");
  }
  const cuerpo = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(mensajeDeError(cuerpo, resp.status));
  return cuerpo;
}

const json = (cuerpo) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(cuerpo),
});

export const api = {
  salud: () => pedir("/health"),
  procesar: (comentario, usuario) =>
    pedir("/agente/comentarios", json({ comentario, usuario: usuario || null, origen: "manual" })),
  decidir: (id, decision, respuesta) =>
    pedir(`/agente/ejecuciones/${id}/decision`,
      json(decision === "corregir" ? { decision, respuesta } : { decision })),
  ejecuciones: (limite = 100) => pedir(`/agente/ejecuciones?limite=${limite}`),
  ejecucion: (id) => pedir(`/agente/ejecuciones/${id}`),
  productos: () => pedir("/productos"),
  pedidos: () => pedir("/pedidos"),
};

/** Abre el WebSocket del modo Live. `usuario` puede ser "@usuario", el link del
 *  live o "demo" para el live simulado. */
export function abrirLive(usuario) {
  const protocolo = window.location.protocol === "https:" ? "wss" : "ws";
  return new WebSocket(`${protocolo}://${window.location.host}/api/live/${encodeURIComponent(usuario)}`);
}
