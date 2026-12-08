import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { ESTADOS, RUTAS, formatearHora } from "../etiquetas.js";
import DetalleEjecucion, { Etiqueta } from "./DetalleEjecucion.jsx";

export default function Historial({ limites }) {
  const [ejecuciones, setEjecuciones] = useState([]);
  const [soloPendientes, setSoloPendientes] = useState(false);
  const [seleccion, setSeleccion] = useState(null);
  const [error, setError] = useState("");

  const cargar = useCallback(() => {
    api.ejecuciones().then(setEjecuciones).catch((e) => setError(e.message));
  }, []);
  useEffect(cargar, [cargar]);

  async function abrir(id) {
    setError("");
    try {
      setSeleccion(await api.ejecucion(id));
    } catch (e) {
      setError(e.message);
    }
  }

  function actualizar(ejecucion) {
    setSeleccion(ejecucion);
    cargar();
  }

  const visibles = soloPendientes
    ? ejecuciones.filter((e) => e.estado === "pendiente_aprobacion")
    : ejecuciones;
  const pendientes = ejecuciones.filter((e) => e.estado === "pendiente_aprobacion").length;

  return (
    <div className="stack">
      <header className="row-entre">
        <div>
          <h1 className="titulo-grande">Historial</h1>
          <p className="subtexto">Cada comentario procesado, con su ruta, estado y traza completa.</p>
        </div>
        <div className="row">
          <label className="check">
            <input type="checkbox" checked={soloPendientes} onChange={(e) => setSoloPendientes(e.target.checked)} />
            Solo pendientes ({pendientes})
          </label>
          <button className="boton" onClick={cargar}>Actualizar</button>
        </div>
      </header>

      {error && <div className="error">{error}</div>}

      <div className="card tabla-scroll">
        <table>
          <thead>
            <tr><th>#</th><th>Hora</th><th>Comentario</th><th>Modelo</th><th>Ruta</th><th>Estado</th><th>LLM / herr.</th></tr>
          </thead>
          <tbody>
            {visibles.map((e) => (
              <tr key={e.id} className={`fila-click ${seleccion?.id === e.id ? "seleccionada" : ""}`}
                onClick={() => abrir(e.id)}>
                <td className="tenue">{e.id}</td>
                <td className="tenue">{formatearHora(e.fecha)}</td>
                <td>{e.usuario && <span className="tenue">@{e.usuario} </span>}{e.comentario}</td>
                <td>{e.clase_modelo ?? "—"}</td>
                <td><Etiqueta info={RUTAS[e.ruta]} /></td>
                <td><Etiqueta info={ESTADOS[e.estado]} /></td>
                <td className="tenue">{e.llamadas_llm} / {e.llamadas_herramienta}</td>
              </tr>
            ))}
            {visibles.length === 0 && (
              <tr><td colSpan={7} className="tenue">No hay ejecuciones{soloPendientes && " pendientes"}.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {seleccion && <DetalleEjecucion ejecucion={seleccion} onCambio={actualizar} limites={limites} />}
    </div>
  );
}
