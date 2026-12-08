import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { formatearHora } from "../etiquetas.js";

export default function Catalogo() {
  const [productos, setProductos] = useState([]);
  const [pedidos, setPedidos] = useState([]);
  const [error, setError] = useState("");

  const cargar = useCallback(() => {
    setError("");
    Promise.all([api.productos(), api.pedidos()])
      .then(([prod, ped]) => { setProductos(prod); setPedidos(ped); })
      .catch((e) => setError(e.message));
  }, []);
  useEffect(cargar, [cargar]);

  const total = pedidos.reduce((s, p) => s + p.precio_unitario * p.cantidad, 0);

  return (
    <div className="stack">
      <header className="row-entre">
        <div>
          <h1 className="titulo-grande">Catálogo y pedidos</h1>
          <p className="subtexto">Lo que el agente consulta y los pedidos que separó con tu aprobación.</p>
        </div>
        <button className="boton" onClick={cargar}>Actualizar</button>
      </header>

      {error && <div className="error">{error}</div>}

      <section className="card tabla-scroll">
        <h2>Catálogo del live</h2>
        <table>
          <thead>
            <tr><th>N.º</th><th>Producto</th><th>Categoría</th><th>Precio</th><th>Tallas</th><th>Colores</th><th>Stock</th></tr>
          </thead>
          <tbody>
            {productos.map((p) => (
              <tr key={p.numero}>
                <td className="numero-producto">{p.numero}</td>
                <td>{p.nombre}</td>
                <td className="tenue">{p.categoria}</td>
                <td>{p.precio_bs} Bs</td>
                <td className="tenue">{p.tallas.join(", ") || "única"}</td>
                <td className="tenue">{p.colores.join(", ") || "—"}</td>
                <td className={p.stock === 0 ? "texto-peligro" : ""}>{p.stock === 0 ? "agotado" : p.stock}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="card tabla-scroll">
        <div className="row-entre">
          <h2>Pedidos separados</h2>
          <span className="tenue">{pedidos.length} pedidos · {total.toFixed(2)} Bs</span>
        </div>
        <table>
          <thead>
            <tr><th>#</th><th>Hora</th><th>Cliente</th><th>Producto</th><th>Talla</th><th>Color</th><th>Cant.</th><th>Total</th><th>Ejecución</th></tr>
          </thead>
          <tbody>
            {pedidos.map((p) => (
              <tr key={p.id}>
                <td className="tenue">{p.id}</td>
                <td className="tenue">{formatearHora(p.fecha)}</td>
                <td>{p.usuario ? `@${p.usuario}` : "—"}</td>
                <td>#{p.numero} {p.nombre}</td>
                <td>{p.talla ?? "—"}</td>
                <td>{p.color ?? "—"}</td>
                <td>{p.cantidad}</td>
                <td>{(p.precio_unitario * p.cantidad).toFixed(2)} Bs</td>
                <td className="tenue">#{p.ejecucion_id}</td>
              </tr>
            ))}
            {pedidos.length === 0 && (
              <tr><td colSpan={9} className="tenue">Todavía no hay pedidos. Aprueba una propuesta de tipo “Separar producto”.</td></tr>
            )}
          </tbody>
        </table>
      </section>
    </div>
  );
}
