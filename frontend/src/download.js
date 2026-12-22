/** Return the file name of a Content-Disposition header, or undefined. */
export function fileName(disposition) {
  const encoded = /filename\*=utf-8''([^;]+)/i.exec(disposition ?? "")?.[1];
  if (encoded) {
    try {
      return decodeURIComponent(encoded.trim());
    } catch {
      // Fall through to the plain name.
    }
  }
  return /filename="([^"]+)"/i.exec(disposition ?? "")?.[1];
}

/** Return the function that sends a message to the Android app, or undefined elsewhere. */
export function androidBus(scope = globalThis) {
  if (typeof scope.externalAppV2?.postMessage === "function") {
    return (payload) =>
      scope.externalAppV2.postMessage(JSON.stringify({ type: "externalBus", payload }));
  }
  if (typeof scope.externalApp?.externalBus === "function") {
    return (payload) => scope.externalApp.externalBus(JSON.stringify(payload));
  }
  return undefined;
}

/**
 * Save a file on the device. Returns its name where the file is known to be complete,
 * and undefined where the browser takes over the download and reports on it itself.
 */
export async function download(url, fallbackName) {
  const send = androidBus();
  if (!send) {
    // The iPhone app and browsers download links that carry this attribute, and
    // take the name from the response.
    const link = document.createElement("a");
    link.href = url;
    link.download = "";
    document.body.append(link);
    link.click();
    link.remove();
    return undefined;
  }

  // The Android app fails to download such links, and names blobs after their random
  // address. This is the message it sends to itself for a blob, with the right name.
  const response = await fetch(url);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const filename = (fileName(response.headers.get("Content-Disposition")) ?? fallbackName)
    .replace(/[\\/:*?"<>|]/g, "_");
  const data = await readAsDataUrl(await response.blob());
  send({ type: "handleBlob", data, filename });
  return filename;
}

function readAsDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}
