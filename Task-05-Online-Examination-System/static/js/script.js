/**
 * Auspify Employees - front-end interactions.
 *
 * The application works with normal HTML forms. JavaScript only adds
 * convenience behaviour: responsive sidebar, confirmation modal, flash
 * auto-dismiss and duplicate-submit protection.
 */
(function () {
  "use strict";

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

    // Reusable delete confirmation modal (shared in base.html).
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

    // Duplicate-submission protection: disable the submit button after a
    // click, while still letting the browser validate the form first.
    document.querySelectorAll('form[method="post"]').forEach(function (form) {
      form.addEventListener("submit", function () {
        var submitButton = form.querySelector('button[type="submit"]');
        if (!submitButton) {
          return;
        }
        window.setTimeout(function () {
          submitButton.disabled = true;
          submitButton.classList.add("disabled");
        }, 0);
      });
    });
  });
})();

/* Password visibility toggles used by the authentication pages. */
(function () {
  "use strict";
  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-password-toggle]").forEach(function (button) {
      button.addEventListener("click", function () {
        var selector = button.getAttribute("data-password-toggle");
        var input = selector ? document.querySelector(selector) : null;
        if (!input) {
          return;
        }
        var showing = input.type === "text";
        input.type = showing ? "password" : "text";
        button.setAttribute("aria-label", showing ? "Show password" : "Hide password");
        button.setAttribute("title", showing ? "Show password" : "Hide password");
        var icon = button.querySelector("i");
        if (icon) {
          icon.className = showing ? "bi bi-eye" : "bi bi-eye-slash";
        }
      });
    });
  });
})();
