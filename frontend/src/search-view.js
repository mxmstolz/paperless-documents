import { LitElement, css, html, nothing } from "lit";
import { repeat } from "lit/directives/repeat.js";
import { mdiClose, mdiFilterVariant, mdiInbox, mdiMagnify, mdiMenu, mdiUpload } from "@mdi/js";
import { errorText } from "./i18n.js";
import { NO_FILTERS, countFilters, searchMessage } from "./query.js";
import { icon, shared, tagStyle } from "./styles.js";
import { processed, upload } from "./upload.js";

const TYPING_PAUSE = 350;

/** Search field, filters and the list of documents of one connection. */
class PaperlessSearchView extends LitElement {
  static properties = {
    hass: { attribute: false },
    showMenu: { attribute: false },
    t: { attribute: false },
    connections: { attribute: false },
    entryId: { attribute: false },
    canUpload: { attribute: false },
    labels: { attribute: false },
    formatDate: { attribute: false },
    _text: { state: true },
    _inbox: { state: true },
    _filters: { state: true },
    _showFilters: { state: true },
    _documents: { state: true },
    _count: { state: true },
    _hasMore: { state: true },
    _loading: { state: true },
    _uploading: { state: true },
    _error: { state: true },
  };

  #page = 1;
  #search = 0;
  #timer;

  constructor() {
    super();
    this._showFilters = false;
    this.#clear();
  }

  // Home Assistant replaces hass on every state change, which changes nothing here.
  shouldUpdate(changed) {
    return !(changed.size === 1 && changed.has("hass") && changed.get("hass"));
  }

  willUpdate(changed) {
    if (changed.has("entryId") && this.entryId) {
      this.#clear();
      this.#load(1);
    }
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    clearTimeout(this.#timer);
  }

  #clear() {
    clearTimeout(this.#timer);
    this._text = "";
    this._inbox = false;
    this._filters = NO_FILTERS;
    this._documents = undefined;
    this._count = 0;
    this._hasMore = false;
    this._error = undefined;
  }

  async #load(page) {
    clearTimeout(this.#timer);
    const search = ++this.#search;
    this._loading = true;
    this._error = undefined;
    try {
      const result = await this.hass.callWS(
        searchMessage(this.entryId, this._text, this._inbox, this._filters, page)
      );
      if (search !== this.#search) return; // A newer search is under way.
      const known = page === 1 ? [] : this._documents;
      const ids = new Set(known.map(({ id }) => id));
      this._documents = [...known, ...result.documents.filter(({ id }) => !ids.has(id))];
      this._count = result.count;
      this._hasMore = result.has_more;
      this.#page = page;
    } catch (err) {
      if (search !== this.#search) return;
      this._error = err;
      if (page === 1) this._documents = undefined;
    }
    this._loading = false;
  }

  #typed(ev) {
    this._text = ev.target.value;
    clearTimeout(this.#timer);
    this.#timer = setTimeout(() => this.#load(1), TYPING_PAUSE);
  }

  #filter(change) {
    this._filters = { ...this._filters, ...change };
    this.#load(1);
  }

  async #upload(file) {
    const { hass, entryId, t } = this;
    const values = { name: file.name };
    let status;
    this._uploading = true;
    try {
      const taskId = await upload(hass, entryId, file);
      this._uploading = false;
      this.#notify(t("upload_done", values));
      status = await processed(hass, entryId, taskId, () => this.isConnected);
    } catch (err) {
      console.error("Paperless Documents:", err);
      // Once handed over, only the news about the progress is missing.
      if (this._uploading) this.#notify(`${t("upload_failed", values)} ${errorText(t, err)}`);
      this._uploading = false;
    }
    if (status === "failure") this.#notify(t("upload_not_processed", values));
    if (status === "success") {
      this.#notify(t("upload_processed", values));
      if (entryId === this.entryId) this.#load(1);
    }
  }

  #notify(message) {
    this.dispatchEvent(
      new CustomEvent("hass-notification", {
        detail: { message, duration: 8000 },
        bubbles: true,
        composed: true,
      })
    );
  }

  #open(document) {
    this.dispatchEvent(new CustomEvent("open-document", { detail: document }));
  }

  render() {
    const { t } = this;
    const active = countFilters(this._filters);
    const searching = Boolean(this._text.trim() || this._inbox || active);
    return html`
      <header>
        ${this.showMenu
          ? html`<button class="icon-button menu" aria-label=${t("menu")} @click=${() =>
              this.dispatchEvent(
                new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })
              )}>
              ${icon(mdiMenu)}
            </button>`
          : nothing}
        <h1>Paperless</h1>
        ${this.connections.length > 1
          ? html`<select class="connection" aria-label=${t("connection")}
              @change=${(ev) =>
                this.dispatchEvent(
                  new CustomEvent("select-connection", { detail: ev.target.value })
                )}>
              ${this.connections.map(
                ({ entry_id, title }) =>
                  html`<option value=${entry_id} .selected=${entry_id === this.entryId}>${title}</option>`
              )}
            </select>`
          : nothing}
        ${this.canUpload
          ? html`<button class="icon-button upload" ?disabled=${this._uploading}
                aria-label=${t(this._uploading ? "uploading" : "upload")} title=${t("upload")}
                @click=${() => this.renderRoot.querySelector("input[type=file]").click()}>
                ${icon(mdiUpload)}
              </button>
              <input type="file" hidden @change=${(ev) => {
                const [file] = ev.target.files;
                ev.target.value = ""; // Or choosing the same file again does nothing.
                if (file) this.#upload(file);
              }} />`
          : nothing}
      </header>
      <div class="bar">
        <form role="search" @submit=${(ev) => {
          ev.preventDefault();
          ev.target.querySelector("input").blur();
          this.#load(1);
        }}>
          ${icon(mdiMagnify)}
          <input type="search" enterkeyhint="search" autocomplete="off" maxlength="500"
            placeholder=${t("search")} aria-label=${t("search")}
            .value=${this._text} @input=${this.#typed} />
        </form>
        <div class="chips">
          <button class="chip" aria-pressed=${this._inbox} @click=${() => {
            this._inbox = !this._inbox;
            this.#load(1);
          }}>
            ${icon(mdiInbox)}${t("inbox")}
          </button>
          <button class="chip" aria-expanded=${this._showFilters}
            aria-pressed=${active > 0}
            @click=${() => (this._showFilters = !this._showFilters)}>
            ${icon(mdiFilterVariant)}${t("filters")}${active ? ` (${active})` : ""}
          </button>
          ${active
            ? html`<button class="chip plain" @click=${() => this.#filter(NO_FILTERS)}>
                ${t("clear_filters")}
              </button>`
            : nothing}
        </div>
        ${this._showFilters ? this.#renderFilters() : nothing}
      </div>
      <div class="progress ${this._loading || this._uploading ? "active" : ""}"></div>
      <main aria-busy=${this._loading}>
        ${this._documents ? this.#renderDocuments(searching) : nothing}
        ${this._error
          ? html`<div class="message" role="alert">
              <p>${errorText(t, this._error)}</p>
              <button class="button" @click=${() =>
                this.#load(this._documents ? this.#page + 1 : 1)}>${t("retry")}</button>
            </div>`
          : nothing}
      </main>
    `;
  }

  #renderFilters() {
    const { t, labels } = this;
    const { tags, correspondent, document_type, storage_path, created_from, created_to } =
      this._filters;
    const chosen = labels.tags.filter(({ id }) => tags.includes(id));
    const select = (name, options, value) => html`
      <label>${t(name)}
        <select @change=${(ev) => this.#filter({ [name]: ev.target.value })}>
          <option value="" .selected=${!value}>${t("all")}</option>
          ${options.map(
            ({ id, name: label }) =>
              html`<option value=${id} .selected=${String(id) === value}>${label}</option>`
          )}
        </select>
      </label>`;
    return html`
      <div class="filters">
        ${select("correspondent", labels.correspondents, correspondent)}
        ${select("document_type", labels.document_types, document_type)}
        ${select("storage_path", labels.storage_paths, storage_path)}
        <label>${t("tags")}
          <select .value=${""} @change=${(ev) => {
            const id = Number(ev.target.value);
            ev.target.value = "";
            if (id) this.#filter({ tags: [...tags, id] });
          }}>
            <option value="">${t("add_tag")}</option>
            ${labels.tags
              .filter(({ id }) => !tags.includes(id))
              .map(({ id, name }) => html`<option value=${id}>${name}</option>`)}
          </select>
        </label>
        <div class="dates">
          <label>${t("from")}
            <input type="date" .value=${created_from} max=${created_to || nothing}
              @change=${(ev) => this.#filter({ created_from: ev.target.value })} />
          </label>
          <label>${t("to")}
            <input type="date" .value=${created_to} min=${created_from || nothing}
              @change=${(ev) => this.#filter({ created_to: ev.target.value })} />
          </label>
        </div>
        ${chosen.length
          ? html`<div class="chosen">
              ${chosen.map(
                (tag) => html`<button class="tag" style=${tagStyle(tag)}
                  aria-label=${t("remove_tag", { name: tag.name })}
                  @click=${() => this.#filter({ tags: tags.filter((id) => id !== tag.id) })}>
                  ${tag.name}${icon(mdiClose)}
                </button>`
              )}
            </div>`
          : nothing}
      </div>
    `;
  }

  #renderDocuments(searching) {
    const { t, labels } = this;
    if (!this._documents.length) {
      return html`<div class="message"><p>${t("no_results")}</p></div>`;
    }
    // Keyed, or a row would briefly show the thumbnail of the document it held before.
    return html`
      <h2>
        ${t(searching ? "results" : "newest")}
        <small>${this._count === 1 ? t("count_one") : t("count_many", { count: this._count })}</small>
      </h2>
      <ul>
        ${repeat(this._documents, ({ id }) => id, (doc) => {
          const correspondent = labels.correspondents.find(({ id }) => id === doc.correspondent);
          const tags = labels.tags.filter(({ id }) => doc.tags.includes(id));
          return html`<li>
            <button class="document" @click=${() => this.#open(doc)}>
              <img src=${doc.thumbnail} alt="" loading="lazy" />
              <span class="text">
                <span class="title">${doc.title}</span>
                <span class="meta">${this.formatDate(doc.created)}${correspondent
                  ? ` · ${correspondent.name}`
                  : ""}</span>
                <span class="tags">${tags.map(
                  (tag) => html`<span class="tag" style=${tagStyle(tag)}>${tag.name}</span>`
                )}</span>
              </span>
            </button>
          </li>`;
        })}
      </ul>
      ${this._hasMore && !this._error
        ? html`<div class="message">
            <button class="button" ?disabled=${this._loading}
              @click=${() => this.#load(this.#page + 1)}>${t("load_more")}</button>
          </div>`
        : nothing}
    `;
  }

  static styles = [
    shared,
    css`
      :host { display: flex; flex-direction: column; height: 100%; min-height: 0; }
      .connection {
        max-width: 45%; min-height: 40px; padding: 0 8px; margin-right: 8px; font: inherit;
        color: inherit; background: transparent; border: 1px solid currentColor; border-radius: 8px;
      }
      .connection option { color: initial; background: initial; }
      .bar {
        flex: none; padding: 12px 12px 8px; max-height: 70%; overflow: auto;
        background: var(--card-background-color); border-bottom: 1px solid var(--divider-color);
      }
      .bar > * { max-width: 1100px; margin-inline: auto; }
      form {
        display: flex; align-items: center; gap: 8px; padding: 0 12px; border-radius: 24px;
        background: var(--secondary-background-color); color: var(--secondary-text-color);
      }
      form:focus-within { outline: 2px solid var(--primary-color); }
      /* Anything below 16px makes the iPhone zoom into the page. */
      input, .filters select {
        min-height: 48px; min-width: 0; font: inherit; font-size: 16px;
        color: var(--primary-text-color);
      }
      form input { flex: 1; border: 0; outline: 0; background: none; appearance: none; }
      .chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
      .chip {
        display: inline-flex; align-items: center; gap: 6px; min-height: 40px; padding: 0 14px;
        border: 1px solid var(--divider-color); border-radius: 20px; background: none;
        color: var(--primary-text-color);
      }
      .chip svg { width: 18px; height: 18px; }
      .chip[aria-pressed="true"] {
        background: var(--primary-color); border-color: var(--primary-color);
        color: var(--text-primary-color, #fff);
      }
      .chip.plain { border-color: transparent; color: var(--primary-color); }
      .filters {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr));
        gap: 8px 12px; margin-top: 8px;
      }
      .filters label { display: grid; gap: 2px; font-size: 13px; color: var(--secondary-text-color); }
      .filters select, .filters input {
        width: 100%; min-height: 44px; padding: 0 8px; border-radius: 8px;
        border: 1px solid var(--divider-color); background: var(--primary-background-color);
      }
      .dates { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
      .chosen { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 8px; }
      .chosen .tag { min-height: 36px; padding: 0 12px; border-radius: 18px; font-size: 14px; }
      .chosen svg { width: 16px; height: 16px; }
      main { flex: 1; min-height: 0; overflow: auto; }
      h2 {
        display: flex; justify-content: space-between; align-items: baseline; gap: 12px;
        max-width: 1124px; margin: 0 auto; padding: 16px 16px 8px; font-size: 16px; font-weight: 500;
      }
      small { font-weight: 400; font-size: 13px; color: var(--secondary-text-color); }
      ul {
        display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr));
        gap: 8px; max-width: 1124px; margin: 0 auto; padding: 0 12px 16px; list-style: none;
      }
      .document {
        display: flex; gap: 12px; width: 100%; height: 100%; padding: 10px; text-align: left;
        color: var(--primary-text-color); background: var(--card-background-color);
        border: 1px solid var(--divider-color); border-radius: var(--ha-card-border-radius, 12px);
      }
      img {
        width: 60px; height: 80px; flex: none; object-fit: cover; object-position: top;
        background: #fff; border-radius: 4px; border: 1px solid var(--divider-color);
      }
      .text { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
      .title {
        display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2;
        overflow: hidden; overflow-wrap: anywhere; font-weight: 500; line-height: 1.35;
      }
      .meta { font-size: 13px; color: var(--secondary-text-color); overflow-wrap: anywhere; }
      .tags { display: flex; flex-wrap: wrap; gap: 4px; }
    `,
  ];
}

customElements.define("paperless-search-view", PaperlessSearchView);
