// PROTOTYPE. Question: can the Home Assistant apps on Android and iPhone show and
// download a PDF that Home Assistant passes through from Paperless?
import * as pdfjs from "pdfjs-dist/legacy/build/pdf.min.mjs";

const DOMAIN = "paperless_documents";
const BASE = new URL(".", import.meta.url).href;
const MAX_CANVAS_PIXELS = 8_000_000; // Phones refuse much larger canvases.

pdfjs.GlobalWorkerOptions.workerSrc = `${BASE}pdf.worker.js`;

const STYLE = `
  /* Home Assistant gives panels no height, and pads them by the safe areas. */
  :host { display: flex; flex-direction: column;
    height: calc(100dvh - var(--safe-area-inset-top, 0px) - var(--safe-area-inset-bottom, 0px));
    background: var(--primary-background-color); color: var(--primary-text-color);
    font-family: var(--ha-font-family-body, Roboto, sans-serif); }
  header { display: flex; align-items: center; gap: 4px; min-height: 56px; padding: 0 8px;
    background: var(--app-header-background-color, var(--primary-color));
    color: var(--app-header-text-color, #fff); }
  header h1 { flex: 1; font-size: 18px; font-weight: 500; margin: 0 4px;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  button, a.button { min-width: 44px; min-height: 44px; border: 0; border-radius: 8px;
    background: none; color: inherit; font: inherit; cursor: pointer; }
  main { flex: 1; overflow: auto; min-height: 0; }
  ul { list-style: none; margin: 0; padding: 8px; }
  li button { display: flex; align-items: center; gap: 12px; width: 100%; padding: 8px;
    text-align: left; }
  li img { width: 48px; height: 64px; object-fit: cover; object-position: top;
    background: #fff; border-radius: 4px; }
  small { color: var(--secondary-text-color); }
  .tools { display: flex; flex-wrap: wrap; gap: 8px; padding: 8px; }
  .tools button { padding: 0 12px; color: var(--text-primary-color, #fff);
    background: var(--primary-color); }
  .pages { overflow: auto; }
  .page { margin: 8px auto; background: #fff; box-shadow: 0 1px 4px #0006; }
  .page canvas { display: block; width: 100%; height: 100%; }
  iframe { width: 100%; height: 70vh; border: 0; }
  pre { margin: 0; padding: 8px; max-height: 24vh; overflow: auto; flex: none;
    font-size: 12px; white-space: pre-wrap; overflow-wrap: anywhere;
    background: var(--secondary-background-color); user-select: text; }
  [hidden] { display: none !important; }
`;

class PaperlessDocumentsPanel extends HTMLElement {
  #hass;
  #entryId;
  #document;
  #pdf;
  #loadingTask;
  #observer;
  #zoom = 1;
  #opened = 0;

  constructor() {
    super();
    this.attachShadow({ mode: "open" }).innerHTML = `
      <style>${STYLE}</style>
      <header>
        <button id="menu" aria-label="Menü">☰</button>
        <button id="back" aria-label="Zurück" hidden>←</button>
        <h1>Paperless (Prototyp)</h1>
      </header>
      <main>
        <ul></ul>
        <section hidden>
          <div class="tools">
            <button id="download">Download A (Link)</button>
            <button id="blob">Download B (Blob)</button>
            <button id="native">Anzeige ohne PDF.js</button>
            <button id="out" aria-label="Verkleinern">−</button>
            <button id="in" aria-label="Vergrößern">+</button>
          </div>
          <div class="pages"></div>
        </section>
      </main>
      <pre></pre>`;
    const on = (id, handler) =>
      this.#$(`#${id}`).addEventListener("click", () =>
        Promise.resolve(handler()).catch((err) => this.#log(`FEHLER ${id}: ${err}`))
      );
    on("menu", () =>
      this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }))
    );
    on("back", () => this.#showList());
    on("download", () => this.#downloadLink());
    on("blob", () => this.#downloadBlob());
    on("native", () => this.#showNative());
    on("in", () => this.#setZoom(this.#zoom * 1.25));
    on("out", () => this.#setZoom(this.#zoom / 1.25));
  }

  // Home Assistant sets this again on every state change.
  set hass(hass) {
    const first = !this.#hass;
    this.#hass = hass;
    if (first) {
      this.#log(navigator.userAgent);
      this.#loadList().catch((err) => this.#log(`FEHLER Liste: ${err.message ?? err}`));
    }
  }

  disconnectedCallback() {
    this.#closePdf();
  }

  #$(selector) {
    return this.shadowRoot.querySelector(selector);
  }

  #log(text) {
    const log = this.#$("pre");
    log.textContent += `${new Date().toLocaleTimeString()} ${text}\n`;
    log.scrollTop = log.scrollHeight;
  }

  async #signedUrl(document, kind) {
    const { path } = await this.#hass.callWS({
      type: "auth/sign_path",
      path: `/api/${DOMAIN}/${this.#entryId}/${document.id}/${kind}`,
      expires: 300,
    });
    return new URL(this.#hass.hassUrl(path), location.href).href;
  }

  async #loadList() {
    const { entry_id, documents } = await this.#hass.callWS({ type: `${DOMAIN}/newest` });
    this.#entryId = entry_id;
    this.#log(`Liste: ${documents.length} Dokumente`);
    this.#$("ul").replaceChildren(
      ...documents.map((doc) => {
        const item = document.createElement("li");
        const button = document.createElement("button");
        const image = document.createElement("img");
        const text = document.createElement("span");
        const date = document.createElement("small");
        image.alt = "";
        date.textContent = doc.created;
        text.append(doc.title, document.createElement("br"), date);
        button.append(image, text);
        button.addEventListener("click", () =>
          this.#open(doc).catch((err) => this.#log(`FEHLER Anzeige: ${err.message ?? err}`))
        );
        item.append(button);
        this.#signedUrl(doc, "thumb").then(
          (url) => (image.src = url),
          (err) => this.#log(`FEHLER Vorschaubild: ${err.message ?? err}`)
        );
        return item;
      })
    );
  }

  #showList() {
    this.#opened++;
    this.#closePdf();
    this.#toggle(false);
    this.#$("h1").textContent = "Paperless (Prototyp)";
  }

  #toggle(open) {
    this.#$("ul").hidden = open;
    this.#$("section").hidden = !open;
    this.#$("#back").hidden = !open;
    this.#$("#menu").hidden = open;
  }

  #closePdf() {
    this.#observer?.disconnect();
    this.#loadingTask?.destroy();
    this.#observer = this.#loadingTask = this.#pdf = undefined;
    this.#$(".pages").replaceChildren();
  }

  async #open(doc) {
    const opened = ++this.#opened;
    this.#closePdf();
    this.#document = doc;
    this.#zoom = 1;
    this.#toggle(true);
    this.#$("h1").textContent = doc.title;
    const start = performance.now();
    const url = await this.#signedUrl(doc, "preview");
    if (opened !== this.#opened) return;
    this.#loadingTask = pdfjs.getDocument({
      url,
      cMapUrl: `${BASE}cmaps/`,
      standardFontDataUrl: `${BASE}standard_fonts/`,
      iccUrl: `${BASE}iccs/`,
      wasmUrl: `${BASE}wasm/`,
    });
    const pdf = await this.#loadingTask.promise;
    if (opened !== this.#opened) return;
    this.#pdf = pdf;
    await this.#layout();
    this.#log(
      `Anzeige: ${pdf.numPages} Seiten in ${Math.round(performance.now() - start)} ms geladen`
    );
  }

  async #setZoom(zoom) {
    if (!this.#pdf) return;
    this.#zoom = Math.min(4, Math.max(0.5, zoom));
    await this.#layout();
  }

  // Only pages near the visible area hold a canvas, or long documents exhaust the phone.
  async #layout() {
    const pdf = this.#pdf;
    const first = (await pdf.getPage(1)).getViewport({ scale: 1 });
    if (pdf !== this.#pdf) return;
    const container = this.#$(".pages");
    const width = Math.min(container.clientWidth - 16, 900) * this.#zoom;
    this.#observer?.disconnect();
    this.#observer = new IntersectionObserver(
      (entries) => {
        for (const { target, isIntersecting } of entries) {
          if (isIntersecting) {
            this.#renderPage(target, pdf, width).catch((err) => {
              if (pdf === this.#pdf) this.#log(`FEHLER Seite ${target.dataset.page}: ${err}`);
            });
          } else {
            target.replaceChildren();
          }
        }
      },
      { root: this.#$("main"), rootMargin: "800px" }
    );
    container.replaceChildren(
      ...Array.from({ length: pdf.numPages }, (_, index) => {
        const page = document.createElement("div");
        page.className = "page";
        page.dataset.page = index + 1;
        page.style.width = `${width}px`;
        page.style.height = `${(width * first.height) / first.width}px`;
        this.#observer.observe(page);
        return page;
      })
    );
  }

  async #renderPage(target, pdf, width) {
    const page = await pdf.getPage(Number(target.dataset.page));
    const natural = page.getViewport({ scale: 1 });
    const height = (width * natural.height) / natural.width;
    const ratio = Math.min(devicePixelRatio || 1, Math.sqrt(MAX_CANVAS_PIXELS / (width * height)));
    const viewport = page.getViewport({ scale: (width / natural.width) * ratio });
    const canvas = document.createElement("canvas");
    canvas.width = Math.floor(viewport.width);
    canvas.height = Math.floor(viewport.height);
    target.style.height = `${height}px`;
    target.replaceChildren(canvas);
    await page.render({ canvas, viewport }).promise;
    canvas.dataset.rendered = "true";
  }

  async #downloadLink() {
    this.#click(await this.#signedUrl(this.#document, "download"));
    this.#log("Download A ausgelöst. Kam die Datei an, und stimmt der Name?");
  }

  async #downloadBlob() {
    const response = await fetch(await this.#signedUrl(this.#document, "download"));
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const url = URL.createObjectURL(await response.blob());
    this.#click(url, `${this.#document.title}.pdf`);
    // The Android app reads the blob after the click, so do not revoke it at once.
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
    this.#log("Download B ausgelöst. Kam die Datei an, und stimmt der Name?");
  }

  // Both apps start a download for links that carry the download attribute.
  #click(href, name = "") {
    const link = document.createElement("a");
    link.href = href;
    link.download = name;
    this.shadowRoot.append(link);
    link.click();
    link.remove();
  }

  async #showNative() {
    this.#closePdf();
    const frame = document.createElement("iframe");
    frame.src = await this.#signedUrl(this.#document, "preview");
    this.#$(".pages").replaceChildren(frame);
    this.#log("Anzeige ohne PDF.js: Ist das PDF sichtbar?");
  }
}

customElements.define("paperless-documents-panel", PaperlessDocumentsPanel);
