// 存档：优先 localStorage；不可用（如沙盒 iframe）时退回内存，只在本次会话内保存。
const KEY = 'jiayuan-feichi-save-v1';
export function createSave(storage) {
  let mem = null, persistent = true;
  try { storage = storage === undefined ? globalThis.localStorage : storage; storage.setItem(KEY + '-t', '1'); storage.removeItem(KEY + '-t'); }
  catch { persistent = false; }
  const fresh = () => ({ money: 0, done: [], best: {} });
  const load = () => {
    if (!persistent) return mem || (mem = fresh());
    try { return { ...fresh(), ...JSON.parse(storage.getItem(KEY) || '{}') }; } catch { return fresh(); }
  };
  const save = (d) => { mem = d; if (persistent) try { storage.setItem(KEY, JSON.stringify(d)); } catch { persistent = false; } };
  return { load, save, get persistent() { return persistent; }, reset: () => save(fresh()) };
}
