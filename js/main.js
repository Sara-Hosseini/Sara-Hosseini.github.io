/* Sara Hosseini · Portfolio scripts
   - Theme: dark by default, light on request, saved in localStorage.
     A tiny inline script in each page's <head> applies the saved theme
     before first paint; this file wires up the toggle button.
   - Mobile navigation toggle.
   - Chart enlargement dialog. */
(function () {
  "use strict";

  var STORAGE_KEY = "theme";
  var root = document.documentElement;

  function readTheme() {
    try {
      return localStorage.getItem(STORAGE_KEY) === "light" ? "light" : "dark";
    } catch (e) {
      return "dark";
    }
  }

  function applyTheme(theme, persist) {
    root.setAttribute("data-theme", theme);
    var next = theme === "dark" ? "light" : "dark";
    document.querySelectorAll(".theme-toggle").forEach(function (btn) {
      btn.textContent = next === "light" ? "Light mode" : "Dark mode";
      btn.setAttribute("aria-label", "Switch to " + next + " mode");
      btn.setAttribute("aria-pressed", theme === "light" ? "true" : "false");
    });
    if (persist) {
      try { localStorage.setItem(STORAGE_KEY, theme); } catch (e) { /* storage unavailable */ }
    }
  }

  function initTheme() {
    applyTheme(readTheme(), false);
    document.querySelectorAll(".theme-toggle").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var current = root.getAttribute("data-theme") === "light" ? "light" : "dark";
        applyTheme(current === "dark" ? "light" : "dark", true);
      });
    });
    // Keep several open tabs in sync.
    window.addEventListener("storage", function (event) {
      if (event.key === STORAGE_KEY) applyTheme(readTheme(), false);
    });
  }

  function initNav() {
    var nav = document.querySelector("header nav");
    var toggle = document.querySelector(".nav-toggle");
    if (!nav || !toggle) return;

    function setOpen(open) {
      nav.classList.toggle("is-open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      toggle.textContent = open ? "Close" : "Menu";
    }

    toggle.addEventListener("click", function () {
      setOpen(!nav.classList.contains("is-open"));
    });
    nav.querySelectorAll(".nav-links a").forEach(function (link) {
      link.addEventListener("click", function () { setOpen(false); });
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && nav.classList.contains("is-open")) {
        setOpen(false);
        toggle.focus();
      }
    });
  }

  function initImageDialog() {
    var dialog = document.getElementById("imgDialog");
    var dialogImg = document.getElementById("imgDialogContent");
    if (!dialog || !dialogImg || typeof dialog.showModal !== "function") return;

    document.querySelectorAll(".img-button").forEach(function (button) {
      button.addEventListener("click", function () {
        var img = button.querySelector("img");
        if (!img) return;
        dialogImg.src = img.currentSrc || img.src;
        dialogImg.alt = img.alt;
        dialog.showModal();
      });
    });

    // Click anywhere (image or backdrop) to close; Escape closes natively.
    dialog.addEventListener("click", function () { dialog.close(); });
  }

  function init() {
    initTheme();
    initNav();
    initImageDialog();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
