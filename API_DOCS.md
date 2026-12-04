# Documentación de la API REST — CMS Portafolio Rey.k1ng

**Autor:** Rey Emiliano Romero Suárez  
**Versión:** `1.0.0`  
**Stack:** Python · FastAPI · Pydantic · SQLite (`cms.db`) · Uvicorn  
**URL base local:** `http://localhost:8000`  
**Prefijo de endpoints:** `/api/v1`

---

## 1. Documentación interactiva automática (OpenAPI)

Con el servidor corriendo (`uvicorn proyectos:app --reload`), FastAPI expone documentación interactiva lista para probar cada endpoint:

- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`
- **Esquema OpenAPI JSON:** `http://localhost:8000/openapi.json` (también exportado en [`openapi.json`](./openapi.json) en este repositorio).

---

## 2. Autenticación y CORS

### Autenticación (`x-token`)
Todos los endpoints bajo `/api/v1/*` requieren el encabezado HTTP:

```http
x-token: admin123
```

- En entorno local el token por defecto es `admin123` (configurable mediante la variable de entorno `CMS_ADMIN_TOKEN`).
- Si el token falta o es incorrecto, la API responde **`401 Unauthorized`**:

```json
{
  "detail": "Token de administrador inválido o ausente"
}
```

### CORS habilitado
Orígenes permitidos por defecto:
- `http://127.0.0.1:5500` y `http://localhost:5500` (Landing estática con Live Server)
- `http://127.0.0.1:5173` y `http://localhost:5173` (Panel CMS React + Vite)

### Archivos estáticos de imágenes
- `GET /img/{ruta}`: expone la carpeta local `img/` en solo lectura para previsualizar certificados locales (por ejemplo `http://localhost:8000/img/certs/aws-cloud-foundations.png`).

---

## 3. Modelo de base de datos (`cms.db` — SQLite)

### Tabla `projects`
| Columna | Tipo | Restricciones |
|---|---|---|
| `project_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` |
| `name` | `TEXT` | `NOT NULL UNIQUE` (3–60 caracteres) |
| `description` | `TEXT` | `NOT NULL` (10–200 caracteres) |
| `tags` | `TEXT` | `NOT NULL` (JSON array de 1–5 etiquetas) |
| `stage` | `TEXT` | `'EN_PROCESO'` \| `'TERMINADO'` |
| `display_order` | `INTEGER` | `NOT NULL` (`> 0`) |
| `demo_url` | `TEXT` | Opcional (`https://...`) |
| `repo_url` | `TEXT` | Opcional (`https://...`) |
| `status` | `TEXT` | `'BORRADOR'` \| `'VISIBLE'` \| `'OCULTO'` |
| `created_at` | `TEXT` | ISO-8601 UTC |
| `updated_at` | `TEXT` | ISO-8601 UTC |

### Tabla `medals`
| Columna | Tipo | Restricciones |
|---|---|---|
| `medal_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` |
| `title` | `TEXT` | `NOT NULL UNIQUE` (2–90 caracteres) |
| `issuer` | `TEXT` | `NOT NULL` (2–90 caracteres) |
| `image_url` | `TEXT` | `NOT NULL` (ruta relativa `img/...`, `https://...` o `data:image/...;base64,...`) |
| `credential_url` | `TEXT` | Opcional (`https://...`) |
| `issued_label` | `TEXT` | Opcional (máx. 40 caracteres) |
| `featured` | `INTEGER` | `1` (principal) \| `0` (grupo "Ver más") |
| `display_order` | `INTEGER` | `NOT NULL` (`> 0`) |
| `status` | `TEXT` | `'BORRADOR'` \| `'VISIBLE'` \| `'OCULTO'` |
| `created_at` | `TEXT` | ISO-8601 UTC |
| `updated_at` | `TEXT` | ISO-8601 UTC |

### Tabla `articles`
| Columna | Tipo | Restricciones |
|---|---|---|
| `article_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` |
| `slug` | `TEXT` | `NOT NULL UNIQUE` |
| `title` | `TEXT` | `NOT NULL` (3–160 caracteres) |
| `excerpt` | `TEXT` | Resumen (máx. 400 caracteres) |
| `category` | `TEXT` | Categoría (2–60 caracteres) |
| `tags` | `TEXT` | JSON array (máx. 10 etiquetas) |
| `author` | `TEXT` | Autor (2–80 caracteres) |
| `published_date` | `TEXT` | Fecha (`YYYY-MM-DD`) |
| `cover_image` | `TEXT` | Opcional (ruta relativa, `https://` o Base64) |
| `status` | `TEXT` | `'BORRADOR'` \| `'VISIBLE'` \| `'OCULTO'` |
| `read_time` | `INTEGER` | Minutos de lectura (`1–120`) |
| `document_json` | `TEXT` | Documento completo por bloques (`blocks`, `typography`, etc.) |
| `created_at` | `TEXT` | ISO-8601 UTC |
| `updated_at` | `TEXT` | ISO-8601 UTC |

---

## 4. Endpoints — Proyectos (`/api/v1/projects`)

| Método | Ruta | Descripción | Respuesta |
|---|---|---|---|
| `GET` | `/api/v1/projects` | Lista proyectos ordenados por `display_order`. Filtros opcionales: `?status=VISIBLE&stage=TERMINADO` | `200 OK` |
| `GET` | `/api/v1/projects/{project_id}` | Obtiene un proyecto por ID | `200 OK` / `404` |
| `POST` | `/api/v1/projects` | Crea un proyecto (inicia en `BORRADOR`) | `201 Created` / `409` / `422` |
| `PUT` | `/api/v1/projects/{project_id}` | Actualiza los datos de un proyecto | `200 OK` / `404` / `409` / `422` |
| `PATCH` | `/api/v1/projects/{project_id}/status` | Cambia `status` (`BORRADOR`, `VISIBLE`, `OCULTO`) | `200 OK` / `404` / `422` |
| `DELETE` | `/api/v1/projects/{project_id}` | Elimina un proyecto | `204 No Content` / `404` |

### Ejemplo `POST /api/v1/projects`
**Request:**
```json
{
  "name": "BakingDesk",
  "description": "Sistema de gestión para repostería: pedidos, productos, inventario y finanzas.",
  "tags": ["Java", "MySQL", "JS"],
  "stage": "TERMINADO",
  "display_order": 1,
  "demo_url": null,
  "repo_url": "https://github.com/253439-ux"
}
```

**Response (`201 Created`):**
```json
{
  "project_id": 2,
  "name": "BakingDesk",
  "description": "Sistema de gestión para repostería: pedidos, productos, inventario y finanzas.",
  "tags": ["Java", "MySQL", "JS"],
  "stage": "TERMINADO",
  "display_order": 1,
  "demo_url": null,
  "repo_url": "https://github.com/253439-ux",
  "status": "BORRADOR",
  "created_at": "2026-11-24T23:27:08.348523+00:00",
  "updated_at": "2026-11-24T23:28:43.850340+00:00"
}
```

---

## 5. Endpoints — Medallas (`/api/v1/medals`)

| Método | Ruta | Descripción | Respuesta |
|---|---|---|---|
| `GET` | `/api/v1/medals` | Lista medallas ordenadas por `display_order`. Filtro opcional: `?status=VISIBLE` | `200 OK` |
| `POST` | `/api/v1/medals` | Crea una medalla (inicia en `BORRADOR`) | `201 Created` / `409` / `422` |
| `PUT` | `/api/v1/medals/{medal_id}` | Actualiza una medalla existente | `200 OK` / `404` / `409` / `422` |
| `PATCH` | `/api/v1/medals/{medal_id}/status` | Cambia `status` (`BORRADOR`, `VISIBLE`, `OCULTO`) | `200 OK` / `404` / `422` |
| `DELETE` | `/api/v1/medals/{medal_id}` | Elimina una medalla | `204 No Content` / `404` |

### Ejemplo `POST /api/v1/medals`
```json
{
  "title": "AWS Cloud Foundations",
  "issuer": "AWS Academy",
  "image_url": "img/certs/aws-cloud-foundations.png",
  "credential_url": null,
  "issued_label": "2026",
  "featured": true,
  "display_order": 1
}
```

---

## 6. Endpoints — Artículos (`/api/v1/articles`)

| Método | Ruta | Descripción | Respuesta |
|---|---|---|---|
| `GET` | `/api/v1/articles` | Lista artículos ordenados por actualización reciente. Filtro opcional: `?status=VISIBLE` | `200 OK` |
| `GET` | `/api/v1/articles/{article_id}` | Obtiene un artículo con su documento completo | `200 OK` / `404` |
| `POST` | `/api/v1/articles` | Crea un artículo con sus bloques editoriales | `201 Created` / `409` / `422` |
| `PUT` | `/api/v1/articles/{article_id}` | Actualiza metadatos, estado y bloques del artículo | `200 OK` / `404` / `409` / `422` |
| `PATCH` | `/api/v1/articles/{article_id}/status` | Cambia `status` (`BORRADOR`, `VISIBLE`, `OCULTO`) y sincroniza el estado interno del documento | `200 OK` / `404` / `422` |
| `DELETE` | `/api/v1/articles/{article_id}` | Elimina un artículo | `204 No Content` / `404` |

### Ejemplo `POST /api/v1/articles`
```json
{
  "slug": "caching-http-apis",
  "title": "Caching HTTP en APIs modernas",
  "excerpt": "Cómo combinar ETag y Cache-Control.",
  "category": "Backend & APIs",
  "tags": ["http", "fastapi"],
  "author": "Rey Emiliano Romero Suárez",
  "published_date": "2026-11-28",
  "cover_image": null,
  "read_time": 4,
  "status": "VISIBLE",
  "document": {
    "blocks": [
      { "id": "b1", "type": "paragraph", "text": "Contenido inicial del artículo." }
    ]
  }
}
```

---

## 7. Endpoints — Dashboard y Publicación

### `GET /api/v1/summary`
Devuelve conteos por módulo, top 8 de etiquetas (`tag_stats`), estado del último `content.json` (`last_publish`) y actividad reciente (`recent_activity`).

```json
{
  "projects": { "total": 3, "visible": 3, "draft": 0, "hidden": 0, "finished": 2, "in_progress": 1 },
  "medals": { "total": 1, "visible": 1, "draft": 0, "hidden": 0, "featured": 1 },
  "articles": { "total": 0, "visible": 0, "draft": 0, "hidden": 0 },
  "tag_stats": [{ "name": "Java", "count": 1 }],
  "last_publish": {
    "exists": true,
    "generated_at": "2026-11-28T20:15:30.998382+00:00",
    "published_projects": 3,
    "published_medals": 1,
    "published_articles": 0
  },
  "recent_activity": []
}
```

### `POST /api/v1/publish`
Exporta de forma atómica (`content.json.tmp` → `content.json`) todos los registros con `status = 'VISIBLE'` de `projects`, `medals` y `articles`.

**Response (`200 OK`):**
```json
{
  "published": 3,
  "published_projects": 3,
  "published_medals": 1,
  "published_articles": 0,
  "file": ".../content.json",
  "generated_at": "2026-11-28T20:15:30.998382+00:00"
}
```

---

## 8. Códigos de error estándar

| Código | Causa |
|---|---|
| `401 Unauthorized` | Encabezado `x-token` ausente o distinto al configurado |
| `404 Not Found` | El `project_id`, `medal_id` o `article_id` no existe |
| `409 Conflict` | Ya existe otro proyecto con el mismo nombre, medalla con el mismo título o artículo con el mismo slug |
| `422 Unprocessable Entity` | Error de validación Pydantic (longitudes, URL sin `https://`, imagen inválida, bloques vacíos) |

---

## 9. Pruebas rápidas con `curl`

```bash
# Listar proyectos
curl -H "x-token: admin123" http://localhost:8000/api/v1/projects

# Obtener resumen del Dashboard
curl -H "x-token: admin123" http://localhost:8000/api/v1/summary

# Publicar contenido visible hacia content.json
curl -X POST -H "x-token: admin123" http://localhost:8000/api/v1/publish
```
