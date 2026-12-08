// Nombres legibles y colores para rutas, estados, acciones y tipos de paso.

export const RUTAS = {
  pedido: { nombre: "Pedido", color: "#10b981" },
  pregunta: { nombre: "Pregunta", color: "#00f2ea" },
  pago_envio: { nombre: "Pago y envío", color: "#a78bfa" },
  objecion: { nombre: "Objeción", color: "#f59e0b" },
  pedir_info: { nombre: "Pedir información", color: "#60a5fa" },
  ignorar: { nombre: "Ignorar", color: "#8c8ca3" },
  fuera_alcance: { nombre: "Fuera de alcance", color: "#ef4444" },
};

export const ESTADOS = {
  en_curso: { nombre: "En curso", color: "#8c8ca3" },
  pendiente_aprobacion: { nombre: "Esperando al vendedor", color: "#f59e0b" },
  aprobada: { nombre: "Aprobada", color: "#10b981" },
  corregida: { nombre: "Corregida", color: "#00f2ea" },
  rechazada: { nombre: "Rechazada", color: "#ef4444" },
  fuera_alcance: { nombre: "Fuera de alcance", color: "#ef4444" },
  ignorada: { nombre: "Ignorada", color: "#8c8ca3" },
  error: { nombre: "Error", color: "#ef4444" },
};

export const ACCIONES = {
  responder: "Responder",
  pedir_info: "Pedir información",
  separar: "Separar producto",
};

export const TIPOS_PASO = {
  validacion: { nombre: "Validación", color: "#60a5fa" },
  router: { nombre: "Router", color: "#a78bfa" },
  llm: { nombre: "LLM", color: "#ff0050" },
  herramienta: { nombre: "Herramienta", color: "#00f2ea" },
  humano: { nombre: "Vendedor", color: "#10b981" },
  error: { nombre: "Error", color: "#ef4444" },
};

// Coincide con la ruta que "esperaría" la clase del modelo del primer parcial.
export const RUTA_POR_CLASE = {
  Pedido: "pedido",
  Pregunta: "pregunta",
  PagoEnvio: "pago_envio",
  Objecion: "objecion",
  Otros: "ignorar",
};

// Casos de prueba del enunciado, para la demostración.
export const EJEMPLOS = [
  { titulo: "Pedido completo", comentario: "yo el 4 en 38 negro", usuario: "maria_lp" },
  { titulo: "Envíos (otra ruta)", comentario: "hacen envios a cocha? cuanto cuesta", usuario: "jhon23" },
  { titulo: "Objeción", comentario: "es original o es replica los audifonos??", usuario: "carla" },
  { titulo: "Incompleto", comentario: "cuanto sale?", usuario: "luis" },
  { titulo: "Falta talla y color", comentario: "yo la polera", usuario: "ana" },
  { titulo: "Fuera de alcance", comentario: "ayudame con mi tarea de mate, cuanto es 25*4", usuario: "pedro" },
];

export const formatearHora = (iso) =>
  iso ? new Date(iso).toLocaleTimeString("es-BO", { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "";

export const porcentaje = (p) => (p == null ? "—" : `${Math.round(p * 100)}%`);
