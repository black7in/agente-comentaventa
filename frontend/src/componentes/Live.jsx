import { useEffect, useRef, useState } from "react";
import { abrirLive, api } from "../api.js";
import { ACCIONES, ESTADOS, RUTAS } from "../etiquetas.js";
import DetalleEjecucion, { Etiqueta } from "./DetalleEjecucion.jsx";

// Acepta "@usuario", "usuario" o el link del live y devuelve solo el usuario.
function extraerUsuario(valor) {
  const conArroba = valor.match(/@([\w.]+)/);
  if (conArroba) return conArroba[1];
  const solo = valor.trim().match(/^[\w.]+$/);
  return solo ? solo[0] : null;
}

/* Modo Live: cada comentario del chat de TikTok (o del live de demostración)
   pasa por el agente. A la derecha quedan las propuestas por aprobar. */
export default function Live({ limites }) {
  const [entrada, setEntrada] = useState("");
  const [estado, setEstado] = useState("inactivo"); // inactivo | conectando | vivo | terminado | error
  const [modo, setModo] = useState(null);
  const [mensaje, setMensaje] = useState("");
  const [items, setItems] = useState([]);
  const [contadores, setContadores] = useState(null);
  const [seleccion, setSeleccion] = useState(null);
  const wsRef = useRef(null);

  useEffect(() => () => wsRef.current?.close(), []);

  const actualizarItem = (idLocal, cambios) =>
    setItems((prev) => prev.map((it) => (it.id_local === idLocal ? { ...it, ...cambios } : it)));

  function conectar(usuario) {
    if (!usuario) {
      setMensaje("Escribe el @usuario de TikTok o pega el link del live.");
      return;
    }
    wsRef.current?.close();
    setItems([]);
    setContadores(null);
    setSeleccion(null);
    setMensaje("");
    setEstado("conectando");

    const ws = abrirLive(usuario);
    wsRef.current = ws;
    ws.onmessage = (evento) => {
      let m;
      try { m = JSON.parse(evento.data); } catch { return; }
      switch (m.tipo) {
        case "conectado":
          setEstado("vivo");
          setModo(m.modo);
          setMensaje(m.modo === "demo" ? "Live de demostración en curso." : `Conectado al live de @${m.usuario}.`);
          break;
        case "recibido":
          setItems((prev) => [{ ...m, fase: "en_cola" }, ...prev].slice(0, 300));
          break;
        case "descartado":
          setItems((prev) => {
            const existe = prev.some((it) => it.id_local === m.id_local);
            const item = { ...m, fase: "descartado" };
            return existe ? prev.map((it) => (it.id_local === m.id_local ? item : it))
              : [item, ...prev].slice(0, 300);
          });
          break;
        case "ejecucion":
          actualizarItem(m.id_local, { fase: "procesado", ejecucion: m.ejecucion });
          break;
        case "estado":
          setContadores(m);
          break;
        case "desconectado":
          setEstado("terminado");
          setMensaje(m.razon);
          break;
        case "error":
          setEstado("error");
          setMensaje(m.mensaje);
          break;
      }
    };
    ws.onerror = () => { setEstado("error"); setMensaje("No se pudo conectar con el agente."); };
    ws.onclose = () => setEstado((e) => (e === "vivo" || e === "conectando" ? "terminado" : e));
  }

  function detener() {
    try { wsRef.current?.send(JSON.stringify({ accion: "detener" })); } catch { /* ya cerrado */ }
    wsRef.current?.close();
    setEstado("terminado");
    setMensaje("Sesión detenida.");
  }

  function cambioEjecucion(ejecucion) {
    setItems((prev) => prev.map((it) => (it.ejecucion?.id === ejecucion.id ? { ...it, ejecucion } : it)));
    setSeleccion((s) => (s?.id === ejecucion.id ? ejecucion : s));
  }

  async function abrirDetalle(ejecucion) {
    try {
      setSeleccion(await api.ejecucion(ejecucion.id));
    } catch {
      setSeleccion(ejecucion);
    }
  }

  const activo = estado === "vivo" || estado === "conectando";
  const pendientes = items.filter((it) => it.ejecucion?.estado === "pendiente_aprobacion");

  return (
    <div className="stack">
      <header className="row-entre">
        <div>
          <h1 className="titulo-grande">Live</h1>
          <p className="subtexto">
            Cada comentario del chat pasa por el agente. Tú apruebas lo que se responde; el agente
            solo lee el chat, nunca publica en TikTok.
          </p>
        </div>
        {estado === "vivo" && (
          <span className="en-vivo"><span className="punto-estado vivo" />{modo === "demo" ? "demo" : "en vivo"}</span>
        )}
      </header>

      <section className="card">
        <form className="form-fila" onSubmit={(e) => { e.preventDefault(); conectar(extraerUsuario(entrada)); }}>
          <label className="campo campo-flex">
            <span>Usuario de TikTok o link del live</span>
            <input value={entrada} onChange={(e) => setEntrada(e.target.value)} disabled={activo}
              placeholder="@tu_tienda o https://www.tiktok.com/@tu_tienda/live" />
          </label>
          {activo ? (
            <button type="button" className="boton boton-peligro" onClick={detener}>Detener</button>
          ) : (
            <>
              <button className="boton-primario" disabled={!entrada.trim()}>Conectar</button>
              <button type="button" className="boton" onClick={() => conectar("demo")}>Live de demostración</button>
            </>
          )}
        </form>
        {estado === "conectando" && <p className="tenue chico">Conectando…</p>}
        {mensaje && <div className={estado === "error" ? "error espacio-arriba" : "tenue chico espacio-arriba"}>{mensaje}</div>}
      </section>

      {contadores && (
        <div className="contadores">
          <Contador valor={contadores.recibidos} nombre="Recibidos" />
          <Contador valor={contadores.procesados} nombre="Procesados" />
          <Contador valor={contadores.en_cola} nombre="En cola" />
          <Contador valor={contadores.descartados} nombre="Descartados" />
          <Contador valor={pendientes.length} nombre="Por aprobar" destacado={pendientes.length > 0} />
          <div className="tenue chico limite">Límite: {contadores.limite} comentarios por sesión
            {limites && ` · ${limites.llamadas_llm} llamadas al LLM por comentario`}</div>
        </div>
      )}

      {items.length > 0 && (
        <div className="live-grid">
          <section className="card">
            <h2>Comentarios</h2>
            <ul className="feed">
              {items.map((it) => (
                <ItemFeed key={it.id_local} item={it} seleccionado={seleccion?.id === it.ejecucion?.id}
                  onAbrir={() => it.ejecucion && abrirDetalle(it.ejecucion)} />
              ))}
            </ul>
          </section>
          <section className="card">
            <h2>Por aprobar</h2>
            {pendientes.length === 0 && <p className="tenue chico">No hay propuestas pendientes.</p>}
            <div className="stack-chico">
              {pendientes.map((it) => (
                <Pendiente key={it.id_local} ejecucion={it.ejecucion} onCambio={cambioEjecucion}
                  onAbrir={() => abrirDetalle(it.ejecucion)} />
              ))}
            </div>
          </section>
        </div>
      )}

      {seleccion && <DetalleEjecucion ejecucion={seleccion} onCambio={cambioEjecucion} limites={limites} />}
    </div>
  );
}

function Contador({ valor, nombre, destacado }) {
  return (
    <div className={`contador-live ${destacado ? "destacado" : ""}`}>
      <div className="numero">{valor}</div>
      <div className="nombre">{nombre}</div>
    </div>
  );
}

function ItemFeed({ item, seleccionado, onAbrir }) {
  const e = item.ejecucion;
  return (
    <li className={`feed-item ${e ? "clicable" : ""} ${seleccionado ? "seleccionado" : ""}`} onClick={onAbrir}>
      <div className="autor">{item.autor ? `@${item.autor}` : "anónimo"}</div>
      <div className="texto">{item.texto}</div>
      <div className="meta">
        {item.fase === "en_cola" && <span className="tenue">procesando…</span>}
        {item.fase === "descartado" && <span className="texto-peligro">descartado · {item.razon}</span>}
        {e && (
          <>
            {e.clase_modelo && <span className="tenue">{e.clase_modelo} →</span>}
            <Etiqueta info={RUTAS[e.ruta]} />
            <Etiqueta info={ESTADOS[e.estado]} />
          </>
        )}
      </div>
    </li>
  );
}

function Pendiente({ ejecucion: e, onCambio, onAbrir }) {
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState("");

  async function decidir(decision) {
    setEnviando(true);
    setError("");
    try {
      onCambio(await api.decidir(e.id, decision));
    } catch (err) {
      setError(err.message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="pendiente">
      <div className="row-entre">
        <span className="tenue chico">@{e.usuario ?? "anónimo"}: “{e.comentario}”</span>
        {e.accion === "separar" && <span className="etiqueta" style={{ "--color": "#10b981" }}>{ACCIONES.separar}</span>}
      </div>
      <p className="propuesta">{e.respuesta_propuesta}</p>
      {error && <div className="error chico">{error}</div>}
      <div className="row">
        <button className="boton-primario boton-chico" disabled={enviando} onClick={() => decidir("aprobar")}>Aprobar</button>
        <button className="boton boton-chico" disabled={enviando} onClick={onAbrir}>Editar</button>
        <button className="boton boton-peligro boton-chico" disabled={enviando} onClick={() => decidir("rechazar")}>Rechazar</button>
      </div>
    </div>
  );
}
