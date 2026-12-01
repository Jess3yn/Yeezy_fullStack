import { useEffect, useState } from 'react';
import { getCurrentUser } from '../lib/auth.js';
import { t, ruta } from '../i18n/ui.js';

export default function Nav({ activa, lang = 'es' }) {
  const tx = t(lang);
  const [admin, setAdmin] = useState(false);
  const [instalar, setInstalar] = useState(null);

  useEffect(() => {
    setAdmin(getCurrentUser()?.rol === 'ADMIN');
  }, []);

  useEffect(() => {
    const guardar = (e) => {
      e.preventDefault();
      setInstalar(e);
    };
    const instalada = () => setInstalar(null);
    window.addEventListener('beforeinstallprompt', guardar);
    window.addEventListener('appinstalled', instalada);
    return () => {
      window.removeEventListener('beforeinstallprompt', guardar);
      window.removeEventListener('appinstalled', instalada);
    };
  }, []);

  async function instalarApp() {
    instalar.prompt();
    await instalar.userChoice;
    setInstalar(null);
  }

  return (
    <header className="nav">
      <div className="nav-top">
        <nav className="menu" aria-label={tx.menuPrincipal}>
          <a className={activa === 'shop' ? 'activo' : ''} href={ruta(lang, '/')}>SHOP</a>
          <a className={activa === 'bully' ? 'activo' : ''}href={ruta(lang, '/bully')}>BULLY</a>
          <a className={activa === 'tour' ? 'activo' : ''} href={ruta(lang, '/tour')}>TOUR</a>
          <a className={activa === 'merch' ? 'activo' : ''} href={ruta(lang, '/merch')}>MERCH</a>
          {admin && <a className={activa === 'admin' ? 'activo' : ''} href="/admin">ADMIN</a>}
        </nav>
        <div className="iconos">
          {instalar && <button className="instalar" onClick={instalarApp}>{tx.instalar}</button>}
          <a className="cuenta"href={ruta(lang, '/login')} aria-label={tx.cuenta}>
            <svg viewBox="0 0 24 24" width="18" height="18">
              <circle cx="12" cy="8" r="4" fill="none" stroke="#111" strokeWidth="1.5" />
              <path d="M4 20c0-4 4-6 8-6s8 2 8 6" fill="none" stroke="#111" strokeWidth="1.5" />
            </svg>
          </a>
          <a className="carrito" href={ruta(lang, '/carrito')} aria-label={tx.carritoAbrir}>
            <svg viewBox="0 0 24 24" width="18" height="18">
              <rect x="4" y="9" width="16" height="12" rx="2" fill="none" stroke="#111" strokeWidth="1.5" />
              <path d="M9 9V7a3 3 0 0 1 6 0v2" fill="none" stroke="#111" strokeWidth="1.5" />
            </svg>
          </a>
        </div>
      </div>
    </header>
  );
}