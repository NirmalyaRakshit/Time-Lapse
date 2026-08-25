/**
 * Dashboard chart + optional live summary refresh.
 */
(function () {
  "use strict";

  const data = window.__DASHBOARD__ || {};
  const canvas = document.getElementById("dashboard-chart");

  if (canvas && typeof Chart !== "undefined") {
    const ink = getComputedStyle(document.body).getPropertyValue("--ink").trim() || "#1c2b22";
    const muted = getComputedStyle(document.body).getPropertyValue("--muted").trim() || "#6a7d70";

    new Chart(canvas, {
      type: "doughnut",
      data: {
        labels: ["Working", "Clocked Out", "Absent", "Late"],
        datasets: [
          {
            data: [
              Number(data.working) || 0,
              Number(data.clocked_out) || 0,
              Number(data.absent) || 0,
              Number(data.late) || 0,
            ],
            backgroundColor: ["#2f5a43", "#c47a2c", "#8fa195", "#9a6b1f"],
            borderWidth: 0,
            hoverOffset: 6,
          },
        ],
      },
      options: {
        responsive: true,
        plugins: {
          legend: {
            position: "bottom",
            labels: { color: ink, boxWidth: 12, padding: 16 },
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                return " " + ctx.label + ": " + ctx.raw;
              },
            },
          },
        },
        cutout: "62%",
      },
    });

    // Keep Chart.js quiet about unused muted
    void muted;
  }
})();
