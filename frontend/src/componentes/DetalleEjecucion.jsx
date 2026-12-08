import { useEffect, useState } from "react";
import { api } from "../api.js";
import { ACCIONES, ESTADOS, RUTAS, RUTA_POR_CLASE, porcentaje } from "../etiquetas.js";
import Traza from "./Traza.jsx";

export function Etiqueta({ info, texto }) {
  if (!info) return null;
  return (
    <span className="etiqueta" style={{ "--color": info.color }}>{texto ?? info.nombre}</span>
  );
}

export default function DetalleEjecucion({ ejecucion: e, onCambio, limites }) {
  const pendiente = e.estado === "pendiente_aprobacion";
  const coincide = e.ruta && RUTA_POR_CLASE[e.clase_modelo] === e.ruta;

  return (
    <section className="stack">
      <div className="card">
        <div className="row-entre">
          <div>
            <div className="tenue chico">Ejecución #{e.id}{e.usuario && ` · @${e.usuario}`}</div>
            <div className="comentario-citado">“{e.comentario}”</div>
          </div>
          <Etiqueta info={ESTADOS[e.estado]} />
        </div>

        <div className="grid grid-3 resumen">
          <div className="dato">
            <div className="dato-titulo">Modelo del primer parcial</div>
            {e.clase_modelo ? (
              <>
                <div className="dato-valor">{e.clase_modelo}</div>
                <div className="tenue chico">confianza {porcentaje(e.probabilidad_modelo)}</div>
              </>
            ) : <div className="tenue">Sin clasificar</div>}
          </div>
          <div className="dato">
            <div className="dato-titulo">Ruta elegida por el router</div>
            {e.ruta ? (
              <>
                <Etiqueta info={RUTAS[e.ruta]} />
                {e.clase_modelo && !coincide && (
                  <div className="aviso-chico">El router corrigió la clase del modelo</div>
                )}
                <div className="tenue chico motivo">{e.motivo_ruta}</div>
              </>
            ) : <div className="tenue">—</div>}
          </div>
          <div className="dato">
            <div className="dato-titulo">Llamadas usadas</div>
            <div className="dato-valor">
              {e.llamadas_llm}<span className="tenue">/{limites?.llamadas_llm ?? "?"}</span> LLM ·{" "}
              {e.llamadas_herramienta}<span className="tenue">/{limites?.llamadas_herramienta ?? "?"}</span> herr.
            </div>
            {e.accion && <div className="tenue chico">Acción: {ACCIONES[e.accion]}</div>}
          </div>
        </div>
      </div>

      {e.estado === "error" && <div className="error"><strong>No se pudo completar.</strong> {e.error}</div>}
      {e.estado === "fuera_alcance" && (
        <div className="alerta">El comentario no tiene relación con la venta del live; el agente no lo responde.</div>
      )}
      {e.estado === "ignorada" && (
        <div className="alerta">Comentario social (saludo, emoji…): no necesita respuesta.</div>
      )}

      {e.respuesta_propuesta && (pendiente
        ? <Aprobacion ejecucion={e} onCambio={onCambio} />
        : <Resultado ejecucion={e} />)}

      {e.hechos && <Hechos hechos={e.hechos} />}

      <Traza pasos={e.pasos} />
    </section>
  );
}

function Aprobacion({ ejecucion: e, onCambio }) {
  const [texto, setTexto] = useState(e.respuesta_propuesta);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => setTexto(e.respuesta_propuesta), [e.id, e.respuesta_propuesta]);

  const editado = texto.trim() !== e.respuesta_propuesta.trim();

  async function decidir(decision) {
    setEnviando(true);
    setError("");
    try {
      onCambio(await api.decidir(e.id, decision, texto));
    } catch (err) {
      setError(err.message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="card aprobacion">
      <div className="row-entre">
        <h2>Respuesta propuesta</h2>
        {e.fuente && <span className="tenue chico">Fuente: {e.fuente}</span>}
      </div>
      <p className="tenue chico">Revísala. Puedes editar el texto antes de aprobar.</p>
      <textarea value={texto} onChange={(ev) => setTexto(ev.target.value)} rows={3} maxLength={300} />
      {e.accion === "separar" && (
        <div className="alerta alerta-accion">
          Al aprobar se ejecuta <code>separar_producto</code>: se registra el pedido y se descuenta el stock.
        </div>
      )}
      {error && <div className="error">{error}</div>}
      <div className="row">
        {editado ? (
          <button className="boton-primario" disabled={enviando || !texto.trim()}
            onClick={() => decidir("corregir")}>Guardar corrección</button>
        ) : (
          <button className="boton-primario" disabled={enviando} onClick={() => decidir("aprobar")}>
            Aprobar
          </button>
        )}
        {editado && (
          <button className="boton" disabled={enviando} onClick={() => setTexto(e.respuesta_propuesta)}>
            Deshacer cambios
          </button>
        )}
        <button className="boton boton-peligro" disabled={enviando} onClick={() => decidir("rechazar")}>
          Rechazar
        </button>
      </div>
    </div>
  );
}

function Resultado({ ejecucion: e }) {
  const separado = e.pasos?.some((p) => p.nombre === "separar_producto" && !p.error);
  return (
    <div className="card">
      <h2>{e.estado === "rechazada" ? "Propuesta rechazada" : "Respuesta final"}</h2>
      {e.estado === "rechazada" ? (
        <p className="tachado">{e.respuesta_propuesta}</p>
      ) : (
        <>
          <p className="respuesta-final">{e.respuesta_final ?? e.respuesta_propuesta}</p>
          {e.estado === "corregida" && (
            <p className="tenue chico">Propuesta original: <span className="tachado">{e.respuesta_propuesta}</span></p>
          )}
        </>
      )}
      {separado && <div className="exito-chico">✓ Producto separado y stock actualizado.</div>}
    </div>
  );
}

function Hechos({ hechos }) {
  if (hechos.politica) {
    return (
      <div className="card">
        <h3>Política consultada</h3>
        <div className="dato-valor">{hechos.politica.seccion}</div>
        <p className="tenue">{hechos.politica.contenido}</p>
      </div>
    );
  }
  if (hechos.producto_existe === false) {
    return <div className="card"><h3>Producto consultado</h3><p>El producto {hechos.numero} no existe en el catálogo.</p></div>;
  }
  const { producto: p, solicitado: s } = hechos;
  if (!p) return null;
  const marca = (v) => (v === true ? "✓" : v === false ? "✗" : "");
  return (
    <div className="card">
      <h3>Producto consultado</h3>
      <div className="row-entre">
        <div className="dato-valor">#{p.numero} · {p.nombre}</div>
        <div className="dato-valor">{p.precio_bs} Bs</div>
      </div>
      <div className="grid grid-3 chico hechos">
        <div><span className="tenue">Tallas:</span> {p.tallas.join(", ") || "única"}
          {s.talla && <> · pidió <strong>{s.talla}</strong> {marca(hechos.talla_valida)}</>}</div>
        <div><span className="tenue">Colores:</span> {p.colores.join(", ") || "—"}
          {s.color && <> · pidió <strong>{s.color}</strong> {marca(hechos.color_valido)}</>}</div>
        <div><span className="tenue">Stock:</span>{" "}
          <span className={p.stock === 0 ? "texto-peligro" : ""}>{p.stock}</span>
          {" "}· pidió {s.cantidad}</div>
      </div>
      {hechos.faltan?.length > 0 && <div className="aviso-chico">Falta: {hechos.faltan.join(" y ")}</div>}
    </div>
  );
}
