/* What the page keeps in this browser for itself: decisions by project, and the folder that was open last. The engine
   has a store of its own (worker.js). Where storage is blocked everything works, it is only not remembered. */

let opened = null;
function db() {
  if (!opened) {
    opened = new Promise((resolve, reject) => {
      const req = indexedDB.open("fontqa-page", 1);
      req.onupgradeneeded = () => { for (const s of ["projects", "handles"]) req.result.createObjectStore(s); };
      req.onsuccess = () => {
        req.result.onversionchange = () => { req.result.close(); opened = null; };
        resolve(req.result);
      };
      req.onerror = () => reject(req.error);
    });
    opened.catch(() => { opened = null; });
  }
  return opened;
}

async function ask(store, mode, how) {
  try {
    const tx = (await db()).transaction(store, mode);
    const r = how(tx.objectStore(store));
    return await new Promise((res, rej) => {
      if (mode === "readonly") r.onsuccess = () => res(r.result);
      else tx.oncomplete = () => res(true);
      tx.onerror = tx.onabort = () => rej(tx.error);
    });
  } catch (err) { return null; }
}
export const load = (store, key) => ask(store, "readonly", (s) => s.get(key));
export const save = (store, key, value) => ask(store, "readwrite", (s) => s.put(value, key));
export const forget = (store, key) => ask(store, "readwrite", (s) => s.delete(key));
