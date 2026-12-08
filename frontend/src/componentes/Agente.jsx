import { useState } from "react";
import { api } from "../api.js";
import { EJEMPLOS } from "../etiquetas.js";
import DetalleEjecucion from "./DetalleEjecucion.jsx";

const MAX = 300;

export default function Agente({ limites }) {
  const [comentario, setComentario] = useState("");
  const [usuario, setUsuario] = useState("");
  const [ejecucion, setEjecucion] = useState(null);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState("");

  async function enviar(texto = comentario, autor = usuario) {
    setCargando(true);
    setError("");
    try {
      setEjecucion(await api.procesar(texto, autor.replace(/^@/, "").trim()));
    } catch (e) {
      setError(e.message);
    } finally {
      setCargando(false);
    }
  }

  function usarEjemplo(ej) {
    setComentario(ej.comentario);
    setUsuario(ej.usuario);
    enviar(ej.comentario, ej.usuario);
  }

  const excedido = comentario.length > MAX;

  return (
    <div className="stack">
      <header>
        <h1 className="titulo-grande">Procesar un comentario</h1>
        <p className="subtexto">
          El agente lo clasifica con el modelo del primer parcial, elige una ruta, consulta el catálogo
          o las políticas y te propone una respuesta. Nada se publica ni se separa sin tu aprobación.
        </p>
      </header>

      <section className="card">
        <form className="stack" onSubmit={(e) => { e.preventDefault(); enviar(); }}>
          <div className="form-fila">
            <label className="campo campo-usuario">
              <span>Usuario</span>
              <input value={usuario} onChange={(e) => setUsuario(e.target.value)}
                placeholder="@cliente" maxLength={51} />
            </label>
            <label className="campo campo-flex">
              <span>Comentario del live</span>
              <input value={comentario} onChange={(e) => setComentario(e.target.value)}
                placeholder="yo el 3 en M negro" autoFocus />
              <span className={`contador ${excedido ? "excedido" : ""}`}>{comentario.length}/{MAX}</span>
            </label>
            <button className="boton-primario" disabled={cargando || !comentario.trim() || excedido}>
              {cargando ? "Procesando…" : "Procesar"}
            </button>
          </div>
        </form>
        <div className="ejemplos">
          <span className="tenue chico">Casos de prueba:</span>
          {EJEMPLOS.map((ej) => (
            <button key={ej.titulo} className="chip" disabled={cargando} onClick={() => usarEjemplo(ej)}
              title={`@${ej.usuario}: ${ej.comentario}`}>
              {ej.titulo}
            </button>
          ))}
        </div>
        <p className="tenue chico ayuda">
          Para probar el fallo del servicio de predicción: <code>docker compose stop clasificador</code>
        </p>
      </section>

      {error && <div className="error">{error}</div>}
      {cargando && !ejecucion && <div className="card tenue">El agente está trabajando…</div>}
      {ejecucion && (
        <DetalleEjecucion ejecucion={ejecucion} onCambio={setEjecucion} limites={limites} />
      )}
    </div>
  );
}
