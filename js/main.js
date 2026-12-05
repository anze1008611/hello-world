(function () {
  'use strict';

  /* ---------- 导航：滚动变色 + 移动端菜单 ---------- */
  var nav = document.getElementById('nav');
  var toggle = nav.querySelector('.nav-toggle');
  var links = nav.querySelector('.nav-links');

  function onScroll() { nav.classList.toggle('scrolled', window.scrollY > 40); }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  toggle.addEventListener('click', function () {
    var open = links.classList.toggle('open');
    nav.classList.toggle('menu-open', open);
    toggle.setAttribute('aria-expanded', String(open));
  });
  links.addEventListener('click', function (e) {
    if (e.target.tagName === 'A') {
      links.classList.remove('open');
      nav.classList.remove('menu-open');
      toggle.setAttribute('aria-expanded', 'false');
    }
  });

  /* ---------- 滚动渐显 + 数字滚动 ---------- */
  function countUp(el) {
    var target = +el.dataset.count, start = null, dur = 1400;
    function step(t) {
      if (!start) start = t;
      var p = Math.min((t - start) / dur, 1);
      el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        en.target.classList.add('in');
        en.target.querySelectorAll('[data-count]').forEach(countUp);
        io.unobserve(en.target);
      });
    }, { threshold: 0.15 });
    document.querySelectorAll('.reveal').forEach(function (el) { io.observe(el); });
  } else {
    document.querySelectorAll('.reveal').forEach(function (el) { el.classList.add('in'); });
  }

  /* ---------- 图库灯箱 ---------- */
  document.querySelectorAll('.masonry figure').forEach(function (fig) {
    fig.addEventListener('click', function () {
      var img = fig.querySelector('img');
      var box = document.createElement('div');
      box.className = 'lightbox';
      box.innerHTML = '<div><img alt=""><p></p></div>';
      box.querySelector('img').src = img.src;
      box.querySelector('img').alt = img.alt;
      box.querySelector('p').textContent = fig.querySelector('figcaption').textContent;
      function close() { box.remove(); document.removeEventListener('keydown', esc); }
      function esc(e) { if (e.key === 'Escape') close(); }
      box.addEventListener('click', close);
      document.addEventListener('keydown', esc);
      document.body.appendChild(box);
    });
  });

  /* ---------- Toast ---------- */
  var toastEl = document.getElementById('toast'), toastTimer;
  function toast(msg, isError) {
    toastEl.textContent = msg;
    toastEl.classList.toggle('error', !!isError);
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('show'); }, 4000);
  }

  /* ---------- 预约表单 ---------- */
  var form = document.getElementById('bookingForm');
  var dateInput = document.getElementById('date');
  var STORE_KEY = 'kaiping-bookings';

  function ymd(d) {
    var m = String(d.getMonth() + 1).padStart(2, '0');
    var day = String(d.getDate()).padStart(2, '0');
    return d.getFullYear() + '-' + m + '-' + day;
  }
  var today = new Date();
  var maxDay = new Date(); maxDay.setDate(maxDay.getDate() + 90);
  var tomorrow = new Date(); tomorrow.setDate(tomorrow.getDate() + 1);
  dateInput.min = ymd(today);
  dateInput.max = ymd(maxDay);
  dateInput.value = ymd(tomorrow);

  function setError(fieldEl, msg) {
    fieldEl.classList.toggle('invalid', !!msg);
    fieldEl.querySelector('.err').textContent = msg || '';
    return !msg;
  }

  function validate(data) {
    var ok = true;
    var f = function (id) { return document.getElementById(id).closest('.field'); };
    ok = setError(f('name'), data.name.length < 2 ? '请填写真实姓名（至少 2 个字）' : '') && ok;
    ok = setError(f('phone'), /^1[3-9]\d{9}$/.test(data.phone) ? '' : '请输入正确的 11 位手机号') && ok;
    var dateMsg = '';
    if (!data.date) dateMsg = '请选择参观日期';
    else if (data.date < dateInput.min) dateMsg = '日期不能早于今天';
    else if (data.date > dateInput.max) dateMsg = '仅可预约 90 天内的日期';
    ok = setError(f('date'), dateMsg) && ok;
    ok = setError(f('people'), data.people >= 1 && data.people <= 50 ? '' : '人数需在 1–50 之间') && ok;
    ok = setError(document.getElementById('siteChips').closest('.field'), data.sites.length ? '' : '请至少选择一个景区') && ok;
    return ok;
  }

  function collect() {
    var fd = new FormData(form);
    return {
      name: String(fd.get('name') || '').trim(),
      phone: String(fd.get('phone') || '').replace(/\s+/g, ''),
      date: String(fd.get('date') || ''),
      people: parseInt(fd.get('people'), 10) || 0,
      sites: fd.getAll('sites'),
      guide: String(fd.get('guide') || ''),
      note: String(fd.get('note') || '').trim()
    };
  }

  function loadLocal() {
    try { return JSON.parse(localStorage.getItem(STORE_KEY)) || []; } catch (e) { return []; }
  }
  function saveLocal(rec) {
    var list = loadLocal();
    list.unshift(rec);
    try { localStorage.setItem(STORE_KEY, JSON.stringify(list.slice(0, 10))); } catch (e) { /* 隐私模式等情况忽略 */ }
  }

  function renderMine() {
    var list = loadLocal();
    var wrap = document.getElementById('myBookings');
    var ul = document.getElementById('myBookingsList');
    wrap.hidden = !list.length;
    ul.innerHTML = '';
    list.forEach(function (b) {
      var li = document.createElement('li');
      var strong = document.createElement('b');
      strong.textContent = b.date + ' · ' + b.people + ' 人';
      li.appendChild(strong);
      li.appendChild(document.createTextNode('　' + b.sites.join('、') + '（' + b.guide + '）  编号 ' + b.id));
      ul.appendChild(li);
    });
  }
  renderMine();

  // 实时清除错误提示
  form.addEventListener('input', function (e) {
    var fieldEl = e.target.closest('.field');
    if (fieldEl && fieldEl.classList.contains('invalid')) setError(fieldEl, '');
  });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var data = collect();
    if (!validate(data)) {
      var first = form.querySelector('.invalid input, .invalid .chips input');
      if (first) first.focus();
      toast('请检查标红的信息', true);
      return;
    }

    var btn = form.querySelector('button[type=submit]');
    btn.disabled = true;
    btn.textContent = '提交中…';

    function done(rec, offline) {
      saveLocal(rec);
      renderMine();
      form.reset();
      dateInput.value = ymd(tomorrow);
      toast('预约成功！编号 ' + rec.id + '，我们会尽快与 ' + rec.name + ' 联系确认' + (offline ? '（已保存在本机）' : ''));
    }

    fetch('api/bookings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    })
      .then(function (res) {
        return res.json().then(function (body) {
          if (!res.ok) throw Object.assign(new Error(body.error || '提交失败'), { server: true });
          return body;
        });
      })
      .then(function (rec) { done(rec, false); })
      .catch(function (err) {
        if (err.server) { toast(err.message, true); return; }
        // 无后端（如直接打开 html 文件或部署在纯静态托管）时，回退为本地保存
        var rec = Object.assign({ id: 'KP' + Date.now().toString(36).toUpperCase() }, data);
        done(rec, true);
      })
      .finally(function () {
        btn.disabled = false;
        btn.textContent = '提交预约';
      });
  });
})();
