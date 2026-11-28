/**
 * Auspify Tasks - task and project interactions.
 *
 * The application works with normal HTML forms. JavaScript only adds small
 * conveniences: picking a project colour and keeping task forms predictable.
 */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var colorInput = document.getElementById("color");
    var swatches = document.querySelectorAll("[data-color-swatch]");

    swatches.forEach(function (swatch) {
      swatch.addEventListener("click", function () {
        if (!colorInput) {
          return;
        }
        colorInput.value = swatch.getAttribute("data-color-swatch");
        swatches.forEach(function (item) {
          item.classList.remove("active");
        });
        swatch.classList.add("active");
      });
    });

    if (colorInput) {
      colorInput.addEventListener("input", function () {
        swatches.forEach(function (item) {
          item.classList.toggle(
            "active",
            item.getAttribute("data-color-swatch").toLowerCase() ===
              colorInput.value.toLowerCase()
          );
        });
      });
    }

    // Keep the task form submit label meaningful while editing.
    var titleInput = document.getElementById("title");
    if (titleInput) {
      titleInput.addEventListener("input", function () {
        titleInput.classList.remove("is-invalid");
      });
    }
  });
})();
