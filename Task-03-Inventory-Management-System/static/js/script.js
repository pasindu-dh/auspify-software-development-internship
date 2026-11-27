/**
 * Auspify Inventory - front-end interactions.
 *
 * The application works with normal HTML forms. JavaScript only adds
 * convenience behaviour: responsive sidebar, confirmation modal, flash
 * auto-dismiss, stock previews and duplicate-submit protection.
 */
(function () {
  "use strict";

  function formatNumber(value) {
    var number = Number(value);
    if (!isFinite(number)) {
      return "0";
    }
    return number.toLocaleString("en-US");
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

    // ------------------------------------------------------------------
    // Stock operation previews
    // ------------------------------------------------------------------

    var productSelect = document.getElementById("product_id");
    if (productSelect) {
      var form = productSelect.closest("form");
      var operation = form ? form.getAttribute("data-stock-operation") : "";
      var supplierSelect = document.getElementById("supplier_id");
      var quantityInput = document.getElementById("quantity");
      var physicalInput = document.getElementById("physical_quantity");
      var availableHint = document.getElementById("availableHint");

      var previewEmpty = document.getElementById("productPreviewEmpty");
      var previewContent = document.getElementById("productPreview");
      var previewName = document.getElementById("previewName");
      var previewMeta = document.getElementById("previewMeta");
      var previewStock = document.getElementById("previewStock");
      var previewMin = document.getElementById("previewMin");
      var previewCategory = document.getElementById("previewCategory");
      var previewSupplier = document.getElementById("previewSupplier");
      var previewStatus = document.getElementById("previewStatus");
      var previewPhysical = document.getElementById("previewPhysical");

      var balanceValue = document.getElementById("previewBalanceValue");
      var balanceCopy = document.getElementById("previewBalanceCopy");
      var balanceLabel = document.querySelector(
        ".difference-panel .difference-label"
      );

      var adjustmentValue = document.getElementById(
        "adjustmentDifferenceValue"
      );
      var adjustmentCopy = document.getElementById(
        "adjustmentDifferenceCopy"
      );

      var currentStock = 0;
      var currentMinimum = 0;

      function selectedOption() {
        var option = productSelect.options[productSelect.selectedIndex];
        return option && option.value ? option : null;
      }

      function renderStatus(stock, minimum) {
        if (!previewStatus) {
          return;
        }
        var status;
        var label;
        if (stock === 0) {
          status = "out";
          label = "Out of Stock";
        } else if (stock <= minimum) {
          status = "low";
          label = "Low Stock";
        } else {
          status = "in";
          label = "In Stock";
        }
        previewStatus.innerHTML =
          '<span class="status-badge ' +
          status +
          '"><span class="status-badge-dot"></span>' +
          label +
          "</span>";
      }

      function updateBalancePreview() {
        if (!balanceValue || !balanceCopy) {
          return;
        }
        var quantity = quantityInput ? parseInt(quantityInput.value, 10) : NaN;
        if (isNaN(quantity) || quantity <= 0) {
          balanceValue.textContent = "—";
          balanceValue.className = "difference-value";
          balanceCopy.textContent = "Enter a quantity to preview the new balance.";
          return;
        }

        var newBalance =
          operation === "out"
            ? currentStock - quantity
            : currentStock + quantity;

        if (newBalance < 0) {
          balanceValue.textContent = "Insufficient";
          balanceValue.className = "difference-value negative";
          balanceCopy.textContent =
            "Only " + formatNumber(currentStock) + " unit(s) available.";
          return;
        }

        balanceValue.textContent = formatNumber(newBalance);
        balanceValue.className =
          "difference-value" + (operation === "in" ? " positive" : "");
        balanceCopy.textContent =
          "Current " +
          formatNumber(currentStock) +
          (operation === "in" ? " + " : " − ") +
          formatNumber(quantity) +
          " = " +
          formatNumber(newBalance) +
          " units";
      }

      function updateDifferencePreview() {
        if (!adjustmentValue || !adjustmentCopy) {
          return;
        }
        var physical = physicalInput
          ? parseInt(physicalInput.value, 10)
          : NaN;

        if (previewPhysical) {
          previewPhysical.textContent =
            isNaN(physical) || physical < 0 ? "—" : formatNumber(physical);
        }

        if (isNaN(physical) || physical < 0) {
          adjustmentValue.textContent = "—";
          adjustmentValue.className = "difference-value";
          adjustmentCopy.textContent =
            "Enter the counted quantity to calculate the adjustment.";
          return;
        }

        var difference = physical - currentStock;
        if (difference === 0) {
          adjustmentValue.textContent = "0";
          adjustmentValue.className = "difference-value";
          adjustmentCopy.textContent =
            "No change — no adjustment will be recorded.";
        } else if (difference > 0) {
          adjustmentValue.textContent = "+" + formatNumber(difference);
          adjustmentValue.className = "difference-value positive";
          adjustmentCopy.textContent =
            "Stock increases by " + formatNumber(difference) + " unit(s).";
        } else {
          adjustmentValue.textContent = formatNumber(difference);
          adjustmentValue.className = "difference-value negative";
          adjustmentCopy.textContent =
            "Stock decreases by " +
            formatNumber(Math.abs(difference)) +
            " unit(s).";
        }
      }

      function updatePreview(applySupplier) {
        var option = selectedOption();
        if (!option) {
          if (previewEmpty) {
            previewEmpty.classList.remove("d-none");
          }
          if (previewContent) {
            previewContent.classList.add("d-none");
          }
          currentStock = 0;
          currentMinimum = 0;
          if (previewStatus) {
            previewStatus.innerHTML = "";
          }
          if (quantityInput) {
            quantityInput.removeAttribute("max");
          }
          if (availableHint) {
            availableHint.textContent = "select a product";
          }
          if (balanceValue) {
            balanceValue.textContent = "—";
            balanceValue.className = "difference-value";
          }
          if (balanceCopy) {
            balanceCopy.textContent =
              "Enter a quantity to preview the new balance.";
          }
          if (adjustmentValue) {
            adjustmentValue.textContent = "—";
            adjustmentValue.className = "difference-value";
          }
          if (adjustmentCopy) {
            adjustmentCopy.textContent =
              "Enter the counted quantity to calculate the adjustment.";
          }
          if (previewPhysical) {
            previewPhysical.textContent = "—";
          }
          return;
        }

        if (previewEmpty) {
          previewEmpty.classList.add("d-none");
        }
        if (previewContent) {
          previewContent.classList.remove("d-none");
        }

        currentStock = parseInt(option.dataset.stock || "0", 10) || 0;
        currentMinimum = parseInt(option.dataset.min || "0", 10) || 0;

        if (previewName) {
          previewName.textContent =
            option.dataset.name || option.textContent.trim();
        }
        if (previewMeta) {
          previewMeta.textContent =
            (option.dataset.code || "") +
            (option.dataset.sku ? " · " + option.dataset.sku : "");
        }
        if (previewStock) {
          previewStock.textContent = formatNumber(currentStock);
        }
        if (previewMin) {
          previewMin.textContent = formatNumber(currentMinimum);
        }
        if (previewCategory) {
          previewCategory.textContent = option.dataset.category || "—";
        }
        if (previewSupplier) {
          previewSupplier.textContent =
            option.dataset.supplierName || "No supplier";
        }

        renderStatus(currentStock, currentMinimum);

        if (operation === "out") {
          if (quantityInput) {
            quantityInput.max = String(currentStock);
          }
          if (availableHint) {
            availableHint.textContent =
              formatNumber(currentStock) + " unit(s) available";
          }
        }

        if (
          applySupplier &&
          supplierSelect &&
          operation === "in"
        ) {
          supplierSelect.value = option.dataset.supplier || "";
        } else if (
          !applySupplier &&
          supplierSelect &&
          operation === "in" &&
          !supplierSelect.value
        ) {
          supplierSelect.value = option.dataset.supplier || "";
        }

        updateBalancePreview();
        updateDifferencePreview();
      }

      productSelect.addEventListener("change", function () {
        updatePreview(true);
      });
      if (quantityInput) {
        quantityInput.addEventListener("input", updateBalancePreview);
      }
      if (physicalInput) {
        physicalInput.addEventListener("input", updateDifferencePreview);
      }

      // Keep the label meaningful for the current page.
      if (balanceLabel && operation === "out") {
        balanceLabel.textContent = "Balance after removal";
      }

      updatePreview(false);
    }

    // ------------------------------------------------------------------
    // Duplicate-submission protection
    // ------------------------------------------------------------------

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
