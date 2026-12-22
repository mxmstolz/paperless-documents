import { LitElement, css, html, nothing } from "lit";
import { mdiArrowLeft, mdiDownload, mdiMagnifyMinusOutline, mdiMagnifyPlusOutline } from "@mdi/js";
import { download } from "./download.js";
import { errorText } from "./i18n.js";
import "./pdf-viewer.js";
import { icon, shared, tagStyle } from "./styles.js";

/** One document: its file, what it is filed under, and the download. */
class PaperlessDocumentView extends LitElement {
  static properties = {
    hass: { attribute: false },
    t: { attribute: false },
    entryId: { attribute: false },
    documentId: { attribute: false },
    /** Already known from the list; loaded otherwise. */
    document: { attribute: false },
    labels: { attribute: false },
    formatDate: { attribute: false },
    _document: { state: true },
    _source: { state: true },
    _text: { state: true },
    _position: { state: true },
    _loading: { state: true },
    _downloading: { state: true },
    _problem: { state: true },
    _retry: { state: true },
  };

  #opened = 0;

  shouldUpdate(changed) {
    return !(changed.size === 1 && changed.has("hass") && changed.get("hass"));
  }

  updated(changed) {
    if (changed.has("entryId") || changed.has("documentId")) this.#open();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    this.#opened++;
  }

  async #open() {
    const opened = ++this.#opened;
    const current = () => opened === this.#opened;
    this._document = this.document;
    this._source = this._text = this._position = this._problem = undefined;
    this._retry = false;
    this._loading = true;
    try {
      this._document ??= await this.hass.callWS({
        type: "paperless_documents/document",
        entry_id: this.entryId,
        document_id: this.documentId,
      });
      if (!current()) return;
      const { preview } = this._document;
      if (!preview) {
        this._problem = this.t("no_preview");
      } else {
        const url = await this.#signedUrl("preview");
        if (!current()) return;
        await this.#show(preview, url, current);
      }
    } catch (err) {
      if (!current()) return;
      if (err?.name === "PasswordException") {
        this._problem = this.t("error_password");
      } else if (err?.code) {
        this._problem = errorText(this.t, err);
        this._retry = true;
      } else {
        console.error("Paperless Documents:", err);
        this._problem = this.t("error_preview");
        this._retry = true;
      }
    }
    if (current()) this._loading = false;
  }

  async #show(preview, url, current) {
    if (preview === "image") {
      this._source = url;
    } else if (preview === "text") {
      const response = await fetch(url);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const text = await response.text();
      if (current()) this._text = text;
    } else {
      await this.updateComplete;
      await this.renderRoot.querySelector("paperless-pdf-viewer").open(url);
    }
  }

  async #signedUrl(kind) {
    const { path } = await this.hass.callWS({
      type: "auth/sign_path",
      path: `/api/paperless_documents/${this.entryId}/${this.documentId}/${kind}`,
      expires: 300,
    });
    return new URL(path, location.origin).href;
  }

  async #download() {
    this._downloading = true;
    let message;
    try {
      const name = await download(
        await this.#signedUrl("download"),
        `${this._document?.title || this.documentId}.pdf`
      );
      if (name) message = this.t("download_started", { name });
    } catch (err) {
      console.error("Paperless Documents:", err);
      message = this.t("download_failed");
    }
    this._downloading = false;
    if (message) {
      this.dispatchEvent(
        new CustomEvent("hass-notification", {
          detail: { message },
          bubbles: true,
          composed: true,
        })
      );
    }
  }

  #zoom(factor) {
    this.renderRoot.querySelector("paperless-pdf-viewer").zoomBy(factor);
  }

  render() {
    const { t } = this;
    const doc = this._document;
    const isPdf = doc?.preview === "pdf" && !this._problem;
    return html`
      <header>
        <button class="icon-button" aria-label=${t("back")}
          @click=${() => this.dispatchEvent(new CustomEvent("close-document"))}>
          ${icon(mdiArrowLeft)}
        </button>
        <h1>${doc?.title ?? ""}</h1>
        <button class="icon-button download" ?disabled=${this._downloading || !doc}
          aria-label=${this._downloading ? t("downloading") : t("download")}
          title=${t("download")} @click=${this.#download}>
          ${icon(mdiDownload)}
        </button>
      </header>
      ${doc ? this.#renderDetails(doc) : nothing}
      <div class="progress ${this._loading || this._downloading ? "active" : ""}"></div>
      <div class="content">
        ${this._problem
          ? html`<div class="message" role="alert">
              <p>${this._problem}</p>
              ${this._retry
                ? html`<button class="button" @click=${this.#open}>${t("retry")}</button>`
                : nothing}
            </div>`
          : nothing}
        ${this._source ? html`<div class="image"><img src=${this._source} alt=${doc.title} /></div>` : nothing}
        ${this._text !== undefined ? html`<pre>${this._text}</pre>` : nothing}
        <paperless-pdf-viewer ?hidden=${!isPdf}
          @page-change=${(ev) => (this._position = ev.detail)}></paperless-pdf-viewer>
        ${isPdf && this._position
          ? html`<div class="controls">
              <button class="icon-button" aria-label=${t("zoom_out")} @click=${() => this.#zoom(1 / 1.4)}>
                ${icon(mdiMagnifyMinusOutline)}
              </button>
              <span>${t("page", this._position)}</span>
              <button class="icon-button" aria-label=${t("zoom_in")} @click=${() => this.#zoom(1.4)}>
                ${icon(mdiMagnifyPlusOutline)}
              </button>
            </div>`
          : nothing}
      </div>
    `;
  }

  #renderDetails(doc) {
    const { t, labels } = this;
    const name = (kind, id) => labels[kind].find((label) => label.id === id)?.name;
    const tags = labels.tags.filter(({ id }) => doc.tags.includes(id));
    const rows = [
      [t("created"), this.formatDate(doc.created)],
      [t("correspondent"), name("correspondents", doc.correspondent)],
      [t("document_type"), name("document_types", doc.document_type)],
      [
        t("tags"),
        tags.length
          ? tags.map((tag) => html`<span class="tag" style=${tagStyle(tag)}>${tag.name}</span> `)
          : undefined,
      ],
    ];
    return html`<details>
      <summary>${t("details")}</summary>
      <p>${doc.title}</p>
      <dl>
        ${rows.map(([label, value]) => (value ? html`<dt>${label}</dt><dd>${value}</dd>` : nothing))}
      </dl>
    </details>`;
  }

  static styles = [
    shared,
    css`
      :host { display: flex; flex-direction: column; height: 100%; min-height: 0; }
      details {
        flex: none; max-height: 50%; overflow: auto; background: var(--card-background-color);
        border-bottom: 1px solid var(--divider-color);
      }
      summary { padding: 0 16px; line-height: 44px; cursor: pointer; }
      details p { margin: 0; padding: 0 16px 8px; font-weight: 500; overflow-wrap: anywhere; }
      dl { display: grid; grid-template-columns: auto 1fr; gap: 6px 16px; margin: 0; padding: 0 16px 16px; }
      dt { color: var(--secondary-text-color); }
      dd { margin: 0; overflow-wrap: anywhere; }
      .content { flex: 1; min-height: 0; position: relative; display: flex; flex-direction: column; }
      paperless-pdf-viewer, .image, pre { flex: 1; min-height: 0; }
      .image, pre { overflow: auto; margin: 0; padding: 12px; }
      .image img { display: block; max-width: 100%; margin: 0 auto; }
      pre { white-space: pre-wrap; overflow-wrap: anywhere; font-size: 14px; }
      .controls {
        position: absolute; left: 50%; bottom: 12px; transform: translateX(-50%);
        display: flex; align-items: center; white-space: nowrap; border-radius: 24px;
        background: var(--card-background-color); color: var(--primary-text-color);
        box-shadow: 0 2px 8px rgb(0 0 0 / 35%); font-size: 14px;
      }
    `,
  ];
}

customElements.define("paperless-document-view", PaperlessDocumentView);
