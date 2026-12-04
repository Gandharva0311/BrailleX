/* IndexedDB Offline Storage & Sync Queue for BrailleX PWA */
window.OfflineDB = (function () {
  const DB_NAME = "braillex_offline_db";
  const DB_VERSION = 1;

  function openDB() {
    return new Promise((resolve, reject) => {
      if (!("indexedDB" in window)) {
        reject(new Error("IndexedDB not supported"));
        return;
      }
      const req = indexedDB.open(DB_NAME, DB_VERSION);
      req.onupgradeneeded = (e) => {
        const db = e.target.result;
        if (!db.objectStoreNames.contains("offline_history")) {
          db.createObjectStore("offline_history", { keyPath: "local_id", autoIncrement: true });
        }
        if (!db.objectStoreNames.contains("kv_store")) {
          db.createObjectStore("kv_store", { keyPath: "key" });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }

  async function saveOfflineTranslation(entry) {
    try {
      const db = await openDB();
      return await new Promise((resolve, reject) => {
        const tx = db.transaction("offline_history", "readwrite");
        tx.objectStore("offline_history").add({
          ...entry,
          synced: Boolean(entry.synced),
          created_at: entry.created_at || new Date().toISOString()
        });
        tx.oncomplete = () => resolve(true);
        tx.onerror = () => reject(tx.error);
      });
    } catch {
      return false;
    }
  }

  async function getOfflineHistory() {
    try {
      const db = await openDB();
      return await new Promise((resolve) => {
        const tx = db.transaction("offline_history", "readonly");
        const req = tx.objectStore("offline_history").getAll();
        req.onsuccess = () => resolve((req.result || []).reverse());
        req.onerror = () => resolve([]);
      });
    } catch {
      return [];
    }
  }

  async function getUnsyncedTranslations() {
    const all = await getOfflineHistory();
    return all.filter((item) => !item.synced);
  }

  async function markSynced(localId) {
    try {
      const db = await openDB();
      return await new Promise((resolve) => {
        const tx = db.transaction("offline_history", "readwrite");
        const store = tx.objectStore("offline_history");
        const getReq = store.get(localId);
        getReq.onsuccess = () => {
          const item = getReq.result;
          if (item) {
            item.synced = true;
            store.put(item);
          }
          resolve(true);
        };
        getReq.onerror = () => resolve(false);
      });
    } catch {
      return false;
    }
  }

  async function setKV(key, value) {
    try {
      const db = await openDB();
      const tx = db.transaction("kv_store", "readwrite");
      tx.objectStore("kv_store").put({ key, value });
    } catch { /* ignore */ }
  }

  async function getKV(key) {
    try {
      const db = await openDB();
      return await new Promise((resolve) => {
        const tx = db.transaction("kv_store", "readonly");
        const req = tx.objectStore("kv_store").get(key);
        req.onsuccess = () => resolve(req.result ? req.result.value : null);
        req.onerror = () => resolve(null);
      });
    } catch {
      return null;
    }
  }

  return { saveOfflineTranslation, getOfflineHistory, getUnsyncedTranslations, markSynced, setKV, getKV };
})();
