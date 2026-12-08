import { useEffect, useState } from "react";
import { api } from "./api.js";
import Agente from "./componentes/Agente.jsx";
import Historial from "./componentes/Historial.jsx";
import Catalogo from "./componentes/Catalogo.jsx";
import Live from "./componentes/Live.jsx";

const VISTAS = [
  { id: "agente", nombre: "Agente", icono: "✦" },
  { id: "live", nombre: "Live", icono: "●" },
  { id: "historial", nombre: "Historial", icono: "☰" },
  { id: "catalogo", nombre: "Catálogo y pedidos", icono: "▦" },
];

export default function App() {
  const [vista, setVista] = useState("agente");
  const [salud, setSalud] = useState(null);

  useEffect(() => {
    const revisar = () => api.salud().then(setSalud).catch(() => setSalud(false));
    revisar();
    const intervalo = setInterval(revisar, 10000);
    return () => clearInterval(intervalo);
  }, []);

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="marca">Agente <span>ComentaVenta</span></div>
        <div className="subtitulo">Asistente de respuestas para tu live</div>
        <nav>
          {VISTAS.map((v) => (
            <button key={v.id} className={`nav-item ${vista === v.id ? "activo" : ""}`}
              onClick={() => setVista(v.id)}>
              <span className="icono">{v.icono}</span>{v.nombre}
            </button>
          ))}
        </nav>
        <Salud salud={salud} />
      </aside>
      <main className="contenido">
        {vista === "agente" && <Agente limites={salud?.limites} />}
        {/* Live queda montado para no cortar la conexión al cambiar de pestaña. */}
        <div hidden={vista !== "live"}><Live limites={salud?.limites} /></div>
        {vista === "historial" && <Historial limites={salud?.limites} />}
        {vista === "catalogo" && <Catalogo />}
      </main>
    </div>
  );
}

function Salud({ salud }) {
  if (salud === null) return <div className="status tenue">Conectando…</div>;
  if (salud === false) {
    return <div className="status"><Punto ok={false} />Agente no disponible</div>;
  }
  return (
    <div className="status">
      <div><Punto ok />Agente</div>
      <div><Punto ok={salud.clasificador === "ok"} />Modelo del primer parcial</div>
      <div><Punto ok={salud.llm_configurado} />LLM ({salud.modelo_llm})</div>
    </div>
  );
}

const Punto = ({ ok }) => <span className={`punto-estado ${ok ? "ok" : "mal"}`} />;
