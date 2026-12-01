from decimal import Decimal
import strawberry, strawberry_django
from django.db import IntegrityError, transaction, connection
from strawberry import auto
from strawberry_django.optimizer import DjangoOptimizerExtension
from . import eventos, models
from typing import AsyncGenerator, Optional, cast
from enum import Enum
from passlib.context import CryptContext
from email_validator import validate_email, EmailNotValidError
from datetime import datetime, timedelta, timezone
import re
from urllib.parse import parse_qs, urlparse
import logging
import sentry_sdk
from yeezy_back.jwt_servicce import generar_access_token, generar_refresh_token, decodificar_token
from yeezy_back.mercadopago_service import crear_pago
from yeezy_back.external_api_utils import ExternalApiError
from yeezy_back.emailjs_service import send_order_confirmation, send_welcome_email
from yeezy_back.ws_auth import usuario_desde_connection_params



pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")
logger = logging.getLogger(__name__)

def requerir_usuario(info: strawberry.Info):
        usuario = info.context.get("usuario")
        if usuario is None:
            if info.context.get("token_expirado"):
                raise Exception("TOKEN_EXPIRADO")
            raise Exception("No autenticado")
        return usuario

def requerir_admin(info: strawberry.Info):
        usuario = requerir_usuario(info)
        if usuario["rol"] != "ADMIN":
            raise Exception("No autorizado")
        return usuario

def validar_audio_disco(audio: str | None, start: int | None, duracion: int | None):
    if start is not None and start < 0:
        raise Exception("El inicio del clip debe ser cero o mayor")
    if duracion is not None and duracion <= 0:
        raise Exception("La duración del clip debe ser mayor que cero segundos")
    if not audio:
        return None, None

    try:
        url = urlparse(audio)
    except ValueError as error:
        raise Exception("El audio debe ser un enlace de YouTube válido") from error
    host = (url.hostname or "").lower()
    if url.scheme != "https":
        raise Exception("El audio debe ser un enlace de YouTube válido")

    video_id = None
    if host == "youtu.be":
        video_id = url.path.strip("/").split("/", 1)[0]
    elif host == "youtube.com" or host.endswith(".youtube.com"):
        if url.path == "/watch":
            video_id = parse_qs(url.query).get("v", [None])[0]
        else:
            path_parts = url.path.strip("/").split("/")
            if len(path_parts) == 2 and path_parts[0] in ("embed", "shorts", "live"):
                video_id = path_parts[1]

    if not video_id or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise Exception("El audio debe ser un enlace de YouTube válido")
    if start is None:
        raise Exception("El inicio del clip debe ser cero o mayor")
    if duracion is None:
        raise Exception("La duración del clip debe ser mayor que cero segundos")
    return audio, start

class RolEnum(Enum):
    ADMIN = "ADMIN"
    CLIENTE = "CLIENTE"
  
Rol = strawberry.enum(RolEnum)

class GeneroEnum(Enum):
    FEMALE = 'FEMALE\n'
    MALE = 'MALE\n'
  
Genero = strawberry.enum(GeneroEnum)


#Usuario
@strawberry.type
class Usuario:
    id: int
    nombre: str
    email: str
    password: strawberry.Private[str]
    rol: Rol # type: ignore

@strawberry.input
class UsuarioInput:
    nombre: str
    email: str
    password: str

@strawberry.input
class CategoriaInput:
    nombre: str

@strawberry.input
class LoginInput:
    email: str
    password: str

@strawberry.type
class AuthPayload:
    access_token: str
    refresh_token: str
    usuario: Usuario
    
@strawberry.type
class RefreshPayload:
    access_token: str
    refresh_token: str

#Categoria

@strawberry_django.type(models.Categoria)
class CategoriaType:
    id: auto
    nombre: auto

#Disco
@strawberry.type()
class DiscoType:
    id: strawberry.ID
    nombre: str
    imagen: str | None
    stock: int
    precio: Decimal
    categoria_id: int
    artista: str
    duracion: int | None
    year: int | None
    audio: str | None
    start: int | None

@strawberry.type()
class DiscoTypeQuery:
    id: strawberry.ID
    nombre: str
    imagen: str | None
    stock: int
    precio: Decimal
    categoria: str
    artista: str
    duracion: int | None
    year: int | None
    audio: str | None
    start: int | None

@strawberry.input
class DiscoInput:
    nombre: str
    imagen: str | None
    stock: int
    precio: Decimal
    categoria_id: int
    artista: str
    duracion: int | None = None
    year: int | None = None
    audio: str | None = None
    start: int | None = None

#Ropa
@strawberry.type()
class RopaType:
    id: strawberry.ID
    nombre: str
    imagen: str | None
    stock: int
    precio: Decimal
    categoria_id: int
    talla: str
    genero: Genero # type: ignore

@strawberry.type()
class RopaTypeQuery:
    id: strawberry.ID
    nombre: str
    imagen: str | None
    stock: int
    precio: Decimal
    categoria: str
    talla: str
    genero: Genero # type: ignore

@strawberry.input
class RopaInput:
    nombre: str
    imagen: str | None
    stock: int
    precio: Decimal
    categoria_id: int
    talla: str
    genero: Genero # type: ignore

@strawberry_django.type(models.Producto)
class ProductoType:
    id: auto
    tipo: auto
    nombre: auto
    imagen: auto
    stock: auto
    precio: auto
    categoria_id: auto
    disco: DiscoType | None
    ropa: RopaType | None

@strawberry_django.type(models.Pedido)
class PedidoType:
    id: auto
    cantidad: auto
    precio_total: auto
    created_at: auto
    producto: ProductoType | None

@strawberry.input
class ItemInput:
    producto_id: strawberry.ID
    cantidad: int


@strawberry.type
class PedidoHistorialType:
    id: strawberry.ID
    producto_id: strawberry.ID
    producto_nombre: str
    imagen: str | None
    cantidad: int
    precio_total: Decimal
    created_at: datetime

@strawberry.input
class PagoInput:
    datos: list[ItemInput]
    token: str
    metodo_pago: str
    correo: str
    emisor: str | None = None
    cuotas: int = 1
    doc_tipo: str | None = None
    doc_numero: str | None = None


@strawberry.type
class PagoPayload:
    pago_id: str
    estado: str
    total: Decimal


@strawberry.type
class AdminResumen:
    ventas_totales: Decimal
    total_pedidos: int
    total_usuarios: int
    total_productos: int
    sin_stock: int


@strawberry.type
class AdminVentaDia:
    dia: str
    total: Decimal


@strawberry.type
class AdminPedido:
    id: strawberry.ID
    usuario_email: str | None
    producto_nombre: str | None
    cantidad: int
    precio_total: Decimal
    created_at: datetime
    pago_id: str | None


@strawberry.type
class AdminProducto:
    id: strawberry.ID
    tipo: str
    nombre: str
    categoria: str | None
    categoria_id: int | None
    stock: int
    precio: Decimal
    imagen: str | None
    audio: str | None
    start: int | None
    duracion: int | None


@strawberry.type
class AdminUsuario:
    id: strawberry.ID
    nombre: str
    email: str
    rol: str


def consultar(sql, params=None):
    with connection.cursor() as conn:
        conn.execute(sql, params or [])
        cols = [c[0] for c in conn.description]
        return [dict(zip(cols, fila)) for fila in conn.fetchall()]


# @strawberry.input
# class ProductoInput:
#     nombre: str
#     precio: Decimal
#     stock: int = 0
#     tipo: str 
#     imagen: str | None = None
#     categoria_id: strawberry.ID

@strawberry.type
class Query:
    productos: list[ProductoType] = strawberry_django.field() 
    categorias: list[CategoriaType] = strawberry_django.field()   
    
    #usuarios: list[Usuario] = strawberry_django.field()             

    @strawberry.field
    def producto(self, id: strawberry.ID) -> ProductoType | None:
        return models.Producto.objects.filter(pk=id).first() # type: ignore

    @strawberry.field
    def discos(self, info: strawberry.Info) -> list[DiscoTypeQuery] | None:
        requerir_usuario(info)
        conn = connection.cursor()
        conn.execute("""
            SELECT p.id, p.nombre, p.stock, c.nombre AS categoria, p.imagen, p.precio,
                   d.artista, d.duracion, d.year, d.audio, d.start
            FROM productos p
            JOIN discos d ON d.producto_id = p.id
            LEFT JOIN categorias c ON c.id = p.categoria_id
            ORDER BY p.nombre 
        """)
        cols = [c[0] for c in conn.description]
        return [DiscoTypeQuery(**r) for r in [dict(zip(cols, row)) for row in conn.fetchall()]]
    
    @strawberry.field
    def ropa(self, info: strawberry.Info) -> list[RopaTypeQuery] | None:
        requerir_usuario(info)
        conn = connection.cursor()
        conn.execute("""
            SELECT p.id, p.nombre, p.stock, c.nombre AS categoria, p.imagen, p.precio,
                   r.genero, r.talla
            FROM productos p
            JOIN ropa r ON r.producto_id = p.id
            LEFT JOIN categorias c ON c.id = p.categoria_id
            ORDER BY p.nombre
        """)
        cols = [c[0] for c in conn.description]
        return [RopaTypeQuery(**r) for r in [dict(zip(cols, row)) for row in conn.fetchall()]]
        
    @strawberry.field
    def mis_pedidos(self, info: strawberry.Info) -> list[PedidoHistorialType]:
        usuario = requerir_usuario(info)
        try:
            usuario_id = int(usuario["usuario_id"])
        except (KeyError, TypeError, ValueError) as error:
            raise Exception("Usuario inválido") from error

        with connection.cursor() as conn:
            conn.execute(
                """
                SELECT pe.id, pe.id_producto AS producto_id,
                       p.nombre AS producto_nombre,
                       p.imagen, pe.cantidad, pe."precioTotal" AS precio_total,
                       pe.created_at
                FROM pedidos pe
                JOIN productos p ON p.id = pe.id_producto
                WHERE pe.id_usuario = %s
                ORDER BY pe.created_at DESC, pe.id DESC
                """,
                [usuario_id],
            )
            columnas = [column[0] for column in conn.description]
            return [
                PedidoHistorialType(**dict(zip(columnas, row)))
                for row in conn.fetchall()
            ]

    @strawberry.field
    def admin_resumen(self, info: strawberry.Info) -> AdminResumen:
        requerir_admin(info)
        fila = consultar("""
            SELECT
                (SELECT COALESCE(SUM("precioTotal"), 0) FROM pedidos) AS ventas_totales,
                (SELECT COUNT(*) FROM pedidos) AS total_pedidos,
                (SELECT COUNT(*) FROM usuarios) AS total_usuarios,
                (SELECT COUNT(*) FROM productos) AS total_productos,
                (SELECT COUNT(*) FROM productos WHERE stock = 0) AS sin_stock
        """)[0]
        return AdminResumen(**fila)

    @strawberry.field
    def admin_ventas_por_dia(self, info: strawberry.Info) -> list[AdminVentaDia]:
        requerir_admin(info)
        filas = consultar("""
            SELECT TO_CHAR(created_at, 'YYYY-MM-DD') AS dia, SUM("precioTotal") AS total
            FROM pedidos
            WHERE created_at >= NOW() - INTERVAL '14 days'
            GROUP BY dia
            ORDER BY dia
        """)
        return [AdminVentaDia(**f) for f in filas]

    @strawberry.field
    def admin_pedidos(self, info: strawberry.Info) -> list[AdminPedido]:
        requerir_admin(info)
        filas = consultar("""
            SELECT pe.id, u.email AS usuario_email, p.nombre AS producto_nombre,
                   pe.cantidad, pe."precioTotal" AS precio_total, pe.created_at, pe.pago_id
            FROM pedidos pe
            LEFT JOIN usuarios u ON u.id = pe.id_usuario
            LEFT JOIN productos p ON p.id = pe.id_producto
            ORDER BY pe.created_at DESC, pe.id DESC
        """)
        return [AdminPedido(**f) for f in filas]

    @strawberry.field
    def admin_productos(self, info: strawberry.Info) -> list[AdminProducto]:
        requerir_admin(info)
        filas = consultar("""
            SELECT p.id, p.tipo, p.nombre, c.nombre AS categoria,
                   p.categoria_id AS categoria_id, p.stock, p.precio, p.imagen,
                   d.audio, d.start, d.duracion
            FROM productos p
            LEFT JOIN categorias c ON c.id = p.categoria_id
            LEFT JOIN discos d ON d.producto_id = p.id AND p.tipo = 'disco'
            ORDER BY p.id
        """)
        return [AdminProducto(**f) for f in filas]

    @strawberry.field
    def admin_usuarios(self, info: strawberry.Info) -> list[AdminUsuario]:
        requerir_admin(info)
        filas = consultar("SELECT id, nombre, email, rol FROM usuarios ORDER BY id")
        return [AdminUsuario(**f) for f in filas]

@strawberry.type
class Mutation:

    @strawberry.mutation
    def crear_categoria(
        self, info: strawberry.Info, input: CategoriaInput
    ) -> CategoriaType:
        requerir_admin(info)
        nombre = input.nombre.strip()
        if not nombre:
            raise Exception("El nombre de la categoría es obligatorio")
        with transaction.atomic():
            with connection.cursor() as conn:
                conn.execute("SELECT pg_advisory_xact_lock(74839201)")
                conn.execute(
                    """
                    SELECT id, nombre FROM categorias WHERE LOWER(BTRIM(nombre)) = LOWER(%s)
                    ORDER BY id
                    LIMIT 1
                    """,
                    [nombre],
                )
                categoria = conn.fetchone()
                if categoria is not None:
                    return CategoriaType(id=categoria[0], nombre=categoria[1])

                conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM categorias")
                categoria_id = conn.fetchone()[0]
                conn.execute(
                    """
                    INSERT INTO categorias (id, nombre)
                    VALUES (%s, %s)
                    RETURNING id, nombre
                    """,
                    [categoria_id, nombre],
                )
                categoria = conn.fetchone()
        return CategoriaType(id=categoria[0], nombre=categoria[1])

    @strawberry.mutation
    def renombrar_categoria(
        self, info: strawberry.Info, id: strawberry.ID, nombre: str
    ) -> bool:
        requerir_admin(info)
        nombre_limpio = nombre.strip()
        if not nombre_limpio:
            raise Exception("El nombre de la categoría es obligatorio")

        with connection.cursor() as conn:
            conn.execute(
                """
                SELECT 1 FROM categorias
                WHERE LOWER(BTRIM(nombre)) = LOWER(%s) AND id <> %s
                LIMIT 1
                """,
                [nombre_limpio, int(id)],
            )
            if conn.fetchone() is not None:
                raise Exception("Ya existe una categoría con ese nombre")
            conn.execute(
                "UPDATE categorias SET nombre = %s WHERE id = %s",
                [nombre_limpio, int(id)],
            )
            if conn.rowcount == 0:
                raise Exception("La categoría no existe")
        return True

    @strawberry.mutation
    def eliminar_categoria(
        self, info: strawberry.Info, id: strawberry.ID
    ) -> bool:
        requerir_admin(info)
        try:
            with transaction.atomic():
                with connection.cursor() as conn:
                    conn.execute("SELECT 1 FROM categorias WHERE id = %s", [int(id)])
                    if conn.fetchone() is None:
                        raise Exception("La categoría no existe")
                    conn.execute(
                        "SELECT 1 FROM productos WHERE categoria_id = %s LIMIT 1",
                        [int(id)],
                    )
                    if conn.fetchone() is not None:
                        raise Exception(
                            "No se puede eliminar: hay productos asignados a esta categoría"
                        )
                    conn.execute("DELETE FROM categorias WHERE id = %s", [int(id)])
        except IntegrityError as error:
            raise Exception(
                "No se puede eliminar la categoría porque está siendo utilizada"
            ) from error
        return True

    @strawberry.mutation
    def crear_disco(
        self, info: strawberry.Info, input: DiscoInput
    ) -> DiscoType:
        requerir_admin(info)
        nombre = input.nombre.strip()
        artista = input.artista.strip()
        if not nombre:
            raise Exception("El nombre del disco es obligatorio")
        if not artista:
            raise Exception("El artista es obligatorio")
        if input.stock < 0:
            raise Exception("El stock no puede ser negativo")
        if input.precio < 0:
            raise Exception("El precio no puede ser negativo")
        audio, start = validar_audio_disco(
            (input.audio or "").strip() or None,
            input.start,
            input.duracion,
        )

        with transaction.atomic():
            with connection.cursor() as conn:
                conn.execute("SELECT pg_advisory_xact_lock(74839202)")
                conn.execute(
                    """
                    SELECT id, tipo, precio, categoria_id, imagen, stock
                    FROM productos
                    WHERE LOWER(BTRIM(nombre)) = LOWER(%s)
                    LIMIT 1
                    """,
                    [nombre],
                )
                existente = conn.fetchone()
                if existente is not None:
                    if existente[1] != "disco":
                        raise Exception("Ya existe otro tipo de producto con ese nombre")
                    conn.execute(
                        """
                        SELECT artista, duracion, year, audio, start
                        FROM discos
                        WHERE producto_id = %s
                        """,
                        [existente[0]],
                    )
                    detalles = conn.fetchone()
                    if detalles is None:
                        raise Exception("El disco existente no tiene sus datos asociados")
                    return DiscoType(
                        id=existente[0],
                        nombre=nombre,
                        imagen=existente[4],
                        stock=existente[5],
                        precio=existente[2],
                        categoria_id=existente[3],
                        artista=detalles[0],
                        duracion=detalles[1],
                        year=detalles[2],
                        audio=detalles[3],
                        start=detalles[4],
                    )

                conn.execute(
                    "SELECT 1 FROM categorias WHERE id = %s",
                    [input.categoria_id],
                )
                if conn.fetchone() is None:
                    raise Exception("La categoría indicada no existe")

                conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM productos")
                disco_id = conn.fetchone()[0]
                conn.execute(
                    """
                    INSERT INTO productos
                        (id, tipo, nombre, precio, categoria_id, stock, imagen)
                    VALUES (%s, 'disco', %s, %s, %s, %s, %s)
                    """,
                    [
                        disco_id,
                        nombre,
                        input.precio,
                        input.categoria_id,
                        input.stock,
                        input.imagen,
                    ],
                )
                conn.execute(
                    """
                    INSERT INTO discos
                        (producto_id, artista, duracion, year, audio, start)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    [disco_id, artista, input.duracion, input.year, audio, start],
                )
                conn.execute(
                    "SELECT nombre FROM categorias WHERE id = %s",
                    [input.categoria_id],
                )
                fila_categoria = conn.fetchone()
                categoria_nombre = fila_categoria[0] if fila_categoria else None

        # La transacción ya se confirmó: avisamos a los suscriptores.
        eventos.publicar_producto_nuevo({
            "id": str(disco_id),
            "tipo": "disco",
            "nombre": nombre,
            "imagen": input.imagen,
            "stock": input.stock,
            "precio": str(input.precio),
            "categoria": categoria_nombre,
            "artista": artista,
            "duracion": input.duracion,
            "year": input.year,
            "audio": audio,
            "start": start,
        })

        return DiscoType(
            id=disco_id,
            nombre=nombre,
            imagen=input.imagen,
            stock=input.stock,
            precio=input.precio,
            categoria_id=input.categoria_id,
            artista=artista,
            duracion=input.duracion,
            year=input.year,
            audio=audio,
            start=start,
        )
    
    @strawberry.mutation
    def crear_ropa(
        self, info: strawberry.Info, input: RopaInput
    ) -> RopaType:
        requerir_admin(info)
        nombre = input.nombre.strip()
        if not nombre:
            raise Exception("El nombre del producto es obligatorio")
        if input.stock < 0:
            raise Exception("El stock no puede ser negativo")
        if input.precio < 0:
            raise Exception("El precio no puede ser negativo")

        with transaction.atomic():
            with connection.cursor() as conn:
                conn.execute("SELECT pg_advisory_xact_lock(74839202)")
                conn.execute(
                    "SELECT 1 FROM categorias WHERE id = %s",
                    [input.categoria_id],
                )
                if conn.fetchone() is None:
                    raise Exception("La categoría indicada no existe")

                conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM productos")
                producto_id = conn.fetchone()[0]
                conn.execute(
                    """
                    INSERT INTO productos
                        (id, tipo, nombre, stock, precio, categoria_id, imagen)
                    VALUES (%s, 'ropa', %s, %s, %s, %s, %s)
                    """,
                    [
                        producto_id,
                        nombre,
                        input.stock,
                        input.precio,
                        input.categoria_id,
                        input.imagen,
                    ],
                )
                conn.execute(
                    """
                    INSERT INTO ropa (producto_id, talla, genero)
                    VALUES (%s, %s, %s)
                    """,
                    [producto_id, input.talla, input.genero.value],
                )
                conn.execute(
                    "SELECT nombre FROM categorias WHERE id = %s",
                    [input.categoria_id],
                )
                fila_categoria = conn.fetchone()
                categoria_nombre = fila_categoria[0] if fila_categoria else None

        # avisamos a los suscriptores.
        eventos.publicar_producto_nuevo({
            "id": str(producto_id),
            "tipo": "ropa",
            "nombre": nombre,
            "imagen": input.imagen,
            "stock": input.stock,
            "precio": str(input.precio),
            "categoria": categoria_nombre,
            "talla": input.talla,
        })

        return RopaType(
            id=producto_id,
            nombre=nombre,
            imagen=input.imagen,
            stock=input.stock,
            precio=input.precio,
            categoria_id=input.categoria_id,
            talla=input.talla,
            genero=input.genero,
        )
    
    @strawberry.mutation
    def pagar_pedido(self, info: strawberry.Info, input: PagoInput) -> PagoPayload:
        usuario = requerir_usuario(info)
        try:
            usuario_id = int(usuario["usuario_id"])
        except (KeyError, TypeError, ValueError) as error:
            raise Exception("Usuario inválido") from error
        if not input.datos:
            raise Exception("El pedido debe incluir al menos un producto")

        cantidades: dict[int, int] = {}
        for item in input.datos:
            try:
                producto_id = int(item.producto_id)
            except (TypeError, ValueError) as error:
                raise Exception("El ID del producto no es válido") from error
            if producto_id <= 0 or item.cantidad <= 0:
                raise Exception("Producto o cantidad no válidos")
            cantidades[producto_id] = cantidades.get(producto_id, 0) + item.cantidad

        with transaction.atomic():
            with connection.cursor() as conn:
                ids = sorted(cantidades)
                marcas = ", ".join(["%s"] * len(ids))
                conn.execute(
                    f"""
                    SELECT id, precio, stock, nombre
                    FROM productos
                    WHERE id IN ({marcas})
                    ORDER BY id
                    FOR UPDATE
                    """,
                    ids,
                )
                productos = {
                    fila[0]: {"precio": fila[1], "stock": fila[2], "nombre": fila[3]}
                    for fila in conn.fetchall()
                }
                faltantes = set(ids) - productos.keys()
                if faltantes:
                    raise Exception("Producto(s) no encontrado(s): " + ", ".join(map(str, sorted(faltantes))))

                total = Decimal("0")
                for producto_id in ids:
                    producto = productos[producto_id]
                    if producto["precio"] is None or producto["stock"] is None:
                        raise Exception("Producto no disponible")
                    if producto["stock"] < cantidades[producto_id]:
                        raise Exception(f"Stock insuficiente para el producto {producto_id}")
                    total += producto["precio"] * cantidades[producto_id]

                pago = crear_pago(
                    total,
                    input.token,
                    input.metodo_pago,
                    input.emisor,
                    input.cuotas,
                    input.correo,
                    f"Pedido Yeezy usuario {usuario_id}",
                    input.doc_tipo,
                    input.doc_numero,
                )
                pago_id = str(pago["id"])

                for producto_id in ids:
                    cantidad = cantidades[producto_id]
                    conn.execute(
                        "UPDATE productos SET stock = stock - %s WHERE id = %s",
                        [cantidad, producto_id],
                    )
                    conn.execute(
                        """
                        INSERT INTO pedidos (id_usuario, id_producto, cantidad, "precioTotal", created_at, pago_id)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        [
                            usuario_id,
                            producto_id,
                            cantidad,
                            productos[producto_id]["precio"] * cantidad,
                            datetime.now(timezone.utc),
                            pago_id,
                        ],
                    )

        order_items = [
            {
                "name": productos[producto_id]["nombre"],
                "quantity": cantidades[producto_id],
                "subtotal": productos[producto_id]["precio"] * cantidades[producto_id],
            }
            for producto_id in sorted(cantidades)
        ]
        try:
            send_order_confirmation(input.correo, pago_id, total, order_items)
        except ExternalApiError as error:
            logger.exception("Could not send order confirmation via EmailJS.")
            sentry_sdk.capture_exception(error)

        return PagoPayload(pago_id=pago_id, estado=pago["status"], total=total)

    @strawberry.mutation
    def actualizar_producto(
        self, info: strawberry.Info, id: strawberry.ID, nombre: str, precio: Decimal,
        stock: int, imagen: str | None, categoria_id: int | None = None,
        audio: str | None = strawberry.UNSET, start: int | None = strawberry.UNSET,
        duracion: int | None = strawberry.UNSET,
    ) -> bool:
        requerir_admin(info)
        if not nombre.strip():
            raise Exception("El nombre es obligatorio")
        if precio < 0 or stock < 0:
            raise Exception("El precio y el stock no pueden ser negativos")
        with transaction.atomic():
            with connection.cursor() as conn:
                conn.execute("SELECT tipo FROM productos WHERE id = %s", [int(id)])
                producto = conn.fetchone()
                if producto is None:
                    raise Exception("El producto no existe")
                if categoria_id is None:
                    conn.execute(
                        """
                        UPDATE productos
                        SET nombre = %s, precio = %s, stock = %s, imagen = %s
                        WHERE id = %s
                        """,
                        [nombre.strip(), precio, stock, imagen, int(id)],
                    )
                else:
                    conn.execute("SELECT 1 FROM categorias WHERE id = %s", [categoria_id])
                    if conn.fetchone() is None:
                        raise Exception("La categoría no existe")
                    conn.execute(
                        """
                        UPDATE productos
                        SET nombre = %s, precio = %s, stock = %s, categoria_id = %s,
                            imagen = %s
                        WHERE id = %s
                        """,
                        [nombre.strip(), precio, stock, categoria_id, imagen, int(id)],
                    )
                if producto[0] == "disco" and any(
                    value is not strawberry.UNSET for value in (audio, start, duracion)
                ):
                    audio_value = (
                        None if audio is strawberry.UNSET else (audio or "").strip() or None
                    )
                    start_value = None if start is strawberry.UNSET else start
                    duration_value = None if duracion is strawberry.UNSET else duracion
                    audio_value, start_value = validar_audio_disco(
                        audio_value,
                        start_value,
                        duration_value,
                    )
                    conn.execute(
                        """
                        UPDATE discos SET audio = %s, start = %s, duracion = %s
                        WHERE producto_id = %s
                        """,
                        [audio_value, start_value, duration_value, int(id)],
                    )
                    if conn.rowcount == 0:
                        raise Exception("Los datos del disco no existen")
        return True

    @strawberry.mutation
    def eliminar_producto(self, info: strawberry.Info, id: strawberry.ID) -> bool:
        requerir_admin(info)
        try:
            with transaction.atomic():
                with connection.cursor() as conn:
                    conn.execute("DELETE FROM ropa WHERE producto_id = %s", [int(id)])
                    conn.execute("DELETE FROM discos WHERE producto_id = %s", [int(id)])
                    conn.execute("DELETE FROM productos WHERE id = %s", [int(id)])
        except IntegrityError as error:
            raise Exception("No se puede eliminar, el producto ya tiene pedidos") from error
        return True

    @strawberry.mutation
    def login(self, input: LoginInput) -> AuthPayload:
        with transaction.atomic():
            conn = connection.cursor()
            conn.execute("""
                SELECT id, email, password, rol, nombre
                FROM usuarios
                WHERE LOWER(email) = LOWER(%s)
                LIMIT 1
            """, [input.email.strip()])
            usuario = conn.fetchone()
            cols = [c[0] for c in conn.description]
            if usuario is None or not pwd_context.verify(input.password, usuario[2]):
                raise Exception("Invalid Credentials")
            access_token = generar_access_token({"usuario_id" : usuario[0], "email": usuario[1],"rol": usuario[3]})
            refresh_token, jti = generar_refresh_token({"usuario_id" : usuario[0], " email": usuario[1], "rol": usuario[3]})
            expires = datetime.now(timezone.utc) + timedelta(minutes=30)
            conn.execute(
                """
                INSERT INTO refresh_tokens (usuario_id, jti, expires_at) VALUES  (%s,%s,%s)
                """
            , [usuario[0], jti, expires])
            return AuthPayload(access_token=access_token, refresh_token=refresh_token, usuario=Usuario(**{**dict(zip(cols, usuario)), "rol": RolEnum(usuario[3])}))
    @strawberry.mutation
    def crear_usuario(self, input:UsuarioInput) -> Optional[Usuario]:
        nombre = input.nombre.strip()
        if not nombre:
            raise Exception("El nombre es obligatorio")
        if len(input.password) < 8:
            raise Exception("La contraseña debe tener al menos 8 caracteres")

        try:
            email_info = validate_email(input.email.strip(), check_deliverability=False)
            normalized_email = email_info.normalized.casefold()
        except EmailNotValidError as e:
            raise Exception(f"Correo invalido: {e}")
        password = pwd_context.hash(input.password)
        
        try:
            with connection.cursor() as conn:
                conn.execute("""
                    INSERT INTO usuarios (nombre, email, password, rol)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, email, password, rol, nombre
                """, [nombre, normalized_email, password, "CLIENTE"])
                usuario = conn.fetchone()
                cols = [c[0] for c in conn.description]
        except IntegrityError as e:
            raise Exception("Este correo ya se encuentra registrado") from e
        if usuario:
            try:
                send_welcome_email(normalized_email, nombre)
            except ExternalApiError as error:
                logger.exception("Could not send account welcome email via EmailJS.")
                sentry_sdk.capture_exception(error)
        return Usuario(**{**dict(zip(cols, usuario)), "rol": RolEnum(usuario[3])}) if usuario else None
    @strawberry.mutation
    def refrescar_token(self, refresh_token:str) -> RefreshPayload:
        payload = decodificar_token(refresh_token)
        if payload is None or payload.get("tipo") != "refresh":
            raise Exception("Refresh Token Invalido")
        jti = payload["jti"]
        usuario_id = payload["usuario_id"]
        with connection.cursor() as conn:
            conn.execute("""
                SELECT * FROM refresh_tokens WHERE jti = %s
            """, [jti])
            refresh = conn.fetchone()
            if refresh is None:
                raise Exception("Refresh Token Invalido")
            if refresh[3]:
                conn.execute("""
                    UPDATE refresh_tokens SET usado = TRUE WHERE usuario_id =  %s
                """, [usuario_id])
                raise Exception("Refresh Token ya utilizado - Session Terminated")
            conn.execute("""
                    UPDATE refresh_tokens SET usado = TRUE WHERE jti =  %s
            """, [jti])
            conn.execute("""
                 SELECT * FROM usuarios WHERE id = %s
            """, [usuario_id])
            usuario = conn.fetchone()
            nuevo_access = generar_access_token({
                "usuario_id" : usuario[0],
                "email": usuario[1],
                "rol": usuario[3],
            })
            nuevo_refresh, nuevo_jti = generar_refresh_token({
                "usuario_id" : usuario[0],
                "email": usuario[1],
                "rol": usuario[3],
             })
            expires = datetime.now(timezone.utc) + timedelta(days=7)
            conn.execute(
            """
            INSERT INTO refresh_tokens (usuario_id, jti, expires_at) VALUES  (%s,%s,%s)             
            """ , [usuario_id, nuevo_jti, expires])
        return RefreshPayload(access_token=nuevo_access, refresh_token=nuevo_refresh)

    @strawberry.mutation
    def logout(self, refresh_token: str) -> bool:
        payload = decodificar_token(refresh_token)
        if payload is None or payload.get("tipo") != "refresh":
            raise Exception("Refresh Token Inválido")
        
        jti = payload["jti"]
        with connection.cursor() as conn:
            conn.execute("""
            SELECT * FROM refresh_tokens WHERE jti = %s
            """,  [jti])
            refresh = conn.fetchone()
            if refresh is None:
                raise Exception("Refresh Token Inválido")
            conn.execute("UPDATE refresh_tokens SET usado = TRUE WHERE jti = %s", [jti])
        return True
    
    # @strawberry.mutation()
    # def crear_producto(self, input: ProductoInput) -> ProductoType:
    #     categoria = models.Categoria.objects.get(pk=input.categoria_id)
    #     return models.Producto.objects.create(
    #         categoria_id=categoria,
    #         nombre=input.nombre,
    #         precio=input.precio,
    #         tipo=input.tipo,
    #         stock=input.stock,
    #         imagen=input.imagen,
    #     ) # type: ignore

    # @strawberry.mutation()
    # def crear_pedido(self, items: list[ItemInput]) -> list[PedidoType]:
    #     if not items or any(i.cantidad < 1 for i in items):
    #         raise ValueError("Pedido inválido")
    #     with transaction.atomic():                      
    #         for it in sorted(items, key=lambda i: int(i.producto_id)):   
    #             p = models.Producto.objects.select_for_update().filter(pk=it.producto_id).first()
    #             if not p or p.precio is None or (p.stock or 0) < it.cantidad:
    #                 raise ValueError("Producto no disponible o sin stock")
    #             p.stock -= it.cantidad
    #             p.save(update_fields=["stock"])
    #             creado = (models.Pedido.objects.create(      
    #                 usuario=user, producto=p, cantidad=it.cantidad, precio_total=p.precio * it.cantidad))
    #     return creado # type: ignore




@strawberry.type
class ProductoNuevoType:
    id: strawberry.ID
    tipo: str
    nombre: str
    imagen: str | None
    stock: int
    precio: Decimal
    categoria: str | None
    artista: str | None = None
    duracion: int | None = None
    audio: str | None = None
    start: int | None = None
    year: int | None = None
    talla: str | None = None


def _producto_nuevo_desde_evento(datos: dict) -> ProductoNuevoType:
    return ProductoNuevoType(
        id=strawberry.ID(str(datos["id"])),
        tipo=datos["tipo"],
        nombre=datos["nombre"],
        imagen=datos.get("imagen"),
        stock=int(datos["stock"]),
        precio=Decimal(str(datos["precio"])),
        categoria=datos.get("categoria"),
        artista=datos.get("artista"),
        duracion=datos.get("duracion"),
        audio=datos.get("audio"),
        start=datos.get("start"),
        year=datos.get("year"),
        talla=datos.get("talla"),
    )


@strawberry.type
class Subscription:
    @strawberry.subscription
    async def producto_nuevo(
        self, info: strawberry.Info
    ) -> AsyncGenerator[ProductoNuevoType, None]:
        """Emite un evento cada vez que el admin crea un disco o una prenda."""
        usuario, token_expirado = usuario_desde_connection_params(
            info.context.get("connection_params")
        )
        if usuario is None:
            raise Exception("TOKEN_EXPIRADO" if token_expirado else "No autenticado")

        ws = info.context["ws"]
        async with ws.listen_to_channel(
            eventos.TIPO_EVENTO_PRODUCTO, groups=[eventos.GRUPO_PRODUCTOS]
        ) as mensajes:
            async for mensaje in mensajes:
                yield _producto_nuevo_desde_evento(mensaje["producto"])


schema = strawberry.Schema(
    query=Query,
    mutation=Mutation,
    subscription=Subscription,
    extensions=[DjangoOptimizerExtension],
)