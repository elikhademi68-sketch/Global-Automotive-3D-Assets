// Apply the saved theme before the stylesheet paints, without inline script
// (the strict CSP allows same-origin script files only). This file never reads or
// writes any API key or vehicle data.
(function () {
  try {
    var prefs = null;
    try { prefs = JSON.parse(localStorage.getItem('g3d.obd.ai.preferences.v1') || 'null'); } catch (err) { prefs = null; }
    var theme = prefs && (prefs.theme === 'light' || prefs.theme === 'dark' || prefs.theme === 'system') ? prefs.theme : 'dark';
    if (theme === 'system') {
      var mq = window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null;
      theme = mq && mq.matches ? 'light' : 'dark';
    }
    document.documentElement.setAttribute('data-theme', theme);
    document.documentElement.style.colorScheme = theme;
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', theme === 'light' ? '#f3f8fc' : '#070c12');
  } catch (err) {
    try { document.documentElement.setAttribute('data-theme', 'dark'); } catch (e) { /* ignore */ }
  }
})();
