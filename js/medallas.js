(function () {
  const contenedor = document.getElementById("medallas-container");
  if (!contenedor) return;

  function el(tag, clases, texto) {
    const nodo = document.createElement(tag);
    if (clases) nodo.className = clases;
    if (texto !== undefined) nodo.textContent = texto;
    return nodo;
  }

  function obtenerDestinoNavegable(medalla) {
    if (medalla.credential_url && /^https?:\/\//i.test(medalla.credential_url)) {
      return medalla.credential_url;
    }
    if (medalla.image_url && !medalla.image_url.startsWith("data:")) {
      return medalla.image_url;
    }
    return null;
  }

  function crearTarjetaMedalla(medalla) {
    const esExtra = medalla.featured === false;
    const destino = obtenerDestinoNavegable(medalla);
    const clasesBase =
      "card group flex flex-col items-center justify-between gap-4 rounded-2xl p-6 text-center" +
      (destino ? " hover:border-accent" : "") +
      (esExtra ? " cert-extra hidden" : "");

    const tarjeta = el(destino ? "a" : "article", clasesBase);
    if (destino) {
      tarjeta.href = destino;
      tarjeta.target = "_blank";
      tarjeta.rel = "noopener noreferrer";
    }

    const img = document.createElement("img");
    img.src = medalla.image_url;
    img.alt = `Certificado: ${medalla.title} — ${medalla.issuer}`;
    img.loading = "lazy";
    img.className =
      "h-40 w-full object-contain transition-transform group-hover:scale-105 sm:h-48";
    tarjeta.appendChild(img);

    const pie = el("div", "flex flex-col gap-1");
    pie.appendChild(el("span", "font-display text-sm leading-tight text-[#C7C7CE]", medalla.title));
    pie.appendChild(
      el(
        "span",
        "text-xs text-[#9A9AA5]",
        medalla.issued_label ? `${medalla.issuer} · ${medalla.issued_label}` : medalla.issuer
      )
    );
    tarjeta.appendChild(pie);

    return tarjeta;
  }

  function configurarBotonVerMas() {
    const btn = document.getElementById("btn-ver-mas-certs");
    if (!btn) return;

    const extras = contenedor.querySelectorAll(".cert-extra");
    if (extras.length === 0) {
      btn.style.display = "none";
      btn.onclick = null;
      return;
    }

    btn.style.display = "";
    let visible = false;
    btn.textContent = "Ver más certificados";
    btn.setAttribute("aria-expanded", "false");

    btn.onclick = function () {
      visible = !visible;
      extras.forEach(function (nodo) {
        nodo.classList.toggle("hidden", !visible);
      });
      btn.textContent = visible ? "Ver menos" : "Ver más certificados";
      btn.setAttribute("aria-expanded", String(visible));
      if (visible) {
        btn.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    };
  }

  async function cargarMedallas() {
    try {
      const respuesta = await fetch("content.json?t=" + Date.now());
      if (!respuesta.ok) throw new Error("HTTP " + respuesta.status);
      const datos = await respuesta.json();

      if (!Array.isArray(datos.medals)) {
        configurarBotonVerMas();
        return;
      }

      if (datos.medals.length === 0) {
        contenedor.replaceChildren(
          el(
            "p",
            "col-span-full text-center text-sm text-[#9A9AA5]",
            "Pronto habrá medallas y certificados publicados aquí."
          )
        );
        configurarBotonVerMas();
        return;
      }

      contenedor.replaceChildren();
      datos.medals.forEach(function (medalla) {
        contenedor.appendChild(crearTarjetaMedalla(medalla));
      });
      configurarBotonVerMas();
    } catch (error) {
      console.error("No se pudieron cargar las medallas desde content.json:", error);
      contenedor.replaceChildren(
        el(
          "p",
          "col-span-full text-center text-sm text-[#9A9AA5]",
          "No se pudieron cargar las medallas. Si estás probando en tu computadora, abre la página con Live Server."
        )
      );
      configurarBotonVerMas();
    }
  }

  cargarMedallas();
})();
