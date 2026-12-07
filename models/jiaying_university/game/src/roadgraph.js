// 路网图：最近节点查询与 A* 寻路（默认只走车行道）。
export function buildGraph(g) {
  const N = g.nodes.length, adj = Array.from({ length: N }, () => []);
  for (const [a, b, len, drive] of g.edges) { adj[a].push([b, len, drive]); adj[b].push([a, len, drive]); }
  const main = new Set(g.main || []);
  const CELL = 30, grid = new Map(), k = (i, j) => i * 100003 + j;
  g.nodes.forEach(([x, y], i) => { const kk = k(Math.floor(x / CELL), Math.floor(y / CELL)); (grid.get(kk) || grid.set(kk, []).get(kk)).push(i); });

  // 最近节点；mainOnly = 只在车行主网中找（保证互相可达）
  function nearest(x, y, mainOnly = true) {
    let best = -1, bd = Infinity;
    for (let r = 0; r < 40 && best < 0; r++) {
      const ci = Math.floor(x / CELL), cj = Math.floor(y / CELL);
      for (let i = ci - r; i <= ci + r; i++) for (let j = cj - r; j <= cj + r; j++) {
        if (Math.max(Math.abs(i - ci), Math.abs(j - cj)) !== r) continue;
        for (const n of grid.get(k(i, j)) || []) {
          if (mainOnly && !main.has(n)) continue;
          const d = Math.hypot(g.nodes[n][0] - x, g.nodes[n][1] - y); if (d < bd) { bd = d; best = n; }
        }
      }
      if (best >= 0) { // 多看一圈，防止网格边缘漏掉更近的点
        const ci2 = Math.floor(x / CELL), cj2 = Math.floor(y / CELL), r2 = r + 1;
        for (let i = ci2 - r2; i <= ci2 + r2; i++) for (let j = cj2 - r2; j <= cj2 + r2; j++)
          for (const n of grid.get(k(i, j)) || []) {
            if (mainOnly && !main.has(n)) continue;
            const d = Math.hypot(g.nodes[n][0] - x, g.nodes[n][1] - y); if (d < bd) { bd = d; best = n; }
          }
      }
    }
    return best;
  }

  function path(a, b, driveOnly = true) {
    if (a < 0 || b < 0) return null;
    if (a === b) return [a];
    const G = new Float64Array(N).fill(Infinity), prev = new Int32Array(N).fill(-1), closed = new Uint8Array(N);
    const h = (n) => Math.hypot(g.nodes[n][0] - g.nodes[b][0], g.nodes[n][1] - g.nodes[b][1]);
    const open = [[h(a), a]]; G[a] = 0;
    while (open.length) {
      // 小顶堆
      const [, u] = popMin(open);
      if (u === b) break;
      if (closed[u]) continue; closed[u] = 1;
      for (const [v, len, drive] of adj[u]) {
        if (driveOnly && !drive) continue;
        const ng = G[u] + len;
        if (ng < G[v]) { G[v] = ng; prev[v] = u; pushHeap(open, [ng + h(v), v]); }
      }
    }
    if (prev[b] < 0) return null;
    const out = [b]; for (let n = b; n !== a; n = prev[n]) out.push(prev[n]);
    return out.reverse();
  }
  // 从 a 出发沿车行道的路网距离（Dijkstra），只展开到 maxDist；返回 Map(节点 → 距离)
  function reach(a, maxDist) {
    const dist = new Map([[a, 0]]), open = [[0, a]];
    while (open.length) {
      const [d, u] = popMin(open);
      if (d > dist.get(u)) continue;
      for (const [v, len, drive] of adj[u]) {
        if (!drive) continue;
        const nd = d + len;
        if (nd <= maxDist && nd < (dist.get(v) ?? Infinity)) { dist.set(v, nd); pushHeap(open, [nd, v]); }
      }
    }
    return dist;
  }
  return { nearest, path, reach, nodes: g.nodes, adj };
}

function pushHeap(h, item) { h.push(item); let i = h.length - 1; while (i > 0) { const p = (i - 1) >> 1; if (h[p][0] <= h[i][0]) break; [h[p], h[i]] = [h[i], h[p]]; i = p; } }
function popMin(h) {
  const top = h[0], last = h.pop();
  if (h.length) { h[0] = last; let i = 0; for (;;) { const l = 2 * i + 1, r = l + 1; let m = i;
    if (l < h.length && h[l][0] < h[m][0]) m = l; if (r < h.length && h[r][0] < h[m][0]) m = r; if (m === i) break; [h[m], h[i]] = [h[i], h[m]]; i = m; } }
  return top;
}
