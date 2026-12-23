import { LitElement, css, html, nothing } from "lit";
import { mdiMenu } from "@mdi/js";
import "./document-view.js";
import { errorText, translator } from "./i18n.js";
import { parsePath } from "./query.js";
import "./search-view.js";
import { icon, shared } from "./styles.js";

const NO_LABELS = Object.freeze({
  tags: [],
  correspondents: [],
  document_types: [],
  storage_paths: [],
});

/**
 * The Paperless panel. Its address is /paperless/<connection>/<document>, so that the
 * back gesture of the phone leads from a document to the list.
 */
class PaperlessDocumentsPanel extends LitElement {
  static properties = {
    hass: { attribute: false },
    narrow: { attribute: false },
    route: { attribute: false },
    _connections: { state: true },
    _labels: { state: true },
    _error: { state: true },
  };

  #started = false;
  #labelsOf;
  #document;
  #language;
  #t = translator("en");
  #dates = new Intl.DateTimeFormat("en", { dateStyle: "medium" });

  constructor() {
    super();
    this._labels = NO_LABELS;
  }

  willUpdate() {
    if (!this.hass) return;
    const language = this.hass.locale?.language ?? this.hass.language ?? "en";
    if (language !== this.#language) {
      this.#language = language;
      this.#t = translator(language);
      this.#dates = new Intl.DateTimeFormat(language, { dateStyle: "medium" });
    }
    if (!this.#started) {
      this.#started = true;
      this.#loadConnections();
    }
    const entryId = this.#entryId;
    if (entryId && entryId !== this.#labelsOf) this.#loadLabels(entryId);
  }

  get #entryId() {
    const { entryId } = parsePath(this.route?.path);
    if (this._connections?.some(({ entry_id }) => entry_id === entryId)) return entryId;
    return (this._connections?.find(({ available }) => available) ?? this._connections?.[0])
      ?.entry_id;
  }

  async #loadConnections() {
    this._error = undefined;
    try {
      this._connections = await this.hass.callWS({ type: "paperless_documents/connections" });
    } catch (err) {
      this._error = err;
    }
  }

  // Without labels the documents can still be searched and read.
  async #loadLabels(entryId) {
    this.#labelsOf = entryId;
    this._labels = NO_LABELS;
    try {
      const labels = await this.hass.callWS({
        type: "paperless_documents/labels",
        entry_id: entryId,
      });
      if (this.#labelsOf === entryId) this._labels = labels;
    } catch (err) {
      console.error("Paperless Documents:", err);
    }
  }

  #navigate(path, replace = false) {
    const url = `${this.route.prefix}${path}`;
    if (replace) history.replaceState({ ...history.state }, "", url);
    else history.pushState({ paperlessDocument: true }, "", url);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace } }));
  }

  #open(ev) {
    this.#document = { entryId: this.#entryId, ...ev.detail };
    this.#navigate(`/${this.#entryId}/${ev.detail.id}`);
  }

  #close() {
    if (history.state?.paperlessDocument) history.back();
    else this.#navigate(`/${this.#entryId}`, true);
  }

  // The created date has no time; read as UTC, it could become the day before.
  #formatDate = (date) => {
    const [year, month, day] = date.slice(0, 10).split("-").map(Number);
    return this.#dates.format(new Date(year, month - 1, day));
  };

  render() {
    if (!this.hass) return nothing;
    const t = this.#t;
    const showMenu = this.narrow || this.hass.dockedSidebar === "always_hidden";
    if (!this._connections?.length) {
      const problem = this._error
        ? errorText(t, this._error)
        : this._connections && t("no_connection");
      return html`
        <header>
          ${showMenu
            ? html`<button class="icon-button" aria-label=${t("menu")} @click=${() =>
                this.dispatchEvent(
                  new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })
                )}>
                ${icon(mdiMenu)}
              </button>`
            : nothing}
          <h1>Paperless</h1>
        </header>
        <div class="progress ${problem ? "" : "active"}"></div>
        ${problem
          ? html`<div class="message">
              <p>${problem}</p>
              <button class="button" @click=${this.#loadConnections}>${t("retry")}</button>
            </div>`
          : nothing}
      `;
    }

    const entryId = this.#entryId;
    const route = parsePath(this.route?.path);
    // Document numbers only mean something within their own connection.
    const documentId = route.entryId === entryId ? route.documentId : undefined;
    const known = this.#document;
    // The list stays in place behind a document, with its results and scroll position.
    return html`
      <paperless-search-view ?hidden=${documentId !== undefined}
        .hass=${this.hass} .showMenu=${showMenu} .t=${t} .connections=${this._connections} .entryId=${entryId}
        .canUpload=${this._connections.find(({ entry_id }) => entry_id === entryId).can_upload}
        .labels=${this._labels} .formatDate=${this.#formatDate}
        @open-document=${this.#open}
        @select-connection=${(ev) => this.#navigate(`/${ev.detail}`, true)}>
      </paperless-search-view>
      ${documentId !== undefined
        ? html`<paperless-document-view
            .hass=${this.hass} .t=${t} .entryId=${entryId} .documentId=${documentId}
            .document=${known?.id === documentId && known.entryId === entryId ? known : undefined}
            .labels=${this._labels} .formatDate=${this.#formatDate}
            @close-document=${this.#close}>
          </paperless-document-view>`
        : nothing}
    `;
  }

  static styles = [
    shared,
    css`
      /* Home Assistant gives panels no height, and pads them by the safe areas. */
      :host {
        display: flex; flex-direction: column; overflow: hidden;
        height: calc(100dvh - var(--safe-area-inset-top, 0px) - var(--safe-area-inset-bottom, 0px));
        background: var(--primary-background-color); color: var(--primary-text-color);
        font-family: var(--ha-font-family-body, Roboto, sans-serif);
      }
      paperless-search-view, paperless-document-view { flex: 1; min-height: 0; }
    `,
  ];
}

customElements.define("paperless-documents-panel", PaperlessDocumentsPanel);
