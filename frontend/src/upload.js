/** Hand a file over to Paperless and return the id of the task that processes it. */
export async function upload(hass, entryId, file) {
  const response = await hass.fetchWithAuth(`/api/paperless_documents/${entryId}/upload`, {
    method: "POST",
    headers: { "X-File-Name": encodeURIComponent(file.name) },
    body: file,
  });
  const answer = await response.json();
  if (!response.ok) throw answer; // Has a code, like the errors of WebSocket commands.
  return answer.task_id;
}

/**
 * Wait for Paperless to process an upload. Returns "success" or "failure", and undefined
 * if that takes too long, cannot be found out, or nobody is waiting any more.
 */
export async function processed(hass, entryId, taskId, isWaiting, pause = 2000, tries = 150) {
  for (let i = 0; i < tries; i++) {
    await new Promise((resolve) => setTimeout(resolve, pause));
    if (!isWaiting()) return undefined;
    const { status } = await hass.callWS({
      type: "paperless_documents/upload_status",
      entry_id: entryId,
      task_id: taskId,
    });
    if (status === "unknown") return undefined;
    if (status !== "pending") return status;
  }
  return undefined;
}
