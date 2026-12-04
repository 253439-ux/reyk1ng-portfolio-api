import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from fastapi import FastAPI, Header, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

TAGS_METADATA = [
    {"name": "Proyectos", "description": "CRUD y visibilidad de proyectos del portafolio."},
    {"name": "Medallas", "description": "Gestión de certificados, insignias e imágenes."},
    {"name": "Artículos", "description": "Editor de artículos técnicos por bloques."},
    {"name": "Dashboard", "description": "Métricas en vivo y actividad reciente desde SQLite."},
    {"name": "Publicación", "description": "Exportación atómica de contenido visible a content.json."},
]

app = FastAPI(
    title="API del CMS — Portafolio Rey.k1ng",
    description=(
        "API REST en FastAPI + SQLite (`cms.db`) para administrar proyectos, medallas/certificados "
        "y artículos del portafolio personal de Rey Emiliano Romero Suárez, con publicación a `content.json`."
    ),
    version="1.0.0",
    openapi_tags=TAGS_METADATA,
)

# CORS: permite que el panel (Live Server o Vite) llame a esta API (puerto 8000).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Token de administrador (en producción usar variable de entorno CMS_ADMIN_TOKEN)
TOKEN_ADMIN = os.getenv("CMS_ADMIN_TOKEN", "admin123")

# Directorio raíz donde viven proyectos.py, cms.db y la landing (index.html + content.json)
BASE_DIR = Path(__file__).resolve().parent

DB = str(BASE_DIR / "cms.db")

# Archivo que lee la landing (siempre junto a index.html, sin depender del directorio desde donde se ejecute uvicorn)
RUTA_CONTENIDO = str(BASE_DIR / "content.json")

# Expone img/ en solo lectura para que el panel React pueda previsualizar rutas relativas (ej. img/certs/...)
CARPETA_IMG = BASE_DIR / "img"
if CARPETA_IMG.is_dir():
    app.mount("/img", StaticFiles(directory=str(CARPETA_IMG)), name="img")


# ---------- Base de datos ----------

def conectar():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def leer(sql, params=()):
    con = conectar()
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def escribir(sql, params=()):
    con = conectar()
    try:
        cursor = con.execute(sql, params)
        con.commit()
        return cursor.lastrowid
    finally:
        con.close()


def crear_tablas():
    escribir("""
        CREATE TABLE IF NOT EXISTS projects (
            project_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL UNIQUE,
            description   TEXT NOT NULL,
            tags          TEXT NOT NULL,
            stage         TEXT NOT NULL CHECK (stage IN ('EN_PROCESO','TERMINADO')),
            display_order INTEGER NOT NULL,
            demo_url      TEXT,
            repo_url      TEXT,
            status        TEXT NOT NULL DEFAULT 'BORRADOR'
                          CHECK (status IN ('BORRADOR','VISIBLE','OCULTO')),
            created_at    TEXT NOT NULL,
            updated_at    TEXT NOT NULL
        )
    """)

    escribir("""
        CREATE TABLE IF NOT EXISTS medals (
            medal_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            title          TEXT NOT NULL UNIQUE,
            issuer         TEXT NOT NULL,
            image_url      TEXT NOT NULL,
            credential_url TEXT,
            issued_label   TEXT,
            featured       INTEGER NOT NULL DEFAULT 1 CHECK (featured IN (0, 1)),
            display_order  INTEGER NOT NULL,
            status         TEXT NOT NULL DEFAULT 'BORRADOR'
                           CHECK (status IN ('BORRADOR','VISIBLE','OCULTO')),
            created_at     TEXT NOT NULL,
            updated_at     TEXT NOT NULL
        )
    """)

    escribir("""
        CREATE TABLE IF NOT EXISTS articles (
            article_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            slug           TEXT NOT NULL UNIQUE,
            title          TEXT NOT NULL,
            excerpt        TEXT NOT NULL DEFAULT '',
            category       TEXT NOT NULL DEFAULT 'Desarrollo',
            tags           TEXT NOT NULL DEFAULT '[]',
            author         TEXT NOT NULL DEFAULT 'Rey Emiliano Romero Suárez',
            published_date TEXT NOT NULL,
            cover_image    TEXT,
            status         TEXT NOT NULL DEFAULT 'BORRADOR'
                           CHECK (status IN ('BORRADOR','VISIBLE','OCULTO')),
            read_time      INTEGER NOT NULL DEFAULT 1,
            document_json  TEXT NOT NULL,
            created_at     TEXT NOT NULL,
            updated_at     TEXT NOT NULL
        )
    """)


crear_tablas()


def fila_proyecto_a_dict(fila):
    proyecto = dict(fila)
    proyecto["tags"] = json.loads(proyecto["tags"])
    return proyecto


def fila_medalla_a_dict(fila):
    medalla = dict(fila)
    medalla["featured"] = bool(medalla["featured"])
    return medalla


def fila_articulo_a_dict(fila):
    articulo = dict(fila)
    articulo["tags"] = json.loads(articulo["tags"] or "[]")
    articulo["document"] = json.loads(articulo["document_json"])
    articulo.pop("document_json", None)
    return articulo


def validar_imagen_opcional(valor: Optional[str], permitir_vacio: bool = False) -> Optional[str]:
    if valor is None:
        if permitir_vacio:
            return None
        raise ValueError("la imagen es obligatoria")

    limpio = valor.strip()
    if not limpio:
        if permitir_vacio:
            return None
        raise ValueError("la imagen es obligatoria")

    if limpio.startswith("data:image/"):
        if ";base64," not in limpio:
            raise ValueError("la imagen en formato data URL debe estar codificada en Base64")
        if len(limpio) > 3_000_000:
            raise ValueError("la imagen supera el tamaño máximo permitido (~2 MB)")
        return limpio

    if limpio.startswith("https://"):
        if len(limpio) > 500:
            raise ValueError("la URL de imagen es demasiado larga")
        return limpio

    # Rutas relativas locales (ej. img/certs/aws-cloud-foundations.png)
    if ".." in limpio or ":" in limpio or limpio.startswith(("/", "\\")):
        raise ValueError("usa una ruta relativa válida (ej. img/...), una URL https:// o una imagen cargada")
    if len(limpio) > 300:
        raise ValueError("la ruta de imagen es demasiado larga")
    return limpio


def normalizar_slug(valor: str) -> str:
    limpio = valor.strip().lower()
    reemplazos = {
        "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u", "ñ": "n",
    }
    for origen, destino in reemplazos.items():
        limpio = limpio.replace(origen, destino)
    limpio = re.sub(r"[^a-z0-9]+", "-", limpio).strip("-")
    return limpio[:110] or "articulo"


# ---------- Modelos Proyectos ----------

class ProyectoIn(BaseModel):
    name: str = Field(min_length=3, max_length=60)
    description: str = Field(min_length=10, max_length=200)
    tags: List[str] = Field(min_length=1, max_length=5)
    stage: Literal["EN_PROCESO", "TERMINADO"]
    display_order: int = Field(gt=0)
    demo_url: Optional[str] = None
    repo_url: Optional[str] = None

    @field_validator("demo_url", "repo_url")
    @classmethod
    def validar_https(cls, valor):
        if valor is not None:
            valor = valor.strip()
            if not valor:
                return None
            if not valor.startswith("https://"):
                raise ValueError("el enlace debe empezar con https://")
        return valor


class ProyectoOut(BaseModel):
    project_id: int
    name: str
    description: str
    tags: List[str]
    stage: str
    display_order: int
    demo_url: Optional[str] = None
    repo_url: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime


class EstadoIn(BaseModel):
    status: Literal["BORRADOR", "VISIBLE", "OCULTO"]


# ---------- Modelos Medallas ----------

class MedallaIn(BaseModel):
    title: str = Field(min_length=2, max_length=90)
    issuer: str = Field(min_length=2, max_length=90)
    image_url: str = Field(min_length=3, max_length=3_000_000)
    credential_url: Optional[str] = None
    issued_label: Optional[str] = Field(default=None, max_length=40)
    featured: bool = True
    display_order: int = Field(gt=0)

    @field_validator("image_url")
    @classmethod
    def validar_imagen_medalla(cls, valor: str):
        resultado = validar_imagen_opcional(valor, permitir_vacio=False)
        assert resultado is not None
        return resultado

    @field_validator("credential_url")
    @classmethod
    def validar_credencial_https(cls, valor):
        if valor is not None:
            valor = valor.strip()
            if not valor:
                return None
            if not valor.startswith("https://"):
                raise ValueError("el enlace de credencial debe empezar con https://")
        return valor


class MedallaOut(BaseModel):
    medal_id: int
    title: str
    issuer: str
    image_url: str
    credential_url: Optional[str] = None
    issued_label: Optional[str] = None
    featured: bool
    display_order: int
    status: str
    created_at: datetime
    updated_at: datetime


# ---------- Modelos Artículos ----------

class ArticuloIn(BaseModel):
    slug: Optional[str] = Field(default=None, max_length=120)
    title: str = Field(min_length=3, max_length=160)
    excerpt: str = Field(default="", max_length=400)
    category: str = Field(default="Desarrollo", min_length=2, max_length=60)
    tags: List[str] = Field(default_factory=list, max_length=10)
    author: str = Field(default="Rey Emiliano Romero Suárez", min_length=2, max_length=80)
    published_date: str = Field(min_length=4, max_length=30)
    cover_image: Optional[str] = Field(default=None, max_length=3_000_000)
    read_time: int = Field(default=1, ge=1, le=120)
    status: Optional[Literal["BORRADOR", "VISIBLE", "OCULTO"]] = None
    document: Dict[str, Any]

    @field_validator("cover_image")
    @classmethod
    def validar_portada(cls, valor: Optional[str]):
        return validar_imagen_opcional(valor, permitir_vacio=True)

    @field_validator("tags")
    @classmethod
    def limpiar_tags(cls, valores: List[str]):
        limpias = []
        for etiqueta in valores:
            texto = etiqueta.strip()
            if texto and texto not in limpias:
                limpias.append(texto[:30])
        return limpias[:10]

    @field_validator("document")
    @classmethod
    def validar_documento(cls, valor: Dict[str, Any]):
        bloques = valor.get("blocks")
        if not isinstance(bloques, list) or len(bloques) == 0:
            raise ValueError("el artículo debe contener al menos un bloque")
        return valor


class ArticuloOut(BaseModel):
    article_id: int
    slug: str
    title: str
    excerpt: str
    category: str
    tags: List[str]
    author: str
    published_date: str
    cover_image: Optional[str] = None
    status: str
    read_time: int
    document: Dict[str, Any]
    created_at: datetime
    updated_at: datetime


# ---------- Funciones de apoyo ----------

def validar_token(x_token: Optional[str]):
    if x_token != TOKEN_ADMIN:
        raise HTTPException(status_code=401, detail="Token de administrador inválido o ausente")


def nombre_proyecto_repetido(nombre: str, ignorar_id: int = -1) -> bool:
    filas = leer(
        "SELECT 1 FROM projects WHERE lower(name) = lower(?) AND project_id != ?",
        (nombre, ignorar_id),
    )
    return len(filas) > 0


def buscar_proyecto_o_404(project_id: int):
    filas = leer("SELECT * FROM projects WHERE project_id = ?", (project_id,))
    if not filas:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    return fila_proyecto_a_dict(filas[0])


def titulo_medalla_repetido(titulo: str, ignorar_id: int = -1) -> bool:
    filas = leer(
        "SELECT 1 FROM medals WHERE lower(title) = lower(?) AND medal_id != ?",
        (titulo, ignorar_id),
    )
    return len(filas) > 0


def buscar_medalla_o_404(medal_id: int):
    filas = leer("SELECT * FROM medals WHERE medal_id = ?", (medal_id,))
    if not filas:
        raise HTTPException(status_code=404, detail="Medalla no encontrada")
    return fila_medalla_a_dict(filas[0])


def slug_articulo_repetido(slug: str, ignorar_id: int = -1) -> bool:
    filas = leer(
        "SELECT 1 FROM articles WHERE lower(slug) = lower(?) AND article_id != ?",
        (slug, ignorar_id),
    )
    return len(filas) > 0


def buscar_articulo_o_404(article_id: int):
    filas = leer("SELECT * FROM articles WHERE article_id = ?", (article_id,))
    if not filas:
        raise HTTPException(status_code=404, detail="Artículo no encontrado")
    return fila_articulo_a_dict(filas[0])


def sanitizar_bloques_para_landing(bloques: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    salida = []
    for bloque in bloques:
        if not isinstance(bloque, dict):
            continue
        tipo = bloque.get("type")
        if tipo in ("paragraph", "h2", "h3"):
            salida.append({"type": tipo, "text": str(bloque.get("text") or "")})
        elif tipo == "list":
            salida.append({
                "type": "list",
                "ordered": bool(bloque.get("ordered")),
                "text": str(bloque.get("text") or ""),
            })
        elif tipo == "code":
            salida.append({
                "type": "code",
                "language": str(bloque.get("language") or "plaintext"),
                "filename": str(bloque.get("filename") or ""),
                "caption": str(bloque.get("caption") or ""),
                "code": str(bloque.get("code") or ""),
            })
        elif tipo == "callout":
            salida.append({
                "type": "callout",
                "variant": str(bloque.get("variant") or "info"),
                "title": str(bloque.get("title") or ""),
                "text": str(bloque.get("text") or ""),
            })
        elif tipo == "quote":
            salida.append({
                "type": "quote",
                "text": str(bloque.get("text") or ""),
                "cite": str(bloque.get("cite") or ""),
            })
        elif tipo == "image":
            imagenes = []
            for img in bloque.get("images") or []:
                if not isinstance(img, dict):
                    continue
                url = str(img.get("url") or "").strip()
                if not url:
                    continue
                if url.startswith("data:image/") or url.startswith("https://") or (
                    ".." not in url and ":" not in url and not url.startswith(("/", "\\"))
                ):
                    imagenes.append({
                        "url": url,
                        "alt": str(img.get("alt") or ""),
                        "caption": str(img.get("caption") or ""),
                    })
            if imagenes:
                salida.append({"type": "image", "images": imagenes})
        elif tipo == "divider":
            salida.append({"type": "divider"})
    return salida


# ---------- Endpoints Proyectos ----------

@app.post("/api/v1/projects", status_code=201, response_model=ProyectoOut, tags=["Proyectos"], summary="Crear proyecto")
def crear_proyecto(datos: ProyectoIn, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)

    if nombre_proyecto_repetido(datos.name):
        raise HTTPException(status_code=409, detail="Ya existe un proyecto con ese nombre")

    ahora = datetime.now(timezone.utc).isoformat()
    nuevo_id = escribir(
        """INSERT INTO projects
           (name, description, tags, stage, display_order, demo_url, repo_url, status, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, 'BORRADOR', ?, ?)""",
        (
            datos.name,
            datos.description,
            json.dumps(datos.tags),
            datos.stage,
            datos.display_order,
            datos.demo_url,
            datos.repo_url,
            ahora,
            ahora,
        ),
    )
    return buscar_proyecto_o_404(nuevo_id)


@app.get("/api/v1/projects", response_model=List[ProyectoOut], tags=["Proyectos"], summary="Listar proyectos")
def listar_proyectos(
    status: Optional[str] = None,
    stage: Optional[str] = None,
    x_token: Optional[str] = Header(default=None),
):
    validar_token(x_token)

    sql = "SELECT * FROM projects WHERE 1=1"
    parametros = []
    if status:
        sql += " AND status = ?"
        parametros.append(status.upper())
    if stage:
        sql += " AND stage = ?"
        parametros.append(stage.upper())
    sql += " ORDER BY display_order"

    return [fila_proyecto_a_dict(f) for f in leer(sql, tuple(parametros))]


@app.get("/api/v1/projects/{project_id}", response_model=ProyectoOut, tags=["Proyectos"], summary="Obtener proyecto por ID")
def obtener_proyecto(project_id: int, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)
    return buscar_proyecto_o_404(project_id)


@app.put("/api/v1/projects/{project_id}", response_model=ProyectoOut, tags=["Proyectos"], summary="Actualizar proyecto")
def editar_proyecto(project_id: int, datos: ProyectoIn, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)
    buscar_proyecto_o_404(project_id)

    if nombre_proyecto_repetido(datos.name, ignorar_id=project_id):
        raise HTTPException(status_code=409, detail="Ya existe un proyecto con ese nombre")

    ahora = datetime.now(timezone.utc).isoformat()
    escribir(
        """UPDATE projects
           SET name = ?, description = ?, tags = ?, stage = ?, display_order = ?,
               demo_url = ?, repo_url = ?, updated_at = ?
           WHERE project_id = ?""",
        (
            datos.name,
            datos.description,
            json.dumps(datos.tags),
            datos.stage,
            datos.display_order,
            datos.demo_url,
            datos.repo_url,
            ahora,
            project_id,
        ),
    )
    return buscar_proyecto_o_404(project_id)


@app.patch("/api/v1/projects/{project_id}/status", response_model=ProyectoOut, tags=["Proyectos"], summary="Cambiar estado de visibilidad del proyecto")
def cambiar_estado_proyecto(project_id: int, datos: EstadoIn, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)
    buscar_proyecto_o_404(project_id)
    ahora = datetime.now(timezone.utc).isoformat()
    escribir(
        "UPDATE projects SET status = ?, updated_at = ? WHERE project_id = ?",
        (datos.status, ahora, project_id),
    )
    return buscar_proyecto_o_404(project_id)


@app.delete("/api/v1/projects/{project_id}", status_code=204, tags=["Proyectos"], summary="Eliminar proyecto")
def eliminar_proyecto(project_id: int, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)
    buscar_proyecto_o_404(project_id)
    escribir("DELETE FROM projects WHERE project_id = ?", (project_id,))
    return Response(status_code=204)


# ---------- Endpoints Medallas ----------

@app.post("/api/v1/medals", status_code=201, response_model=MedallaOut, tags=["Medallas"], summary="Crear medalla o certificado")
def crear_medalla(datos: MedallaIn, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)

    if titulo_medalla_repetido(datos.title):
        raise HTTPException(status_code=409, detail="Ya existe una medalla con ese título")

    ahora = datetime.now(timezone.utc).isoformat()
    nuevo_id = escribir(
        """INSERT INTO medals
           (title, issuer, image_url, credential_url, issued_label, featured, display_order, status, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, 'BORRADOR', ?, ?)""",
        (
            datos.title,
            datos.issuer,
            datos.image_url,
            datos.credential_url,
            datos.issued_label,
            1 if datos.featured else 0,
            datos.display_order,
            ahora,
            ahora,
        ),
    )
    return buscar_medalla_o_404(nuevo_id)


@app.get("/api/v1/medals", response_model=List[MedallaOut], tags=["Medallas"], summary="Listar medallas")
def listar_medallas(
    status: Optional[str] = None,
    x_token: Optional[str] = Header(default=None),
):
    validar_token(x_token)

    sql = "SELECT * FROM medals WHERE 1=1"
    parametros = []
    if status:
        sql += " AND status = ?"
        parametros.append(status.upper())
    sql += " ORDER BY display_order"

    return [fila_medalla_a_dict(f) for f in leer(sql, tuple(parametros))]


@app.put("/api/v1/medals/{medal_id}", response_model=MedallaOut, tags=["Medallas"], summary="Actualizar medalla")
def editar_medalla(medal_id: int, datos: MedallaIn, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)
    buscar_medalla_o_404(medal_id)

    if titulo_medalla_repetido(datos.title, ignorar_id=medal_id):
        raise HTTPException(status_code=409, detail="Ya existe una medalla con ese título")

    ahora = datetime.now(timezone.utc).isoformat()
    escribir(
        """UPDATE medals
           SET title = ?, issuer = ?, image_url = ?, credential_url = ?, issued_label = ?,
               featured = ?, display_order = ?, updated_at = ?
           WHERE medal_id = ?""",
        (
            datos.title,
            datos.issuer,
            datos.image_url,
            datos.credential_url,
            datos.issued_label,
            1 if datos.featured else 0,
            datos.display_order,
            ahora,
            medal_id,
        ),
    )
    return buscar_medalla_o_404(medal_id)


@app.patch("/api/v1/medals/{medal_id}/status", response_model=MedallaOut, tags=["Medallas"], summary="Cambiar estado de visibilidad de la medalla")
def cambiar_estado_medalla(medal_id: int, datos: EstadoIn, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)
    buscar_medalla_o_404(medal_id)
    ahora = datetime.now(timezone.utc).isoformat()
    escribir(
        "UPDATE medals SET status = ?, updated_at = ? WHERE medal_id = ?",
        (datos.status, ahora, medal_id),
    )
    return buscar_medalla_o_404(medal_id)


@app.delete("/api/v1/medals/{medal_id}", status_code=204, tags=["Medallas"], summary="Eliminar medalla")
def eliminar_medalla(medal_id: int, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)
    buscar_medalla_o_404(medal_id)
    escribir("DELETE FROM medals WHERE medal_id = ?", (medal_id,))
    return Response(status_code=204)


# ---------- Endpoints Artículos ----------

@app.post("/api/v1/articles", status_code=201, response_model=ArticuloOut, tags=["Artículos"], summary="Crear artículo")
def crear_articulo(datos: ArticuloIn, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)

    slug = normalizar_slug(datos.slug or datos.title)
    if slug_articulo_repetido(slug):
        raise HTTPException(status_code=409, detail="Ya existe un artículo con ese slug")

    estado = datos.status or "BORRADOR"
    doc_con_slug = {**datos.document, "slug": slug}
    ahora = datetime.now(timezone.utc).isoformat()

    nuevo_id = escribir(
        """INSERT INTO articles
           (slug, title, excerpt, category, tags, author, published_date, cover_image,
            status, read_time, document_json, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            slug,
            datos.title.strip(),
            datos.excerpt.strip(),
            datos.category.strip(),
            json.dumps(datos.tags, ensure_ascii=False),
            datos.author.strip(),
            datos.published_date.strip(),
            datos.cover_image,
            estado,
            datos.read_time,
            json.dumps(doc_con_slug, ensure_ascii=False),
            ahora,
            ahora,
        ),
    )
    return buscar_articulo_o_404(nuevo_id)


@app.get("/api/v1/articles", response_model=List[ArticuloOut], tags=["Artículos"], summary="Listar artículos")
def listar_articulos(
    status: Optional[str] = None,
    x_token: Optional[str] = Header(default=None),
):
    validar_token(x_token)

    sql = "SELECT * FROM articles WHERE 1=1"
    parametros = []
    if status:
        sql += " AND status = ?"
        parametros.append(status.upper())
    sql += " ORDER BY updated_at DESC, article_id DESC"

    return [fila_articulo_a_dict(f) for f in leer(sql, tuple(parametros))]


@app.get("/api/v1/articles/{article_id}", response_model=ArticuloOut, tags=["Artículos"], summary="Obtener artículo por ID")
def obtener_articulo(article_id: int, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)
    return buscar_articulo_o_404(article_id)


@app.put("/api/v1/articles/{article_id}", response_model=ArticuloOut, tags=["Artículos"], summary="Actualizar artículo")
def editar_articulo(article_id: int, datos: ArticuloIn, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)
    actual = buscar_articulo_o_404(article_id)

    slug = normalizar_slug(datos.slug or datos.title)
    if slug_articulo_repetido(slug, ignorar_id=article_id):
        raise HTTPException(status_code=409, detail="Ya existe otro artículo con ese slug")

    estado = datos.status or actual["status"]
    doc_con_slug = {**datos.document, "slug": slug}
    ahora = datetime.now(timezone.utc).isoformat()

    escribir(
        """UPDATE articles
           SET slug = ?, title = ?, excerpt = ?, category = ?, tags = ?, author = ?,
               published_date = ?, cover_image = ?, status = ?, read_time = ?,
               document_json = ?, updated_at = ?
           WHERE article_id = ?""",
        (
            slug,
            datos.title.strip(),
            datos.excerpt.strip(),
            datos.category.strip(),
            json.dumps(datos.tags, ensure_ascii=False),
            datos.author.strip(),
            datos.published_date.strip(),
            datos.cover_image,
            estado,
            datos.read_time,
            json.dumps(doc_con_slug, ensure_ascii=False),
            ahora,
            article_id,
        ),
    )
    return buscar_articulo_o_404(article_id)


@app.patch("/api/v1/articles/{article_id}/status", response_model=ArticuloOut, tags=["Artículos"], summary="Cambiar estado de visibilidad del artículo")
def cambiar_estado_articulo(article_id: int, datos: EstadoIn, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)
    actual = buscar_articulo_o_404(article_id)
    doc = dict(actual["document"])
    doc["status"] = "published" if datos.status == "VISIBLE" else ("review" if datos.status == "OCULTO" else "draft")
    ahora = datetime.now(timezone.utc).isoformat()
    escribir(
        "UPDATE articles SET status = ?, document_json = ?, updated_at = ? WHERE article_id = ?",
        (datos.status, json.dumps(doc, ensure_ascii=False), ahora, article_id),
    )
    return buscar_articulo_o_404(article_id)


@app.delete("/api/v1/articles/{article_id}", status_code=204, tags=["Artículos"], summary="Eliminar artículo")
def eliminar_articulo(article_id: int, x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)
    buscar_articulo_o_404(article_id)
    escribir("DELETE FROM articles WHERE article_id = ?", (article_id,))
    return Response(status_code=204)


# ---------- Resumen para Dashboard ----------

@app.get("/api/v1/summary", tags=["Dashboard"], summary="Resumen global, etiquetas y actividad reciente")
def obtener_resumen(x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)

    proyectos = [fila_proyecto_a_dict(f) for f in leer("SELECT * FROM projects ORDER BY display_order")]
    medallas = [fila_medalla_a_dict(f) for f in leer("SELECT * FROM medals ORDER BY display_order")]
    articulos_filas = leer(
        "SELECT article_id, slug, title, category, tags, status, read_time, updated_at FROM articles ORDER BY updated_at DESC"
    )
    articulos = []
    for f in articulos_filas:
        item = dict(f)
        item["tags"] = json.loads(item.get("tags") or "[]")
        articulos.append(item)

    ultima_pub = {
        "exists": False,
        "generated_at": None,
        "published_projects": 0,
        "published_medals": 0,
        "published_articles": 0,
    }
    if os.path.isfile(RUTA_CONTENIDO):
        try:
            with open(RUTA_CONTENIDO, "r", encoding="utf-8") as archivo:
                contenido = json.load(archivo)
            ultima_pub = {
                "exists": True,
                "generated_at": contenido.get("generated_at"),
                "published_projects": len(contenido.get("projects") or []),
                "published_medals": len(contenido.get("medals") or []),
                "published_articles": len(contenido.get("articles") or []),
            }
        except Exception:
            pass

    conteo_tags: Dict[str, int] = {}
    actividad = []
    for p in proyectos:
        for t in p["tags"]:
            etiqueta = str(t).strip()
            if etiqueta:
                conteo_tags[etiqueta] = conteo_tags.get(etiqueta, 0) + 1
        actividad.append({
            "kind": "project",
            "id": p["project_id"],
            "title": p["name"],
            "subtitle": "Terminado" if p["stage"] == "TERMINADO" else "En proceso",
            "status": p["status"],
            "tags": p["tags"],
            "updated_at": p["updated_at"],
        })
    for m in medallas:
        actividad.append({
            "kind": "medal",
            "id": m["medal_id"],
            "title": m["title"],
            "subtitle": m["issuer"] + (" · Destacada" if m["featured"] else " · Ver más"),
            "status": m["status"],
            "tags": [m["issuer"]],
            "updated_at": m["updated_at"],
        })
    for a in articulos:
        for t in a["tags"]:
            etiqueta = str(t).strip()
            if etiqueta:
                conteo_tags[etiqueta] = conteo_tags.get(etiqueta, 0) + 1
        actividad.append({
            "kind": "article",
            "id": a["article_id"],
            "title": a["title"],
            "subtitle": f"{a['category']} · {a['read_time']} min",
            "status": a["status"],
            "tags": a["tags"],
            "updated_at": a["updated_at"],
        })

    actividad.sort(key=lambda item: item["updated_at"] or "", reverse=True)
    top_tags = [
        {"name": nombre, "count": total}
        for nombre, total in sorted(conteo_tags.items(), key=lambda par: (-par[1], par[0].lower()))[:8]
    ]

    return {
        "projects": {
            "total": len(proyectos),
            "visible": sum(1 for p in proyectos if p["status"] == "VISIBLE"),
            "draft": sum(1 for p in proyectos if p["status"] == "BORRADOR"),
            "hidden": sum(1 for p in proyectos if p["status"] == "OCULTO"),
            "finished": sum(1 for p in proyectos if p["stage"] == "TERMINADO"),
            "in_progress": sum(1 for p in proyectos if p["stage"] == "EN_PROCESO"),
        },
        "medals": {
            "total": len(medallas),
            "visible": sum(1 for m in medallas if m["status"] == "VISIBLE"),
            "draft": sum(1 for m in medallas if m["status"] == "BORRADOR"),
            "hidden": sum(1 for m in medallas if m["status"] == "OCULTO"),
            "featured": sum(1 for m in medallas if m["featured"]),
        },
        "articles": {
            "total": len(articulos),
            "visible": sum(1 for a in articulos if a["status"] == "VISIBLE"),
            "draft": sum(1 for a in articulos if a["status"] == "BORRADOR"),
            "hidden": sum(1 for a in articulos if a["status"] == "OCULTO"),
        },
        "tag_stats": top_tags,
        "last_publish": ultima_pub,
        "recent_activity": actividad[:30],
    }


# ---------- Publicación a la landing ----------

@app.post("/api/v1/publish", tags=["Publicación"], summary="Exportar contenido visible a content.json")
def publicar(x_token: Optional[str] = Header(default=None)):
    validar_token(x_token)

    filas_proyectos = leer("SELECT * FROM projects WHERE status = 'VISIBLE' ORDER BY display_order")
    visibles_proyectos = []
    for fila in filas_proyectos:
        p = fila_proyecto_a_dict(fila)
        visibles_proyectos.append({
            "name": p["name"],
            "description": p["description"],
            "tags": p["tags"],
            "stage": p["stage"],
            "demo_url": p["demo_url"],
            "repo_url": p["repo_url"],
        })

    filas_medallas = leer("SELECT * FROM medals WHERE status = 'VISIBLE' ORDER BY display_order")
    visibles_medallas = []
    for fila in filas_medallas:
        m = fila_medalla_a_dict(fila)
        visibles_medallas.append({
            "title": m["title"],
            "issuer": m["issuer"],
            "image_url": m["image_url"],
            "credential_url": m["credential_url"],
            "issued_label": m["issued_label"],
            "featured": m["featured"],
        })

    filas_articulos = leer(
        "SELECT * FROM articles WHERE status = 'VISIBLE' ORDER BY published_date DESC, article_id DESC"
    )
    visibles_articulos = []
    for fila in filas_articulos:
        a = fila_articulo_a_dict(fila)
        doc = a["document"]
        portada = a["cover_image"] if doc.get("coverEnabled", True) else None
        visibles_articulos.append({
            "slug": a["slug"],
            "title": a["title"],
            "excerpt": a["excerpt"],
            "category": a["category"],
            "tags": a["tags"],
            "author": a["author"],
            "date": a["published_date"],
            "cover_image": portada,
            "read_time": a["read_time"],
            "blocks": sanitizar_bloques_para_landing(doc.get("blocks") or []),
        })

    ahora = datetime.now(timezone.utc).isoformat()
    contenido = {
        "generated_at": ahora,
        "projects": visibles_proyectos,
        "medals": visibles_medallas,
        "articles": visibles_articulos,
    }
    ruta_temporal = f"{RUTA_CONTENIDO}.tmp"
    with open(ruta_temporal, "w", encoding="utf-8") as archivo:
        json.dump(contenido, archivo, ensure_ascii=False, indent=2)
    os.replace(ruta_temporal, RUTA_CONTENIDO)

    return {
        "published": len(visibles_proyectos),
        "published_projects": len(visibles_proyectos),
        "published_medals": len(visibles_medallas),
        "published_articles": len(visibles_articulos),
        "file": RUTA_CONTENIDO,
        "generated_at": ahora,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("proyectos:app", reload=True)
