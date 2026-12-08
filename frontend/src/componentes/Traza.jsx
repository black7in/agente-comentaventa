import { useState } from "react";
import { TIPOS_PASO, formatearHora } from "../etiquetas.js";

// Registro paso a paso de la ejecución: lo que pide el enunciado para
// reproducir la demostración (ruta, herramientas, resultados y errores).
export default function Traza({ pasos = [] }) {
  return (
    <div className="card">
      <div className="row-entre">
        <h2>Traza de la ejecución</h2>
        <span className="tenue chico">{pasos.length} pasos</span>
      </div>
      <ol className="traza">
        {pasos.map((p) => <Paso key={p.orden} paso={p} />)}
      </ol>
    </div>
  );
}

function Paso({ paso: p }) {
  const [abierto, setAbierto] = useState(false);
  const tipo = TIPOS_PASO[p.tipo] ?? { nombre: p.tipo, color: "#8c8ca3" };
  const tieneDetalle = p.entrada != null || p.salida != null || p.error;

  return (
    <li className={`paso ${p.error ? "paso-error" : ""}`} style={{ "--color": tipo.color }}>
      <button className="paso-cabecera" onClick={() => tieneDetalle && setAbierto(!abierto)}
        disabled={!tieneDetalle}>
        <span className="paso-orden">{p.orden}</span>
        <span className="paso-tipo">{tipo.nombre}</span>
        <span className="paso-nombre">{p.nombre}</span>
        {p.error && <span className="texto-peligro chico">error</span>}
        <span className="paso-meta">
          {p.duracion_ms != null && `${p.duracion_ms} ms · `}{formatearHora(p.fecha)}
          {tieneDetalle && <span className="flecha">{abierto ? "▾" : "▸"}</span>}
        </span>
      </button>
      {abierto && (
        <div className="paso-detalle">
          {p.error && <Bloque titulo="Error" valor={p.error} />}
          {p.entrada != null && <Bloque titulo="Entrada" valor={p.entrada} />}
          {p.salida != null && <Bloque titulo="Salida" valor={p.salida} />}
        </div>
      )}
    </li>
  );
}

function Bloque({ titulo, valor }) {
  const texto = typeof valor === "string" ? valor : JSON.stringify(desanidar(valor), null, 2);
  return (
    <div>
      <div className="tenue chico">{titulo}</div>
      <pre>{texto}</pre>
    </div>
  );
}

// Los mensajes al LLM se guardan como texto JSON; se muestran ya parseados.
function desanidar(valor) {
  if (valor && typeof valor.mensaje === "string") {
    try {
      return { ...valor, mensaje: JSON.parse(valor.mensaje) };
    } catch {
      return valor;
    }
  }
  return valor;
}
