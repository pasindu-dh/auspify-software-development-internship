/**
 * Auspify Library - front-end interactions.
 *
 * The application works with normal HTML forms; JavaScript only adds
 * convenience behaviours (sidebar, modals, date helpers and previews).
 */
(function () {
  "use strict";

  function addDays(isoDate, days) {
    if (!isoDate) {
      return "";
    }
    var parts = isoDate.split("-");
    var value = new Date(
      Number(parts[0]),
      Number(parts[1]) - 1,
      Number(parts[2])
    );
    value.setDate(value.getDate() + days);
    var month = String(value.getMonth() + 1).padStart(2, "0");
    var day = String(value.getDate()).padStart(2, "0");
    return value.getFullYear() + "-" + month + "-" + day;
  }

  document.addEventListener("DOMContentLoaded", function () {
    var body = document.body;
    var sidebarToggle = document.getElementById("sidebarToggle");
    var sidebarClose = document.getElementById("sidebarClose");
    var sidebarBackdrop = document.getElementById("sidebarBackdrop");
    var sidebarLinks = document.querySelectorAll(".sidebar .nav-item");

    function setSidebar(open) {
      body.classList.toggle("sidebar-open", open);
      if (sidebarToggle) {
        sidebarToggle.setAttribute("aria-expanded", String(open));
      }
    }

    if (sidebarToggle) {
      sidebarToggle.addEventListener("click", function () {
        setSidebar(true);
      });
    }

    if (sidebarClose) {
      sidebarClose.addEventListener("click", function () {
        setSidebar(false);
      });
    }

    if (sidebarBackdrop) {
      sidebarBackdrop.addEventListener("click", function () {
        setSidebar(false);
      });
    }

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && body.classList.contains("sidebar-open")) {
        setSidebar(false);
      }
    });

    sidebarLinks.forEach(function (link) {
      link.addEventListener("click", function () {
        if (window.innerWidth < 992) {
          setSidebar(false);
        }
      });
    });

    window.addEventListener("resize", function () {
      if (window.innerWidth >= 992) {
        setSidebar(false);
      }
    });

    // Auto-dismiss flash messages after a short reading window.
    document.querySelectorAll(".app-alert").forEach(function (alertElement) {
      window.setTimeout(function () {
        if (window.bootstrap && window.bootstrap.Alert) {
          window.bootstrap.Alert.getOrCreateInstance(alertElement).close();
        }
      }, 6000);
    });

    // Reusable delete confirmation modal for books and members.
    var deleteModalElement = document.getElementById("deleteModal");
    if (deleteModalElement && window.bootstrap) {
      var deleteModal = window.bootstrap.Modal.getOrCreateInstance(
        deleteModalElement
      );
      var deleteForm = deleteModalElement.querySelector("#deleteForm");
      var deleteName = deleteModalElement.querySelector("#deleteName");
      var deleteMeta = deleteModalElement.querySelector("#deleteMeta");

      document
        .querySelectorAll("[data-delete-trigger]")
        .forEach(function (trigger) {
          trigger.addEventListener("click", function (event) {
            event.preventDefault();
            if (deleteForm) {
              deleteForm.setAttribute("action", trigger.dataset.deleteUrl);
            }
            if (deleteName) {
              deleteName.textContent = trigger.dataset.deleteName || "";
            }
            if (deleteMeta) {
              deleteMeta.textContent = trigger.dataset.deleteMeta || "";
            }
            deleteModal.show();
          });
        });
    }

    // Return modal: populate the action and book/member details.
    var returnModalElement = document.getElementById("returnModal");
    if (returnModalElement && window.bootstrap) {
      var returnModal = window.bootstrap.Modal.getOrCreateInstance(
        returnModalElement
      );
      var returnForm = returnModalElement.querySelector("#returnForm");
      var returnBook = returnModalElement.querySelector("#returnBook");
      var returnMember = returnModalElement.querySelector("#returnMember");
      var returnDue = returnModalElement.querySelector("#returnDue");
      var returnDateInput =
        returnModalElement.querySelector("#return_date");

      document
        .querySelectorAll("[data-return-trigger]")
        .forEach(function (trigger) {
          trigger.addEventListener("click", function (event) {
            event.preventDefault();
            if (returnForm) {
              returnForm.setAttribute("action", trigger.dataset.returnUrl);
            }
            if (returnBook) {
              returnBook.textContent = trigger.dataset.returnBook || "";
            }
            if (returnMember) {
              returnMember.textContent = trigger.dataset.returnMember || "";
            }
            if (returnDue) {
              returnDue.textContent = trigger.dataset.returnDue || "—";
            }
            if (returnDateInput) {
              returnDateInput.value = trigger.dataset.returnToday || "";
              returnDateInput.max = trigger.dataset.returnToday || "";
              returnDateInput.min = trigger.dataset.returnIssue || "";
            }
            returnModal.show();
          });
        });
    }

    // Issue form: keep the due date sensible and preview the selected book.
    var issueDateInput = document.getElementById("issue_date");
    var dueDateInput = document.getElementById("due_date");
    if (issueDateInput && dueDateInput) {
      issueDateInput.addEventListener("change", function () {
        if (!issueDateInput.value) {
          return;
        }
        dueDateInput.min = issueDateInput.value;
        if (!dueDateInput.value) {
          dueDateInput.value = addDays(issueDateInput.value, 14);
        }
      });
    }

    var bookSelect = document.getElementById("book_id");
    var previewTitle = document.getElementById("previewTitle");
    var previewMeta = document.getElementById("previewMeta");
    var previewStock = document.getElementById("previewStock");

    function updateBookPreview() {
      if (!bookSelect || !previewTitle || !previewMeta) {
        return;
      }
      var option = bookSelect.options[bookSelect.selectedIndex];
      if (!option || !option.value) {
        previewTitle.textContent = "No book selected";
        previewMeta.textContent = "Choose an available title to see its stock here.";
        if (previewStock) {
          previewStock.textContent = "—";
        }
        return;
      }
      previewTitle.textContent = option.dataset.title || "Selected book";
      previewMeta.textContent =
        (option.dataset.author || "Unknown author") +
        (option.dataset.category ? " · " + option.dataset.category : "");
      if (previewStock) {
        previewStock.textContent =
          (option.dataset.available || "0") +
          " of " +
          (option.dataset.total || "0") +
          " copies available";
      }
    }

    if (bookSelect) {
      bookSelect.addEventListener("change", updateBookPreview);
      updateBookPreview();
    }
  });
})();
