export const NO_FILTERS = Object.freeze({
  tags: [],
  correspondent: "",
  document_type: "",
  storage_path: "",
  created_from: "",
  created_to: "",
});

/** Count the filters that are set, for the badge on the filter button. */
export function countFilters(filters) {
  return (
    filters.tags.length +
    (filters.correspondent ? 1 : 0) +
    (filters.document_type ? 1 : 0) +
    (filters.storage_path ? 1 : 0) +
    (filters.created_from || filters.created_to ? 1 : 0)
  );
}

/** Build the search message; only what is set is sent. */
export function searchMessage(entryId, text, inbox, filters, page) {
  const message = { type: "paperless_documents/search", entry_id: entryId, page };
  if (text.trim()) message.text = text.trim();
  if (inbox) message.inbox = true;
  if (filters.tags.length) message.tags = filters.tags;
  if (filters.correspondent) message.correspondent = Number(filters.correspondent);
  if (filters.document_type) message.document_type = Number(filters.document_type);
  if (filters.storage_path) message.storage_path = Number(filters.storage_path);
  if (filters.created_from) message.created_from = filters.created_from;
  if (filters.created_to) message.created_to = filters.created_to;
  return message;
}

/** Split the part of the address behind /paperless into connection and document. */
export function parsePath(path) {
  const [entryId, documentId] = (path ?? "").split("/").filter(Boolean);
  return {
    entryId,
    documentId: /^\d+$/.test(documentId ?? "") ? Number(documentId) : undefined,
  };
}
