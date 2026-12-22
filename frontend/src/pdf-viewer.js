import * as pdfjs from "pdfjs-dist/legacy/build/pdf.min.mjs";

const BASE = new URL(".", import.meta.url).href;
pdfjs.GlobalWorkerOptions.workerSrc = `${BASE}pdf.worker.js`;

const MAX_CANVAS_PIXELS = 8_000_000; // Phones refuse much larger canvases.
const MAX_FIT_WIDTH = 900;
const MIN_ZOOM = 1;
const MAX_ZOOM = 5;
const MARGIN = 8;

const STYLE = `
  :host { display: block; overflow: auto; position: relative; touch-action: pan-x pan-y;
    background: var(--secondary-background-color); }
  .pages { width: max-content; min-width: 100%; padding: 1px ${MARGIN}px; box-sizing: border-box; }
  .page { margin: ${MARGIN}px auto; background: #fff; box-shadow: 0 1px 4px rgb(0 0 0 / 30%); }
  canvas { display: block; width: 100%; height: 100%; }
`;

/**
 * Shows all pages of a PDF below each other.
 *
 * Only pages near the visible area hold a canvas, or long documents exhaust the memory
 * of a phone. Fires "page-change" with { page, pages }.
 */
class PaperlessPdfViewer extends HTMLElement {
  #container;
  #task;
  #pdf;
  #pages = [];
  #near = new Set();
  #nearObserver;
  #resizeObserver;
  #zoom = 1;
  #fitWidth = 0;
  #pinch;
  #current = 0;
  #renderTimer;

  constructor() {
    super();
    this.attachShadow({ mode: "open" }).innerHTML =
      `<style>${STYLE}</style><div class="pages"></div>`;
    this.#container = this.shadowRoot.querySelector(".pages");
    this.addEventListener("scroll", () => this.#reportPage(), { passive: true });
    this.addEventListener("touchstart", (ev) => this.#pinchStart(ev), { passive: true });
    this.addEventListener("touchmove", (ev) => this.#pinchMove(ev), { passive: false });
    this.addEventListener("touchend", () => this.#pinchEnd());
    this.addEventListener("touchcancel", () => this.#pinchEnd());
    this.addEventListener("dblclick", (ev) =>
      this.#zoomAt(this.#zoom > 1 ? 1 : 2, ev.clientX, ev.clientY)
    );
    this.addEventListener(
      "wheel",
      (ev) => {
        if (!ev.ctrlKey) return;
        ev.preventDefault();
        this.#zoomAt(this.#zoom * Math.exp(-ev.deltaY / 200), ev.clientX, ev.clientY);
      },
      { passive: false }
    );
  }

  connectedCallback() {
    this.#resizeObserver = new ResizeObserver(() => {
      if (this.#pdf && this.#availableWidth() !== this.#fitWidth) this.#resize();
    });
    this.#resizeObserver.observe(this);
  }

  disconnectedCallback() {
    this.#resizeObserver?.disconnect();
    this.close();
  }

  /** Load a PDF. Rejects if it cannot be read. */
  async open(url) {
    this.close();
    const task = (this.#task = pdfjs.getDocument({
      url,
      cMapUrl: `${BASE}cmaps/`,
      standardFontDataUrl: `${BASE}standard_fonts/`,
      iccUrl: `${BASE}iccs/`,
      wasmUrl: `${BASE}wasm/`,
    }));
    let pdf;
    let first;
    try {
      pdf = await task.promise;
      first = (await pdf.getPage(1)).getViewport({ scale: 1 });
    } catch (err) {
      if (task !== this.#task) return; // Closed in the meantime.
      throw err;
    }
    if (task !== this.#task) return;

    this.#pdf = pdf;
    this.#nearObserver = new IntersectionObserver(
      (entries) => {
        for (const { target, isIntersecting } of entries) {
          const page = this.#pages[Number(target.dataset.index)];
          if (isIntersecting) this.#near.add(page);
          else this.#release(page);
        }
        this.#renderNear();
      },
      { root: this, rootMargin: "600px" }
    );
    this.#pages = Array.from({ length: pdf.numPages }, (_, index) => {
      const element = document.createElement("div");
      element.className = "page";
      element.dataset.index = index;
      // The size of the first page, until a page is rendered and its own is known.
      return { element, number: index + 1, ratio: first.height / first.width };
    });
    this.#container.replaceChildren(...this.#pages.map(({ element }) => element));
    this.#resize();
    for (const { element } of this.#pages) this.#nearObserver.observe(element);
    this.#reportPage();
  }

  close() {
    clearTimeout(this.#renderTimer);
    this.#nearObserver?.disconnect();
    for (const page of this.#pages) this.#release(page);
    this.#task?.destroy();
    this.#task = this.#pdf = this.#pinch = undefined;
    this.#pages = [];
    this.#near.clear();
    this.#zoom = 1;
    this.#current = 0;
    this.#container.style.transform = "";
    this.#container.replaceChildren();
  }

  zoomBy(factor) {
    const box = this.getBoundingClientRect();
    this.#zoomAt(this.#zoom * factor, box.left + box.width / 2, box.top + box.height / 2);
  }

  #availableWidth() {
    return Math.min(this.clientWidth - 2 * MARGIN, MAX_FIT_WIDTH);
  }

  #resize() {
    this.#fitWidth = this.#availableWidth();
    for (const page of this.#pages) this.#size(page);
    // Until then, the browser stretches what is already rendered.
    clearTimeout(this.#renderTimer);
    this.#renderTimer = setTimeout(() => this.#renderNear(), 120);
  }

  #size({ element, ratio }) {
    const width = this.#fitWidth * this.#zoom;
    element.style.width = `${width}px`;
    element.style.height = `${width * ratio}px`;
  }

  /** Zoom so that the point of the page below the fingers or the pointer stays there. */
  #zoomAt(zoom, clientX, clientY) {
    if (!this.#pdf) return;
    const target = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, zoom));
    const anchor = this.#pages.reduce((best, page) => {
      const box = page.element.getBoundingClientRect();
      const distance = Math.max(box.top - clientY, clientY - box.bottom, 0);
      return !best || distance < best.distance ? { page, box, distance } : best;
    }, undefined);
    const x = (clientX - anchor.box.left) / anchor.box.width;
    const y = (clientY - anchor.box.top) / anchor.box.height;
    this.#zoom = target;
    this.#resize();
    const box = anchor.page.element.getBoundingClientRect();
    this.scrollLeft += box.left + x * box.width - clientX;
    this.scrollTop += box.top + y * box.height - clientY;
  }

  #pinchStart(ev) {
    if (ev.touches.length !== 2 || !this.#pdf) return;
    const [a, b] = ev.touches;
    const box = this.#container.getBoundingClientRect();
    const x = (a.clientX + b.clientX) / 2;
    const y = (a.clientY + b.clientY) / 2;
    this.#pinch = { distance: distance(a, b), x, y, scale: 1 };
    this.#container.style.transformOrigin = `${x - box.left}px ${y - box.top}px`;
  }

  #pinchMove(ev) {
    if (!this.#pinch || ev.touches.length !== 2) return;
    ev.preventDefault();
    const scale = distance(ev.touches[0], ev.touches[1]) / this.#pinch.distance;
    this.#pinch.scale =
      Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, this.#zoom * scale)) / this.#zoom;
    this.#container.style.transform = `scale(${this.#pinch.scale})`;
  }

  #pinchEnd() {
    if (!this.#pinch) return;
    const { scale, x, y } = this.#pinch;
    this.#pinch = undefined;
    this.#container.style.transform = "";
    this.#zoomAt(this.#zoom * scale, x, y);
  }

  #reportPage() {
    if (!this.#pages.length) return;
    const middle = this.scrollTop + this.clientHeight / 2;
    let page = this.#pages.findIndex(
      ({ element }) => element.offsetTop + element.offsetHeight >= middle
    );
    page = page === -1 ? this.#pages.length : page + 1;
    if (page === this.#current) return;
    this.#current = page;
    this.dispatchEvent(
      new CustomEvent("page-change", { detail: { page, pages: this.#pages.length } })
    );
  }

  #release(page) {
    this.#near.delete(page);
    page.rendering?.cancel();
    page.rendering = page.renderedWidth = undefined;
    page.element.replaceChildren();
  }

  #renderNear() {
    for (const page of this.#near) {
      this.#render(page).catch((err) => {
        if (err?.name !== "RenderingCancelledException" && this.#pdf) {
          console.error(`Paperless Documents: page ${page.number}`, err);
        }
      });
    }
  }

  async #render(page) {
    const width = this.#fitWidth * this.#zoom;
    if (page.renderedWidth === width || width <= 0) return;
    page.renderedWidth = width;
    page.rendering?.cancel();
    page.rendering = undefined;

    const source = await this.#pdf.getPage(page.number);
    if (page.renderedWidth !== width) return; // Zoomed or scrolled away meanwhile.
    const natural = source.getViewport({ scale: 1 });
    page.ratio = natural.height / natural.width;
    this.#size(page);

    const sharpness = Math.min(
      devicePixelRatio || 1,
      Math.sqrt(MAX_CANVAS_PIXELS / (width * width * page.ratio))
    );
    const viewport = source.getViewport({ scale: (width / natural.width) * sharpness });
    const canvas = document.createElement("canvas");
    canvas.width = Math.floor(viewport.width);
    canvas.height = Math.floor(viewport.height);
    const rendering = (page.rendering = source.render({ canvas, viewport }));
    await rendering.promise;
    if (page.rendering !== rendering) return;
    page.rendering = undefined;
    page.element.replaceChildren(canvas);
  }
}

function distance(a, b) {
  return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) || 1;
}

customElements.define("paperless-pdf-viewer", PaperlessPdfViewer);
