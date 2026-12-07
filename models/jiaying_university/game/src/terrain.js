// 地形高程：world.hm 为 Int16（厘米）的 base64 网格，第 0 行对应 y0；Z 与校园 GLB 一致。
export function decodeHeights(hm) {
  const bin = globalThis.atob(hm.b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const i16 = new Int16Array(bytes.buffer);
  const out = new Float32Array(i16.length);
  for (let i = 0; i < i16.length; i++) out[i] = i16[i] / 100;
  return out;
}

export function createTerrain(hm) {
  const H = hm.data || decodeHeights(hm);
  const { w, h, x0, y0, grid } = hm;
  const x1 = x0 + (w - 1) * grid, y1 = y0 + (h - 1) * grid;
  function height(x, y) {
    let fx = (x - x0) / grid, fy = (y - y0) / grid;
    fx = Math.min(Math.max(fx, 0), w - 1.0001); fy = Math.min(Math.max(fy, 0), h - 1.0001);
    const j = Math.floor(fx), i = Math.floor(fy), tx = fx - j, ty = fy - i;
    const a = H[i * w + j], b = H[i * w + j + 1], c = H[(i + 1) * w + j], d = H[(i + 1) * w + j + 1];
    return a * (1 - tx) * (1 - ty) + b * tx * (1 - ty) + c * (1 - tx) * ty + d * tx * ty;
  }
  const inBounds = (x, y, margin = 0) => x > x0 + margin && x < x1 - margin && y > y0 + margin && y < y1 - margin;
  return { height, inBounds, bounds: { x0, y0, x1, y1 } };
}
