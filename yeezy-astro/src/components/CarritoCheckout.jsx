import { useEffect, useState } from 'react';
import { clearAuth, getAccessToken } from '../lib/auth.js';
import { pagarPedido, getMisPedidos } from '../lib/api.js';
import PagoMercadoPago from './PagoMercadoPago.jsx';
import { t, ruta } from '../i18n/ui.js';
import { clearCart, getCart,
  removeFromCart,
  subscribeToCart,
  updateCartQuantity,
} from '../lib/cart.js';

const money = (value) => `$${Number(value).toFixed(2)}`;

function displayDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
}

export default function CarritoCheckout({ lang = 'es' }) {
  const tx = t(lang);
  const [cart, setCart] = useState([]);

  const [orders, setOrders] = useState([]);
  const [loadingOrders, setLoadingOrders] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [authenticated, setAuthenticated] = useState(false);

  useEffect(() => {
    setCart(getCart());
    return subscribeToCart(setCart);}, []);



  useEffect(() => {
    let cancelled = false;
    const hasSession = Boolean(getAccessToken());
    setAuthenticated(hasSession);

    if (!hasSession) {
      setLoadingOrders(false);
      return () => {
        cancelled = true;
      }; }

    getMisPedidos()
      .then((items) => {
        if (!cancelled) setOrders(items);
      })
      .catch((cause) => {
        if (!cancelled) {
          setError(cause instanceof Error ? cause.message : tx.errorHistorial);
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingOrders(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const total = cart.reduce(
    (sum, item) => sum + Number(item.precio) * Number(item.cantidad),
    0,
  );

  function changeQuantity(item, quantity) {
    setError('');
    try {
      updateCartQuantity(item.productoId, item.tipo, quantity);
      setCart(getCart());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : tx.errorCantidad);
    }
  }

  function deleteItem(item) {
    removeFromCart(item.productoId, item.tipo);
    setCart(getCart());
  }

  async function pagar(datosPago) {
    setError('');
    setMessage('');
    if (cart.length === 0) {
      setError(tx.carritoVacio);
      return;
    }
    if (!getAccessToken()) {
      setAuthenticated(false);
      setError(tx.iniciaParaPagar);
      return;
    }

    setSubmitting(true);
    try {
      const pago = await pagarPedido(cart, datosPago);
      clearCart();
      setCart([]);
      setMessage(tx.pagoAprobado(pago.pagoId));
      try {
        setOrders(await getMisPedidos());
      } catch {
        setError(tx.errorHistorial);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : tx.errorPago);
      setAuthenticated(Boolean(getAccessToken()));
    } finally {
      setSubmitting(false);
    }
  }

  function logout() {
    clearAuth();
    setAuthenticated(false);
    setOrders([]);
    setError(tx.sesionCerrada);
  }

  return (
    <section className="cart-page">
   <h1 className="form-titulo">{tx.tituloCarrito}</h1>
      {!authenticated && (
        <p className="form-msg">
          <a href={ruta(lang, '/login')}>{tx.iniciaSesion}</a> {tx.paraPagar}
        </p>
      )}
      {error && <p className="form-msg" role="alert">{error}</p>}
      {message && <p className="form-msg" role="status">{message}</p>}

      <section aria-label={tx.productosCarrito}>
        {cart.length === 0 ? (
         <p className="form-msg">{tx.carritoVacio}</p>
        ) : (
          <>
            {cart.map((item) => (
              <article className="cart-row" key={`${item.tipo}-${item.productoId}`}>
                <div className="cart-item-image">
                  {item.imagen
                    ? <img src={item.imagen} alt="" />
                    : <div className="sin-imagen" />}
                </div>
                <div className="cart-item-info">
                  <p className="nombre">{item.nombre}</p>
                  <p className="estado">{item.tipo === 'ropa' ? tx.ropa : tx.disco}</p>
                  <p className="nombre">{money(item.precio)} {tx.cadaUno}</p>
                </div>
                <label className="cart-quantity">
                {tx.cantidad}
                  <input
                    type="number"
                    min="1"
                    max={item.stock}
                    value={item.cantidad}
                    onChange={(event) => changeQuantity(item, event.target.value)}
                  />
                </label>
                <p className="nombre">{money(item.precio * item.cantidad)}</p>
                <button className="cart-remove" type="button" onClick={() => deleteItem(item)}>
                {tx.quitar}
                </button>
              </article>
            ))}
            <div className="cart-total">
            <span>{tx.total}</span>
              <strong>{money(total)}</strong>
            </div>
            {authenticated
              ? <PagoMercadoPago total={total} procesando={submitting} onPagar={pagar} onError={setError} lang={lang}/>
              : <p className="form-msg"><a href={ruta(lang, '/login')}>{tx.iniciaSesion}</a> {tx.paraPagarCorto}</p>}
          </>
        )}
      </section>

      <section className="order-history" aria-labelledby="order-history-title">
        <div className="order-heading">
          <h2 className="form-titulo" id="order-history-title">{tx.tusPedidos}</h2>
          {authenticated && (
            <button className="cart-remove" type="button" onClick={logout}>
             {tx.cerrarSesion}
            </button>
          )}
        </div>
        {loadingOrders && <p className="form-msg" role="status">{tx.cargandoPedidos}</p>}
        {!loadingOrders && authenticated && orders.length === 0 && (
          <p className="form-msg">{tx.sinPedidos}</p>
        )}
        {!loadingOrders && orders.map((order) => (
          <article className="order-row" key={order.id}>
            <div>
              <p className="nombre">{order.nombre} × {order.cantidad}</p>
              <p className="estado">{displayDate(order.createdAt)}</p>
            </div>
            <strong>{money(order.precioTotal)}</strong>
          </article>
        ))}
      </section>
    </section>
  );
}
