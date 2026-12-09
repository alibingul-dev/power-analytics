/* Power Analytics · TL karşılıkları (Ali, 28 Kas 2026 sesli toplantı; kurulum 9 Ara 2026).
   Yalnız TR görünümde: $/€ geçen her metnin yanına "(≈ X TL)" ekler, sayfa sonuna kur kaynağı ve tarihi yazar.
   Kur: rates.json (TCMB döviz satış, günlük iş akışı). 26 saatten eski kur "kur bayat" etiketi alır.
   Metin düğümlerine dokunmaz (i18n.js orijinal EN metni o düğümlerde tutar); yalnız arkalarına ayrı <span> koyar. */
(function () {
  var R = null, STALE_H = 26, MARK = "fx-tl", NOTE = "fx-note";
  var SKIP = "script,style,svg,textarea,select,option,input,.posttext,.lang-sw,.fx-tl,.fx-note,[data-nofx]";
  var RX = /([$€])\s?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s?(bn|m|k)?(?![A-Za-z])(\s?\/\s?(MWh|kWh|kW|MW))?(\s?per kW-year)?/g;
  var done = new WeakMap();

  function tr() { return document.documentElement.lang === "tr"; }
  function n(v, d) { return v.toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d }); }
  /* Hafta sonu sayılmaz: Cuma kuru Pazartesi bülteni gelene kadar geçerli (Ali, 9 Ara 2026).
     Yaş = yayından bu yana geçen saatler, İstanbul saatiyle Cumartesi ve Pazar saatleri hariç. */
  function ageH() {
    var t = new Date(R.published).getTime(), now = Date.now(), h = 0;
    if (!isFinite(t)) return Infinity;
    for (; t < now && h < 1000; t += 36e5) {
      var d = new Date(t + 3 * 36e5).getUTCDay();          // İstanbul = UTC+3
      if (d !== 0 && d !== 6) h += Math.min(1, (now - t) / 36e5);
    }
    return h;
  }
  function stale() { return !(ageH() <= STALE_H); }
  function trDate(s) { var p = s.split("-"); return p[2] + "." + p[1] + "." + p[0]; }

  function tl(sym, num, suf, unit, perkw) {
    var v = parseFloat(num.replace(/,/g, "")) * (sym === "$" ? R.usd_try : R.eur_try);
    if (!isFinite(v) || v === 0) return null;
    var big = { bn: 1e9, m: 1e6, k: 1e3 }[suf] || 1; v *= big;
    var s;
    if (v >= 1e9) s = n(v / 1e9, 1) + " mr TL";
    else if (v >= 1e6) s = n(v / 1e6, 1) + " mn TL";
    else s = n(v, v < 100 ? 1 : 0) + " TL";
    if (unit) s += "/" + unit;
    if (perkw) s += " / kW-yıl";
    return "≈ " + s;
  }

  function scan(t) {
    var txt = t.nodeValue, out = [], m;
    if (!txt || (txt.indexOf("$") < 0 && txt.indexOf("€") < 0)) return out;
    RX.lastIndex = 0;
    while ((m = RX.exec(txt))) { var s = tl(m[1], m[2], m[3], m[5], m[6]); if (s) out.push(s); }
    return out;
  }

  function mark(t) {
    if (!t.parentNode || (t.parentNode.closest && t.parentNode.closest(SKIP))) return;
    var key = t.nodeValue;
    if (done.get(t) === key) return;
    var nx = t.nextSibling;
    if (nx && nx.nodeType === 1 && nx.classList.contains(MARK)) nx.remove();
    done.set(t, key);
    var parts = scan(t); if (!parts.length) return;
    var sp = document.createElement("span");
    sp.className = MARK; sp.setAttribute("data-noi18n", "");
    sp.title = "TCMB döviz satış kuru, " + trDate(R.date) + (stale() ? " · kur bayat" : "");
    sp.textContent = " (" + parts.join(" · ") + ")";
    t.parentNode.insertBefore(sp, t.nextSibling);
  }

  function walk(root) {
    if (root.nodeType === 3) return mark(root);
    if (root.nodeType !== 1 || (root.closest && root.closest(SKIP))) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), t, list = [];
    while ((t = w.nextNode())) list.push(t);
    list.forEach(mark);
  }

  function note() {
    var el = document.querySelector("." + NOTE);
    if (!el) { el = document.createElement("p"); el.className = NOTE; el.setAttribute("data-noi18n", ""); (document.querySelector("main") || document.body).appendChild(el); }
    el.textContent = "TL karşılıkları: TCMB döviz satış kuru, " + trDate(R.date) +
      " (1 USD = " + n(R.usd_try, 2) + " TL · 1 EUR = " + n(R.eur_try, 2) + " TL). Yaklaşık değerdir." +
      (stale() ? " Kur bayat · " + trDate(R.date) : "");
    el.classList.toggle("stale", stale());
  }

  function clear() {
    document.querySelectorAll("." + MARK + ",." + NOTE).forEach(function (e) { e.remove(); });
    done = new WeakMap();
  }

  function apply() { if (!R) return; if (tr()) { walk(document.body); note(); } else clear(); }

  function init() {
    var css = document.createElement("style");
    css.textContent = ".fx-tl{color:var(--muted,#8A9BB0);font-size:.86em;font-weight:400;white-space:normal}" +
      ".fx-note{color:var(--muted,#8A9BB0);font-size:12px;line-height:1.5;margin:18px 16px;text-align:center}" +
      ".fx-note.stale{color:#F59E0B}";
    document.head.appendChild(css);
    new MutationObserver(function (ms) {
      if (!R) return;
      var langChange = false;
      ms.forEach(function (m) {
        if (m.type === "attributes") { langChange = true; return; }
        if (!tr()) return;
        if (m.type === "characterData") mark(m.target);
        else m.addedNodes.forEach(function (x) { if (!(x.nodeType === 1 && (x.classList.contains(MARK) || x.classList.contains(NOTE)))) walk(x); });
      });
      if (langChange) apply();
    }).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"], childList: true, subtree: true, characterData: true });
    fetch("rates.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (j && j.usd_try > 0 && j.eur_try > 0 && j.date && j.published) { R = j; apply(); } })
      .catch(function () {});
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
