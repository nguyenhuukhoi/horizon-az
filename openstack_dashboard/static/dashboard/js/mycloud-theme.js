/*
 * MyCloud theme behaviour.
 *
 * Added to Horizon's common compressed JS bundle by
 * openstack_dashboard/enabled/_9030_mycloud_theme.py (ADD_JS_FILES), so it
 * is loaded with every theme. It does nothing unless the page was rendered
 * by the MyCloud theme: the theme's _sidebar.html renders the "mc-i18n" JSON
 * block, and its auth/_login_form.html renders #loginBtn with data-mc-*
 * labels on the login page (which has no sidebar).
 * User-visible strings come from that JSON block (see the mycloud_i18n
 * template tag); nothing here matches translated text to decide behaviour.
 */
(function () {
  'use strict';
  var MC_PAGE = !!document.getElementById('mc-i18n');
  var MC_LOGIN = !!document.querySelector('#splash #loginBtn[data-mc-busy-label]');
  if (!MC_PAGE && !MC_LOGIN) { return; }

// Shared utilities — used by multiple IIFEs below to avoid duplication.
  window._mcUtil = window._mcUtil || {
    esc: function (s) {
      return String(s || '').replace(/[&<>"']/g, function (c) {
        return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
      });
    },
    classify: function (t) {
      t = (t || '').toLowerCase();
      if (/^available$/.test(t)) {
        return 'ok';
      }
      if (/^in[- ]use$/.test(t)) {
        return 'info';
      }
      if (/active|running|online|enabled|^up$/.test(t)) {
        return 'ok';
      }
      if (/offline|error|crash|fail|deleted|^down$/.test(t)) {
        return 'err';
      }
      if (/degraded|pending|paus|suspend|block/.test(t)) {
        return 'warn';
      }
      if (new RegExp('build|reboot|rebuild|migrat|resiz|spawn|schedul|rescue|password|' +
          'block device|networking|prepar|powering|image|verify').test(t)) {
        return 'info';
      }
      return 'muted';
    },
    ICONS: {
      'server':'<rect width="20" height="8" x="2" y="2" rx="2" ry="2"/> <rect width="20" ' +
          'height="8" x="2" y="14" rx="2" ry="2"/> <line x1="6" x2="6.01" y1="6" y2="6"/> <line ' +
          'x1="6" x2="6.01" y1="18" y2="18"/>',
      'server-cog':'<path d="m10.852 14.772-.383.923"/> <path d="M13.148 14.772a3 3 0 1 ' +
          '0-2.296-5.544l-.383-.923"/> <path d="m13.148 9.228.383-.923"/> <path d="m13.53 ' +
          '15.696-.382-.924a3 3 0 1 1-2.296-5.544"/> <path d="m14.772 10.852.923-.383"/> <path ' +
          'd="m14.772 13.148.923.383"/> <path d="M4.5 10H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h16a2 2 ' +
          '0 0 1 2 2v4a2 2 0 0 1-2 2h-.5"/> <path d="M4.5 14H4a2 2 0 0 0-2 2v4a2 2 0 0 0 2 ' +
          '2h16a2 2 0 0 0 2-2v-4a2 2 0 0 0-2-2h-.5"/> <path d="M6 18h.01"/> <path d="M6 6h.01"/> ' +
          '<path d="m9.228 10.852-.923-.383"/> <path d="m9.228 13.148-.923.383"/>',
      'image':'<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/> <circle cx="9" cy="9" ' +
          'r="2"/> <path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>',
      'key-round':'<path d="M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 ' +
          '1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 ' +
          '1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4z"/> <circle cx="16.5" cy="7.5" r=".5" ' +
          'fill="currentColor"/>',
      'boxes':'<path d="M2.97 12.92A2 2 0 0 0 2 14.63v3.24a2 2 0 0 0 .97 1.71l3 1.8a2 2 0 0 0 ' +
          '2.06 0L12 19v-5.5l-5-3-4.03 2.42Z"/> <path d="m7 16.5-4.74-2.85"/> <path d="m7 16.5 ' +
          '5-3"/> <path d="M7 16.5v5.17"/> <path d="M12 13.5V19l3.97 2.38a2 2 0 0 0 2.06 ' +
          '0l3-1.8a2 2 0 0 0 .97-1.71v-3.24a2 2 0 0 0-.97-1.71L17 10.5l-5 3Z"/> <path d="m17 ' +
          '16.5-5-3"/> <path d="m17 16.5 4.74-2.85"/> <path d="M17 16.5v5.17"/> <path d="M7.97 ' +
          '4.42A2 2 0 0 0 7 6.13v4.37l5 3 5-3V6.13a2 2 0 0 0-.97-1.71l-3-1.8a2 2 0 0 0-2.06 0l-3 ' +
          '1.8Z"/> <path d="M12 8 7.26 5.15"/> <path d="m12 8 4.74-2.85"/> <path d="M12 13.5V8"/>',
      'layers':'<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 ' +
          '0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z"/> <path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 ' +
          '0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12"/> <path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 ' +
          '0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17"/>',
      'library-big':'<rect width="8" height="18" x="3" y="3" rx="1"/> <path d="M7 3v18"/> <path ' +
          'd="M20.4 18.9c.2.5-.1 1.1-.6 1.3l-1.9.7c-.5.2-1.1-.1-1.3-.6L11.1 ' +
          '5.1c-.2-.5.1-1.1.6-1.3l1.9-.7c.5-.2 1.1.1 1.3.6Z"/>',
      'tags':'<path d="M13.172 2a2 2 0 0 1 1.414.586l6.71 6.71a2.4 2.4 0 0 1 0 3.408l-4.592 ' +
          '4.592a2.4 2.4 0 0 1-3.408 0l-6.71-6.71A2 2 0 0 1 6 9.172V3a1 1 0 0 1 1-1z"/> <path ' +
          'd="M2 7v6.172a2 2 0 0 0 .586 1.414l6.71 6.71a2.4 2.4 0 0 0 3.191.193"/> <circle ' +
          'cx="10.5" cy="6.5" r=".5" fill="currentColor"/>',
      'code-xml':'<path d="m18 16 4-4-4-4"/> <path d="m6 8-4 4 4 4"/> <path d="m14.5 4-5 16"/>',
      'database':'<ellipse cx="12" cy="5" rx="9" ry="3"/> <path d="M3 5V19A9 3 0 0 0 21 19V5"/> ' +
          '<path d="M3 12A9 3 0 0 0 21 12"/>',
      'tag':'<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 ' +
          '1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"/> ' +
          '<circle cx="7.5" cy="7.5" r=".5" fill="currentColor"/>',
      'camera':'<path d="M13.997 4a2 2 0 0 1 1.76 1.05l.486.9A2 2 0 0 0 18.003 7H20a2 2 0 0 1 2 ' +
          '2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h1.997a2 2 0 0 0 ' +
          '1.759-1.048l.489-.904A2 2 0 0 1 10.004 4z"/> <circle cx="12" cy="13" r="3"/>',
      'archive':'<rect width="20" height="5" x="2" y="3" rx="1"/> <path d="M4 8v11a2 2 0 0 0 2 ' +
          '2h12a2 2 0 0 0 2-2V8"/> <path d="M10 12h4"/>',
      'waypoints':'<path d="m10.586 5.414-5.172 5.172"/> <path d="m18.586 13.414-5.172 5.172"/> ' +
          '<path d="M6 12h12"/> <circle cx="12" cy="20" r="2"/> <circle cx="12" cy="4" r="2"/> ' +
          '<circle cx="20" cy="12" r="2"/> <circle cx="4" cy="12" r="2"/>',
      'scale':'<path d="M12 3v18"/> <path d="m19 8 3 8a5 5 0 0 1-6 0zV7"/> <path d="M3 7h1a17 17 ' +
          '0 0 0 8-2 17 17 0 0 0 8 2h1"/> <path d="m5 8 3 8a5 5 0 0 1-6 0zV7"/> <path d="M7 ' +
          '21h10"/>',
      'network':'<rect x="16" y="16" width="6" height="6" rx="1"/> <rect x="2" y="16" width="6" ' +
          'height="6" rx="1"/> <rect x="9" y="2" width="6" height="6" rx="1"/> <path d="M5 ' +
          '16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3"/> <path d="M12 12V8"/>',
      'router':'<rect width="20" height="8" x="2" y="14" rx="2"/> <path d="M6.01 18H6"/> <path ' +
          'd="M10.01 18H10"/> <path d="M15 10v4"/> <path d="M17.84 7.17a4 4 0 0 0-5.66 0"/> ' +
          '<path d="M20.66 4.34a8 8 0 0 0-11.31 0"/>',
      'shield':'<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 ' +
          '0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 ' +
          '1 1z"/>',
      'shield-check':'<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 ' +
          '13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 ' +
          '5a1 1 0 0 1 1 1z"/> <path d="m9 12 2 2 4-4"/>',
      'shield-plus':'<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 ' +
          '13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 ' +
          '5a1 1 0 0 1 1 1z"/> <path d="M9 12h6"/> <path d="M12 9v6"/>',
      'fingerprint':'<path d="M12 10a2 2 0 0 0-2 2c0 1.02-.1 2.51-.26 4"/> <path d="M14 13.12c0 ' +
          '2.38 0 6.38-1 8.88"/> <path d="M17.29 21.02c.12-.6.43-2.3.5-3.02"/> <path d="M2 12a10 ' +
          '10 0 0 1 18-6"/> <path d="M2 16h.01"/> <path d="M21.8 16c.2-2 .131-5.354 0-6"/> <path ' +
          'd="M5 19.5C5.5 18 6 15 6 12a6 6 0 0 1 .34-2"/> <path d="M8.65 ' +
          '22c.21-.66.45-1.32.57-2"/> <path d="M9 6.8a6 6 0 0 1 9 5.2v2"/>',
      'globe':'<circle cx="12" cy="12" r="10"/> <path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 ' +
          '0 0 0-20"/> <path d="M2 12h20"/>',
      'building-2':'<path d="M10 12h4"/> <path d="M10 8h4"/> <path d="M14 21v-3a2 2 0 0 0-4 ' +
          '0v3"/> <path d="M6 10H4a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 ' +
          '0-2-2h-2"/> <path d="M6 21V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v16"/>',
      'cable':'<path d="M17 19a1 1 0 0 1-1-1v-2a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2a1 1 0 0 1-1 ' +
          '1z"/> <path d="M17 21v-2"/> <path d="M19 14V6.5a1 1 0 0 0-7 0v11a1 1 0 0 1-7 0V10"/> ' +
          '<path d="M21 21v-2"/> <path d="M3 5V3"/> <path d="M4 10a2 2 0 0 1-2-2V6a1 1 0 0 1 ' +
          '1-1h4a1 1 0 0 1 1 1v2a2 2 0 0 1-2 2z"/> <path d="M7 5V3"/>',
      'gauge':'<path d="m12 14 4-4"/> <path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
      'forward':'<path d="m15 17 5-5-5-5"/> <path d="M4 18v-2a4 4 0 0 1 4-4h12"/>',
      'git-compare':'<circle cx="18" cy="18" r="3"/> <circle cx="6" cy="6" r="3"/> <path d="M13 ' +
          '6h3a2 2 0 0 1 2 2v7"/> <path d="M11 18H8a2 2 0 0 1-2-2V9"/>',
      'package':'<path d="M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 ' +
          '2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"/> <path d="M12 22V12"/> <polyline ' +
          'points="3.29 7 12 12 20.71 7"/> <path d="m7.5 4.27 9 5.15"/>',
      'cpu':'<path d="M12 20v2"/> <path d="M12 2v2"/> <path d="M17 20v2"/> <path d="M17 2v2"/> ' +
          '<path d="M2 12h2"/> <path d="M2 17h2"/> <path d="M2 7h2"/> <path d="M20 12h2"/> <path ' +
          'd="M20 17h2"/> <path d="M20 7h2"/> <path d="M7 20v2"/> <path d="M7 2v2"/> <rect x="4" ' +
          'y="4" width="16" height="16" rx="2"/> <rect x="8" y="8" width="8" height="8" rx="1"/>',
      'sliders-horizontal':'<path d="M10 5H3"/> <path d="M12 19H3"/> <path d="M14 3v4"/> <path ' +
          'd="M16 17v4"/> <path d="M21 12h-9"/> <path d="M21 19h-5"/> <path d="M21 5h-7"/> <path ' +
          'd="M8 10v4"/> <path d="M8 12H3"/>',
      'folder':'<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 ' +
          '0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
      'user':'<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/> <circle cx="12" cy="7" r="4"/>',
      'users':'<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/> <path d="M16 3.128a4 4 0 0 ' +
          '1 0 7.744"/> <path d="M22 21v-2a4 4 0 0 0-3-3.87"/> <circle cx="9" cy="7" r="4"/>',
      'award':'<path d="m15.477 12.89 1.515 8.526a.5.5 0 0 1-.81.47l-3.58-2.687a1 1 0 0 0-1.197 ' +
          '0l-3.586 2.686a.5.5 0 0 1-.81-.469l1.514-8.526"/> <circle cx="12" cy="8" r="6"/>',
      'id-card':'<path d="M16 10h2"/> <path d="M16 14h2"/> <path d="M6.17 15a3 3 0 0 1 5.66 0"/> ' +
          '<circle cx="9" cy="11" r="2"/> <rect x="2" y="5" width="20" height="14" rx="2"/>',
      'dash':'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" ' +
          'height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" ' +
          'y="14" width="7" height="7" rx="1.5"/>',
      'info':'<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.5h.01"/>',
      'dot':'<circle cx="12" cy="12" r="3.4"/>'
    },
  // Panel URL fragment -> ICONS key. The last three entries are dashboard
  // roots; they only apply to sidebar links (exact suffix).
    PATH_ICONS: [
    ['/instances/','server'],['/hypervisors/','server-cog'],['/images/','image'],
    ['/key_pairs/','key-round'],['/server_groups/','boxes'],['/aggregates/','layers'],
    ['/volume_groups/','library-big'],['/group_types/','tags'],['/api_access/','code-xml'],
    ['/volumes/','database'],['/volume_types/','tag'],['/snapshots/','camera'],
    ['/backups/','archive'],['/vg_snapshots/','camera'],['/network_topology/','waypoints'],
    ['/load_balancer/','scale'],['/networks/','network'],['/routers/','router'],
    ['/security_groups/','shield'],['/rbac_policies/','shield-check'],
    ['/identity_providers/','fingerprint'],
    ['/floating_ips/','globe'],['/domains/','building-2'],['/trunks/','cable'],
    ['/network_qos/','gauge'],['/floating_ip_portforwardings/','forward'],
    ['/mappings/','git-compare'],
    ['/containers/','package'],['/flavors/','cpu'],['/defaults/','sliders-horizontal'],
    ['/metadata_defs/','tags'],['/info/','info'],['/projects/','folder'],
    ['/identity/','folder'],['/users/','user'],['/groups/','users'],
    ['/roles/','award'],['/application_credentials/','key-round'],['/credentials/','id-card'],
    ['/overview/','dash'],['/project/','dash'],['/admin/','dash']
    ],
  // Icon key for a URL path. Sidebar links match the panel URL suffix (and
  // fall back to a dot); any other URL (action targets, the current page)
  // matches a panel fragment anywhere in the path, or returns null.
    iconForPath: function (path, sidebar) {
      var map = window._mcUtil.PATH_ICONS;
      path = String(path || '').split(/[?#]/)[0];
      if (sidebar) {
        for (var i = 0; i < map.length; i++) {
          if (path.slice(-map[i][0].length) === map[i][0]) {
            return map[i][1];
          }
        }
        return 'dot';
      }
    // The deepest fragment wins: /identity/users/create/ -> users.
      var best = null;
      var bestAt = -1;
      for (var j = 0; j < map.length - 3; j++) {
        var at = path.lastIndexOf(map[j][0]);
        if (at > bestAt) { best = map[j][1]; bestAt = at; }
      }
      return best;
    },
  // Parse a <script type="application/json"> block rendered by Django's
  // json_script filter. Returns null when the block is absent or invalid.
    readJson: function (id) {
      var el = document.getElementById(id);
      if (!el) {
        return null;
      }
      try { return JSON.parse(el.textContent); } catch (e) { return null; }
    },
  // Translated label rendered server-side by the mycloud_i18n template tag.
    _i18n: null,
    t: function (key, fallback) {
      var u = window._mcUtil;
      if (u._i18n === null) {
        u._i18n = u.readJson('mc-i18n') || {};
      }
      var v = u._i18n[key];
      return typeof v === 'string' && v ? v : fallback || '';
    },
  // Replace python-style %(name)s placeholders.
    fmt: function (s, params) {
      return String(s || '').replace(/%\((\w+)\)s/g, function (m, k) {
        return params && typeof params[k] !== 'undefined' ? String(params[k]) : m;
      });
    },
  // Locale for number formatting (Django's active language), or undefined.
    lang: function () {
      return window._mcUtil.t('lang');
    },
    _obs: [],
  // Single shared MutationObserver: every decorator IIFE below registers its
  // callback here instead of creating its own observer. One rAF-batched
  // dispatch per mutation burst replaces 8 independent observer callbacks,
  // so AJAX/Angular-heavy pages re-decorate in one pass per frame.
    _mcbs: [],
    onMutate: function (fn) {
      var u = window._mcUtil;
      u._mcbs.push(fn);
      if (u._mo || !window.MutationObserver) {
        return;
      }
      var raf = window.requestAnimationFrame || function (cb) { return setTimeout(cb, 16); };
      var scheduled = false;
      u._mo = new MutationObserver(function () {
        if (scheduled) {
          return;
        }
        scheduled = true;
        raf(function () {
          scheduled = false;
          for (var i = 0; i < u._mcbs.length; i++) {
            try { u._mcbs[i](); } catch (e) { /* ignore */ }
          }
        });
      });
      u._mo.observe(document.body, { childList: true, subtree: true, characterData: true });
      u._obs.push(u._mo);
    }
  };
  window.addEventListener('beforeunload', function () {
    (window._mcUtil._obs || []).forEach(function (o) {
      try { o.disconnect(); } catch (e) { /* ignore */ }
    });
  }, { once: true });

// Everything up to the login module only runs on MyCloud dashboard pages.
  if (MC_PAGE) {

// MyCloud: sidebar behaviour (static Project / Admin / Identity headers, A11;
// group classes). Icons and chevrons are CSS (R20-01 / R20-02).
// Dashboards and panel groups are recognised by their slug (from the ids that
// Horizon's sidebar template renders), never by their translated label.
    (function () {
      var u = window._mcUtil;
      if (!u) {
        return;
      }
  // <ul id="sidebar-accordion-<dashboard slug>" class="panel-collapse">
      function dashboardSlug(dashboard) {
        var body = dashboard.querySelector(':scope > .panel-collapse');
        var m = /^sidebar-accordion-(.+)$/.exec(body && body.id || '');
        return m ? m[1] : '';
      }
      function run() {
        var dashboards = document.querySelectorAll('#sidebar .openstack-dashboard');
    // Admin user? The Admin dashboard only renders when the user has the admin
    // role; we use its presence to keep Identity open for admins only.
        var slugs = [];
        for (var k = 0; k < dashboards.length; k++) {
          slugs.push(dashboardSlug(dashboards[k]));
        }
        var hasAdmin = slugs.indexOf('admin') !== -1;
        for (var d = 0; d < dashboards.length; d++) {
          var label = dashboards[d].querySelector(':scope > a');
          var slug = slugs[d];
          if (!label || !slug) {
            continue;
          }
          if (slug === 'project') {
            dashboards[d].classList.add('mc-dashboard-project');
          }
          if (slug === 'admin') {
            dashboards[d].classList.add('mc-dashboard-admin');
          }
          if (slug === 'identity') {
            dashboards[d].classList.add('mc-dashboard-identity');
            var identityGroups = dashboards[d].querySelectorAll('.openstack-panel-group');
            for (var ig = 0; ig < identityGroups.length; ig++) {
              var groupLabel = identityGroups[ig].querySelector(':scope > a');
              var groupTarget = groupLabel && (groupLabel.getAttribute('aria-controls') ||
                                           groupLabel.getAttribute('data-target')) || '';
              if (/-federation$/.test(groupTarget)) {
                identityGroups[ig].classList.add('mc-panel-group-federation');
              }
            }
          }
      // Project & Admin always stay open. Identity stays open only for admins;
      // regular (non-admin) users can still collapse it.
          var isStatic = slug === 'project' || slug === 'admin' ||
                     hasAdmin && slug === 'identity';
          if (!isStatic) {
            continue;
          }
          dashboards[d].classList.add('mc-dashboard-static');
          label.removeAttribute('data-toggle');
          label.removeAttribute('data-target');
          label.removeAttribute('href');
      // A11: no longer a toggle (always open, no href): drop aria-expanded and
      // keep it out of the Tab order.
          label.removeAttribute('aria-expanded');
          label.setAttribute('tabindex', '-1');
          var body = dashboards[d].querySelector(':scope > .panel-collapse');
          if (body) {
            body.classList.add('in');
            body.style.height = 'auto';
          }
        }

    // Panel icons and group chevrons are CSS masks (_styles.scss, R20-01 /
    // R20-02), painted with the first frame; nothing to insert here.
      }
  // The theme bundle is loaded at the end of <body>, after the sidebar markup,
  // so run now (before DOMContentLoaded) to swap the icons as early as possible.
      run();
      if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', run, { once: true });
      }
    })();

// MyCloud: row-action dropdowns near the viewport bottom open upward, and any
// menu taller than the space on its side is capped to that space and scrolls
// internally, so every Horizon action stays reachable (Instances has 20+).
// Inside an ancestor that clips or scrolls (list tables scroll sideways in
// their card up to 1199 px; overflow-x other than visible clips vertically
// too) the space above stops at that ancestor's top edge: a drop-up menu
// that rose past it could never be scrolled back into view. A menu only
// opens upward there when it fits below that edge (capped to at least
// 160px); otherwise it opens downward and scrolls with the card (R17-01).
    (function () {
      var selector = '#content_body td.actions_column .dropdown-toggle[data-toggle="dropdown"]';

      function clippingAncestor(el) {
        var stop = document.getElementById('content_body');
        for (var n = el.parentElement; n && n !== stop; n = n.parentElement) {
          var cs = window.getComputedStyle(n);
          if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
            return n;
          }
        }
        return null;
      }

      function menuHeight(menu) {
        var display = menu.style.display;
        var visibility = menu.style.visibility;
        var pointerEvents = menu.style.pointerEvents;

        menu.style.display = 'block';
        menu.style.visibility = 'hidden';
        menu.style.pointerEvents = 'none';
        var height = menu.getBoundingClientRect().height || menu.scrollHeight;
        menu.style.display = display;
        menu.style.visibility = visibility;
        menu.style.pointerEvents = pointerEvents;
        return height;
      }

      function placeMenu(toggle) {
        var group = toggle.closest ? toggle.closest('.btn-group') : null;
        if (!group) {
          return;
        }
        var menu = group.querySelector('.dropdown-menu');
        if (!menu) {
          return;
        }

        group.classList.remove('mc-action-dropup');
        menu.style.maxHeight = 'none';
        menu.style.overflowY = 'visible';
        var rect = toggle.getBoundingClientRect();
        var height = menuHeight(menu);
    // The fixed top navbar overlaps the page, so space above the toggle stops at
    // the navbar's bottom edge — otherwise a drop-up menu slides behind it and
    // hides its first options.
        var nav = document.querySelector('.navbar-fixed-top');
        var top = nav ? nav.getBoundingClientRect().bottom : 0;
        var clip = clippingAncestor(group);
        if (clip) {
          top = Math.max(top, clip.getBoundingClientRect().top);
        }
        var below = window.innerHeight - rect.bottom - 12;
        var above = rect.top - top - 12;

        var dropUp = height > below && above > below &&
          (!clip || above >= Math.min(height, 160));
        if (dropUp) {
          group.classList.add('mc-action-dropup');
        }

    // Cap the menu to the space on the chosen side so a long action list stays
    // fully on-screen and scrolls internally instead of running off the viewport.
        var space = Math.max(dropUp ? above : below, 160);
        menu.style.maxHeight = space + 'px';
        menu.style.overflowY = 'auto';
      }

  // Capture runs before Bootstrap's delegated click handler, preventing one
  // frame of the menu appearing in the wrong direction.
      document.addEventListener('click', function (event) {
        var toggle = event.target.closest ? event.target.closest(selector) : null;
        if (toggle) {
          placeMenu(toggle);
        }
      }, true);

  // AJAX table refreshes reuse the delegated listener. Clear placement when a
  // menu closes so the next opening is measured against its current position.
      if (window.jQuery) {
        window.jQuery(document).on(
      'hidden.bs.dropdown',
      '#content_body td.actions_column .btn-group',
      function () {
        this.classList.remove('mc-action-dropup');
        var m = this.querySelector('.dropdown-menu');
        if (m) { m.style.maxHeight = ''; m.style.overflowY = ''; }
      }
    );
      }
    })();

// MyCloud: sidebar accordion — only ONE named panel group (Compute/Volumes/
// Network/...) open per dashboard. Opening one collapses the siblings.
// The unnamed "default" group (Overview / API Access) has no toggle, so it
// always stays visible.
    (function () {
      function init() {
        var $ = window.jQuery;
        if (!$) {
          return;
        }
        $('#sidebar').on('show.bs.collapse',
      '.openstack-panel-group > .collapse, .openstack-dashboard > .panel-collapse',
      function (e) {
        // Only ONE section open at a time across the whole sidebar — both panel
        // groups (Compute/Volumes/…) AND collapsible dashboards (Admin/Identity).
        // Opening one collapses every other open one, except an ancestor of the
        // one being opened (so opening a group inside Admin doesn't collapse
        // Admin) and the always-open Project dashboard (mc-dashboard-static).
        var opening = e.target;
        var open = '#sidebar .openstack-panel-group > .collapse.in,' +
                   '#sidebar .openstack-dashboard:not(.mc-dashboard-static) > .panel-collapse.in';
        $(open).each(function () {
          if (this !== opening && !$.contains(this, opening)) {
            $(this).collapse('hide');
          }
        });
      });
      }
      if (document.readyState !== 'loading') {
        init();
      } else {
        document.addEventListener('DOMContentLoaded', init);
      }
    })();

// MyCloud: route marker for optional Octavia/Load Balancer styling. The
// Octavia dashboard is an Angular plugin, so this lets CSS target it without
// touching other Angular resource tables.
    (function () {
      function run() {
        var path = window.location.pathname || '';
        var hash = window.location.hash || '';
        var url = path + hash;
        var isLb = /\/project\/load_balancer\/?/.test(path) ||
               /project\/load_balancer\/?/.test(hash);
        document.body.classList.toggle('mc-lbaas-page', isLb);
        document.body.classList.toggle(
      'mc-project-instances-page',
      /\/project\/instances(?:\/|$)/.test(path));
        document.body.classList.toggle(
      'mc-admin-instances-page',
      /\/admin\/instances(?:\/|$)/.test(path));
        document.body.classList.toggle(
      'mc-project-volumes-page',
      /\/project\/volumes(?:\/|$)/.test(path));
        document.body.classList.toggle(
      'mc-admin-volumes-page',
      /\/admin\/volumes(?:\/|$)/.test(path));
    // Angular routed-detail pages we card-ify (ngdetails/<TYPE>). Set from the
    // URL on first paint so the header styling applies before Angular renders
    // the breadcrumb — no raw "Back" flash on refresh. Decode in case :: is
    // %3A-encoded in the path.
        var u = url; try { u = decodeURIComponent(url); } catch (e) { /* ignore */ }
        var isNg = new RegExp('/ngdetails/(OS::Glance::Image|OS::Nova::Keypair|' +
          'OS::Nova::ServerGroup|OS::Keystone::User|OS::Neutron::QoSPolicy|' +
          'OS::Neutron::Trunk|OS::Keystone::Domain)\\b').test(u);
        document.body.classList.toggle('mc-ngdetail', isNg);
      }
      run();
      window.addEventListener('hashchange', run);
      window.addEventListener('popstate', run);
  // Angular client-side navigation: follow the router's own lifecycle event
  // instead of wrapping the History API. Angular bootstraps ng-app (on
  // <body>) from a jQuery ready callback, which jQuery runs asynchronously,
  // so the injector may not exist yet on DOMContentLoaded. Try then, again
  // from jQuery ready (queued after Angular's own callback), then a few
  // bounded retries; the hook is registered exactly once.
      var hooked = false;
      var retries = 0;
      function hookAngular() {
        if (hooked || !window.angular) {
          return hooked;
        }
        try {
          var injector = window.angular.element(document.body).injector();
          if (!injector) {
            return false;
          }
          injector.get('$rootScope').$on('$locationChangeSuccess', function () {
            window.setTimeout(run, 0);
          });
          hooked = true;
        } catch (e) { /* ignore */ }
        return hooked;
      }
      function retryHook() {
        if (hookAngular() || retries >= 10) {
          return;
        }
        retries++;
        window.setTimeout(retryHook, 200);
      }
      function start() {
        if (hookAngular()) {
          return;
        }
        if (window.jQuery) {
          window.jQuery(retryHook);
        } else {
          retryHook();
        }
      }
      if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start, { once: true });
      } else {
        start();
      }
    })();

// MyCloud: heading text of the Angular detail cards whose title is drawn by
// CSS (content: attr(data-mc-title)), taken from the translated labels.
    (function () {
      var u = window._mcUtil;
      if (!u) {
        return;
      }
      var TITLES = [
    ['[ng-controller^="horizon.app.core.keypairs.DetailsController"] ' +
        '.detail', 'title_keypair', 'Key Pair'],
    ['[ng-controller^="ServerGroupOverviewController"]', 'title_server_group', 'Server Group'],
    ['[ng-controller^="TrunkOverviewController"]', 'title_trunk', 'Trunk']
      ];
      function run() {
        if (!document.body.classList.contains('mc-ngdetail')) {
          return;
        }
        for (var i = 0; i < TITLES.length; i++) {
          var els = document.querySelectorAll(TITLES[i][0]);
          for (var j = 0; j < els.length; j++) {
            if (!els[j].hasAttribute('data-mc-title')) {
              els[j].setAttribute('data-mc-title', u.t(TITLES[i][1], TITLES[i][2]));
            }
          }
        }
      }
      function init() {
        run();
        u.onMutate(run);
      }
      if (document.readyState !== 'loading') {
        init();
      } else {
        document.addEventListener('DOMContentLoaded', init);
      }
    })();

// MyCloud: title the Octavia LBaaS detail card with its resource type (e.g.
// "Load Balancer"), read from hz-resource-property-list's resource-type-name.
    (function () {
  // Translated heading per Octavia resource type; the CamelCase split of
  // the type name is only a fallback for types not listed here.
      var TITLE_KEYS = {
        LoadBalancer: 'title_load_balancer', Listener: 'title_listener',
        Pool: 'title_pool', Member: 'title_member',
        HealthMonitor: 'title_health_monitor', L7Policy: 'title_l7_policy',
        L7Rule: 'title_l7_rule', Flavor: 'title_flavor'
      };
      function label(rt) {
        var t = (rt || '').split('::').pop();                 // "LoadBalancer"
        var fallback = t.replace(/([a-z0-9])([A-Z])/g, '$1 $2').trim(); // "Load Balancer"
        var key = TITLE_KEYS[t];
        return key && window._mcUtil ? window._mcUtil.t(key, fallback) : fallback;
      }
      function run() {
        if (!document.body.classList.contains('mc-lbaas-page')) {
          return;
        }
        var cards = document.querySelectorAll('#content_body .col-md-6.detail');
        for (var i = 0; i < cards.length; i++) {
          var c = cards[i];
          if (c.dataset.mcTitled || c.querySelector('h3, h4')) {
            continue;
          }
          var rp = c.querySelector('hz-resource-property-list[resource-type-name]');
          var t = rp ? label(rp.getAttribute('resource-type-name')) : '';
          if (!t) {
            continue;
          }
          c.dataset.mcTitled = '1';
          var hh = document.createElement('h4');
          hh.textContent = t;
          c.insertBefore(hh, c.firstChild);
        }
      }
      function init() {
        run();
        if (!window._mcUtil) {
          return;
        }
        var p = false;
        window._mcUtil.onMutate(function () {
          if (p) {
            return;
          } p = true;
          setTimeout(function () { p = false; run(); }, 150);
        });
      }
      if (document.readyState !== 'loading') {
        init();
      } else {
        document.addEventListener('DOMContentLoaded', init);
      }
    })();

// MyCloud: turn the Django volume-family detail overview (a flat .detail with
// h4 sections) into separate cards, reusing the instance-detail card grid so it
// looks identical. Django renders the DOM server-side, so this is reliable.
    (function () {
      function addBack() {
        var hdr = document.querySelector('.page-header.detail-header');
        if (!hdr) {
          return;
        }
        var row = hdr.querySelector('.row') || hdr;
        if (row.querySelector('.mc-back-to-list')) {
          return;
        }
    // R20-06: horizon/common/_detail_header.html renders the link with the
    // breadcrumb's list URL. Only a header without one gets a button here.
        var url = listUrl();
        var a = document.createElement(url ? 'a' : 'button');
        a.className = 'mc-back-to-list';
        a.textContent = window._mcUtil ? window._mcUtil.t('back_to_list', 'Back to ' +
            'list') : 'Back to list';
        if (url) {
          a.href = url;
        } else {
          a.type = 'button';
          a.addEventListener('click', function () {
            history.back();
          });
        }
        row.appendChild(a);
      }
  // A10: the page breadcrumb's last link is the resource list URL. Used as
  // the real href (same host only) so Back, Ctrl+click and middle-click all
  // open the list; without one the link falls back to history.back().
      function listUrl() {
        var bc = document.querySelector('.page-breadcrumb .breadcrumb, .breadcrumb');
        var links = bc ? bc.querySelectorAll('a') : [];
        var url = links.length ? links[links.length - 1].getAttribute('href') : null;
        if (!url) {
          return null;
        }
        try {
          return new URL(url, location.origin).host === location.host ? url : null;
        } catch (err) {
          return null;
        }
      }
      function resourceLabel() {
    // Heading for the leading (id/status) card = the resource type, taken from
    // the breadcrumb's last link (the list name, already translated). English
    // plurals are singularised (Volumes -> Volume, RBAC Policies -> RBAC
    // Policy); other languages keep the list name as rendered.
        var u = window._mcUtil;
        var bc = document.querySelector('.page-breadcrumb .breadcrumb, .breadcrumb');
        var links = bc ? bc.querySelectorAll('a') : [];
        var t = links.length ? (links[links.length - 1].textContent || '').trim() : '';
        if (!t) {
          return u ? u.t('details', 'Details') : 'Details';
        }
        if (!/^en(?:-|$)/i.test(u && u.lang() || 'en')) {
          return t;
        }
        if (/ies$/i.test(t)) {
          return t.replace(/ies$/i, 'y');
        }
        if (/s$/i.test(t)) {
          return t.replace(/s$/i, '');
        }
        return t;
      }
      function wrapOne(detail) {
        if (detail.dataset.mcCarded || detail.classList.contains('mc-instance-overview')) {
          return;
        }
        if (!detail.querySelector('dl.dl-horizontal')) {
          return;
        }
        detail.dataset.mcCarded = '1';
        var els = Array.prototype.slice.call(detail.children);
        var groups = [];
        var g = null;
        for (var i = 0; i < els.length; i++) {
          var el = els[i];
          if (el.tagName === 'H4') {
            g = [el];
            groups.push(g);
          } else if (el.tagName === 'HR') {
            if (el.parentNode) {
              el.parentNode.removeChild(el);
            }
          } else {
            if (!g) {
              g = [];
              groups.unshift(g);
            }
            g.push(el);
          }
        }
        detail.classList.add('mc-instance-overview');
        for (var k = 0; k < groups.length; k++) {
          var grp = groups[k];
          var noH4 = !(grp[0] && grp[0].tagName === 'H4');
          var hasTable = false;
          for (var t = 0; t < grp.length; t++) {
            if (grp[t].querySelector && grp[t].querySelector('table')) {
              hasTable = true;
            }
          }
          var sec = document.createElement('section');
          sec.className = 'mc-instance-card' + (noH4 || hasTable ? ' mc-instance-card--wide' : '');
          if (noH4) {
            var hh = document.createElement('h4');
            hh.textContent = resourceLabel();
            sec.appendChild(hh);
          }
          for (var m = 0; m < grp.length; m++) {
            sec.appendChild(grp[m]);
          }
          detail.appendChild(sec);
        }
      }
      function run() {
    // Django detail pages render a .detail-header; Angular routed-detail does
    // not, so this only touches Django pages (Angular handled separately).
        if (!document.querySelector('.detail-header')) {
          return;
        }
        addBack();
        var ds = document.querySelectorAll('#content_body .detail');
        for (var d = 0; d < ds.length; d++) {
          wrapOne(ds[d]);
        }
      }
      function init() {
        run();
        if (!window._mcUtil) {
          return;
        }
        var pending = false;
        window._mcUtil.onMutate(function () {
          if (pending) {
            return;
          }
          pending = true;
          setTimeout(function () { pending = false; run(); }, 150);
        });
      }
      if (document.readyState !== 'loading') {
        init();
      } else {
        document.addEventListener('DOMContentLoaded', init);
      }
    })();

// MyCloud: replace Octavia's dense magic-search toolbar with the mockup shape
// while still driving the real Horizon magic-search input underneath.
    (function () {
      function isLbPage() {
        return document.body.classList.contains('mc-lbaas-page');
      }
      function keyEvent(type, code) {
        var ev;
        try {
          ev = new KeyboardEvent(type, {
            bubbles: true,
            cancelable: true,
            key: code === 13 ? 'Enter' : '',
            code: code === 13 ? 'Enter' : '',
            keyCode: code,
            which: code
          });
          try {
            Object.defineProperty(ev, 'keyCode', { get: function () { return code; } });
            Object.defineProperty(ev, 'which', { get: function () { return code; } });
          } catch (ignore) { /* ignore */ }
        } catch (ignore) {
          ev = document.createEvent('Event');
          ev.initEvent(type, true, true);
          ev.keyCode = code;
          ev.which = code;
        }
        return ev;
      }
      function clickNative(el) {
        if (!el) {
          return;
        }
        if (window.angular) {
          try {
            window.angular.element(el).triggerHandler('click');
            return;
          } catch (ignore) { /* ignore */ }
        }
        el.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      }
      function submitSearch(preamble, value) {
        var nativeInput = preamble.querySelector('.hz-magic-search-bar .search-input');
        if (!nativeInput) {
          return;
        }
        if (!value) {
          clickNative(preamble.querySelector('.hz-magic-search-bar .magic-search-clear'));
          return;
        }
        nativeInput.value = value;
        nativeInput.dispatchEvent(new Event('input', { bubbles: true }));
        nativeInput.dispatchEvent(new Event('change', { bubbles: true }));
        nativeInput.dispatchEvent(keyEvent('keyup', 13));
      }
      function decoratePreamble(preamble) {
        if (!isLbPage() || !preamble || preamble.querySelector('.mc-lb-filterbar')) {
          return;
        }
        var nativeSearch = preamble.querySelector('.hz-magic-search-bar');
        if (!nativeSearch) {
          return;
        }
        nativeSearch.classList.add('mc-lb-native-search');
        var bar = document.createElement('div');
        bar.className = 'mc-lb-filterbar';
        var u = window._mcUtil;
        var esc = u.esc;
        bar.innerHTML =
      '<span class="mc-lb-filter-field" aria-hidden="true">' +
        esc(u.t('lb_filter_field', 'Name =')) + '</span>' +
      '<input type="text" class="form-control mc-lb-filter-input" name="mc-lb-filter" ' +
          'autocomplete="off" ' +
          'aria-label="' + esc(u.t('lb_filter_label', 'Filter load balancers')) + '">' +
      '<button type="button" class="btn btn-default ' +
          'mc-lb-filter-apply">' + esc(u.t('filter', 'Filter')) + '</button>';
        nativeSearch.parentNode.insertBefore(bar, nativeSearch);
        var input = bar.querySelector('.mc-lb-filter-input');
        var apply = bar.querySelector('.mc-lb-filter-apply');
        apply.addEventListener('click', function () {
          submitSearch(preamble, (input.value || '').trim());
        });
        input.addEventListener('keydown', function (ev) {
          if (ev.key === 'Enter' || ev.keyCode === 13) {
            ev.preventDefault();
            apply.click();
          }
        });
      }
      function fixActionsHeader(table) {
        if (!isLbPage() || !table) {
          return;
        }
        var headers = table.querySelectorAll('thead tr.table_column_header th, thead tr th');
        if (!headers.length) {
          return;
        }
        var last = headers[headers.length - 1];
        if ((last.textContent || '').trim()) {
          return;
        }
        if (!table.querySelector('td.actions_column, tbody .btn')) {
          return;
        }
        last.textContent = window._mcUtil.t('actions', 'Actions');
      }
      function run() {
        if (!isLbPage()) {
          return;
        }
        var preambles = document.querySelectorAll('#content_body hz-resource-table ' +
            '.hz-dynamic-table-preamble');
        for (var i = 0; i < preambles.length; i++) {
          decoratePreamble(preambles[i]);
        }
        var tables = document.querySelectorAll('#content_body hz-resource-table table.table');
        for (var t = 0; t < tables.length; t++) {
          fixActionsHeader(tables[t]);
        }
      }
      function init() {
        run();
    // The shared dispatcher is already rAF-batched, so run directly.
        if (window._mcUtil) {
          window._mcUtil.onMutate(run);
        }
      }
      if (document.readyState !== 'loading') {
        init();
      } else {
        document.addEventListener('DOMContentLoaded', init);
      }
    })();

// MyCloud: colour the Status / Power State cells of Django tables as pills
// (like the mockup). Columns are found by their Horizon column name
// (th[data-mc-col], see the theme's horizon/common/_data_table.html), not by
// the translated header. Only plain-text cells are touched; Angular tables are
// left alone. Re-runs on Horizon's AJAX row refreshes (the row is replaced).
    (function () {
      var u = window._mcUtil;
      if (!u) {
        return;
      }
      var classify = u.classify;
      var STATUS_COLUMNS = { status: true, state: true, power_state: true };
  // The Compute Host table has its own badges (Hypervisors module).
      var TABLES = '#content_body .table_wrapper table.datatable:not(#compute_host)';

  // Colour rule. Cells of a status=True column carry Horizon's class for
  // the column's status_choices: status_down (failed), warning (not in
  // status_choices: transitional/unknown, e.g. build, resize, migrating;
  // the row gets the same class) or status_up. status_up only means
  // "stable", not "healthy": SHUTOFF, PAUSED, SUSPENDED, SHELVED... are
  // status_up too, so it is never shown green on its own.
  //   1. status_down          -> err  (red)
  //   2. warning / unknown    -> info (blue, transitional)
  //   3. otherwise classify() on the English value (green/amber/...);
  //      anything it does not know stays muted (grey), status_up included.
  // classify() only knows English, so other locales get red/blue/grey.
      function kind(cell, label) {
        if (cell.classList.contains('status_down')) {
          return 'err';
        }
        if (cell.classList.contains('warning') || cell.classList.contains('status_unknown')) {
          return 'info';
        }
        return classify(label);
      }
      function badgeTable(table) {
        var headers = table.querySelectorAll('thead tr.table_column_header > th');
        var cols = [];
        for (var i = 0; i < headers.length; i++) {
          if (STATUS_COLUMNS[headers[i].getAttribute('data-mc-col')]) {
            cols.push(i);
          }
        }
        if (!cols.length) {
          return;
        }
        var rows = table.querySelectorAll('tbody > tr:not(.empty)');
        for (var r = 0; r < rows.length; r++) {
          var cells = rows[r].children;
          for (var c = 0; c < cols.length; c++) {
            var cell = cells[cols[c]];
            if (!cell) {
              continue;
            }
            var dw = cell.querySelector('.table_cell_data_wrapper') || cell;
            var badge = dw.querySelector('.mc-stat-badge');
            if (badge) {
              badge.className = 'mc-stat-badge ' + kind(cell, (badge.textContent || '').trim());
              continue;
            }
        // Never rewrite cells holding links, controls or Angular directives.
            if (dw.querySelector('a, button, input, select, textarea, [ng-bind], [ng-if]')) {
              continue;
            }
            var txt = (dw.textContent || '').trim();
            if (!txt) {
              continue;
            }
            var sp = document.createElement('span');
            sp.className = 'mc-stat-badge ' + kind(cell, txt);
            sp.textContent = txt;
            dw.textContent = '';
            dw.appendChild(sp);
          }
        }
      }
      function run() {
        var tables = document.querySelectorAll(TABLES);
        for (var t = 0; t < tables.length; t++) {
          badgeTable(tables[t]);
        }
      }
      function init() {
        run();
        var pending = false;
        function schedule() {
          if (pending) {
            return;
          }
          pending = true;
          window.setTimeout(function () { pending = false; run(); }, 0);
        }

    // Horizon replaces an updating row, then emits `update` on its table.
    // Hooking that lifecycle keeps status pills in sync without polling.
        if (window.jQuery) {
          window.jQuery(document).on(
        'update.mcStatusPills',
        '#content_body table.datatable',
        schedule);
        }

        u.onMutate(schedule);
      }
      if (document.readyState !== 'loading') {
        init();
      } else {
        document.addEventListener('DOMContentLoaded', init);
      }
    })();

// MyCloud: name links of Django tables are cut with an ellipsis by the theme
// CSS (td.anchor > a); expose the full name as the link's tooltip. The same
// goes for the plain-text Host and Image Name cells of Admin > Instances
// (R13-15). Adds a title where none exists and keeps its own titles in step
// with the text; never changes the text, the DOM structure or an upstream
// title, and leaves Angular tables alone (their names wrap). Attribute writes
// do not wake the shared observer (it watches childList/characterData only).
    (function () {
      var u = window._mcUtil;
      if (!u) {
        return;
      }
      var LINKS = '#content_body .table_wrapper table.datatable td.anchor > a';
      // A title written here is marked data-mc-name-title="1" so it can follow
      // the link text when that changes in place; a title that came from
      // upstream (no marker) is never touched, even when it is empty.
      // (data-mc-title is already the detail-card heading label used by the
      // CSS content: attr() rules, so the marker has its own name.)
      var MARK = 'data-mc-name-title';
      // Admin > Instances: columns found by their Horizon column name
      // (th[data-mc-col], the theme's horizon/common/_data_table.html).
      var CELL_TABLES = 'body.mc-admin-instances-page #content_body ' +
        '.table_wrapper table#instances.datatable';
      var CELL_COLS = ['host', 'image_name'];
      // Cells holding links, controls or Angular directives are not plain text.
      var NOT_PLAIN = 'a, button, input, select, textarea, [ng-bind], [ng-if]';
      // minLen: shorter texts (e.g. the "-" of a volume-booted instance) get no
      // title, and a title written here earlier is removed.
      function title(el, minLen) {
        var owned = el.getAttribute(MARK) === '1';
        if (el.hasAttribute('title') && !owned) {
          return;
        }
        var txt = (el.textContent || '').replace(/\s+/g, ' ').trim();
        if (txt.length < minLen) {
          if (owned) {
            el.removeAttribute('title');
            el.removeAttribute(MARK);
          }
          return;
        }
        if (el.getAttribute('title') !== txt) {
          el.setAttribute('title', txt);
        }
        if (!owned) {
          el.setAttribute(MARK, '1');
        }
      }
      function plainCells(table) {
        var hs = table.querySelectorAll('thead tr.table_column_header > th');
        var idx = [];
        for (var i = 0; i < hs.length; i++) {
          if (CELL_COLS.indexOf(hs[i].getAttribute('data-mc-col')) >= 0) {
            idx.push(i);
          }
        }
        var out = [];
        var rows = idx.length ? table.querySelectorAll('tbody > tr:not(.empty)') : [];
        for (var r = 0; r < rows.length; r++) {
          for (var c = 0; c < idx.length; c++) {
            var cell = rows[r].children[idx[c]];
            if (cell && cell.tagName === 'TD' && !cell.querySelector(NOT_PLAIN)) {
              out.push(cell);
            }
          }
        }
        return out;
      }
      function run() {
        var links = document.querySelectorAll(LINKS);
        for (var i = 0; i < links.length; i++) {
          title(links[i], 1);
        }
        var tables = document.querySelectorAll(CELL_TABLES);
        for (var t = 0; t < tables.length; t++) {
          var cells = plainCells(tables[t]);
          for (var c = 0; c < cells.length; c++) {
            title(cells[c], 2);
          }
        }
      }
      function init() {
        run();
        var pending = false;
        u.onMutate(function () {
          if (pending) {
            return;
          }
          pending = true;
          window.setTimeout(function () { pending = false; run(); }, 150);
        });
      }
      if (document.readyState !== 'loading') {
        init();
      } else {
        document.addEventListener('DOMContentLoaded', init);
      }
    })();

// MyCloud: Image detail — Image + Security side by side (2 cards), then
// Custom Properties full width below, like the default theme. The CSS >
// combinator is unreliable through Angular's custom-element wrappers, so
// normalise the rows in JS.
    (function () {
      function fix() {
        var ctrl = document.querySelector('[ng-controller^="ImageOverviewController"],' +
          '[ng-controller^="NetworkQoSOverviewController"]');
        if (!ctrl || ctrl.dataset.mcGrid) {
          return;
        }
    // children gives ELEMENT nodes only — no Angular comment nodes
        var rows = [];
        for (var i = 0; i < ctrl.children.length; i++) {
          if (ctrl.children[i].classList.contains('row')) {
            rows.push(ctrl.children[i]);
          }
        }
        if (rows.length < 2) {
          return; // Angular not done rendering yet
        }
        ctrl.dataset.mcGrid = '1';
        var CARD = 'padding:0 20px 16px!important;box-sizing:border-box;margin:0!important';
    // Row 0: Image + Security side by side — 2 equal cards (stretch to same
    // height so the shorter Security card has no bare gap below it).
        var r0 = rows[0];
        r0.style.cssText = 'display:flex!important;flex-wrap:wrap;align-items:stretch;margin:0 0 ' +
            '16px!important;gap:16px';
        for (var j = 0; j < r0.children.length; j++) {
          r0.children[j].style.cssText = 'flex:1 1 ' +
              '0;min-width:0;float:none!important;width:auto!important;' + CARD;
        }
    // Remaining rows (Custom Properties): full width.
        for (var k = 1; k < rows.length; k++) {
          rows[k].style.cssText = 'display:block!important;margin:0 0 16px!important';
          for (var m = 0; m < rows[k].children.length; m++) {
            rows[k].children[m].style.cssText = 'float:none!important;width:100%!important;' + CARD;
          }
        }
      }
      function init() {
        fix();
        if (!window._mcUtil) {
          return;
        }
        var pending = false;
        window._mcUtil.onMutate(function () {
          if (pending) {
            return;
          }
          pending = true;
          setTimeout(function () { pending = false; fix(); }, 150);
        });
      }
      if (document.readyState !== 'loading') {
        init();
      } else {
        document.addEventListener('DOMContentLoaded', init);
      }
    })();

// MyCloud: Admin Hypervisors page layout. Keep Horizon's real tables/actions,
// but combine capacity columns into the compact meter cells used by the mockup.
// Columns are found by their Horizon column name (th[data-mc-col], set by the
// theme's horizon/common/_data_table.html) and rows by data-object-id; every
// number comes from the typed JSON blocks of admin/hypervisors/index.html,
// never from the localized cell text.
    (function () {
      var u = window._mcUtil;
      if (!u || !document.getElementById('mc-hv-phys')) {
        return;
      }
      var esc = u.esc;
      var t = u.t;
      var PHYS = u.readJson('mc-hv-phys') || {};
      var PROV = u.readJson('mc-hv-prov') || [];
      var HV = {};
      (u.readJson('mc-hv-list') || []).forEach(function (h) { HV[h.id] = h; });
      var NONE = '–';

      function isNum(v) { return typeof v === 'number' && isFinite(v); }
      function fmtNum(v, digits) {
        if (!isNum(v)) {
          return NONE;
        }
        try {
          return v.toLocaleString(u.lang() || [], { maximumFractionDigits: digits || 0 });
        } catch (e) {
          return String(Math.round(v));
        }
      }
      function fmtMB(mb) {
        if (!isNum(mb)) {
          return NONE;
        }
        var gb = mb / 1024;
        if (gb >= 1024) {
          return fmtNum(gb / 1024, 1) + 'TB';
        }
        if (gb >= 100) {
          return fmtNum(gb, 0) + 'GB';
        }
        return fmtNum(gb, 1) + 'GB';
      }
      function fmtGB(gb) {
        if (!isNum(gb)) {
          return NONE;
        }
        if (gb >= 1024) {
          return fmtNum(gb / 1024, 1) + 'TB';
        }
        return fmtNum(gb, 0) + 'GB';
      }
      function pct(used, total) {
        if (!isNum(used) || !isNum(total) || total <= 0) {
          return null;
        }
        return Math.max(0, Math.round(used / total * 100));
      }
      function meterClass(value) {
        if (value >= 90) {
          return 'is-danger';
        }
        if (value >= 75) {
          return 'is-warn';
        }
        return 'is-ok';
      }
  // neutral: the denominator is a physical total, not what the scheduler
  // allows (allocation ratio unknown), so the meter is grey, not a warning.
      function meterBar(value, neutral) {
        if (value === null) {
          return '';
        }
        return '<div class="mc-meter" aria-hidden="true"><i class="' +
      (neutral ? 'is-neutral' : meterClass(value)) +
      '" style="transform:scaleX(' + Math.min(value, 100) / 100 + ')"></i></div>';
      }
      function meterHtml(usedText, totalText, value, cls, meta, neutral) {
        return '<div class="' + cls + '">' +
      '<div class="mc-hv-meter-line"><span>' + esc(usedText) + ' / ' + esc(totalText) + '</span>' +
      '<span class="mc-hv-pct">' + (value === null ? NONE : value + '%') + '</span></div>' +
      meterBar(value, neutral) +
      (meta ? '<div class="mc-hv-provider-meta">' + esc(meta) + '</div>' : '') +
      '</div>';
      }
  // Hypervisor tab meter for an overcommittable resource (vCPU, RAM): the
  // committed capacity (total x allocation ratio, from the host's Placement
  // provider) is the denominator when known; otherwise the physical total,
  // shown neutral with a "physical" note.
      function capacityMeter(used, physical, committed, fmt) {
        if (isNum(committed)) {
          return meterHtml(fmt(isNum(used) ? used : 0), fmt(committed),
                       pct(isNum(used) ? used : 0, committed), 'mc-hv-meter');
        }
        return meterHtml(fmt(isNum(used) ? used : 0), fmt(physical),
                     pct(isNum(used) ? used : 0, physical), 'mc-hv-meter',
                     t('hv_physical', 'physical'), true);
      }

  // th[data-mc-col] -> column index, for one table.
      function columns(table) {
        var map = {};
        var hs = table.querySelectorAll('thead tr.table_column_header > th');
        for (var i = 0; i < hs.length; i++) {
          var name = hs[i].getAttribute('data-mc-col');
          if (name) {
            map[name] = i;
          }
        }
        return map;
      }
      function headerCell(table, idx) {
        return table.querySelectorAll('thead tr.table_column_header > th')[idx] || null;
      }
      function dataRows(table) {
        var all = Array.prototype.slice.call(table.querySelectorAll('tbody > tr'));
        return all.filter(function (tr) {
          return tr.children && tr.children.length && !tr.classList.contains('empty');
        });
      }
      function hideColumn(table, idx) {
        if (typeof idx === 'undefined') {
          return;
        }
        var th = headerCell(table, idx);
        if (th) {
          th.classList.add('mc-hv-col-hide');
        }
        var rows = dataRows(table);
        for (var r = 0; r < rows.length; r++) {
          if (rows[r].children[idx]) {
            rows[r].children[idx].classList.add('mc-hv-col-hide');
          }
        }
      }
      function setHeader(table, idx, label) {
        var th = headerCell(table, idx);
        if (th) {
          th.textContent = label;
        }
      }
      function text(el) {
        return (el && el.textContent || '').replace(/\s+/g, ' ').trim();
      }
      function applyClientFilter(table, query) {
        query = (query || '').toLowerCase();
        var rows = dataRows(table);
        for (var i = 0; i < rows.length; i++) {
          var match = !query || text(rows[i]).toLowerCase().indexOf(query) !== -1;
          rows[i].style.display = match ? '' : 'none';
        }
      }
      function headerActions() {
        var uid = 'mc-hv-filter-' + Math.random().toString(36).slice(2);
        return '<div class="mc-hv-table-actions">' +
      '<label class="mc-hv-filter" ' +
          'for="' + uid + '"><input id="' + uid + '" type="search" name="mc-hv-filter" ' +
          'autocomplete="off" placeholder="' +
      esc(t('hv_filter_placeholder', 'Filter hosts…')) + '" aria-label="' +
      esc(t('filter', 'Filter')) + '" ' +
          'data-mc-hv-filter></label>' +
      '</div>';
      }
      function insertPanelHead(table, title, countText, withActions) {
        var wrapper = table.closest('.table_wrapper');
        if (!wrapper || wrapper.querySelector(':scope > .mc-hv-table-head')) {
          return;
        }
        wrapper.insertAdjacentHTML('afterbegin',
      '<div class="mc-hv-table-head"><div class="mc-hv-table-title">' + esc(title) + '</div>' +
      (countText ? '<span class="mc-hv-count">' + esc(countText) + '</span>' : '') +
      (withActions ? headerActions() : '') + '</div>');
        var input = withActions && wrapper.querySelector('[data-mc-hv-filter]');
        if (input) {
          input.addEventListener('input', function () { applyClientFilter(table, input.value); });
        }
      }

  // Placement provider for a hypervisor hostname: exact (case-insensitive)
  // name first; the short host name only when exactly one provider has it.
      function providerForHost(host) {
        var target = String(host || '').trim().toLowerCase();
        if (!target) {
          return null;
        }
        var shortTarget = target.split('.')[0];
        var shortMatches = [];
        for (var i = 0; i < PROV.length; i++) {
          var name = String(PROV[i].name || '').trim().toLowerCase();
          if (name === target) {
            return PROV[i];
          }
          if (name.split('.')[0] === shortTarget) {
            shortMatches.push(PROV[i]);
          }
        }
        return shortMatches.length === 1 ? shortMatches[0] : null;
      }

      function ensureHypervisorVcpuColumn(table, cols) {
        if (table.getAttribute('data-mc-vcpu') === '1') {
          return;
        }
        if (typeof cols.hostname === 'undefined' || typeof cols.memory_used === 'undefined') {
          return;
        }
        var ramTh = headerCell(table, cols.memory_used);
        var th = document.createElement('th');
        th.className = ramTh.className;
        th.setAttribute('data-mc-col', 'mc_vcpu');
        th.textContent = t('hv_vcpu', 'vCPU');
        ramTh.parentNode.insertBefore(th, ramTh);

        var rows = dataRows(table);
        for (var r = 0; r < rows.length; r++) {
          var cells = rows[r].children;
          if (!cells[cols.hostname] || !cells[cols.memory_used]) {
            continue;
          }
          var hv = HV[rows[r].getAttribute('data-object-id')];
          var provider = providerForHost(hv ? hv.host : text(cells[cols.hostname]));
          var td = document.createElement('td');
          td.setAttribute('data-mc-vcpu', '1');
          var hasVcpu = isNum(provider && provider.vcpus_capacity) &&
            provider.vcpus_capacity > 0 ||
            isNum(provider && provider.vcpus) && provider.vcpus > 0;
          if (provider && hasVcpu) {
            td.innerHTML = capacityMeter(provider.vcpus_used, provider.vcpus,
                                     provider.vcpus_capacity, fmtNum);
          } else {
            td.textContent = NONE;
          }
          cells[cols.memory_used].parentNode.insertBefore(td, cells[cols.memory_used]);
        }
        table.setAttribute('data-mc-vcpu', '1');
      }

      function decorateHypervisors(table) {
        if (table.classList.contains('mc-hv-enhanced')) {
          return;
        }
        var cols = columns(table);
        if (typeof cols.hostname === 'undefined' || typeof cols.memory_used === 'undefined' ||
        typeof cols.memory === 'undefined' || typeof cols.local_used === 'undefined' ||
        typeof cols.local === 'undefined') {
          return;
        }
    // Resolve every index before the vCPU column shifts the cells.
        var memUsed = cols.memory_used;
        var memTotal = cols.memory;
        var diskUsed = cols.local_used;
        var diskTotal = cols.local;
        var hostname = cols.hostname;
        var type = cols.hypervisor_type;
        var instances = cols.running_vms;
        var rows = dataRows(table);
        table.classList.add('mc-hv-enhanced');
        for (var r = 0; r < rows.length; r++) {
          var cells = rows[r].children;
          var hv = HV[rows[r].getAttribute('data-object-id')];
          if (cells[hostname] && !cells[hostname].querySelector('.mc-hv-host')) {
            var hvWrap = document.createElement('span'); hvWrap.className = 'mc-hv-host';
            var hvDot = document.createElement('span'); hvDot.className = 'mc-hv-dot';
            var hvInner = document.createElement('span');
            while (cells[hostname].firstChild) {
              hvInner.appendChild(cells[hostname].firstChild);
            }
            hvWrap.appendChild(hvDot); hvWrap.appendChild(hvInner);
            cells[hostname].appendChild(hvWrap);
          }
          if (typeof type !== 'undefined' && cells[type] &&
              !cells[type].querySelector('.mc-hv-tag')) {
            var tag = document.createElement('span');
            tag.className = 'mc-hv-tag';
            tag.textContent = text(cells[type]);
            cells[type].textContent = '';
            cells[type].appendChild(tag);
          }
      // Without raw numbers for this row the localized text stays as is.
          if (hv && cells[memUsed]) {
            var memProvider = providerForHost(hv.host);
            cells[memUsed].innerHTML = capacityMeter(
              hv.memory_mb_used, hv.memory_mb,
              memProvider && memProvider.memory_mb_capacity, fmtMB);
          }
          if (hv && cells[diskUsed]) {
            cells[diskUsed].innerHTML = meterHtml(fmtGB(hv.local_gb_used), fmtGB(hv.local_gb),
                                              pct(hv.local_gb_used, hv.local_gb), 'mc-hv-meter');
          }
          if (typeof instances !== 'undefined' && cells[instances]) {
            cells[instances].classList.add('mc-hv-instances');
          }
        }
        setHeader(table, memUsed, t('hv_ram', 'RAM'));
        setHeader(table, diskUsed, t('hv_local_storage', 'Local Storage'));
        hideColumn(table, memTotal);
        hideColumn(table, diskTotal);
        insertPanelHead(table, t('hv_hosts', 'Hosts'),
                    u.fmt(rows.length === 1
                      ? t('hv_hosts_count_one', '%(count)s host')
                      : t('hv_hosts_count_other', '%(count)s hosts'), { count: rows.length }),
                    false);
        ensureHypervisorVcpuColumn(table, columns(table));
      }

      var PROVIDER_GROUPS = [
    { key: 'vcpus', cols: ['vcpus_used', 'vcpus_reserved', 'vcpus', 'vcpus_ar'],
      label: ['hv_vcpus_group', 'vCPUs (used / committed · reserved · ratio)'], fmt: fmtNum },
    { key: 'pcpus', cols: ['pcpus_used', 'pcpus_reserved', 'pcpus', 'pcpus_ar'],
      label: ['hv_pcpus_group', 'pCPUs (used / committed · reserved · ratio)'], fmt: fmtNum },
    { key: 'memory_mb', cols: ['memory_used', 'memory_reserved', 'memory', 'memory_ar'],
      label: ['hv_memory_group', 'RAM (used / committed · reserved · ratio)'], fmt: fmtMB },
    { key: 'disk_gb', cols: ['disk_used', 'disk_reserved', 'disk', 'disk_ar'],
      label: ['hv_disk_group', 'Storage (used / committed · reserved · ratio)'], fmt: fmtGB }
      ];

  // Raw Placement numbers of one provider row. The Resource Provider tab is
  // not preloaded (Horizon fetches it by AJAX when opened), so the numbers
  // come from the row itself (data-mc-raw, written by the theme's
  // horizon/common/_data_table_row.html), never from the page-load JSON,
  // which may be stale or miss providers that appeared since.
      function providerRowData(tr) {
        var raw = tr.getAttribute('data-mc-raw');
        if (!raw) {
          return null;
        }
        try { return JSON.parse(raw); } catch (err) { return null; }
      }

  // Each resource is handled on its own: a null capacity means "no such
  // inventory / unknown" (the cell keeps Horizon's text), while 0 is real
  // data (shown, without a percentage).
      function decorateProviders(table) {
        if (table.classList.contains('mc-hv-provider-enhanced') ||
        table.classList.contains('mc-hv-provider-raw-missing')) {
          return false;
        }
        var cols = columns(table);
        if (typeof cols.name === 'undefined') {
          return false;
        }
        var rows = dataRows(table);
        var data = rows.map(providerRowData);
    // Without raw numbers for every row, leave Horizon's table untouched
    // rather than hiding columns or overwriting values.
        if (data.some(function (d) { return d === null; })) {
          table.classList.add('mc-hv-provider-raw-missing');
          return false;
        }
        table.classList.add('mc-hv-provider-enhanced');
        insertPanelHead(table, t('hv_resource_providers', 'Resource Providers'), '', true);

        for (var g = 0; g < PROVIDER_GROUPS.length; g++) {
          var grp = PROVIDER_GROUPS[g];
          var usedIdx = cols[grp.cols[0]];
          if (typeof usedIdx === 'undefined') {
            continue;
          }
          var decorated = false;
          for (var r = 0; r < rows.length; r++) {
            var cell = rows[r].children[usedIdx];
            var p = data[r];
            var capacity = p[grp.key + '_capacity'];
            if (!cell || !isNum(capacity)) {
              continue;
            }
            var used = isNum(p[grp.key + '_used']) ? p[grp.key + '_used'] : 0;
        // Placement schedules against the committed capacity
        // (total x allocation ratio), not the raw physical total.
            var meta = u.fmt(t('hv_reserved_ratio', 'reserved %(reserved)s \u00b7 ratio ' +
                '%(ratio)s'), {
                  reserved: grp.fmt(p[grp.key + '_reserved']),
                  ratio: fmtNum(p[grp.key + '_ar'], 2)
                });
            cell.innerHTML = meterHtml(grp.fmt(used), grp.fmt(capacity), pct(used, capacity),
                                   'mc-hv-provider-meter', meta);
            decorated = true;
          }
      // Only fold the reserved/total/ratio columns into the meter when at
      // least one row of this resource got a meter; otherwise keep them.
          if (!decorated) {
            continue;
          }
          setHeader(table, usedIdx, t(grp.label[0], grp.label[1]));
          hideColumn(table, cols[grp.cols[1]]);
          hideColumn(table, cols[grp.cols[2]]);
          hideColumn(table, cols[grp.cols[3]]);
        }
        return true;
      }

  // Horizon marks status=True cells with status_up / status_down.
      function setBadge(cell, kind) {
        var holder = cell.querySelector('.table_cell_data_wrapper') || cell;
        var badge = holder.querySelector('.mc-stat-badge');
        if (!badge) {
          var label = text(holder);
          if (!label) {
            return;
          }
          badge = document.createElement('span');
          badge.textContent = label;
          holder.textContent = '';
          holder.appendChild(badge);
        }
        badge.className = 'mc-stat-badge ' + kind;
      }
      function decorateComputeHosts(table) {
        if (table.classList.contains('mc-hv-compute-enhanced')) {
          return;
        }
        var cols = columns(table);
        if (typeof cols.host === 'undefined') {
          return;
        }
        table.classList.add('mc-hv-compute-enhanced');
        insertPanelHead(table, t('hv_compute_hosts', 'Compute Hosts'), '', true);

        var up = 0;
        var down = 0;
    // Own rule, not the shared status-pill one: here status_up/status_down
    // come from two-value choices (service enabled/disabled, state up/down),
    // where "up" really means the service is running, so up stays green.
        var rows = dataRows(table);
        for (var r = 0; r < rows.length; r++) {
          var cells = rows[r].children;
          var st = typeof cols.status !== 'undefined' ? cells[cols.status] : null;
          if (st) {
            setBadge(st, st.classList.contains('status_down') ? 'muted' : 'info');
          }
          var sv = typeof cols.state !== 'undefined' ? cells[cols.state] : null;
          if (sv) {
            var isDown = sv.classList.contains('status_down');
            setBadge(sv, isDown ? 'err' : 'ok');
            if (isDown) {
              down++;
            } else {
              up++;
            }
          }
        }
        var trend = document.getElementById('mc-hv-host-trend');
        if (trend && (up || down)) {
          trend.textContent = u.fmt(t('hv_up_down', '%(up)s up · %(down)s ' +
              'down'), { up: up, down: down });
        }
      }

  // Summary cards, vCPU and RAM handled independently.
  // Hypervisor / Compute Host tabs: Nova usage against the committed
  // Placement capacity when it is known (0 included), else against the
  // physical total, shown neutral with a "physical" note (same rule as the
  // meters). Resource Provider tab: Placement usage against committed
  // capacity of the providers actually listed in that tab (the page-load
  // JSON until the tab has been fetched); a resource without capacity data
  // says "Placement data unavailable" instead of showing physical numbers.
  // Unchanged values are not rewritten: writing text is a DOM mutation that
  // would wake the shared observer again.
      function setText(id, value) {
        var el = document.getElementById(id);
        if (el && el.textContent !== String(value)) {
          el.textContent = value;
        }
      }
      function setTrend(id, value, text, neutral) {
        var el = document.getElementById(id);
        if (!el) {
          return;
        }
        el.classList.remove('is-ok', 'is-warn', 'is-danger');
        var hasText = typeof text === 'string';
        var label;
        if (hasText) {
          label = text;
        } else if (value === null) {
          label = NONE;
        } else {
          label = value + '%' + (neutral ? ' ' + t('hv_physical', 'physical') : '');
        }
        if (el.textContent !== label) {
          el.textContent = label;
        }
        if (!hasText && value !== null && !neutral) {
          el.classList.add(meterClass(value));
        }
      }
  // c: {used, total, neutral, unavailable}
      function renderCard(prefix, c, fmt) {
        if (c.unavailable) {
          setText(prefix + '-used', NONE);
          setText(prefix + '-total', NONE);
          setTrend(prefix + '-pct', null, t('hv_placement_unavailable', 'Placement data ' +
              'unavailable'));
          return;
        }
        setText(prefix + '-used', fmt(c.used));
        setText(prefix + '-total', fmt(c.total));
        setTrend(prefix + '-pct', pct(c.used, c.total), null, c.neutral);
      }
      function sum(list, key) {
        var s = null;
        for (var i = 0; i < list.length; i++) {
          if (list[i] && isNum(list[i][key])) {
            s = (s || 0) + list[i][key];
          }
        }
        return s;
      }
      function currentProviders() {
        var table = document.querySelector('#content_body .mc-hv-tabs-shell table#providers');
        if (!table) {
          return PROV;
        }
        return dataRows(table).map(providerRowData).filter(function (d) { return d !== null; });
      }
      function syncCapacity() {
        var active = document.querySelector('.mc-hv-tabs-shell .nav-tabs li.active a');
        var target = '';
        if (active) {
          target = active.getAttribute('data-target') || active.getAttribute('href') || '';
        }
        var providers = currentProviders();
        var vc = sum(providers, 'vcpus_capacity');
        var mc = sum(providers, 'memory_mb_capacity');
        if (target.indexOf('__provider') === -1) {
          renderCard('mc-hv-vcpu', isNum(vc)
            ? { used: PHYS.vcpus_used, total: vc }
            : { used: PHYS.vcpus_used, total: PHYS.vcpus, neutral: true }, fmtNum);
          renderCard('mc-hv-ram', isNum(mc)
            ? { used: PHYS.memory_mb_used, total: mc }
            : { used: PHYS.memory_mb_used, total: PHYS.memory_mb, neutral: true }, fmtMB);
          return;
        }
        renderCard('mc-hv-vcpu', isNum(vc)
          ? { used: sum(providers, 'vcpus_used') || 0, total: vc }
          : { unavailable: true }, fmtNum);
        renderCard('mc-hv-ram', isNum(mc)
          ? { used: sum(providers, 'memory_mb_used') || 0, total: mc }
          : { unavailable: true }, fmtMB);
      }

      function run() {
        var shell = '#content_body .mc-hv-tabs-shell ';
        var hv = document.querySelector(shell + 'table#hypervisors');
        if (hv) {
          decorateHypervisors(hv);
        }
        var prov = document.querySelector(shell + 'table#providers');
    // Newly decorated = the tab content just arrived: refresh the cards.
        if (prov && decorateProviders(prov)) {
          syncCapacity();
        }
        var hosts = document.querySelector(shell + 'table#compute_host');
        if (hosts) {
          decorateComputeHosts(hosts);
        }
      }
      function init() {
        run();
        syncCapacity();
        document.addEventListener('click', function (event) {
          var tab = event.target.closest && event.target.closest('.mc-hv-tabs-shell .nav-tabs ' +
              'a[data-toggle="tab"]');
          if (tab) {
            setTimeout(syncCapacity, 0);
          }
        });
        if (window.jQuery) {
          window.jQuery(document).on('shown.bs.tab', '.mc-hv-tabs-shell .nav-tabs ' +
              'a[data-toggle="tab"]', syncCapacity);
        }
        var pending = false;
        u.onMutate(function () {
          if (pending) {
            return;
          }
          pending = true;
          setTimeout(function () { pending = false; run(); }, 150);
        });
      }
      if (document.readyState !== 'loading') {
        init();
      } else {
        document.addEventListener('DOMContentLoaded', init);
      }
    })();

// MyCloud: give Create/Allocate/Import/Launch controls a semantic SVG icon
// from the same icon set as the design mockup. Delete/Edit stay untouched.
// Idempotent + re-runs on AJAX refresh.
//
// Which controls get an icon is decided from markup only (Horizon action ids
// and classes, the create "+" icon, cancel classes/handlers), never from the
// translated label. The icon itself comes from the target URL or the current
// panel; the English label is only a last-resort hint for picking a glyph.
// Horizon's own icon node is kept (it may carry an Angular spinner binding)
// and only hidden by CSS while idle; controls are never replaced.
    (function () {
      var u = window._mcUtil;
      if (!u) {
        return;
      }
      var IC = u.ICONS;
      var RULES = [
    [/instance/, 'server'],
    [/key pair/, 'key-round'], [/server group/, 'boxes'], [/security group/, 'shield'],
    [/group type/, 'tags'], [/volume type/, 'tag'], [/host aggregate/, 'layers'],
    [/flavor/, 'cpu'], [/rbac/, 'shield-check'], [/namespace/, 'tags'],
    [/qos/, 'gauge'], [/trunk/, 'cable'], [/router/, 'router'],
    [/\brule\b/, 'shield-plus'], [/forwarding/, 'forward'],
    [/floating ip|allocate ip|\bip\b/, 'globe'],
    [/domain/, 'building-2'], [/project/, 'folder'], [/identity provider/, 'fingerprint'],
    [/application credential/, 'key-round'], [/credential/, 'id-card'], [/mapping/, 'git-compare'],
    [/role/, 'award'], [/load balancer/, 'scale'], [/image/, 'image'],
    [/network/, 'network'], [/container/, 'package'], [/volume group/, 'library-big'],
    [/snapshot/, 'camera'], [/volume/, 'database'], [/\buser\b/, 'user'], [/group/, null]
      ];
      function pickFromLabel(label) {
        var l = (label || '').toLowerCase();
        for (var i = 0; i < RULES.length; i++) {
          if (RULES[i][0].test(l)) {
            if (RULES[i][1] === null) {
              return /identity|\/groups/.test(location.pathname) ? 'users' : 'library-big';
            }
            return RULES[i][1];
          }
        }
        return null;
      }
      function iconKey(el) {
        var href = el.getAttribute && el.getAttribute('href');
        return href && href.charAt(0) !== '#' && u.iconForPath(href) ||
           u.iconForPath(location.pathname) ||
           pickFromLabel((el.textContent || el.value || '').replace(/\s+/g, ' ').trim());
      }
      function svg(key) {
        return '<svg class="mc-act-ic" aria-hidden="true" viewBox="0 0 24 24" fill="none" ' +
            'stroke="currentColor" stroke-width="1.9" stroke-linecap="round" ' +
            'stroke-linejoin="round">' + IC[key] + '</svg>';
      }
  // Add our icon next to Horizon's icon node (kept for its bindings).
      function addIcon(btn, key) {
        var fa = btn.querySelector('.fa, .glyphicon, i[class*="fa-"]');
        btn.classList.add('mc-keep-fa');
        if (fa) {
          fa.insertAdjacentHTML('afterend', svg(key));
        } else {
          btn.insertAdjacentHTML('afterbegin', svg(key));
        }
      }
      function isTransferAction(btn) {
        if (!btn || !btn.matches) {
          return false;
        }
        if (btn.matches('.membership a[href="#add_remove"], .fa-arrow-up, .fa-arrow-down')) {
          return true;
        }
        return !!(btn.closest && btn.closest('.transfer-table, .metadata-tree') &&
      (btn.matches('.fa-plus, .fa-minus') || btn.querySelector('.fa-plus, .fa-minus, ' +
          '.fa-arrow-up, .fa-arrow-down')));
      }
      function setTransferState(btn, isAdd) {
        var injected = btn.querySelectorAll('.mc-act-ic, .mc-btn-ic');
        for (var i = 0; i < injected.length; i++) {
          injected[i].remove();
        }
        btn.classList.remove('mc-create-btn', 'mc-transfer-add', 'mc-transfer-remove',
                             'mc-keep-fa');
        btn.classList.add(isAdd ? 'mc-transfer-add' : 'mc-transfer-remove');
      }
      function decorateTransferActions() {
        var membership = document.querySelectorAll('.membership a[href="#add_remove"]');
        for (var i = 0; i < membership.length; i++) {
          var memberButton = membership[i];
          var isAvailable = !!(memberButton.closest && memberButton.closest('.available_members'));
          setTransferState(memberButton,
                           isAvailable || (memberButton.textContent || '').trim() === '+');
        }
        var transfers = document.querySelectorAll(
      '.transfer-table .fa-arrow-up, .transfer-table .fa-arrow-down,' +
      '.transfer-table .fa-plus, .transfer-table .fa-minus,' +
      '.metadata-tree .fa-plus, .metadata-tree .fa-minus');
        for (var j = 0; j < transfers.length; j++) {
          var control = transfers[j];
          var button = control.matches('.btn, button, ' +
              'a') ? control : control.closest('.btn, button, a');
          if (!button) {
            continue;
          }
          setTransferState(button,
        control.matches('.fa-arrow-up, ' +
            '.fa-plus') || !!control.querySelector('.fa-arrow-up, .fa-plus'));
        }
      }
      function bindTransferActions() {
        document.addEventListener('click', function (event) {
          var target = event.target && event.target.closest
            ? event.target.closest('.membership a[href="#add_remove"]')
            : null;
          if (!target) {
            return;
          }
      // Horizon's delegated membership handler runs on the list before this
      // document handler. Read the new parent/text and repaint in the same
      // click instead of waiting for the debounced mutation observer.
          var isAvailable = !!(target.closest && target.closest('.available_members'));
          setTransferState(target, isAvailable || (target.textContent || '').trim() === '+');
        });
      }
  // Table toolbar actions that create something: Django action ids
  // (<table>__action_<name>) / classes, or the create "+" icon that both
  // Django LinkActions and Angular create actions render.
      var CREATE_ID = /__action_(create|launch|import|allocate|add|register)/;
      function isCreateAction(btn) {
        return CREATE_ID.test(btn.id || '') ||
      btn.classList.contains('btn-create') || btn.classList.contains('btn-launch') ||
      !!btn.querySelector('.fa-plus, .fa-cloud-upload');
      }
      function decorate(btn) {
        if (isTransferAction(btn)) {
          return;
        }
        if (btn.querySelector('.mc-act-ic, .mc-btn-ic')) {
          return; // already has our icon
        }
        if (!isCreateAction(btn)) {
          return;
        }
        var key = iconKey(btn);
        if (!key) {
          return;
        }
        addIcon(btn, key);
        if (!btn.classList.contains('btn-launch')) {
          btn.classList.add('mc-create-btn'); // brand-blue, like the mockup
        }
      }
  // Modal/wizard primary button (NOT Next/Back), including the Launch
  // Instance finish button whose icon node carries the Angular spinner.
  // Django modals submit with <input type=submit>, which cannot hold a child
  // icon; the theme CSS draws that icon, the input is left untouched.
      function decorateModals() {
        var sbs = document.querySelectorAll(
      '.modal-footer ' +
          'button.btn-primary:not(.next):not(.back):not(.button-next):not(.button-previous),' +
      '.modal-footer a.btn-primary:not(.next):not(.back),' +
      '.ng-wizard .btn.finish');
        for (var i = 0; i < sbs.length; i++) {
          var sb = sbs[i];
          if (isTransferAction(sb)) {
            continue;
          }
          if (sb.querySelector('.mc-act-ic, .mc-btn-ic')) {
            continue;
          }
          if (/\b(next|back|fa-arrow-up|fa-arrow-down)\b/.test(sb.className)) {
            continue;
          }
          var key = u.iconForPath(location.pathname);
          if (!key) {
            continue;
          }
          addIcon(sb, key);
        }
      }
  // Cancel buttons in modals/wizards: give them a consistent X icon.
      var X_ICON = '<svg class="mc-act-ic" aria-hidden="true" viewBox="0 0 24 24" fill="none" ' +
          'stroke="currentColor" stroke-width="1.9" stroke-linecap="round" ' +
          'stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>';
      var CANCEL = '.modal .btn.cancel, .modal .btn[ng-click*="cancel"], .modal ' +
          '.btn[ng-click*="$dismiss"],' +
               '.ng-wizard .btn[ng-click*="cancel"]';
      function decorateCancel() {
        var btns = document.querySelectorAll(CANCEL);
        for (var i = 0; i < btns.length; i++) {
          var b = btns[i];
          if (b.classList.contains('close')) {
            continue;
          }
          if (b.querySelector('.mc-act-ic')) {
            continue;
          }
          if (b.querySelector('.fa, .glyphicon, i[class*="fa-"]')) {
            continue; // already has (masked X)
          }
          b.insertAdjacentHTML('afterbegin', X_ICON);
        }
      }
      function syncSpinnerScrim() {
        var spinners = document.querySelectorAll('.modal.loading, .modal.modal-wait-spinner');
        var isOpen = false;
        for (var i = 0; i < spinners.length; i++) {
          var spinner = spinners[i];
          if (spinner.classList.contains('in') || spinner.classList.contains('show') ||
          window.getComputedStyle(spinner).display !== 'none') {
            isOpen = true;
            break;
          }
        }
        document.body.classList.toggle('mc-spinner-modal-open', isOpen);
      }
      function run() {
        syncSpinnerScrim();
        decorateTransferActions();
    // Django toolbars (.table_actions) are drawn by CSS (R20-04); only the
    // client-rendered Angular toolbars are decorated here.
        var btns = document.querySelectorAll(
      '#content_body .hz-dynamic-table-actions a.btn, #content_body .hz-dynamic-table-actions ' +
          'button.btn');
        for (var i = 0; i < btns.length; i++) {
          decorate(btns[i]);
        }
        decorateModals();
        decorateCancel();
      }
      function init() {
        bindTransferActions();
        run();
    // Shared body-wide dispatcher already batches mutation bursts into one
    // animation frame. Decorate immediately in that frame so modal labels and
    // their icons paint together instead of exposing the native button first.
        u.onMutate(run);
      }
      init();
      if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', run, { once: true });
      }
    })();

// MyCloud (R20-10): the theme keeps the page scrollbar's gutter
// (html { scrollbar-gutter: stable }), so hiding the scrollbar for a
// Bootstrap modal leaves no gap to fill. Bootstrap 3 would still pad the body
// and the fixed top bar by the scrollbar width, making the page behind a
// Django modal 15px narrower; tell it there is nothing to compensate.
    (function () {
      function patch() {
        var $ = window.jQuery;
        var Modal = $ && $.fn && $.fn.modal && $.fn.modal.Constructor;
        if (!Modal || Modal.prototype.mcGutter || !window.CSS || !CSS.supports ||
            !CSS.supports('scrollbar-gutter', 'stable')) {
          return;
        }
        Modal.prototype.mcGutter = true;
        Modal.prototype.checkScrollbar = function () {
          this.bodyIsOverflowing = false;
          this.scrollbarWidth = 0;
        };
      }
      patch();
      if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', patch, { once: true });
      }
    })();

// MyCloud: close the off-canvas sidebar (mobile/tablet) when the backdrop or a
// nav link is tapped. Horizon's own hamburger toggles the `.on-screen` class;
// this just adds the expected "tap outside / navigate to close" behaviour.
    (function () {
      function close() {
        var sb = document.getElementById('sidebar');
        var mask = document.getElementById('sidebar-mask');
        if (sb) { sb.classList.remove('on-screen'); }
        if (mask) { mask.classList.remove('on-screen'); }
      }
      document.addEventListener('click', function (e) {
        var t = e.target;
        if (!t || !t.closest) { return; }
        if (t.closest('#sidebar-mask')) { close(); return; }
        if (t.closest('#sidebar a.openstack-panel')) { close(); }
      });
    })();

  } // MC_PAGE

// MyCloud: login page (body#splash, Horizon's auth/_login_page.html with the
// theme's _login_form.html blocks). Blocks a second submit and shows a
// spinner on the button, and adds a keyboard-accessible show/hide password
// button. Labels come from data-* attributes on #loginBtn. The re-login
// modal (auth/_login_modal.html) is left to Horizon: its styling lives under
// #splash .login only, and a second reveal control would conflict with
// Horizon's own .password-icon there.
  (function () {
    var FORM = 'body#splash form[action$="/auth/login/"]';
    var EYE = '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7z"/><circle cx="12" ' +
        'cy="12" r="3"/>';
    var EYE_OFF = '<path d="M9.9 5.2A9.8 9.8 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 ' +
        '4"/><path d="M6.3 6.3A17 17 0 0 0 2 12s3.5 7 10 7a9.8 9.8 0 0 0 4.1-.9"/><path d="M3 ' +
        '3l18 18"/>';

    function label(form, name, fallback) {
      var btn = form.querySelector('#loginBtn');
      return btn && btn.getAttribute(name) || fallback;
    }
    function eyeSvg(paths) {
      return '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" ' +
          'stroke="currentColor" stroke-width="2" stroke-linecap="round" ' +
          'stroke-linejoin="round">' + paths + '</svg>';
    }
    function revealDisabled() {
      var conf = window.horizon && window.horizon.conf;
      return !!(conf && conf.disable_password_reveal);
    }
    function addEye(form) {
      if (revealDisabled() || form.querySelector('.mc-eye')) {
        return;
      }
      var pw = form.querySelector('input[name="password"]');
      if (!pw || pw.type !== 'password') {
        return;
      }
      var show = label(form, 'data-mc-show-label', 'Show password');
      var hide = label(form, 'data-mc-hide-label', 'Hide password');
      var eye = document.createElement('button');
      eye.type = 'button';
      eye.className = 'mc-eye';
      eye.setAttribute('aria-pressed', 'false');
      eye.setAttribute('aria-label', show);
      eye.innerHTML = eyeSvg(EYE_OFF);
      pw.insertAdjacentElement('afterend', eye);
      pw.classList.add('mc-pw');
      form.classList.add('mc-has-eye');
      eye.addEventListener('click', function () {
      // Look the field up again: Horizon's own reveal helper may have
      // replaced the input element.
        var field = form.querySelector('input[name="password"]');
        if (!field) {
          return;
        }
        var reveal = field.type === 'password';
        field.type = reveal ? 'text' : 'password';
        eye.setAttribute('aria-pressed', reveal ? 'true' : 'false');
        eye.setAttribute('aria-label', reveal ? hide : show);
        eye.innerHTML = eyeSvg(reveal ? EYE : EYE_OFF);
      });
    }
    function setBusy(form, busy) {
      var btn = form.querySelector('#loginBtn');
      if (busy) {
        form.setAttribute('data-mc-submitting', '1');
      } else {
        form.removeAttribute('data-mc-submitting');
      }
      if (!btn) {
        return;
      }
      var text = btn.querySelector('.mc-btn-label');
      if (text) {
        if (!btn.hasAttribute('data-mc-idle-label')) {
          btn.setAttribute('data-mc-idle-label', text.textContent);
        }
        text.textContent = busy
          ? label(form, 'data-mc-busy-label', text.textContent)
          : btn.getAttribute('data-mc-idle-label');
      }
      btn.classList.toggle('mc-busy', busy);
      btn.disabled = busy;
      if (busy) {
        btn.setAttribute('aria-busy', 'true');
      } else {
        btn.removeAttribute('aria-busy');
      }
    }

  // Delegated on document; FORM limits it to the login page.
    document.addEventListener('submit', function (e) {
      var form = e.target;
      if (!form.matches || !form.matches(FORM)) {
        return;
      }
      if (form.getAttribute('data-mc-submitting') === '1') { e.preventDefault(); return; }
      if (e.defaultPrevented) {
        return;
      }
      setBusy(form, true);
    });
  // Belt-and-braces: swallow clicks on a button whose form is submitting.
    document.addEventListener('click', function (e) {
      var btn = e.target.closest ? e.target.closest('#loginBtn') : null;
      if (btn && btn.form && btn.form.getAttribute('data-mc-submitting') === '1') {
        e.preventDefault();
      }
    }, true);
  // Back/forward cache: a restored page must not stay locked.
    window.addEventListener('pageshow', function (e) {
      if (!e.persisted) {
        return;
      }
      var forms = document.querySelectorAll(FORM);
      for (var i = 0; i < forms.length; i++) {
        setBusy(forms[i], false);
      }
    });

    function run() {
      var forms = document.querySelectorAll(FORM);
      for (var i = 0; i < forms.length; i++) {
        addEye(forms[i]);
      }
    }
    function init() {
      run();
      if (window._mcUtil) {
        window._mcUtil.onMutate(run);
      }
    }
    if (document.readyState !== 'loading') {
      init();
    } else {
      document.addEventListener('DOMContentLoaded', init);
    }
  })();
})();
