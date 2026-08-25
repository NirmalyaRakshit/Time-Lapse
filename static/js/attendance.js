/**
 * Attendance list: edit corrections, photo viewer, filtered Excel export, live search.
 */
(function () {
  "use strict";

  const editForm = document.getElementById("edit-form");
  const editDate = document.getElementById("edit-date");
  const editEmployee = document.getElementById("edit-employee");
  const editSubtitle = document.getElementById("edit-subtitle");
  const editClockIn = document.getElementById("edit-clock-in");
  const editClockOut = document.getElementById("edit-clock-out");
  const editRemarks = document.getElementById("edit-remarks");
  const searchInput = document.getElementById("filter-search");
  const table = document.getElementById("attendance-table");
  const exportBtn = document.getElementById("btn-export-filtered");
  const photoImg = document.getElementById("photo-modal-img");
  const photoTitle = document.getElementById("photo-modal-title");

  document.querySelectorAll(".btn-edit-attendance").forEach(function (btn) {
    btn.addEventListener("click", function () {
      editDate.value = btn.dataset.date || "";
      editEmployee.value = btn.dataset.employee || "";
      editClockIn.value = btn.dataset.clockIn || "";
      editClockOut.value = btn.dataset.clockOut || "";
      editRemarks.value = btn.dataset.remarks || "";
      editSubtitle.textContent = (btn.dataset.employee || "") + " · " + (btn.dataset.date || "");
      openModal("edit-modal");
    });
  });

  if (editForm) {
    editForm.addEventListener("submit", async function (event) {
      event.preventDefault();
      const result = await apiJson("/api/admin/attendance/edit", {
        method: "POST",
        body: {
          date: editDate.value,
          employee: editEmployee.value,
          clock_in: editClockIn.value,
          clock_out: editClockOut.value,
          remarks: editRemarks.value,
        },
      });
      if (result.ok) {
        showToast(result.message || "Updated.", "success");
        closeModal("edit-modal");
        setTimeout(function () {
          location.reload();
        }, 400);
      } else {
        showToast(result.error || "Update failed.", "error");
      }
    });
  }

  document.querySelectorAll(".btn-view-photo").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const src = btn.dataset.src;
      if (!src) return;
      photoImg.src = src;
      photoTitle.textContent = btn.dataset.label || "Photo";
      openModal("photo-modal");
    });
  });

  // Instant client-side search across currently loaded rows
  if (searchInput && table) {
    searchInput.addEventListener("input", function () {
      const q = searchInput.value.trim().toLowerCase();
      table.querySelectorAll("tbody tr").forEach(function (row) {
        const text = row.textContent.toLowerCase();
        row.style.display = !q || text.indexOf(q) !== -1 ? "" : "none";
      });
    });
  }

  if (exportBtn) {
    exportBtn.addEventListener("click", async function () {
      const params = new URLSearchParams(window.location.search);
      const result = await apiJson("/api/admin/export", {
        method: "POST",
        body: {
          date: params.get("date") || "",
          month: params.get("month") || "",
          employee: params.get("employee") || "",
          status: params.get("status") || "",
        },
      });
      if (result.ok && result.download_url) {
        showToast(result.message || "Excel ready.", "success");
        window.location.href = result.download_url;
      } else {
        showToast((result && result.error) || "Export failed.", "error");
      }
    });
  }
})();
