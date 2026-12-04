# Portafolio Personal — Rey.k1ng + API CMS (FastAPI + SQLite)

Portafolio personal de **Rey Emiliano Romero Suárez** (`Rey.k1ng`), compuesto por una landing page estática conectada a un backend en **FastAPI + SQLite (`cms.db`)** y gestionada desde el panel CMS en React + TypeScript (`cms-view-main`).

## Estructura del proyecto

- `index.html` — Landing page principal (Hero, Sobre mí, Servicios, Proyectos, Skills & Certificados, Artículos y Contacto).
- `css/styles.css` — Identidad visual oscura (`#0A0A0D`, `#17171D`, `#1D1D24`, `#2A2A33`, acento `#FF4438` → `#FF8A38`, tipografías **Chakra Petch** y **Poppins**).
- `js/main.js` — Terminal interactiva del hero, modal de demos, descarga de CV y formulario de WhatsApp.
- `js/proyectos.js` — Renderiza proyectos visibles desde `content.json` y enlaza demos locales (`demo/`).
- `js/medallas.js` — Renderiza medallas/certificados visibles desde `content.json` y controla el botón `#btn-ver-mas-certs`.
- `js/articulos.js` — Renderiza artículos publicados desde `content.json` con modal lector seguro.
- `proyectos.py` — API REST en FastAPI (`/api/v1/projects`, `/api/v1/medals`, `/api/v1/articles`, `/api/v1/summary` y `/api/v1/publish`) con SQLite (`cms.db`) y exportación atómica a `content.json`.
- `API_DOCS.md` y `openapi.json` — Documentación completa de endpoints, esquemas SQLite, validaciones y ejemplos de uso.
- `content.json` — Snapshot publicado que consume la landing page.
- `img/certs/` — Imágenes locales de certificados y medallas.
- `demo/` — Demos interactivos embebidos (`BakingDesk` y `Sumas de Riemann`).

## Cómo ejecutar en local

### 1. Instalar dependencias del backend

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Encender la API FastAPI (`http://localhost:8000`)

```bash
uvicorn proyectos:app --reload
```

- Token local de práctica: `admin123` (configurable mediante la variable de entorno `CMS_ADMIN_TOKEN`).
- Documentación interactiva Swagger: `http://localhost:8000/docs`.

### 3. Abrir la landing page

Sirve la carpeta raíz con **Live Server** (`http://127.0.0.1:5500/index.html`) o cualquier servidor estático:

```bash
python -m http.server 5500
```

### 4. Encender el panel CMS (`cms-view-main`, `http://localhost:5173`)

En la carpeta `cms-view-main`:

```bash
npm install
npm run dev
```

## Flujo de publicación

1. Inicia sesión en el panel CMS (`http://localhost:5173`) con tu token de administrador.
2. Crea, edita o cambia el estado (`BORRADOR`, `VISIBLE`, `OCULTO`) de **Proyectos**, **Medallas** o **Artículos** — los cambios se guardan en `cms.db`.
3. Pulsa **Publicar a landing** (`POST /api/v1/publish`) para regenerar `content.json` con todos los elementos `VISIBLE`.
4. Recarga la landing para ver los cambios reflejados al instante.
