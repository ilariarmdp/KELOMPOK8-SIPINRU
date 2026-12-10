/* Loading global SIPINRU
   - tampil saat pindah halaman / kirim form, minimal MIN_MS milidetik supaya terbaca
   - tombol submit dikunci (anti klik ganda) */
(function () {
  var MIN_MS = 600;        // <- ubah lama tampil minimum di sini (milidetik)
  var MAX_MS = 30000, timer = null, wait = null, locked = [];

  var box = document.createElement('div');
  box.id = 'sp-loading';
  box.hidden = true;
  box.setAttribute('role', 'status');
  box.setAttribute('aria-live', 'polite');
  box.innerHTML = '<div class="sp-card"><div class="sp-spin"></div><span id="sp-text">Memuat...</span></div>';
  document.body.appendChild(box);

  function show(text) {
    document.getElementById('sp-text').textContent = text || 'Memuat...';
    box.hidden = false;
    clearTimeout(timer);
    timer = setTimeout(hide, MAX_MS);          // pengaman: tidak pernah menggantung selamanya
  }
  function hide() {
    box.hidden = true;
    clearTimeout(timer);
    clearTimeout(wait);
    locked.forEach(function (b) { b.disabled = false; b.classList.remove('sp-busy'); });
    locked = [];
  }

  // tombol Back / halaman dari cache browser
  window.addEventListener('pageshow', hide);

  // ---- klik link internal ----
  document.addEventListener('click', function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest ? e.target.closest('a[href]') : null;
    if (!a) return;
    var href = a.getAttribute('href');
    if (!href || href.charAt(0) === '#' || /^(javascript|mailto|tel):/i.test(href)) return;
    if ((a.target && a.target !== '_self') || a.hasAttribute('download') || a.hasAttribute('data-no-loading')) return;
    var url;
    try { url = new URL(a.href, location.href); } catch (_) { return; }
    if (url.origin !== location.origin) return;
    if (/export|download=1|\/berkas\//.test(url.pathname + url.search)) return;   // unduhan/berkas

    e.preventDefault();
    show(/logout/.test(url.pathname) ? 'Sedang keluar...' : 'Memuat halaman...');
    wait = setTimeout(function () { location.href = a.href; }, MIN_MS);
  });

  // ---- kirim form ----
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (e.defaultPrevented || f.hasAttribute('data-no-loading')) return;   // dibatalkan (mis. konfirmasi "Batal")
    if (f.target && f.target !== '_self') return;
    if (f.dataset.spSent) { e.preventDefault(); return; }                  // cegah kirim ganda

    e.preventDefault();
    f.dataset.spSent = '1';
    var sub = e.submitter;
    show(/^\/login/.test(location.pathname) ? 'Sedang masuk...' : 'Memproses...');

    // simpan nama/nilai tombol yang ditekan (mis. action=approve) lalu kunci tombol
    if (sub && sub.name) {
      var h = document.createElement('input');
      h.type = 'hidden'; h.name = sub.name; h.value = sub.value;
      f.appendChild(h);
    }
    f.querySelectorAll('button:not([type="button"]), input[type="submit"]').forEach(function (b) {
      b.disabled = true; b.classList.add('sp-busy'); locked.push(b);
    });

    wait = setTimeout(function () { HTMLFormElement.prototype.submit.call(f); }, MIN_MS);
  });
})();