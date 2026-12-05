// 开平碉楼宣传站 —— 零依赖 Node.js 服务器
// 运行：node server.js   然后访问 http://localhost:3000
// 预约数据保存在 data/bookings.json
// 查看预约：设置环境变量 ADMIN_TOKEN 后访问 /api/bookings?token=<ADMIN_TOKEN>

const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const PORT = process.env.PORT || 3000;
const ROOT = __dirname;
const DATA_DIR = path.join(ROOT, 'data');
const DATA_FILE = path.join(DATA_DIR, 'bookings.json');
const ADMIN_TOKEN = process.env.ADMIN_TOKEN || '';

const SITES = ['自力村碉楼群', '立园', '马降龙村落群', '锦江里瑞石楼'];
const GUIDES = ['自由行', '讲解员陪同', '团体定制'];
const MIME = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8', '.jpg': 'image/jpeg',
  '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.md': 'text/plain; charset=utf-8'
};
const PUBLIC = /^\/(index\.html|css\/[\w.-]+|js\/[\w.-]+|images\/[\w.-]+)$/;

function readBookings() {
  try { return JSON.parse(fs.readFileSync(DATA_FILE, 'utf8')); } catch { return []; }
}
function writeBookings(list) {
  fs.mkdirSync(DATA_DIR, { recursive: true });
  const tmp = DATA_FILE + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(list, null, 2));
  fs.renameSync(tmp, DATA_FILE);
}

function send(res, code, body, type = 'application/json; charset=utf-8') {
  res.writeHead(code, { 'Content-Type': type, 'X-Content-Type-Options': 'nosniff' });
  res.end(typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body));
}

function validate(b) {
  const str = (v, max) => (typeof v === 'string' ? v.trim().slice(0, max) : '');
  const d = {
    name: str(b.name, 30),
    phone: str(b.phone, 11),
    date: str(b.date, 10),
    people: Number.parseInt(b.people, 10),
    sites: Array.isArray(b.sites) ? b.sites.filter((s) => SITES.includes(s)) : [],
    guide: GUIDES.includes(b.guide) ? b.guide : '自由行',
    note: str(b.note, 300)
  };
  if (d.name.length < 2) return { error: '请填写真实姓名' };
  if (!/^1[3-9]\d{9}$/.test(d.phone)) return { error: '手机号格式不正确' };
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d.date)) return { error: '日期格式不正确' };
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const day = new Date(d.date + 'T00:00:00');
  const diff = (day - today) / 86400000;
  if (Number.isNaN(diff) || diff < 0 || diff > 90) return { error: '仅可预约今天起 90 天内的日期' };
  if (!(d.people >= 1 && d.people <= 50)) return { error: '人数需在 1–50 之间' };
  if (!d.sites.length) return { error: '请至少选择一个景区' };
  return { data: d };
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost');

  if (url.pathname === '/api/bookings' && req.method === 'POST') {
    let raw = '';
    req.setEncoding('utf8');
    req.on('data', (c) => {
      raw += c;
      if (raw.length > 10_000) { send(res, 413, { error: '请求过大' }); req.destroy(); }
    });
    req.on('end', () => {
      let body;
      try { body = JSON.parse(raw); } catch { return send(res, 400, { error: '数据格式错误' }); }
      const { error, data } = validate(body || {});
      if (error) return send(res, 400, { error });
      const rec = {
        id: 'KP' + Date.now().toString(36).toUpperCase() + crypto.randomBytes(1).toString('hex').toUpperCase(),
        ...data,
        createdAt: new Date().toISOString()
      };
      const list = readBookings();
      list.push(rec);
      writeBookings(list);
      console.log(`[预约] ${rec.id} ${rec.name} ${rec.date} ${rec.people}人 ${rec.sites.join('/')}`);
      send(res, 201, rec);
    });
    return;
  }

  if (url.pathname === '/api/bookings' && req.method === 'GET') {
    if (!ADMIN_TOKEN || url.searchParams.get('token') !== ADMIN_TOKEN) return send(res, 403, { error: '无权限' });
    return send(res, 200, readBookings());
  }

  if (req.method !== 'GET' && req.method !== 'HEAD') return send(res, 405, { error: 'Method Not Allowed' });

  let p;
  try {
    p = url.pathname === '/' ? '/index.html' : decodeURIComponent(url.pathname);
  } catch {
    // 非法的百分号编码（如 /%E0）会让 decodeURIComponent 抛错，不处理会使整个服务器崩溃
    return send(res, 400, 'Bad Request', 'text/plain; charset=utf-8');
  }
  if (!PUBLIC.test(p)) return send(res, 404, 'Not Found', 'text/plain; charset=utf-8');
  const file = path.join(ROOT, p);
  fs.readFile(file, (err, buf) => {
    if (err) return send(res, 404, 'Not Found', 'text/plain; charset=utf-8');
    send(res, 200, buf, MIME[path.extname(file)] || 'application/octet-stream');
  });
});

server.listen(PORT, () => console.log(`开平碉楼宣传站已启动：http://localhost:${PORT}`));
