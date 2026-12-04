// articulos.js
// Lee los artículos publicados en content.json y renderiza tarjetas + modal lector seguro.

(function () {
  const contenedor = document.getElementById("articulos-container");
  if (!contenedor) return;

  const modal = document.getElementById("article-modal");
  const backdrop = document.getElementById("article-backdrop");
  const btnCerrar = document.getElementById("btn-cerrar-articulo");
  const modalMeta = document.getElementById("article-modal-meta");
  const modalCoverWrap = document.getElementById("article-modal-cover-wrap");
  const modalKicker = document.getElementById("article-modal-kicker");
  const modalTitle = document.getElementById("article-modal-title");
  const modalExcerpt = document.getElementById("article-modal-excerpt");
  const modalTags = document.getElementById("article-modal-tags");
  const modalBlocks = document.getElementById("article-modal-blocks");
  const modalScroll = document.getElementById("article-modal-scroll");

  function el(tag, clases, texto) {
    const nodo = document.createElement(tag);
    if (clases) nodo.className = clases;
    if (texto !== undefined) nodo.textContent = texto;
    return nodo;
  }

  // Renderizado seguro de markdown inline (**negrita**, *cursiva*, `código`, [texto](https://...))
  function appendInlineFormatted(parent, rawText) {
    const text = String(rawText || "");
    const regex = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\(https?:\/\/[^\s)]+\))/g;
    let lastIndex = 0;
    let match;

    while ((match = regex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parent.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
      }
      const token = match[0];
      if (token.startsWith("`") && token.endsWith("`")) {
        parent.appendChild(el("code", "article-inline-code", token.slice(1, -1)));
      } else if (token.startsWith("**") && token.endsWith("**")) {
        parent.appendChild(el("strong", "font-semibold text-white", token.slice(2, -2)));
      } else if (token.startsWith("*") && token.endsWith("*")) {
        parent.appendChild(el("em", "italic", token.slice(1, -1)));
      } else if (token.startsWith("[")) {
        const linkMatch = token.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
        if (linkMatch) {
          const a = el("a", "text-accent underline hover:opacity-80", linkMatch[1]);
          a.href = linkMatch[2];
          a.target = "_blank";
          a.rel = "noopener noreferrer";
          parent.appendChild(a);
        } else {
          parent.appendChild(document.createTextNode(token));
        }
      }
      lastIndex = regex.lastIndex;
    }

    if (lastIndex < text.length) {
      parent.appendChild(document.createTextNode(text.slice(lastIndex)));
    }
  }

  function renderBlock(bloque) {
    if (!bloque || typeof bloque !== "object") return null;

    if (bloque.type === "paragraph") {
      const p = el("p");
      appendInlineFormatted(p, bloque.text);
      return p;
    }

    if (bloque.type === "h2") {
      return el("h3", "", bloque.text || "");
    }

    if (bloque.type === "h3") {
      return el("h4", "", bloque.text || "");
    }

    if (bloque.type === "code") {
      const wrap = el("div", "article-code-wrap");
      const head = el("div", "article-code-head");
      head.appendChild(el("span", "", bloque.filename || "código"));
      head.appendChild(el("span", "uppercase text-accent", bloque.language || "plaintext"));
      wrap.appendChild(head);

      const pre = el("pre", "article-code-pre");
      pre.appendChild(el("code", "", bloque.code || ""));
      wrap.appendChild(pre);

      if (bloque.caption) {
        wrap.appendChild(el("div", "article-code-cap", bloque.caption));
      }
      return wrap;
    }

    if (bloque.type === "callout") {
      const variant = bloque.variant || "info";
      const box = el("div", "article-callout article-callout--" + variant);
      if (bloque.title) {
        box.appendChild(el("div", "article-callout-title", bloque.title));
      }
      const body = el("p", "text-sm leading-relaxed");
      appendInlineFormatted(body, bloque.text);
      box.appendChild(body);
      return box;
    }

    if (bloque.type === "list") {
      const listEl = el(
        bloque.ordered ? "ol" : "ul",
        "article-list " + (bloque.ordered ? "list-decimal" : "list-disc")
      );
      const lines = String(bloque.text || "")
        .split("\n")
        .map(function (line) {
          return line.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, "").trim();
        })
        .filter(Boolean);
      lines.forEach(function (line) {
        const li = el("li");
        appendInlineFormatted(li, line);
        listEl.appendChild(li);
      });
      return listEl;
    }

    if (bloque.type === "quote") {
      const bq = el("blockquote", "article-quote");
      const p = el("p");
      appendInlineFormatted(p, bloque.text);
      bq.appendChild(p);
      if (bloque.cite) {
        bq.appendChild(el("cite", "", "— " + bloque.cite));
      }
      return bq;
    }

    if (bloque.type === "image" && Array.isArray(bloque.images)) {
      const stack = el("div", "flex flex-col gap-4");
      bloque.images.forEach(function (item) {
        if (!item || !item.url) return;
        const fig = el("figure", "article-figure");
        const img = document.createElement("img");
        img.src = item.url;
        img.alt = item.alt || "Imagen del artículo";
        img.loading = "lazy";
        fig.appendChild(img);
        if (item.caption) {
          fig.appendChild(el("figcaption", "", item.caption));
        }
        stack.appendChild(fig);
      });
      return stack;
    }

    if (bloque.type === "divider") {
      return el("hr", "my-2 border-[var(--line)]");
    }

    return null;
  }

  function abrirArticulo(articulo) {
    if (!modal || !modalBlocks) return;

    if (modalMeta) {
      modalMeta.textContent = `${articulo.author || "Rey Emiliano Romero Suárez"} · ${articulo.date || ""} · ${articulo.read_time || 1} min`;
    }

    if (modalCoverWrap) {
      modalCoverWrap.replaceChildren();
      if (articulo.cover_image) {
        const img = document.createElement("img");
        img.src = articulo.cover_image;
        img.alt = articulo.title || "Portada";
        img.className = "mb-5 max-h-64 w-full rounded-xl border border-[var(--line)] object-cover";
        modalCoverWrap.appendChild(img);
      }
    }

    if (modalKicker) modalKicker.textContent = articulo.category || "Artículo";
    if (modalTitle) modalTitle.textContent = articulo.title || "";
    if (modalExcerpt) {
      modalExcerpt.textContent = articulo.excerpt || "";
      modalExcerpt.style.display = articulo.excerpt ? "" : "none";
    }

    if (modalTags) {
      modalTags.replaceChildren();
      (articulo.tags || []).forEach(function (tag) {
        modalTags.appendChild(el("span", "tag rounded-full px-3 py-1 text-xs font-medium", "#" + tag));
      });
    }

    modalBlocks.replaceChildren();
    (articulo.blocks || []).forEach(function (bloque) {
      const nodo = renderBlock(bloque);
      if (nodo) modalBlocks.appendChild(nodo);
    });

    if (modalScroll) modalScroll.scrollTop = 0;
    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
  }

  function cerrarArticulo() {
    if (!modal) return;
    modal.classList.remove("is-open");
    modal.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
  }

  if (btnCerrar) btnCerrar.addEventListener("click", cerrarArticulo);
  if (backdrop) backdrop.addEventListener("click", cerrarArticulo);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && modal && modal.classList.contains("is-open")) {
      cerrarArticulo();
    }
  });

  function crearTarjetaArticulo(articulo) {
    const card = el(
      "button",
      "card group overflow-hidden rounded-2xl text-left flex flex-col h-full transition-colors"
    );
    card.type = "button";

    if (articulo.cover_image) {
      const cover = document.createElement("img");
      cover.src = articulo.cover_image;
      cover.alt = articulo.title || "Portada del artículo";
      cover.loading = "lazy";
      cover.className = "aspect-video w-full object-cover border-b border-[var(--line)]";
      card.appendChild(cover);
    } else {
      const placeholder = el(
        "div",
        "flex aspect-video w-full flex-col items-center justify-center gap-2 border-b border-[var(--line)] bg-gradient-to-br from-[#1D1D24] to-[#0A0A0D] px-5 text-center"
      );
      placeholder.appendChild(
        el("span", "font-display text-xs font-semibold uppercase tracking-widest text-accent", articulo.category || "Artículo")
      );
      placeholder.appendChild(
        el("span", "font-display text-base font-bold text-[#F2F2F5] line-clamp-2", articulo.title || "")
      );
      card.appendChild(placeholder);
    }

    const body = el("div", "p-6 flex flex-col flex-grow");
    const meta = el("div", "mb-2 flex items-center justify-between gap-2 text-xs text-[#9A9AA5]");
    meta.appendChild(el("span", "font-display font-semibold text-accent", articulo.category || "Desarrollo"));
    meta.appendChild(el("span", "", `${articulo.date || ""} · ${articulo.read_time || 1} min`));
    body.appendChild(meta);

    body.appendChild(el("h3", "font-display mb-2 text-lg font-semibold text-[#F2F2F5]", articulo.title || ""));
    if (articulo.excerpt) {
      body.appendChild(el("p", "mb-4 text-sm leading-relaxed text-[#9A9AA5]", articulo.excerpt));
    }

    const tagsRow = el("div", "mt-auto flex flex-wrap gap-2");
    (articulo.tags || []).slice(0, 4).forEach(function (t) {
      tagsRow.appendChild(el("span", "tag rounded-full px-3 py-1 text-xs font-medium", "#" + t));
    });
    body.appendChild(tagsRow);

    body.appendChild(
      el("span", "mt-4 inline-flex items-center gap-1 font-display text-xs font-semibold text-accent", "Leer artículo →")
    );

    card.appendChild(body);
    card.addEventListener("click", function () {
      abrirArticulo(articulo);
    });
    return card;
  }

  function mostrarMensaje(texto) {
    contenedor.replaceChildren(
      el("p", "col-span-full text-center text-sm text-[#9A9AA5]", texto)
    );
  }

  async function cargarArticulos() {
    try {
      const respuesta = await fetch("content.json?t=" + Date.now());
      if (!respuesta.ok) throw new Error("HTTP " + respuesta.status);
      const datos = await respuesta.json();
      const lista = Array.isArray(datos.articles) ? datos.articles : [];

      if (lista.length === 0) {
        mostrarMensaje("Próximamente artículos técnicos y notas de desarrollo publicadas desde el CMS.");
        return;
      }

      contenedor.replaceChildren();
      lista.forEach(function (articulo) {
        contenedor.appendChild(crearTarjetaArticulo(articulo));
      });
    } catch (error) {
      console.error("No se pudieron cargar los artículos desde content.json:", error);
      mostrarMensaje(
        "No se pudieron cargar los artículos. Si estás probando en tu computadora, abre la página con Live Server."
      );
    }
  }

  cargarArticulos();
})();
