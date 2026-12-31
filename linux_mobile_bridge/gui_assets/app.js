(function () {
  'use strict';
  var T = {};
  var devices = [];
  var VIEWS = ['devices', 'detail', 'files', 'backups', 'logs', 'recovery', 'doctor', 'about'];

  function $(id) { return document.getElementById(id); }
  function tr(key) { return T[key] || key; }
  function clear(node) { while (node.firstChild) { node.removeChild(node.firstChild); } }
  function mk(tag, text, cls) {
    var e = document.createElement(tag);
    if (text !== undefined && text !== null) { e.textContent = String(text); }
    if (cls) { e.className = cls; }
    return e;
  }

  function setStatus(kind, text) {
    var s = $('status');
    var icon = kind === 'ok' ? '\u2714 ' : (kind === 'err' ? '\u2716 ' : '\u2139 ');
    s.className = 'status ' + kind;
    s.textContent = icon + text;
  }

  function api(method, path, body) {
    var opts = { method: method, credentials: 'same-origin', headers: {} };
    if (method === 'POST') {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body || {});
    }
    return fetch(path, opts).then(function (r) {
      return r.json().then(function (d) { return { ok: r.ok, data: d }; },
        function () { return { ok: false, data: { error: tr('gui_failed') } }; });
    });
  }

  function report(res, outId) {
    var d = res.data || {};
    if (!res.ok || d.error) {
      setStatus('err', d.error || tr('gui_failed'));
      return false;
    }
    var text = [d.output, d.errors].filter(Boolean).join('\n');
    if (outId) { $(outId).textContent = text; }
    setStatus(d.ok === false ? 'err' : 'ok', d.ok === false ? tr('gui_failed') : (d.demo ? tr('gui_demo_skipped') : tr('gui_ok')));
    return d.ok !== false;
  }

  function selected(id) {
    var v = $(id).value;
    if (!v) { setStatus('err', tr('gui_no_device')); }
    return v;
  }

  function deviceByRef(ref) {
    for (var i = 0; i < devices.length; i++) { if (devices[i].ref === ref) { return devices[i]; } }
    return null;
  }

  function fillSelects() {
    var sels = document.querySelectorAll('select.devsel');
    for (var i = 0; i < sels.length; i++) {
      var sel = sels[i], keep = sel.value;
      clear(sel);
      var first = mk('option', tr('gui_pick_device'));
      first.value = '';
      sel.appendChild(first);
      for (var j = 0; j < devices.length; j++) {
        var d = devices[j];
        var o = mk('option', d.name + ' (' + d.platform + ', ' + d.id + ')');
        o.value = d.ref;
        sel.appendChild(o);
      }
      sel.value = keep;
      if (!sel.value && devices.length === 1) { sel.value = devices[0].ref; }
    }
    updateFilesView();
  }

  function updateFilesView() {
    var d = deviceByRef($('sel-files').value);
    var ios = !!d && d.platform === 'ios';
    $('files-ios-note').hidden = !ios;
    $('push-box').disabled = ios;
    $('push-box').hidden = ios;
    var cur = $('ls-path').value;
    $('ls-path').value = ios ? '/DCIM' : (cur === '/DCIM' ? '/sdcard' : cur);
  }

  function renderCards() {
    var ul = $('device-cards');
    clear(ul);
    if (!devices.length) {
      var li0 = mk('li', tr('no_devices'), 'card');
      ul.appendChild(li0);
      return;
    }
    devices.forEach(function (d) {
      var li = mk('li', null, 'card');
      li.appendChild(mk('h3', d.name));
      var ready = d.state === 'device' || d.state === 'paired';
      var dl = mk('dl', null, 'facts');
      dl.appendChild(mk('dt', tr('gui_platform')));
      dl.appendChild(mk('dd', d.platform));
      dl.appendChild(mk('dt', tr('gui_id')));
      dl.appendChild(mk('dd', d.id));
      dl.appendChild(mk('dt', tr('gui_state')));
      var dd = mk('dd');
      dd.appendChild(mk('span', ready ? '\u2714 ' + tr('gui_state_ok') : '\u26A0 ' + tr('gui_state_attention'),
        'badge ' + (ready ? 'ok' : 'attention')));
      dd.appendChild(mk('span', ' (' + d.state + ')'));
      dl.appendChild(dd);
      li.appendChild(dl);
      var b = mk('button', tr('gui_details'));
      b.type = 'button';
      b.setAttribute('aria-label', tr('gui_details') + ': ' + d.name);
      b.addEventListener('click', function () {
        $('sel-detail').value = d.ref;
        location.hash = '#detail';
        loadDetail();
      });
      li.appendChild(b);
      ul.appendChild(li);
    });
  }

  function loadDevices() {
    setStatus('info', tr('gui_loading'));
    return api('GET', '/api/devices').then(function (res) {
      if (!res.ok) { setStatus('err', (res.data && res.data.error) || tr('gui_failed')); return; }
      devices = res.data.devices || [];
      renderCards();
      fillSelects();
      var warn = (res.data.missing || []).map(function (m) { return m; }).join(', ');
      setStatus('ok', tr('gui_ok') + (warn ? ' (' + warn + ')' : ''));
    });
  }

  function flatten(obj, prefix, rows) {
    Object.keys(obj).sort().forEach(function (k) {
      var v = obj[k], name = prefix ? prefix + '.' + k : k;
      if (v && typeof v === 'object') { flatten(v, name, rows); } else { rows.push([name, v]); }
    });
    return rows;
  }

  function loadDetail() {
    var ref = selected('sel-detail');
    if (!ref) { return; }
    setStatus('info', tr('gui_loading'));
    api('GET', '/api/info?device=' + encodeURIComponent(ref)).then(function (res) {
      var dl = $('detail-out');
      clear(dl);
      if (!res.ok || res.data.error) { setStatus('err', res.data.error || tr('gui_failed')); return; }
      flatten(res.data.info, '', []).forEach(function (r) {
        dl.appendChild(mk('dt', r[0]));
        dl.appendChild(mk('dd', r[1]));
      });
      setStatus('ok', tr('gui_ok'));
    });
  }

  function lsFiles(ev) {
    ev.preventDefault();
    var ref = selected('sel-files');
    if (!ref) { return; }
    setStatus('info', tr('gui_loading'));
    api('GET', '/api/files?device=' + encodeURIComponent(ref) + '&path=' + encodeURIComponent($('ls-path').value))
      .then(function (res) { report(res, 'files-out'); });
  }

  function post(ev, path, bodyFn, outId, confirmId) {
    ev.preventDefault();
    var body = bodyFn();
    if (!body) { return; }
    setStatus('info', tr('gui_loading'));
    api('POST', path, body).then(function (res) {
      var ok = report(res, outId);
      if (ok && confirmId) { $(confirmId).value = ''; }
      if (ok && path === '/api/backup/create') { loadBackups(); }
    });
  }

  function loadBackups() {
    api('GET', '/api/backups').then(function (res) {
      var ul = $('backup-list');
      clear(ul);
      if (!res.ok || res.data.error) { return; }
      var list = res.data.backups || [];
      if (!list.length) { ul.appendChild(mk('li', tr('gui_backups_none'))); }
      list.forEach(function (b) {
        ul.appendChild(mk('li', b.name + ' - ' + b.created + ' - ' + b.platform + ' - ' + b.device));
      });
    });
  }

  function loadDoctor() {
    setStatus('info', tr('gui_loading'));
    api('GET', '/api/doctor').then(function (res) {
      var ul = $('doctor-out'), hints = $('doctor-hints');
      clear(ul);
      if (!res.ok || res.data.error) { setStatus('err', res.data.error || tr('gui_failed')); return; }
      var tools = res.data.tools || {}, missing = false;
      Object.keys(tools).forEach(function (name) {
        var ok = tools[name];
        if (!ok) { missing = true; }
        ul.appendChild(mk('li', (ok ? '\u2714 ' : '\u2716 ') + name + ': ' + tr(ok ? 'doctor_found' : 'doctor_missing')));
      });
      hints.hidden = !missing;
      hints.textContent = missing ? res.data.hints : '';
      setStatus('ok', tr('gui_ok'));
    });
  }

  function showView() {
    var name = (location.hash || '#devices').slice(1);
    if (VIEWS.indexOf(name) < 0) { name = 'devices'; }
    VIEWS.forEach(function (v) { $('view-' + v).hidden = (v !== name); });
    var links = document.querySelectorAll('[data-nav]');
    for (var i = 0; i < links.length; i++) {
      if (links[i].getAttribute('data-nav') === name) { links[i].setAttribute('aria-current', 'page'); }
      else { links[i].removeAttribute('aria-current'); }
    }
    return name;
  }

  function onHash() {
    var name = showView();
    $('h-' + name).focus();
    if (name === 'backups') { loadBackups(); }
    if (name === 'doctor') { loadDoctor(); }
  }

  function init() {
    $('refresh-devices').addEventListener('click', loadDevices);
    $('form-detail').addEventListener('submit', function (e) { e.preventDefault(); loadDetail(); });
    $('sel-files').addEventListener('change', updateFilesView);
    $('form-ls').addEventListener('submit', lsFiles);
    $('form-pull').addEventListener('submit', function (e) {
      post(e, '/api/files/pull', function () {
        var ref = selected('sel-files');
        return ref && { device: ref, remote: $('pull-remote').value, local_dir: $('pull-local').value };
      }, 'files-out');
    });
    $('form-push').addEventListener('submit', function (e) {
      post(e, '/api/files/push', function () {
        var ref = selected('sel-files');
        return ref && { device: ref, local: $('push-local').value, remote: $('push-remote').value,
          overwrite: $('push-overwrite').checked, confirm: $('push-confirm').value };
      }, 'files-out', 'push-confirm');
    });
    $('form-backup').addEventListener('submit', function (e) {
      post(e, '/api/backup/create', function () {
        var ref = selected('sel-backup');
        return ref && { device: ref, folders: $('backup-folders').value, confirm: $('backup-confirm').value };
      }, 'backups-out', 'backup-confirm');
    });
    $('form-verify').addEventListener('submit', function (e) {
      post(e, '/api/backup/verify', function () { return { path: $('verify-path').value }; }, 'backups-out');
    });
    $('btn-restore').addEventListener('click', function () {
      api('GET', '/api/restore-plan').then(function (res) { report(res, 'backups-out'); });
    });
    $('form-logs').addEventListener('submit', function (e) {
      post(e, '/api/logs', function () {
        var ref = selected('sel-logs');
        return ref && { device: ref, max_lines: $('logs-max').value, seconds: $('logs-seconds').value,
          redact: $('logs-redact').checked };
      }, 'logs-out');
    });
    $('btn-recover').addEventListener('click', function () {
      api('GET', '/api/recover').then(function (res) { report(res, 'recover-out'); });
    });
    $('btn-restart-adb').addEventListener('click', function (e) {
      post(e, '/api/recover/restart-adb', function () { return {}; }, 'recover-out');
    });
    $('form-reboot').addEventListener('submit', function (e) {
      post(e, '/api/recover/reboot', function () {
        var ref = selected('sel-reboot');
        return ref && { device: ref, target: $('reboot-target').value, confirm: $('reboot-confirm').value };
      }, 'recover-out', 'reboot-confirm');
    });
    $('btn-doctor').addEventListener('click', loadDoctor);
    window.addEventListener('hashchange', onHash);
    showView();
    loadDevices();
  }

  api('GET', '/api/i18n').then(function (res) {
    T = res.data || {};
    init();
  });
}());
