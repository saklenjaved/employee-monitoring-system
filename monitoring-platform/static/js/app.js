// Small helpers for every page: toast messages and trend charts.
// Live updates, filters and paging use HTMX attributes in the templates, not code here.

(function () {
  "use strict";

  // Toasts close by themselves after a few seconds; the close button closes them at once.
  function setUpToasts(root) {
    root.querySelectorAll(".toast").forEach(function (toast) {
      if (toast.dataset.ready) return;
      toast.dataset.ready = "1";
      var close = function () { toast.classList.add("toast-hide"); setTimeout(function () { toast.remove(); }, 300); };
      toast.querySelector("button").addEventListener("click", close);
      setTimeout(close, 6000);
    });
  }

  // The Admin dashboard replaces three panels while the page stays open. Keep each list where the
  // reader scrolled it, and keep keyboard focus on the same link.
  var LIVE_PANELS = ["employee-monitoring", "team-performance", "top-applications"];
  var kept = null;

  document.addEventListener("htmx:beforeSwap", function (event) {
    if (!event.detail.target || event.detail.target.id !== "employee-monitoring") return;
    // A failed refresh replaces nothing, so nothing is kept for a later, unrelated update to apply.
    kept = null;
    if (!event.detail.shouldSwap) return;
    var active = document.activeElement;
    kept = { tops: {}, panel: null, href: null, scroller: null };
    LIVE_PANELS.forEach(function (id) {
      var list = document.querySelector("#" + id + " .scroll-y");
      if (list) kept.tops[id] = list.scrollTop;
      var panel = document.getElementById(id);
      // A scrolling list can itself have focus (arrow keys scroll it). Remember that too.
      if (panel && panel.contains(active) && active.matches(".scroll-y, .emp-scroll")) kept.scroller = id;
      if (panel && panel.contains(active) && active.getAttribute("href")) {
        kept.panel = id;
        kept.href = active.getAttribute("href");
      }
    });
  });

  document.addEventListener("htmx:afterSettle", function () {
    if (!kept) return;
    Object.keys(kept.tops).forEach(function (id) {
      var list = document.querySelector("#" + id + " .scroll-y");
      if (list) list.scrollTop = kept.tops[id];
    });
    if (kept.scroller) {
      var scroller = document.querySelector("#" + kept.scroller + " .scroll-y, #" + kept.scroller + " .emp-scroll");
      if (scroller) scroller.focus({ preventScroll: true });
    }
    if (kept.panel) {
      var links = document.querySelectorAll("#" + kept.panel + " a[href]");
      Array.prototype.forEach.call(links, function (link) {
        if (link.getAttribute("href") === kept.href) link.focus({ preventScroll: true });
      });
    }
    kept = null;
  });

  // Category order and labels match analytics.services.CATEGORY_KEYS.
  var CATEGORIES = [
    ["productive", "Productive"],
    ["neutral", "Neutral"],
    ["unproductive", "Unproductive"],
    ["unclassified", "Unclassified"],
  ];

  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }

  function shortDate(iso) {
    // The date is a calendar day (YYYY-MM-DD). Format it in UTC so the browser's own time zone cannot shift the day.
    var parts = iso.split("-");
    var d = new Date(Date.UTC(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2])));
    return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "UTC" });
  }

  function hours(value) {
    // The same text as the server's "duration" filter. Round to whole seconds first, so it never shows 60s.
    var total = Math.round(value * 3600);
    var h = Math.floor(total / 3600), m = Math.floor(total / 60) % 60, s = total % 60;
    var two = function (n) { return String(n).padStart(2, "0"); };
    if (h) return h + "h " + two(m) + "m " + two(s) + "s";
    if (m) return m + "m " + two(s) + "s";
    return s + "s";
  }

  function fillTable(table, data) {
    // Same columns as the chart: the categories, then the idle line, then the activity share.
    var head = "<tr><th>Date</th>" + CATEGORIES.map(function (c) { return "<th>" + c[1] + "</th>"; }).join("") + "<th>Idle</th><th>Activity</th></tr>";
    var rows = data.labels.map(function (label, i) {
      var cells = CATEGORIES.map(function (c) { return "<td>" + hours(data.series[c[0]][i]) + "</td>"; }).join("");
      var idle = data.idle_hours ? hours(data.idle_hours[i]) : "-";
      var activity = data.activity_percent[i] === null ? "-" : data.activity_percent[i] + "%";
      return "<tr><td>" + shortDate(label) + "</td>" + cells + "<td>" + idle + "</td><td>" + activity + "</td></tr>";
    });
    table.innerHTML = head + rows.join("");
  }

  function drawTrend(box) {
    if (box.dataset.ready || typeof Chart === "undefined") return;
    box.dataset.ready = "1";
    loadTrend(box);
  }

  // Pages with usage figures keep themselves current. Every 30 seconds the parts marked data-live are
  // read again from the server, and each chart redraws if its numbers changed.
  var REFRESH_MS = 30000;

  function refreshUsage() {
    if (document.hidden) return;
    document.querySelectorAll("[data-trend-url]").forEach(function (box) {
      if (box.dataset.ready) loadTrend(box);
    });
    var parts = document.querySelectorAll("[data-live]");
    if (!parts.length) return;
    fetch(window.location.href, { credentials: "same-origin" })
      .then(function (response) { if (!response.ok) throw new Error(response.status); return response.text(); })
      .then(function (html) {
        var fresh = new DOMParser().parseFromString(html, "text/html");
        parts.forEach(function (part) {
          var next = fresh.getElementById(part.id);
          // Missing means another page came back, for example the sign-in page.
          if (!next) throw new Error("missing " + part.id);
          if (part.innerHTML !== next.innerHTML) part.innerHTML = next.innerHTML;
        });
        document.dispatchEvent(new CustomEvent("usage:refreshed"));
        showStaleNote(parts[0], false);
      })
      .catch(function () { showStaleNote(parts[0], true); });
  }

  function showStaleNote(part, failed) {
    var note = document.getElementById("live-failed");
    if (!failed) { if (note) note.remove(); return; }
    if (note) return;
    note = document.createElement("p");
    note.id = "live-failed";
    note.className = "refresh-note";
    note.setAttribute("role", "status");
    note.textContent = "Live updates are not working, so this may be out of date. We will keep trying.";
    part.parentNode.insertBefore(note, part);
  }

  setInterval(refreshUsage, REFRESH_MS);

  function loadTrend(box) {
    var drawn = box.trendData !== undefined;
    fetch(box.dataset.trendUrl, { headers: { Accept: "application/json" }, credentials: "same-origin" })
      .then(function (response) { if (!response.ok) throw new Error(response.status); return response.json(); })
      .then(function (data) {
        var text = JSON.stringify(data);
        if (text === box.trendData) return;  // nothing new, so the chart and an open tooltip stay as they are
        box.trendData = text;
        var empty = box.querySelector(".chart-empty");
        fillTable(box.querySelector("table"), data);
        var total = CATEGORIES.reduce(function (sum, c) { return sum + data.series[c[0]].reduce(function (a, b) { return a + b; }, 0); }, 0);
        if (box.chart) { box.chart.destroy(); box.chart = null; }
        box.querySelector(".chart-box").hidden = !total;
        empty.hidden = !!total;
        if (!total) {
          var first = shortDate(data.labels[0]);
          var last = shortDate(data.labels[data.labels.length - 1]);
          empty.textContent = "No application time was recorded from " + first + " to " + last + ". " +
            "Time shows here once an agent uploads its usage. Use the date filter above to choose other days.";
          return;
        }
        var surface = cssVar("--color-surface");
        // A short day is easier to read in minutes than as a fraction of an hour.
        var idle = data.idle_hours || [];
        var longest = data.labels.reduce(function (most, label, i) {
          var used = CATEGORIES.reduce(function (sum, c) { return sum + data.series[c[0]][i]; }, 0);
          return Math.max(most, used, idle[i] || 0);
        }, 0);
        var factor = longest < 2 ? 60 : 1;
        var unit = factor === 60 ? "m" : "h";
        var scaled = function (values) { return values.map(function (v) { return v * factor; }); };
        // Idle is its own bar beside the categories, on the same scale, so the heights can be compared.
        var idleBar = {
          label: "Idle", data: scaled(idle), stack: "idle", backgroundColor: cssVar("--color-muted"),
          borderRadius: 4, maxBarThickness: 28,
        };
        box.chart = new Chart(box.querySelector("canvas"), {
          type: "bar",
          data: {
            labels: data.labels.map(shortDate),
            datasets: CATEGORIES.map(function (c) {
              return {
                label: c[1],
                data: scaled(data.series[c[0]]),
                stack: "used",
                backgroundColor: cssVar("--cat-" + c[0]),
                borderColor: surface,
                borderWidth: { top: 2 },  // a 2px surface gap between stacked segments
                borderRadius: 4,
                borderSkipped: "start",
                maxBarThickness: 28,
              };
            }).concat([idleBar]),
          },
          options: {
            // A redraw after a refresh appears at once, without growing from zero again.
            animation: drawn ? false : undefined,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            scales: {
              x: { stacked: true, grid: { display: false }, ticks: { color: cssVar("--color-muted"), maxRotation: 0, autoSkip: true } },
              y: {
                stacked: true,
                beginAtZero: true,
                border: { display: false },
                grid: { color: cssVar("--color-border") },
                ticks: { color: cssVar("--color-muted"), callback: function (v) { return +v.toFixed(2) + unit; } },
                title: { display: true, text: factor === 60 ? "Minutes" : "Hours", color: cssVar("--color-muted") },
              },
            },
            plugins: {
              legend: { position: "top", align: "start", labels: { usePointStyle: true, pointStyle: "rectRounded", color: cssVar("--color-text") } },
              tooltip: {
                callbacks: {
                  label: function (ctx) { return " " + ctx.dataset.label + ": " + hours(ctx.parsed.y / factor); },
                  footer: function (items) {
                    var activity = data.activity_percent[items[0].dataIndex];
                    return activity === null ? "" : "Activity: " + activity + "%";
                  },
                },
              },
            },
          },
        });
      })
      .catch(function () {
        // A failed redraw keeps the chart on screen and tries again at the next refresh.
        if (drawn) return;
        box.trendData = undefined;
        box.querySelector(".chart-box").hidden = true;
        var empty = box.querySelector(".chart-empty");
        empty.textContent = "The chart could not be loaded. Reload the page to try again.";
        empty.hidden = false;
      });
  }

  // Forms with data-confirm ask first. The dialog is built here, so no template needs markup for it.
  function openConfirm(form, submitter) {
    var backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    backdrop.innerHTML =
      '<div class="modal" role="dialog" aria-modal="true" aria-labelledby="confirm-title">' +
      '<h2 id="confirm-title"></h2>' +
      '<p class="muted"></p>' +
      '<div class="actions">' +
      '<button type="button" class="secondary" data-cancel>Cancel</button>' +
      '<button type="button" data-ok></button>' +
      "</div></div>";
    backdrop.querySelector("h2").textContent = form.dataset.confirmTitle || "Are you sure?";
    backdrop.querySelector("p").textContent = form.dataset.confirm;
    var ok = backdrop.querySelector("[data-ok]");
    ok.textContent = form.dataset.confirmLabel || "Continue";
    if (form.hasAttribute("data-confirm-danger")) ok.classList.add("danger");

    function close() {
      document.removeEventListener("keydown", onKey);
      backdrop.remove();
      form.querySelector("button, [type=submit]") && form.querySelector("button, [type=submit]").focus();
    }
    function onKey(event) {
      if (event.key === "Escape") { close(); return; }
      if (event.key !== "Tab") return;
      // Keep Tab inside the dialog: wrap from the last button to the first and back.
      var buttons = backdrop.querySelectorAll("button");
      var first = buttons[0], last = buttons[buttons.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }

    backdrop.querySelector("[data-cancel]").addEventListener("click", close);
    backdrop.addEventListener("click", function (event) { if (event.target === backdrop) close(); });
    ok.addEventListener("click", function () {
      close();
      form.dataset.confirmed = "1";
      // Pass the button that was pressed, so its name and value (for example one audit row's "single") are sent.
      form.requestSubmit(submitter || undefined);
    });
    document.addEventListener("keydown", onKey);
    document.body.appendChild(backdrop);
    backdrop.querySelector("[data-cancel]").focus();
  }

  function setUpConfirm(root) {
    root.querySelectorAll("form[data-confirm]").forEach(function (form) {
      if (form.dataset.ready) return;
      form.dataset.ready = "1";
      form.addEventListener("submit", function (event) {
        if (form.dataset.confirmed) { delete form.dataset.confirmed; return; }
        event.preventDefault();
        openConfirm(form, event.submitter);
      });
    });
  }

  // Screenshots captured per day, for the Admin dashboard.
  function drawShotBars(box) {
    if (box.dataset.ready || typeof Chart === "undefined") return;
    box.dataset.ready = "1";
    var labels = box.dataset.labels ? box.dataset.labels.split(",") : [];
    var counts = box.dataset.counts ? box.dataset.counts.split(",").map(Number) : [];
    var total = counts.reduce(function (a, b) { return a + b; }, 0);
    if (!total) {
      box.querySelector("canvas").hidden = true;
      box.nextElementSibling.hidden = false;
      return;
    }
    new Chart(box.querySelector("canvas"), {
      type: "bar",
      data: {
        labels: labels.map(shortDate),
        datasets: [{ label: "Screenshots", data: counts, backgroundColor: cssVar("--color-online"), borderRadius: 4, maxBarThickness: 28 }],
      },
      options: {
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: function (ctx) { return " " + ctx.parsed.y + " screenshot" + (ctx.parsed.y === 1 ? "" : "s"); } } } },
        scales: {
          x: { grid: { display: false }, ticks: { color: cssVar("--color-muted"), maxRotation: 0, autoSkip: true } },
          y: { beginAtZero: true, ticks: { color: cssVar("--color-muted"), precision: 0 }, grid: { color: cssVar("--color-border") } },
        },
      },
    });
  }

  // The date range bar: presets submit at once; "Custom range" shows the two date fields first.
  function setUpRange(form) {
    if (form.dataset.ready) return;
    form.dataset.ready = "1";
    var select = form.querySelector("select[name=preset]");
    var custom = form.querySelector("[data-range-custom]");
    select.addEventListener("change", function () {
      if (select.value === "custom") {
        custom.hidden = false;
        form.querySelector("input[name=start]").focus();
      } else {
        form.submit();
      }
    });
  }

  // In-place actions (HTMX) send their result as a "toast" event from the HX-Trigger header.
  document.body.addEventListener("toast", function (event) {
    var detail = event.detail || {};
    var container = document.querySelector(".toasts");
    if (!container) {
      container = document.createElement("ul");
      container.className = "toasts";
      container.setAttribute("role", "status");
      container.setAttribute("aria-live", "polite");
      document.body.appendChild(container);
    }
    var item = document.createElement("li");
    item.className = "toast " + (detail.tags || "");
    var text = document.createElement("span");
    text.textContent = detail.message || "";
    var close = document.createElement("button");
    close.type = "button";
    close.setAttribute("aria-label", "Close message");
    close.innerHTML = "&times;";
    item.append(text, close);
    container.appendChild(item);
    setUpToasts(container);
  });

  // A live panel (one that refreshes itself every few seconds) whose refresh failed says so inside the panel,
  // so the figures are not shown as current with no sign. The next good refresh replaces the panel and the note with it.
  document.body.addEventListener("htmx:responseError", showRefreshFailure);
  document.body.addEventListener("htmx:sendError", showRefreshFailure);

  function showRefreshFailure(event) {
    var detail = event.detail || {};
    var panel = detail.target || detail.elt || event.target;
    if (!panel || !panel.matches || !panel.matches('[hx-trigger*="every"]')) return;
    // The Admin dashboard refresh feeds several cards, so its note goes above the first of them.
    if (panel.id === "employee-monitoring") panel = document.getElementById("totals-freshness") || panel;
    if (panel.querySelector(":scope > .refresh-note")) return;
    var note = document.createElement("p");
    note.className = "refresh-note";
    note.setAttribute("role", "status");
    panel.prepend(note);
    // The words go in after the empty box is on the page, so screen readers announce them.
    // The cause is not named: it may be the network, the server or a changed sign-in.
    setTimeout(function () {
      note.textContent = "Live updates are not working, so this may be out of date. We will keep trying.";
    }, 100);
  }

  // Light / dark theme. base.html applies the saved choice before the page paints; this keeps the buttons in step.
  function currentTheme() {
    return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  }

  function paintThemeToggles() {
    var dark = currentTheme() === "dark";
    var label = dark ? "Switch to light mode" : "Switch to dark mode";
    document.querySelectorAll("[data-theme-toggle]").forEach(function (button) {
      button.setAttribute("aria-label", label);
      button.title = label;
    });
  }

  document.addEventListener("click", function (event) {
    var button = event.target.closest && event.target.closest("[data-theme-toggle]");
    if (!button) return;
    var next = currentTheme() === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try { localStorage.setItem("theme", next); } catch (e) { /* storage blocked: the choice lasts until reload */ }
    // Charts take their colors when they are drawn, so a page with charts is reloaded to redraw them.
    if (document.querySelector("canvas") && window.Chart) { window.location.reload(); return; }
    paintThemeToggles();
  });

  // A link to something inside a closed <details> opens it first, so the link never lands on a closed bar.
  document.addEventListener("click", function (event) {
    var link = event.target.closest && event.target.closest('a[href^="#"]');
    var target = link && document.getElementById(link.getAttribute("href").slice(1));
    var panel = target && target.closest("details");
    if (panel) panel.open = true;
  });

  // Eye icons drawn inline, because the shared icon sprite is only on signed-in pages.
  var EYE_ICON = '<svg class="i" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>';
  var EYE_OFF_ICON = '<svg class="i" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3l18 18"/><path d="M10.6 6.1A9.8 9.8 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 4.1"/><path d="M6.6 6.6C3.7 8.4 2 12 2 12s3.5 7 10 7a9.7 9.7 0 0 0 4.4-1"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>';

  // Forms marked data-password-toggle get a small eye button on each password field. It shows or hides the typed password.
  function setUpPasswordToggles(root) {
    root.querySelectorAll("form[data-password-toggle] input[type=password]").forEach(function (input) {
      if (input.dataset.toggleReady) return;
      input.dataset.toggleReady = "1";
      var wrap = document.createElement("div");
      wrap.className = "pw-wrap";
      input.parentNode.insertBefore(wrap, input);
      wrap.appendChild(input);
      var button = document.createElement("button");
      button.type = "button";
      button.className = "pw-toggle";
      wrap.appendChild(button);
      var show = function (visible) {
        var label = visible ? "Hide password" : "Show password";
        input.type = visible ? "text" : "password";
        button.setAttribute("aria-pressed", visible ? "true" : "false");
        button.setAttribute("aria-label", label);
        button.title = label;
        button.innerHTML = visible ? EYE_OFF_ICON : EYE_ICON;
      };
      button.addEventListener("click", function () { show(input.type === "password"); input.focus(); });
      // Send the form with the field hidden again, so password managers still see a password field.
      if (input.form) input.form.addEventListener("submit", function () { show(false); });
      show(false);
    });
  }

  // Forms with data-busy-text disable their submit button and show that work is in progress, so a second press does nothing.
  function setUpBusy(root) {
    root.querySelectorAll("form[data-busy-text]").forEach(function (form) {
      if (form.dataset.busyReady) return;
      form.dataset.busyReady = "1";
      form.addEventListener("submit", function (event) {
        if (event.defaultPrevented) return;
        var button = form.querySelector("button[type=submit]");
        if (!button) return;
        // Wait one tick so the browser still sends the form before the button is disabled.
        setTimeout(function () { button.disabled = true; button.textContent = form.dataset.busyText; }, 0);
      });
    });
  }

  // Copy buttons: copy the text of the element named in data-copy and show "Copied" for a moment.
  function setUpCopy(root) {
    root.querySelectorAll("[data-copy]").forEach(function (button) {
      if (button.dataset.copyReady) return;
      button.dataset.copyReady = "1";
      button.addEventListener("click", function () {
        var source = document.getElementById(button.getAttribute("data-copy"));
        if (!source || !navigator.clipboard) return;
        navigator.clipboard.writeText(source.textContent.trim()).then(function () {
          var label = button.textContent;
          button.textContent = "Copied";
          setTimeout(function () { button.textContent = label; }, 1500);
        });
      });
    });
  }

  // After a failed submit, mark the bad fields and point them at their messages. The first one gets focus.
  function setUpFormErrors(root) {
    var first = null;
    root.querySelectorAll("[data-error-for]").forEach(function (message, index) {
      var input = document.getElementById(message.dataset.errorFor);
      if (!input) return;
      message.id = message.dataset.errorFor + "-error" + index;
      input.setAttribute("aria-invalid", "true");
      input.setAttribute("aria-describedby", message.id);
      first = first || input;
    });
    root.querySelectorAll("form").forEach(function (form) {
      var summary = form.querySelector("[data-form-error]");
      if (!summary) return;
      summary.id = summary.id || "form-error";
      form.querySelectorAll("input:not([type=hidden])").forEach(function (input) {
        input.setAttribute("aria-invalid", "true");
        input.setAttribute("aria-describedby", summary.id);
        first = first || input;
      });
    });
    if (first && root === document) first.focus();
  }

  function setUp(root) {
    setUpBusy(root);
    setUpCopy(root);
    setUpFormErrors(root);
    setUpToasts(root);
    setUpPasswordToggles(root);
    setUpConfirm(root);
    root.querySelectorAll("[data-range-form]").forEach(setUpRange);
    root.querySelectorAll("[data-trend-url]").forEach(drawTrend);
    root.querySelectorAll("[data-shot-bars]").forEach(drawShotBars);
  }

  document.addEventListener("DOMContentLoaded", function () { setUp(document); paintThemeToggles(); });
  // Content swapped in by HTMX gets the same treatment.
  document.addEventListener("htmx:load", function (event) { setUp(event.target); });
})();
