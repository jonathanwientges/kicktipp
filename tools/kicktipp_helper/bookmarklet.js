// Kicktipp-Helfer bookmarklet -- readable source.
// Built into a javascript: URL by `python -m src.kicktipp_fill --install`
// (writes tools/kicktipp_helper/install.html). Rules for this file, so the
// naive line join in kicktipp_fill.bookmarklet_href() stays valid:
//   * comments only on their own lines, starting with //
//   * every statement ends with an explicit semicolon
//   * ASCII only (umlauts as \u escapes)
// It fills the Tippabgabe score inputs from a Tipp-Code and NEVER submits:
// the user checks the form and presses Kicktipp's own save button.
(function () {
var FIELD = /^spieltippForms\[([^\]]+)\]\.(heimTipp|gastTipp)$/;
// Must stay identical to kicktipp_submit._CLUB_NOISE_RE / _normalize_team_token.
var NOISE = /\b(?:1\.?\s*)?(?:FC|FSV|VfL|VfB|TSG|SV|SC|SpVgg|Borussia|Bor\.?|Eintracht|1899|1846|1900|1907|18\d{2}|19\d{2}|0[4-9]|[4-9]\d)\b/gi;
function norm(n) {
  var s = (n || "").replace(/\s*\([HA]\)\s*$/, "").trim();
  s = s.replace(NOISE, " ");
  s = s.replace(/[.\-]/g, " ");
  return s.replace(/\s+/g, " ").trim().toLowerCase();
}
function cellText(c) {
  return (c.textContent || "").replace(/\s+/g, " ").trim();
}
var rows = [];
var trs = document.querySelectorAll("tr");
for (var i = 0; i < trs.length; i++) {
  var tr = trs[i];
  var heim = null, gast = null;
  var ins = tr.querySelectorAll("input");
  for (var j = 0; j < ins.length; j++) {
    var m = FIELD.exec(ins[j].name || "");
    if (m && m[2] === "heimTipp") { heim = ins[j]; }
    if (m && m[2] === "gastTipp") { gast = ins[j]; }
  }
  if (!heim || !gast) { continue; }
  var names = [];
  var cells = tr.querySelectorAll("td,th");
  for (var k = 0; k < cells.length; k++) {
    if (cells[k].querySelector("input")) { continue; }
    var t = cellText(cells[k]);
    if (!t || /^[\d.:,\s\/\-]+$/.test(t)) { continue; }
    names.push(t);
  }
  rows.push({ tr: tr, heim: heim, gast: gast, names: names });
}
if (!rows.length) {
  alert("Kicktipp-Helfer: Keine Tippfelder gefunden. Bitte eingeloggt die Seite \u201eTippabgabe\u201c deiner Tipprunde \u00f6ffnen und dann erneut klicken.");
  return;
}
function decode(b64) {
  b64 = b64.replace(/-/g, "+").replace(/_/g, "/");
  while (b64.length % 4) { b64 += "="; }
  var bin = atob(b64);
  var bytes = new Uint8Array(bin.length);
  for (var i = 0; i < bin.length; i++) { bytes[i] = bin.charCodeAt(i); }
  return JSON.parse(new TextDecoder("utf-8").decode(bytes));
}
function setVal(el, v) {
  el.value = String(v);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
  el.style.background = "#d4f7d4";
}
function banner(html) {
  var old = document.getElementById("kt-helfer-banner");
  if (old) { old.parentNode.removeChild(old); }
  var d = document.createElement("div");
  d.id = "kt-helfer-banner";
  d.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:2147483647;background:#185FA5;color:#fff;font:15px/1.45 -apple-system,BlinkMacSystemFont,sans-serif;padding:12px 44px 12px 16px;box-shadow:0 2px 8px rgba(0,0,0,.3)";
  d.innerHTML = html;
  var x = document.createElement("span");
  x.textContent = "\u00d7";
  x.style.cssText = "position:absolute;right:16px;top:8px;font-size:24px;cursor:pointer";
  x.onclick = function () { d.parentNode.removeChild(d); };
  d.appendChild(x);
  document.body.appendChild(d);
}
// Finds the code anywhere in a text: a lone code, a whole copied e-mail,
// or the #KT1:... fragment of the report's link (maybe percent-encoded).
function parse(text) {
  var t = String(text || "");
  try { t = decodeURIComponent(t); } catch (e) { t = String(text || ""); }
  var cands = [t, t.replace(/\s+/g, "")];
  for (var i = 0; i < cands.length; i++) {
    var m = cands[i].match(/KT1:([A-Za-z0-9_\-]+)/);
    if (m) {
      try { return decode(m[1]); } catch (e) { continue; }
    }
  }
  return null;
}
function fill(text) {
  if (!/KT1/.test(String(text || ""))) { alert("Kicktipp-Helfer: Das ist kein Tipp-Code (er beginnt mit KT1:)."); return; }
  var data = parse(text);
  if (!data) { alert("Kicktipp-Helfer: Der Tipp-Code ist unvollst\u00e4ndig oder besch\u00e4digt. Bitte neu kopieren."); return; }
  var used = {}, filled = 0, locked = 0, unmatched = 0;
  for (var i = 0; i < rows.length; i++) {
    var r = rows[i];
    r.tr.style.background = "";
    var hit = -1;
    if (r.names.length >= 2) {
      var h = norm(r.names[0]), a = norm(r.names[1]);
      for (var j = 0; j < data.tips.length; j++) {
        var tp = data.tips[j];
        if (data.teams[tp[0]].indexOf(h) >= 0 && data.teams[tp[1]].indexOf(a) >= 0) { hit = j; break; }
      }
    }
    if (hit < 0) { unmatched++; r.tr.style.background = "#fde2e2"; continue; }
    used[hit] = true;
    if (r.heim.disabled || r.heim.readOnly || r.gast.disabled || r.gast.readOnly) { locked++; continue; }
    setVal(r.heim, data.tips[hit][2]);
    setVal(r.gast, data.tips[hit][3]);
    filled++;
  }
  var spare = 0;
  for (var s = 0; s < data.tips.length; s++) { if (!used[s]) { spare++; } }
  var msg = "<b>Kicktipp-Helfer" + (data.md ? " &middot; Spieltag " + data.md : "") + ":</b> " + filled + " Tipp(s) eingetragen.";
  if (locked) { msg += " " + locked + " Spiel(e) bereits gesperrt."; }
  if (unmatched) { msg += " <b>" + unmatched + " Spiel(e) nicht zugeordnet</b> (rot, unver\u00e4ndert)."; }
  if (spare) { msg += " " + spare + " Tipp(s) aus dem Code passen zu keinem Spiel auf dieser Seite (anderer Spieltag?)."; }
  msg += "<br>Bitte pr\u00fcfen und dann selbst auf <b>Tipps speichern</b> klicken.";
  banner(msg);
}
function ask() {
  var c = prompt("Kicktipp-Helfer: Tipp-Code aus dem Wochenbericht einf\u00fcgen (beginnt mit KT1:)");
  if (c) { fill(c); }
}
// 1st choice: the report's "Tippabgabe mit Tipps oeffnen" link carries the
// code in the URL fragment (never sent to Kicktipp's server).
if (/KT1/.test(location.hash) && parse(location.hash)) {
  fill(location.hash);
} else if (navigator.clipboard && navigator.clipboard.readText) {
  navigator.clipboard.readText().then(function (t) {
    if (/KT1:/.test(t || "")) { fill(t); } else { ask(); }
  }, ask);
} else {
  ask();
}
})();
