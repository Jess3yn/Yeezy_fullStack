import { useEffect, useState } from 'react';
import { getCurrentUser } from '../lib/auth.js';
import YouTubeClipPlayer from './YouTubeClipPlayer.jsx';
import {
  getPanel,
  actualizarProducto,
  eliminarProducto,
  crearCategoria,
  renombrarCategoria,
  eliminarCategoria,
  crearRopa,
  crearDisco,
  getProductImages,
  uploadProductImage,
  searchMusicBrainzReleases,
} from '../lib/admin.js';
import '../styles/pago-admin.css';

const dinero = (valor) => `$${Number(valor).toFixed(2)}`;
const fecha = (valor) => new Date(valor).toLocaleString();

const pestanas = [
  { clave: 'resumen', titulo: 'RESUMEN' },
  { clave: 'pedidos', titulo: 'PEDIDOS' },
  { clave: 'productos', titulo: 'PRODUCTOS' },
  { clave: 'usuarios', titulo: 'USUARIOS' },
  { clave: 'categorias', titulo: 'CATEGORIAS' },

];

const productoVacio = {
  tipo: 'ropa',
  nombre: '',
  imagen: '',
  precio: '',
  stock: '',
  categoriaId: '',
  talla: '',
  genero: 'MALE',
  artista: '',
  duracion: '',
  year: '',
  audio: '',
  start: 0,
};

function SelectorImagen({ value, images, disabled, onChange, onUpload }) {
  const seleccion = value && !/^https?:\/\//i.test(value)
    ? value.replace(/^products\//, '')
    : value || '';
  const imagenSeleccionada = images.find((imagen) => imagen.name === seleccion);
  const urlPrevia = imagenSeleccionada?.url
    || (/^https?:\/\//i.test(seleccion) ? seleccion : '');

  return (
    <div className="admin-imagen-selector">
      <select
        aria-label="Seleccionar imagen del bucket"
        disabled={disabled}
        value={seleccion}
        onChange={(evento) => onChange(evento.target.value)}
      >
        <option value="">SIN IMAGEN</option>
        {seleccion && !imagenSeleccionada && (
          <option value={seleccion}>IMAGEN ACTUAL</option>
        )}
        {images.map((imagen) => (
          <option key={imagen.name} value={imagen.name}>{imagen.name}</option>
        ))}
      </select>
      <label>
        <input
          accept="image/jpeg,image/png,image/gif,image/webp"
          aria-label="Subir imagen a Supabase"
          disabled={disabled}
          type="file"
          onChange={(evento) => {
            const archivo = evento.target.files?.[0];
            evento.target.value = '';
            if (archivo) onUpload(archivo);
          }}
        />
      </label>
      {urlPrevia && <img src={urlPrevia} alt="Vista previa del producto" />}
    </div>
  );
}

export default function AdminPanel() {
  const [usuario, setUsuario] = useState(null);
  const [listo, setListo] = useState(false);
  const [panel, setPanel] = useState(null);
  const [pestana, setPestana] = useState('resumen');
  const [productos, setProductos] = useState([]);
  const [imagenes, setImagenes] = useState([]);
  const [nuevo, setNuevo] = useState(productoVacio);
  
  const [nombreCategoria, setNombreCategoria] = useState('');
  const [nombresCategorias, setNombresCategorias] = useState({});

  const [guardandoCategoria, setGuardandoCategoria] = useState(false);
  const [categoriaEnProceso, setCategoriaEnProceso] = useState(null);
  const [guardandoProductoId, setGuardandoProductoId] = useState(null);
  const [subiendoImagen, setSubiendoImagen] = useState(false);
  const [buscandoLanzamientos, setBuscandoLanzamientos] = useState(false);
  const [lanzamientos, setLanzamientos] = useState([]);
  const [mensaje, setMensaje] = useState('');

  useEffect(() => {
    setUsuario(getCurrentUser());
    setListo(true);
  }, []);

  async function cargar() {
    try {
      const datos = await getPanel();
      setPanel(datos);
      setProductos(datos.adminProductos);
      setImagenes(await getProductImages());
    } catch (error) {
      setMensaje(error.message);
    }
  }

  useEffect(() => {
    if (usuario && usuario.rol === 'ADMIN') cargar();
  }, [usuario]);

  function cambiar(id, campo, valor) {
    setProductos((actuales) => actuales.map((p) => (
      p.id === id ? { ...p, [campo]: valor } : p
    )));
  }

  async function subirImagen(archivo, alCompletar) {
    setMensaje('');
    setSubiendoImagen(true);
    try {
      const imagen = await uploadProductImage(archivo);
      setImagenes((actuales) => [...actuales, imagen].sort((a, b) => a.name.localeCompare(b.name)));
      alCompletar(imagen.name);
      setMensaje('Imagen subiba');
    } catch (error) {
      setMensaje(error.message);
    } finally {
      setSubiendoImagen(false);
    }
  }

  async function guardar(producto) {
    setMensaje('');
    setGuardandoProductoId(producto.id);
    try {
      await actualizarProducto(producto);
      setMensaje('Producto actualizado');
      await cargar();
    } catch (error) {
      setMensaje(error.message);
    } finally {
      setGuardandoProductoId(null);
    }
  }

  async function borrar(producto) {
    if (!window.confirm(`¿Eliminar ${producto.nombre}?`)) return;
    setMensaje('');
    try {
      await eliminarProducto(producto.id);
      setMensaje('Producto eliminado');
      cargar();
    } catch (error) {
      setMensaje(error.message);
    }
  }

  async function agregar(evento) {
    evento.preventDefault();
    setMensaje('');
    try {
      if (nuevo.tipo === 'ropa') await crearRopa(nuevo);
      else await crearDisco(nuevo);
      setNuevo(productoVacio);
      setMensaje('Producto creado');
      cargar();
    } catch (error) {
      setMensaje(error.message);
    }
  }

  async function buscarLanzamientos() {
    setMensaje('');
    setBuscandoLanzamientos(true);
    try {
      const resultados = await searchMusicBrainzReleases(nuevo.artista, nuevo.nombre);
      setLanzamientos(resultados);
      if (resultados.length === 0) setMensaje('MusicBrainz no encontró lanzamientos para esa búsqueda.');
    } catch (error) {
      setMensaje(error.message);
    } finally {
      setBuscandoLanzamientos(false);
    }
  }

  async function agregarCategoria(evento) {
    evento.preventDefault();
    setMensaje('');
    setGuardandoCategoria(true);
    try {
      const categoria = await crearCategoria(nombreCategoria);
      const yaExistia = panel.categorias.some(
        (existente) => String(existente.id) === String(categoria.id),
      );
      setPanel((actual) => ({
        ...actual,
        categorias: [...actual.categorias.filter(
          (existente) => String(existente.id) !== String(categoria.id),
        ), categoria].sort((a, b) => a.nombre.localeCompare(b.nombre, 'es')),
      }));
      setNombreCategoria('');
      setMensaje(yaExistia ? 'La categoría ya existe' : 'Categoría creada');
    } catch (error) {
      setMensaje(error.message);
    } finally {
      setGuardandoCategoria(false);
    }
  }

  async function guardarCategoria(categoria) {
    const nombre = nombresCategorias[categoria.id] ?? categoria.nombre;
    setMensaje('');
    setCategoriaEnProceso(categoria.id);
    try {
      await renombrarCategoria(categoria.id, nombre);
      setPanel((actual) => ({
        ...actual,
        categorias: actual.categorias
          .map((item) => item.id === categoria.id ? { ...item, nombre: nombre.trim() } : item)
          .sort((a, b) => a.nombre.localeCompare(b.nombre, 'es')),
      }));
      setNombresCategorias((actual) => {
        const { [categoria.id]: omitido, ...resto } = actual;
        return resto;
      });
      setMensaje('Cambio de nombre de categoria');
    } catch (error) {
      setMensaje(error.message);
    } finally {
      setCategoriaEnProceso(null);
    }
  }

  async function borrarCategoria(categoria) {
    if (!window.confirm(`¿Eliminar la categoría "${categoria.nombre}"?`)) return;
    setMensaje('');
    setCategoriaEnProceso(categoria.id);
    try {
      await eliminarCategoria(categoria.id);
      setPanel((actual) => ({
        ...actual,
        categorias: actual.categorias.filter((item) => item.id !== categoria.id),
      }));
      setNombresCategorias((actual) => {
        const { [categoria.id]: omitido, ...resto } = actual;
        return resto;
      });
      setMensaje('Categoría eliminada');
    } catch (error) {
      setMensaje(error.message);
    } finally {
      setCategoriaEnProceso(null);
    }
  }

  function campo(nombre) {
    return {
      value: nuevo[nombre],
      onChange: (e) => setNuevo({ ...nuevo, [nombre]: e.target.value }),
    };
  }

  if (!listo) return null;

  if (!usuario) {
    return (
      <section className="admin-page">
        <p className="form-msg"><a href="/login">Inicia sesión</a> para entrar</p>
      </section>
    );
  }

  if (usuario.rol !== 'ADMIN') {
    return (
      <section className="admin-page">
        <p className="form-msg">Esta página es solo para administradores</p>
      </section>
    );
  }

  const maximo = panel
    ? Math.max(1, ...panel.adminVentasPorDia.map((v) => Number(v.total)))
    : 1;

  return (
    <section className="admin-page">
      <h1 className="form-titulo">ADMIN</h1>
      <div className="encabezado">
        <div className="toggle">
          {pestanas.map((p) => (
            <button
              key={p.clave}
              className={pestana === p.clave ? 'activo' : ''}
              onClick={() => setPestana(p.clave)}
            >
              {p.titulo}
            </button>
          ))}
        </div>
      </div>
      

      {panel && pestana === 'resumen' && (
        <>
          <div className="admin-tarjetas">
            <div className="admin-tarjeta"><span>VENTAS</span><strong>{dinero(panel.adminResumen.ventasTotales)}</strong></div>
            <div className="admin-tarjeta"><span>PEDIDOS</span><strong>{panel.adminResumen.totalPedidos}</strong></div>
            <div className="admin-tarjeta"><span>USUARIOS</span><strong>{panel.adminResumen.totalUsuarios}</strong></div>
            <div className="admin-tarjeta"><span>PRODUCTOS</span><strong>{panel.adminResumen.totalProductos}</strong></div>
            <div className="admin-tarjeta"><span>SIN STOCK</span><strong>{panel.adminResumen.sinStock}</strong></div>
          </div>
          <p className="seccion">VENTAS DE LOS ULTIMOS 14 DIAS</p>
          {panel.adminVentasPorDia.length === 0 && <p className="form-msg">Todavía no hay ventas.</p>}
          <div className="admin-barras">
            {panel.adminVentasPorDia.map((v) => (
              <div className="admin-barra" key={v.dia}>
                <span className="admin-barra-valor">{dinero(v.total)}</span>
                <div className="admin-barra-col" style={{ height: `${(Number(v.total) / maximo) * 100}%` }}></div>
                <span className="admin-barra-dia">{v.dia.slice(5)}</span>
              </div>
            ))}
          </div>
        </>
      )}

      {panel && pestana === 'pedidos' && (
        <div className="admin-tabla-wrap">
          <table className="admin-tabla">
            <thead>
              <tr><th>ID</th><th>CLIENTE</th><th>PRODUCTO</th><th>CANT.</th><th>TOTAL</th><th>FECHA</th><th>PAGO MP</th></tr>
            </thead>
            <tbody>
              {panel.adminPedidos.map((p) => (
                <tr key={p.id}>
                  <td>{p.id}</td>
                  <td>{p.usuarioEmail}</td>
                  <td>{p.productoNombre}</td>
                  <td>{p.cantidad}</td>
                  <td>{dinero(p.precioTotal)}</td>
                  <td>{fecha(p.createdAt)}</td>
                  <td>{p.pagoId || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {panel && pestana === 'productos' && (
        <>
          <div className="admin-tabla-wrap">
            <table className="admin-tabla">
              <thead>
                <tr><th>ID</th><th>TIPO</th><th>NOMBRE</th><th>IMAGEN</th><th>YOUTUBE</th><th>INICIO (S)</th><th>CLIP (S)</th><th>PRUEBA</th><th>CATEGORIA</th><th>PRECIO</th><th>STOCK</th><th></th></tr>
              </thead>
              <tbody>
                {productos.map((p) => (
                  <tr key={p.id}>
                    <td>{p.id}</td>
                    <td>{p.tipo}</td>
                    <td><input value={p.nombre} onChange={(e) => cambiar(p.id, 'nombre', e.target.value)} /></td>
                    <td>
                      <SelectorImagen
                        value={p.imagen}
                        images={imagenes}
                        disabled={subiendoImagen || guardandoProductoId === p.id}
                        onChange={(valor) => cambiar(p.id, 'imagen', valor)}
                        onUpload={(archivo) => subirImagen(
                          archivo,
                          (nombre) => cambiar(p.id, 'imagen', nombre),
                        )}
                      />
                    </td>
                    {p.tipo === 'disco' ? (
                      <>
                        <td>
                          <input
                            aria-label={`Enlace de YouTube de ${p.nombre}`}
                            autoComplete="url"
                            placeholder="https://youtube.com/..."
                            type="url"
                            value={p.audio ?? ''}
                            onChange={(e) => cambiar(p.id, 'audio', e.target.value)}
                          />
                        </td>
                        <td>
                          <input
                            aria-label={`Inicio del clip de ${p.nombre}, en segundos`}
                            min="0"
                            step="1"
                            type="number"
                            value={p.start ?? 0}
                            onChange={(e) => cambiar(p.id, 'start', e.target.value)}
                          />
                        </td>
                        <td>
                          <input
                            aria-label={`Duración del clip de ${p.nombre}, en segundos`}
                            min="1"
                            step="1"
                            type="number"
                            value={p.duracion ?? ''}
                            onChange={(e) => cambiar(p.id, 'duracion', e.target.value)}
                          />
                        </td>
                        <td>
                          <YouTubeClipPlayer
                            audioUrl={p.audio}
                            duration={p.duracion}
                            label={`audio de ${p.nombre}`}
                            showWhenUnavailable
                            start={p.start}
                          />
                        </td>
                      </>
                    ) : <td colSpan="4">-</td>}
                    <td>
                      <select
                        aria-label={`Categoría de ${p.nombre}`}
                        required
                        value={p.categoriaId ?? ''}
                        onChange={(e) => cambiar(p.id, 'categoriaId', e.target.value)}
                      >
                        <option value="">CATEGORÍA</option>
                        {panel.categorias.map((categoria) => (
                          <option key={categoria.id} value={categoria.id}>{categoria.nombre}</option>
                        ))}
                      </select>
                    </td>
                    <td><input type="number" step="0.01" min="0" value={p.precio} onChange={(e) => cambiar(p.id, 'precio', e.target.value)} /></td>
                    <td><input type="number" min="0" value={p.stock} onChange={(e) => cambiar(p.id, 'stock', e.target.value)} /></td>
                    <td className="admin-acciones">
                      <button
                        disabled={guardandoProductoId === p.id || subiendoImagen}
                        onClick={() => guardar(p)}
                      >
                        {guardandoProductoId === p.id ? 'GUARDANDO...' : 'GUARDAR'}
                      </button>
                      <button onClick={() => borrar(p)}>ELIMINAR</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="seccion">NUEVO PRODUCTO</p>
          <form className="form admin-form" onSubmit={agregar}>
            <select value={nuevo.tipo} onChange={(e) => setNuevo({ ...nuevo, tipo: e.target.value })}>
              <option value="ropa">ROPA</option>
              <option value="disco">DISCO</option>
            </select>
            <input placeholder="NOMBRE" required {...campo('nombre')} />
            <SelectorImagen
              value={nuevo.imagen}
              images={imagenes}
              disabled={subiendoImagen}
              onChange={(valor) => setNuevo({ ...nuevo, imagen: valor })}
              onUpload={(archivo) => subirImagen(
                archivo,
                (nombre) => setNuevo((actual) => ({ ...actual, imagen: nombre })),
              )}
            />
            <input type="number" step="0.01" min="0" placeholder="PRECIO" required {...campo('precio')} />
            <input type="number" min="0" placeholder="STOCK" required {...campo('stock')} />
            <select required {...campo('categoriaId')}>
              <option value="">CATEGORIA</option>
              {panel.categorias.map((c) => (
                <option key={c.id} value={c.id}>{c.nombre}</option>
              ))}
            </select>
            {nuevo.tipo === 'ropa' ? (
              <>
                <input placeholder="TALLA" required {...campo('talla')} />
                <select {...campo('genero')}>
                  <option value="MALE">MALE</option>
                  <option value="FEMALE">FEMALE</option>
                </select>
              </>
            ) : (
              <>
                <input placeholder="ARTISTA" required {...campo('artista')} />
                <button
                  disabled={buscandoLanzamientos || !nuevo.artista.trim() || !nuevo.nombre.trim()}
                  onClick={buscarLanzamientos}
                  type="button"
                >
                  {buscandoLanzamientos ? 'BUSCANDO...' : 'BUSCAR DATOS DEL DISCO'}
                </button>
                {lanzamientos.length > 0 && (
                  <div className="musicbrainz-resultados" aria-label="Resultados de MusicBrainz">
                    {lanzamientos.map((lanzamiento) => (
                      <button
                        key={lanzamiento.id}
                        onClick={() => {
                          setNuevo((actual) => ({
                            ...actual,
                            nombre: lanzamiento.title || actual.nombre,
                            artista: lanzamiento.artist || actual.artista,
                            year: lanzamiento.year ? String(lanzamiento.year) : actual.year,
                          }));
                          setLanzamientos([]);
                        }}
                        type="button"
                      >
                        <span>{lanzamiento.title} — {lanzamiento.artist}</span>
                        <small>{[lanzamiento.year, lanzamiento.country].filter(Boolean).join(' · ')}</small>
                      </button>
                    ))}
                  </div>
                )}
                <input
                  type="number"
                  min="1"
                  step="1"
                  placeholder="DURACIÓN DEL CLIP (segundos)"
                  required={Boolean(nuevo.audio?.trim())}
                  {...campo('duracion')}
                />
                <input type="number" min="0" placeholder="AÑO" {...campo('year')} />
                <input
                  autoComplete="url"
                  placeholder="LINK DE YOUTUBE"
                  type="url"
                  {...campo('audio')}
                />
                <input
                  type="number"
                  min="0"
                  step="1"
                  placeholder="INICIO DEL CLIP (segundos)"
                  {...campo('start')}
                />
                <YouTubeClipPlayer
                  audioUrl={nuevo.audio}
                  duration={nuevo.duracion}
                  label="audio del nuevo disco"
                  showWhenUnavailable
                  start={nuevo.start}
                />
              </>
            )}
            <button type="submit" disabled={subiendoImagen}>
              {subiendoImagen ? 'SUBIENDO IMAGEN...' : 'CREAR'}
            </button>
          </form>
        </>
      )}
      {mensaje && <p className="form-msg" role="status">{mensaje}</p>}
      {!panel && !mensaje && <p className="form-msg">Cargando...</p>}
      {panel && pestana === 'usuarios' && (
        <div className="admin-tabla-wrap">
          <table className="admin-tabla">
            <thead>
              <tr><th>ID</th><th>NOMBRE</th><th>CORREO</th><th>ROL</th></tr>
            </thead>
            <tbody>
              {panel.adminUsuarios.map((u) => (
                <tr key={u.id}>
                  <td>{u.id}</td>
                  <td>{u.nombre}</td>
                  <td>{u.email}</td>
                  <td>{u.rol}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {panel && pestana === 'categorias' && (
        <>
          <p className="seccion">NUEVA CATEGORÍA</p>
          <form className="form admin-form" onSubmit={agregarCategoria}>
            <input
              aria-label="Nombre de la categoría"
              autoComplete="off"
              maxLength="100"
              placeholder="NOMBRE"
              required
              value={nombreCategoria}
              onChange={(evento) => setNombreCategoria(evento.target.value)}
            />
            <button type="submit" disabled={guardandoCategoria}>
              {guardandoCategoria ? 'GUARDANDO...' : 'CREAR CATEGORÍA'}
            </button>
          </form>

          <p className="seccion">CATEGORÍAS EXISTENTES</p>
          <div className="admin-tabla-wrap">
            <table className="admin-tabla">
              <thead>
                <tr><th>ID</th><th>NOMBRE</th><th>ACCIONES</th></tr>
              </thead>
              <tbody>
                {panel.categorias.map((categoria) => (
                  <tr key={categoria.id}>
                    <td>{categoria.id}</td>
                    <td>
                      <input
                        aria-label={`Nombre de categoría ${categoria.nombre}`}
                        required
                        value={nombresCategorias[categoria.id] ?? categoria.nombre}
                        onChange={(evento) => setNombresCategorias((actual) => ({
                          ...actual,
                          [categoria.id]: evento.target.value,
                        }))}
                      />
                    </td>
                    <td className="admin-acciones">
                      <button
                        disabled={categoriaEnProceso !== null}
                        onClick={() => guardarCategoria(categoria)}
                      >
                        {categoriaEnProceso === categoria.id ? 'GUARDANDO...' : 'RENOMBRAR'}
                      </button>
                      <button
                        disabled={categoriaEnProceso !== null}
                        onClick={() => borrarCategoria(categoria)}
                      >
                        ELIMINAR
                      </button>
                    </td>
                  </tr>
                ))}
                {panel.categorias.length === 0 && (
                  <tr><td colSpan="3">No hay categorías registradas</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )
      
      }
    </section>
  );
}
