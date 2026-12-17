/* MedConAI — small progressive enhancements. Every page also works without JS. */
(function () {
  "use strict";

  var root = document.documentElement;

  /* ---------- Theme toggle (cookie so the server renders the right theme next time) ---------- */
  function syncThemeButtons() {
    var dark = root.dataset.theme === "dark";
    document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", dark ? "true" : "false");
      btn.setAttribute("aria-label", dark ? btn.dataset.labelLight : btn.dataset.labelDark);
      btn.title = btn.getAttribute("aria-label");
    });
  }
  document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var next = root.dataset.theme === "dark" ? "light" : "dark";
      root.dataset.theme = next;
      document.cookie = "mc_theme=" + next + "; path=/; max-age=31536000; SameSite=Lax";
      syncThemeButtons();
    });
  });
  syncThemeButtons();

  /* ---------- Filters: apply as soon as a select changes ---------- */
  var filters = document.getElementById("filters");
  if (filters) {
    filters.querySelectorAll("select").forEach(function (sel) {
      sel.addEventListener("change", function () { filters.submit(); });
    });
  }

  /* ---------- Selection + downloads on the exams page ---------- */
  var table = document.getElementById("exam-table");
  var selbar = document.getElementById("selbar");
  var dlForm = document.getElementById("download-form");
  var toast = document.getElementById("toast");

  function fill(tpl, n) { return tpl.replace("{n}", n); }

  function showToast(text) {
    if (!toast) return;
    toast.querySelector("[data-toast-text]").textContent = text;
    toast.hidden = false;
    clearTimeout(showToast.t);
    showToast.t = setTimeout(function () { toast.hidden = true; }, 6000);
  }

  function filenameFrom(response, fallback) {
    var cd = response.headers.get("Content-Disposition") || "";
    var m = /filename="?([^";]+)"?/i.exec(cd);
    return m ? m[1] : fallback;
  }

  // POST the form with fetch, save the file, then reload so "New" turns into "Downloaded".
  function downloadVia(form, extra) {
    var data = new FormData(form);
    (extra || []).forEach(function (pair) { data.append(pair[0], pair[1]); });
    root.style.cursor = "progress";
    return fetch(form.action, { method: "POST", body: data, credentials: "same-origin" })
      .then(function (res) {
        if (!res.ok) { return res.text().then(function (t) { throw new Error(t); }); }
        return res.blob().then(function (blob) {
          var a = document.createElement("a");
          a.href = URL.createObjectURL(blob);
          a.download = filenameFrom(res, "medconai.json");
          document.body.appendChild(a);
          a.click();
          setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); window.location.reload(); }, 800);
        });
      })
      .catch(function (err) {
        root.style.cursor = "";
        showToast((err && err.message) || (toast && toast.dataset.error) || "Error");
      });
  }

  if (table && selbar && dlForm) {
    var boxes = Array.prototype.slice.call(table.querySelectorAll("input.ck[data-id]"));
    var all = document.getElementById("select-all");
    var text = selbar.querySelector("[data-sel-text]");
    var zipBtn = selbar.querySelector("[data-sel-download]");

    function selected() { return boxes.filter(function (b) { return b.checked; }); }

    function update() {
      var sel = selected();
      var n = sel.length;
      boxes.forEach(function (b) { b.closest("tr").classList.toggle("is-selected", b.checked); });
      selbar.hidden = n === 0;
      text.textContent = n === 1 ? selbar.dataset.one : fill(selbar.dataset.many, n);
      zipBtn.querySelector("span").textContent = n === 1 ? selbar.dataset.zipOne : fill(selbar.dataset.zipMany, n);
      var enabled = boxes.filter(function (b) { return !b.disabled; });
      if (all) {
        all.checked = enabled.length > 0 && n === enabled.length;
        all.indeterminate = n > 0 && n < enabled.length;
      }
    }

    boxes.forEach(function (b) { b.addEventListener("change", update); });
    if (all) {
      all.addEventListener("change", function () {
        boxes.forEach(function (b) { if (!b.disabled) b.checked = all.checked; });
        update();
      });
    }
    selbar.querySelector("[data-sel-clear]").addEventListener("click", function () {
      boxes.forEach(function (b) { b.checked = false; });
      update();
    });
    zipBtn.addEventListener("click", function () {
      // The checked boxes are inputs of this form, so FormData already carries their ids.
      if (selected().length) downloadVia(dlForm);
    });
    update();
  }

  var newForm = document.getElementById("download-new");
  if (newForm) {
    newForm.addEventListener("submit", function (e) {
      e.preventDefault();
      downloadVia(newForm);
    });
  }

  // Single downloads are plain links; refresh the list shortly after so the row shows "Downloaded".
  document.querySelectorAll("a[data-single-download]").forEach(function (a) {
    a.addEventListener("click", function () { setTimeout(function () { window.location.reload(); }, 1500); });
  });
})();
