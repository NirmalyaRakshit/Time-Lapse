/**
 * Shared UI helpers: toasts, theme, modal open/close, JSON fetch.
 */
(function () {
  "use strict";

  const toastRoot = document.getElementById("toast-root");

  function showToast(message, type) {
    if (!toastRoot || !message) return;
    const el = document.createElement("div");
    el.className = "toast toast-" + (type || "info");
    el.textContent = message;
    toastRoot.appendChild(el);
    setTimeout(function () {
      el.style.opacity = "0";
      el.style.transform = "translateX(12px)";
      el.style.transition = "0.3s ease";
      setTimeout(function () {
        el.remove();
      }, 320);
    }, 4200);
  }

  window.showToast = showToast;

  // Flash messages from Flask
  if (Array.isArray(window.__FLASH__)) {
    window.__FLASH__.forEach(function (pair) {
      const category = pair[0] === "error" ? "error" : "success";
      showToast(pair[1], category);
    });
  }

  // Theme persistence
  function applyTheme(theme) {
    document.body.setAttribute("data-theme", theme === "dark" ? "dark" : "light");
    try {
      localStorage.setItem("attendance_theme", theme);
    } catch (e) {
      /* ignore */
    }
  }

  function initTheme() {
    let theme = "light";
    try {
      theme = localStorage.getItem("attendance_theme") || "light";
    } catch (e) {
      theme = "light";
    }
    applyTheme(theme);
  }

  initTheme();

  const themeToggle = document.getElementById("theme-toggle");
  if (themeToggle) {
    themeToggle.addEventListener("click", function () {
      const current = document.body.getAttribute("data-theme") === "dark" ? "dark" : "light";
      applyTheme(current === "dark" ? "light" : "dark");
    });
  }

  window.openModal = function (id) {
    const modal = document.getElementById(id);
    if (modal) modal.hidden = false;
  };

  window.closeModal = function (id) {
    const modal = document.getElementById(id);
    if (modal) modal.hidden = true;
  };

  document.addEventListener("click", function (event) {
    const closer = event.target.closest("[data-close-modal]");
    if (!closer) return;
    const modal = closer.closest(".modal");
    if (modal) modal.hidden = true;
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    document.querySelectorAll(".modal:not([hidden])").forEach(function (modal) {
      modal.hidden = true;
    });
  });

  /**
   * POST/PUT/DELETE JSON helper.
   */
  window.apiJson = async function (url, options) {
    const opts = options || {};
    const response = await fetch(url, {
      method: opts.method || "GET",
      headers: Object.assign(
        { Accept: "application/json" },
        opts.body ? { "Content-Type": "application/json" } : {},
        opts.headers || {}
      ),
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });

    let data = {};
    try {
      data = await response.json();
    } catch (e) {
      data = { ok: false, error: "Unexpected server response." };
    }

    if (!response.ok && !data.error) {
      data.error = "Request failed (" + response.status + ").";
      data.ok = false;
    }
    return data;
  };
})();
