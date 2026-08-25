/**
 * Employee CRUD UI.
 */
(function () {
  "use strict";

  const modal = document.getElementById("employee-modal");
  const form = document.getElementById("employee-form");
  const title = document.getElementById("employee-modal-title");
  const idEl = document.getElementById("emp-id");
  const nameEl = document.getElementById("emp-name");
  const statusEl = document.getElementById("emp-status");
  const joiningEl = document.getElementById("emp-joining");
  const addBtn = document.getElementById("btn-add-employee");

  function openCreate() {
    title.textContent = "Add Employee";
    idEl.value = "";
    nameEl.value = "";
    statusEl.value = "active";
    joiningEl.value = "";
    openModal("employee-modal");
    nameEl.focus();
  }

  function openEdit(btn) {
    title.textContent = "Edit Employee";
    idEl.value = btn.dataset.id || "";
    nameEl.value = btn.dataset.name || "";
    statusEl.value = btn.dataset.status || "active";
    joiningEl.value = btn.dataset.joining || "";
    openModal("employee-modal");
    nameEl.focus();
  }

  if (addBtn) addBtn.addEventListener("click", openCreate);

  document.querySelectorAll(".btn-edit").forEach(function (btn) {
    btn.addEventListener("click", function () {
      openEdit(btn);
    });
  });

  document.querySelectorAll(".btn-delete").forEach(function (btn) {
    btn.addEventListener("click", async function () {
      const name = btn.dataset.name || "this employee";
      if (!confirm("Delete " + name + "? This cannot be undone.")) return;
      const result = await apiJson("/api/admin/employees/" + encodeURIComponent(btn.dataset.id), {
        method: "DELETE",
      });
      if (result.ok) {
        showToast(result.message || "Deleted.", "success");
        setTimeout(function () {
          location.reload();
        }, 500);
      } else {
        showToast(result.error || "Delete failed.", "error");
      }
    });
  });

  if (form) {
    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      const payload = {
        name: nameEl.value.trim(),
        status: statusEl.value,
        joining_date: joiningEl.value,
      };
      if (!payload.name) {
        showToast("Name is required.", "error");
        return;
      }

      const empId = idEl.value.trim();
      let result;
      if (empId) {
        result = await apiJson("/api/admin/employees/" + encodeURIComponent(empId), {
          method: "PUT",
          body: payload,
        });
      } else {
        result = await apiJson("/api/admin/employees", {
          method: "POST",
          body: payload,
        });
      }

      if (result.ok) {
        showToast(result.message || "Saved.", "success");
        closeModal("employee-modal");
        setTimeout(function () {
          location.reload();
        }, 400);
      } else {
        showToast(result.error || "Save failed.", "error");
      }
    });
  }

  // silence unused
  void modal;
})();
