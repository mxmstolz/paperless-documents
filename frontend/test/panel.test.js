import assert from "node:assert/strict";
import { test } from "node:test";
import { androidBus, fileName } from "../src/download.js";
import { errorText, texts, translator } from "../src/i18n.js";
import { NO_FILTERS, countFilters, parsePath, searchMessage } from "../src/query.js";
import { processed, upload } from "../src/upload.js";

test("both languages have the same texts and placeholders", () => {
  assert.deepEqual(Object.keys(texts.de).sort(), Object.keys(texts.en).sort());
  for (const [key, text] of Object.entries(texts.en)) {
    const placeholders = (value) => (value.match(/\{\w+\}/g) ?? []).sort();
    assert.deepEqual(placeholders(texts.de[key]), placeholders(text), key);
  }
});

test("the language of Home Assistant decides, with English as fallback", () => {
  assert.equal(translator("de-CH")("inbox"), "Posteingang");
  assert.equal(translator("fr")("inbox"), "Inbox");
  assert.equal(translator(undefined)("page", { page: 2, pages: 9 }), "Page 2 of 9");
});

test("unknown errors get a general text", () => {
  const t = translator("en");
  assert.equal(errorText(t, { code: "cannot_connect" }), t("error_cannot_connect"));
  assert.equal(errorText(t, { code: "strange" }), t("error_unknown"));
  assert.equal(errorText(t, undefined), t("error_unknown"));
});

test("file names keep their umlauts", () => {
  assert.equal(
    fileName(`attachment; filename="Muller.pdf"; filename*=utf-8''M%C3%BCller%20%E2%80%93%20A.pdf`),
    "Müller – A.pdf"
  );
  assert.equal(fileName('attachment; filename="Rechnung.pdf"'), "Rechnung.pdf");
  assert.equal(fileName(`attachment; filename="a.pdf"; filename*=utf-8''%E0%A4%A`), "a.pdf");
  assert.equal(fileName(null), undefined);
});

test("messages reach old and new versions of the Android app", () => {
  const sent = [];
  androidBus({ externalAppV2: { postMessage: (m) => sent.push(JSON.parse(m)) } })({ type: "x" });
  androidBus({ externalApp: { externalBus: (m) => sent.push(JSON.parse(m)) } })({ type: "x" });
  assert.deepEqual(sent, [{ type: "externalBus", payload: { type: "x" } }, { type: "x" }]);
  assert.equal(androidBus({}), undefined);
});

test("only filters that are set are sent", () => {
  assert.deepEqual(searchMessage("e", "  ", false, NO_FILTERS, 1), {
    type: "paperless_documents/search",
    entry_id: "e",
    page: 1,
  });
  const filters = {
    tags: [1, 2],
    correspondent: "3",
    document_type: "4",
    storage_path: "5",
    created_from: "2026-01-01",
    created_to: "2026-02-01",
  };
  assert.deepEqual(searchMessage("e", " Strom ", true, filters, 2), {
    type: "paperless_documents/search",
    entry_id: "e",
    page: 2,
    text: "Strom",
    inbox: true,
    tags: [1, 2],
    correspondent: 3,
    document_type: 4,
    storage_path: 5,
    created_from: "2026-01-01",
    created_to: "2026-02-01",
  });
  assert.equal(countFilters(filters), 6);
  assert.equal(countFilters(NO_FILTERS), 0);
});

test("the address names connection and document", () => {
  assert.deepEqual(parsePath("/abc/12"), { entryId: "abc", documentId: 12 });
  assert.deepEqual(parsePath("/abc"), { entryId: "abc", documentId: undefined });
  assert.deepEqual(parsePath("/abc/x1"), { entryId: "abc", documentId: undefined });
  assert.deepEqual(parsePath(undefined), { entryId: undefined, documentId: undefined });
});

test("an upload names the file and reports why it failed", async () => {
  const calls = [];
  const hass = (ok, answer) => ({
    fetchWithAuth: async (...args) => {
      calls.push(args);
      return { ok, json: async () => answer };
    },
  });
  const file = { name: "Müller.pdf" };
  assert.equal(await upload(hass(true, { task_id: "t" }), "e", file), "t");
  assert.equal(calls[0][0], "/api/paperless_documents/e/upload");
  assert.equal(calls[0][1].headers["X-File-Name"], "M%C3%BCller.pdf");
  assert.equal(calls[0][1].body, file);
  await assert.rejects(upload(hass(false, { code: "upload_rejected" }), "e", file), {
    code: "upload_rejected",
  });
});

test("waiting for an upload ends with its result, or when nobody waits", async () => {
  const wait = (answers, waiting = () => true) =>
    processed({ callWS: async () => ({ status: answers.shift() }) }, "e", "t", waiting, 0, 3);
  assert.equal(await wait(["pending", "success"]), "success");
  assert.equal(await wait(["failure"]), "failure");
  assert.equal(await wait(["unknown", "success"]), undefined);
  assert.equal(await wait(["pending", "pending", "pending", "success"]), undefined);
  assert.equal(await wait(["success"], () => false), undefined);
});
