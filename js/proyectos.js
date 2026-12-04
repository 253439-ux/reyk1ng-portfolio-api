// proyectos.js
// Lee content.json (lo genera el CMS al darle "Publicar") y dibuja las tarjetas.

(function () {
  const contenedor = document.getElementById("proyectos-container");
  if (!contenedor) return;

  // Demos interactivos que viven dentro de este sitio (carpeta demo/).
  // La clave tiene que ser IGUAL al nombre del proyecto en el CMS.
  const DEMOS_LOCALES = {
    "BakingDesk": {
      src: "demo/login.html",
      label: "bakingdesk.demo — usuario: demo / contraseña: demo123",
      texto: "Clic para entrar",
    },
    "Sumas de Riemann": {
      src: "demo/riemann/index.html",
      label: "riemann.demo — calculadora interactiva",
      texto: "Clic para calcular",
    },
  };

  // Colores de portada para las tarjetas interactivas (se van turnando)
  const PALETAS = [
    { fondo: "from-[#FBE1E7] to-[#F3C8D2]", texto: "text-[#8a3b4e]" },
    { fondo: "from-[#E4E9FD] to-[#C7D2FB]", texto: "text-[#3B4A9C]" },
    { fondo: "from-[#E2F3E8] to-[#C5E6D0]", texto: "text-[#2F6B45]" },
  ];

  const ICONO_PLAY =
    '<svg width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M5 3l14 9-14 9V3z"/></svg>';
  const ICONO_MEDALLA =
    '<svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#6B6B75" stroke-width="1.8"><circle cx="12" cy="9" r="6"/><path d="M9 14l-2 7 5-3 5 3-2-7"/></svg>';
  const ICONO_CODIGO =
    '<svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#6B6B75" stroke-width="1.8"><path d="M8 9l-5 5 5 5M16 9l5 5-5 5M14 4l-4 20"/></svg>';

  // Crea un elemento con clases y texto. Uso textContent (no innerHTML)
  // para que ningún dato del CMS pueda meter HTML o scripts en la página.
  function el(tag, clases, texto) {
    const nodo = document.createElement(tag);
    if (clases) nodo.className = clases;
    if (texto !== undefined) nodo.textContent = texto;
    return nodo;
  }

  function crearTags(tags) {
    const fila = el("div", "flex flex-wrap gap-2 mt-auto");
    tags.forEach(function (t) {
      fila.appendChild(el("span", "tag rounded-full px-3 py-1 text-xs font-medium", t));
    });
    return fila;
  }

  function crearEnlaces(p) {
    const fila = el("div", "mb-4 flex flex-wrap gap-4 text-xs");
    if (p.demo_url) {
      const a = el("a", "font-semibold text-accent hover:underline", "Ver demo");
      a.href = p.demo_url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      fila.appendChild(a);
    }
    if (p.repo_url) {
      const a = el("a", "font-semibold text-[#C7C7CE] hover:text-accent", "Ver código");
      a.href = p.repo_url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      fila.appendChild(a);
    }
    return fila;
  }

  function crearCuerpo(p, conEnlaces) {
    const cuerpo = el("div", "p-6 flex flex-col flex-grow");
    cuerpo.appendChild(el("h3", "font-display mb-2 text-lg font-semibold", p.name));
    cuerpo.appendChild(el("p", "mb-4 text-sm leading-relaxed text-[#9A9AA5]", p.description));
    if (conEnlaces && (p.demo_url || p.repo_url)) cuerpo.appendChild(crearEnlaces(p));
    cuerpo.appendChild(crearTags(p.tags || []));
    return cuerpo;
  }

  // Tarjeta que abre el demo dentro del modal
  function tarjetaInteractiva(p, demo, paleta) {
    const boton = el(
      "button",
      "js-open-demo card group overflow-hidden rounded-2xl text-left flex flex-col h-full"
    );
    boton.type = "button";
    boton.dataset.src = demo.src;
    boton.dataset.label = demo.label;

    const portada = el(
      "div",
      "flex aspect-video w-full items-center justify-center bg-gradient-to-br " + paleta.fondo
    );
    const centro = el("div", "flex flex-col items-center gap-3 " + paleta.texto);
    centro.insertAdjacentHTML("beforeend", ICONO_PLAY);
    centro.appendChild(el("span", "font-display text-xs font-semibold", demo.texto));
    portada.appendChild(centro);

    boton.appendChild(portada);
    boton.appendChild(crearCuerpo(p, false));
    return boton;
  }

  // Tarjeta normal (sin demo dentro del sitio)
  function tarjetaSimple(p) {
    const tarjeta = el("div", "card relative overflow-hidden rounded-2xl text-left flex flex-col h-full");
    const enProceso = p.stage === "EN_PROCESO";

    if (enProceso) {
      tarjeta.appendChild(
        el(
          "span",
          "absolute right-4 top-4 z-10 rounded-full bg-accent px-3 py-1 font-display text-[11px] font-semibold text-[#150505]",
          "En proceso"
        )
      );
    }

    const portada = el(
      "div",
      "flex aspect-video w-full flex-col items-center justify-center gap-3 bg-gradient-to-br from-[#1D1D24] to-[#0A0A0D]"
    );
    portada.insertAdjacentHTML("beforeend", enProceso ? ICONO_MEDALLA : ICONO_CODIGO);
    if (enProceso) {
      portada.appendChild(el("span", "font-display text-sm text-[#6B6B75]", "Próximamente"));
    }

    tarjeta.appendChild(portada);
    tarjeta.appendChild(crearCuerpo(p, true));
    return tarjeta;
  }

  // Abre el modal del demo. Se hace aquí porque estas tarjetas se crean DESPUÉS
  // de que main.js ya registró sus eventos, así que main.js no las conoce.
  function abrirDemo(evento) {
    const modal = document.getElementById("demo-modal");
    const iframe = document.getElementById("demo-iframe");
    const etiqueta = document.getElementById("demo-modal-label");
    if (!modal || !iframe) return;

    const boton = evento.currentTarget;
    iframe.src = boton.dataset.src;
    if (etiqueta) etiqueta.textContent = boton.dataset.label || "";
    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
  }

  function mostrarMensaje(texto) {
    contenedor.replaceChildren(
      el("p", "col-span-full text-center text-sm text-[#9A9AA5]", texto)
    );
  }

  function pintar(proyectos) {
    if (proyectos.length === 0) {
      mostrarMensaje("Pronto habrá proyectos publicados aquí.");
      return;
    }

    contenedor.replaceChildren();
    let indicePaleta = 0;

    proyectos.forEach(function (p) {
      const demo = DEMOS_LOCALES[p.name];
      let tarjeta;
      if (demo) {
        tarjeta = tarjetaInteractiva(p, demo, PALETAS[indicePaleta % PALETAS.length]);
        indicePaleta += 1;
        tarjeta.addEventListener("click", abrirDemo);
      } else {
        tarjeta = tarjetaSimple(p);
      }
      contenedor.appendChild(tarjeta);
    });
  }

  async function cargar() {
    try {
      // ?t=... evita que el navegador use una copia vieja del archivo
      const respuesta = await fetch("content.json?t=" + Date.now());
      if (!respuesta.ok) throw new Error("HTTP " + respuesta.status);
      const datos = await respuesta.json();
      pintar(datos.projects || []);
    } catch (error) {
      console.error("No se pudo cargar content.json:", error);
      mostrarMensaje(
        "No se pudieron cargar los proyectos. Si estás probando en tu computadora, abre la página con Live Server."
      );
    }
  }

  cargar();
})();