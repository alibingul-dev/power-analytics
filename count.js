/* Traffic for standalone pages: GoatCounter (poweranalytics), no cookies, no personal data.
   Live path only. Inside a frame nothing is sent: index.html already counts that hash route. */
(function () {
  if (!/^\/power-analytics\//.test(location.pathname) || window.top !== window) return;
  var page = "/" + location.pathname.split("/").pop().replace(/\.html$/, "");
  window.goatcounter = { no_onload: true };
  var s = document.createElement("script");
  s.async = true;
  s.src = "https://gc.zgo.at/count.js";
  s.onload = function () { window.goatcounter.count({ path: page }); };
  document.head.appendChild(s);
})();
