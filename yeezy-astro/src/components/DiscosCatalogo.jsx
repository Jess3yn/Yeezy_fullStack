import { useEffect, useState } from 'react';
import ProductGrid from './ProductGrid.jsx';
import YouTubeClipPlayer from './YouTubeClipPlayer.jsx';
import { getDiscos } from '../lib/api.js';
import { suscribirProductoNuevo } from '../lib/realtime.js';
import { t, ruta } from '../i18n/ui.js';

export default function DiscosCatalogo({ lang = 'es' }) {
  const tx = t(lang);
  const [discos, setDiscos] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelado = false;

    getDiscos()
      .then((items) => {
        if (!cancelado) setDiscos(items);
      })
      .catch((cause) => {
        if (!cancelado) {
          setError(cause instanceof Error ? (cause.message === 'Iniciar Sesion' ? tx.pideLogin : cause.message) : tx.errorDiscos);
        }})
      .finally(() => {
        if (!cancelado) setCargando(false);
 });

    return () => {
      cancelado = true;
    };
  }, []);

  // Tiempo real: cuando el admin crea un disco, aparece sin recargar la página.
  useEffect(() => {
    if (cargando || error) return undefined;

    return suscribirProductoNuevo('disco', (disco) => {
      setDiscos((actuales) =>
        actuales.some((actual) => actual.id === disco.id)
          ? actuales
          : [...actuales, disco].sort((a, b) => a.nombre.localeCompare(b.nombre)),
      );
    });
  }, [cargando, error]);

  return (
    <>
      {cargando && <p className="form-msg" role="status">{tx.cargandoDiscos}</p>}
      {error && (
        <p className="form-msg" role="alert">
          {error} <a href={ruta(lang, '/login')}>{tx.iniciaSesion}</a>
        </p>
      )}
      {!cargando && !error && (
        <ProductGrid
          productos={discos}
          tipo="disco"
          lang={lang}
          renderAccion={(disco) => (
            <YouTubeClipPlayer
              audioUrl={disco.audio}
              duration={disco.duracion}
              label={tx.audioDe(disco.nombre)}
              lang={lang}
              start={disco.start}
            />
          )}
        />
      )}
    </>
  );
}