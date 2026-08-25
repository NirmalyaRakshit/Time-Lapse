/**
 * Home screen: live clock, clock-in / clock-out flow, today's timeline.
 */
(function () {
  "use strict";

  const dateEl = document.getElementById("live-date");
  const timeEl = document.getElementById("live-time");
  const selectEl = document.getElementById("employee-select");
  const btnIn = document.getElementById("btn-clock-in");
  const btnOut = document.getElementById("btn-clock-out");
  const timelineEl = document.getElementById("home-timeline");

  function pad(n) {
    return String(n).padStart(2, "0");
  }

  function tickClock() {
    const now = new Date();
    const days = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
    const months = [
      "January", "February", "March", "April", "May", "June",
      "July", "August", "September", "October", "November", "December",
    ];
    if (dateEl) {
      dateEl.textContent =
        days[now.getDay()] + ", " + months[now.getMonth()] + " " + now.getDate() + ", " + now.getFullYear();
    }
    if (timeEl) {
      timeEl.textContent = pad(now.getHours()) + ":" + pad(now.getMinutes()) + ":" + pad(now.getSeconds());
    }
  }

  tickClock();
  setInterval(tickClock, 1000);

  async function refreshTimeline() {
    if (!timelineEl) return;
    try {
      const res = await fetch("/api/today-timeline");
      const data = await res.json();
      const items = (data && data.timeline) || [];
      if (!items.length) {
        timelineEl.innerHTML = '<li class="timeline-empty">No activity yet today.</li>';
        return;
      }
      timelineEl.innerHTML = items
        .slice(0, 10)
        .map(function (item) {
          return (
            "<li>" +
            '<span class="timeline-time">' +
            escapeHtml(item.time) +
            "</span>" +
            '<span class="timeline-action">' +
            escapeHtml(item.action) +
            "</span>" +
            '<span class="timeline-name">' +
            escapeHtml(item.employee) +
            "</span>" +
            "</li>"
          );
        })
        .join("");
    } catch (e) {
      /* silent — timeline is optional enrichment */
    }
  }

  function escapeHtml(value) {
    return String(value || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function runClockAction(action) {
    const employee = selectEl ? selectEl.value.trim() : "";
    if (!employee) {
      showToast("Please select an employee first.", "error");
      return;
    }

    const isIn = action === "in";
    let photo;
    try {
      photo = await CameraCapture.open({
        title: isIn ? "Clock In Photo" : "Clock Out Photo",
        subtitle: "Capture a clear face photo for " + employee + ".",
      });
    } catch (err) {
      if (err && err.message && err.message.indexOf("cancelled") === -1) {
        showToast(err.message, "error");
      }
      return;
    }

    if (!photo) {
      showToast("A photo is required to continue.", "error");
      return;
    }

    const endpoint = isIn ? "/api/clock-in" : "/api/clock-out";
    const btn = isIn ? btnIn : btnOut;
    if (btn) btn.disabled = true;

    try {
      const result = await apiJson(endpoint, {
        method: "POST",
        body: { employee: employee, photo: photo },
      });
      if (result.ok) {
        showToast(result.message || "Success.", "success");
        refreshTimeline();
      } else {
        showToast(result.error || "Something went wrong.", "error");
      }
    } catch (e) {
      showToast("Network error. Is the app still running?", "error");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  if (btnIn) btnIn.addEventListener("click", function () { runClockAction("in"); });
  if (btnOut) btnOut.addEventListener("click", function () { runClockAction("out"); });

  refreshTimeline();
  setInterval(refreshTimeline, 30000);
})();
