import { useEffect, useState } from 'react';
import ProductGrid from './ProductGrid.jsx';
import { getProductos } from '../lib/api.js';
import { suscribirProductoNuevo } from '../lib/realtime.js';
import { t, ruta } from '../i18n/ui.js';

const catalogos = [
  { clave: 'destacado', titulo: 'destacado' },
  { clave: 'calzado', titulo: 'calzado' },
  { clave: 'top', titulo: 'top' },
  { clave: 'bottom', titulo: 'bottom' },
  { clave: 'under', titulo: 'under' },
  { clave: 'accesorio', titulo: 'accesorio' },
  { clave: 'all', titulo: 'all' },
];

export default function CategoriasShop({ lang = 'es' }) {
  const tx = t(lang);
  const [activa, setActiva] = useState('all');
  const [productos, setProductos] = useState([]);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelado = false;
    setCargando(true);
    getProductos()
      .then((items) => {
        if (!cancelado) setProductos(items);
      })
      .catch((cause) => {
        if (!cancelado) {
          setProductos([]);
          setError(cause instanceof Error ? (cause.message === 'Iniciar Sesion' ? tx.pideLogin : cause.message) : tx.errorCatalogo);
        }})
      .finally(() => {
        if (!cancelado) setCargando(false); });

    return () => {
      cancelado = true;
    };
  }, []);

  // Tiempo real: cuando el admin crea una prenda, aparece sin recargar la página.
  useEffect(() => {
    if (cargando || error) return undefined;

    return suscribirProductoNuevo('ropa', (prenda) => {
      setProductos((actuales) =>
        actuales.some((actual) => actual.id === prenda.id)
          ? actuales
          : [...actuales, prenda].sort((a, b) => a.nombre.localeCompare(b.nombre)),
      );
    });
  }, [cargando, error]);

  const items = activa === 'all'
    ? productos
    : activa === 'destacado' ? productos.filter((producto) => producto.destacado) : productos.filter((producto) => producto.seccion === activa);

  return (
    <>
      <div className="encabezado">
        <div className="toggle">
          {catalogos.map((categoria) => (
            <button
            key={categoria.clave}
            className={activa === categoria.clave ? 'activo' : ''}
            onClick={() => setActiva(categoria.clave)}
            >
            {tx.categorias[categoria.titulo]}
            </button>
          ))}
        </div>
      </div>
      {cargando && <p className="form-msg" role="status">{tx.cargandoRopa}</p>}
      {error && (
        <p className="form-msg" role="alert">
          {error} <a href={ruta(lang, '/login')}>{tx.iniciaSesion}</a>
        </p>
      )}
      {!cargando && !error && <ProductGrid productos={items} tipo="ropa" lang={lang} />}
    </>
  );
}