/**
 * EduManage - front-end interactions.
 *
 * Kept intentionally small: the application works through normal HTML forms,
 * and JavaScript only adds convenience behaviours.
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

    // Remember that the user is leaving the mobile menu when the viewport grows.
    window.addEventListener("resize", function () {
      if (window.innerWidth >= 992) {
        setSidebar(false);
      }
    });

    // Auto-dismiss success / error notifications after a short reading window.
    document.querySelectorAll(".app-alert").forEach(function (alertElement) {
      window.setTimeout(function () {
        if (window.bootstrap && window.bootstrap.Alert) {
          window.bootstrap.Alert.getOrCreateInstance(alertElement).close();
        }
      }, 6000);
    });

    // Delete confirmation modal: reuse one dialog for every table row.
    var deleteModalElement = document.getElementById("deleteModal");
    if (deleteModalElement && window.bootstrap) {
      var deleteModal = window.bootstrap.Modal.getOrCreateInstance(deleteModalElement);
      var deleteForm = deleteModalElement.querySelector("#deleteForm");
      var deleteName = deleteModalElement.querySelector("#deleteStudentName");
      var deleteMeta = deleteModalElement.querySelector("#deleteStudentMeta");

      document.querySelectorAll("[data-delete-trigger]").forEach(function (trigger) {
        trigger.addEventListener("click", function () {
          if (deleteForm) {
            deleteForm.setAttribute("action", trigger.dataset.deleteUrl);
          }
          if (deleteName) {
            deleteName.textContent = trigger.dataset.studentName;
          }
          if (deleteMeta) {
            deleteMeta.textContent =
              trigger.dataset.studentCode + " · " + trigger.dataset.studentCourse;
          }
          deleteModal.show();
        });
      });
    }
  });
})();
