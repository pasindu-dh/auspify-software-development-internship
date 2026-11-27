/**
 * Auspify Exams - timed attempt workspace.
 *
 * The server owns the deadline.  This script only displays the remaining
 * time, debounces answer autosaves, updates the question navigator, and
 * submits the form automatically at zero.  Without JavaScript the normal
 * form POST still works and the server enforces expiry.
 */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var form = document.getElementById("examForm");
    var timer = document.getElementById("examTimer");
    if (!form || !timer) {
      return;
    }

    var saveUrl = form.dataset.saveUrl || "";
    var remaining = parseInt(timer.dataset.remainingSeconds || "0", 10);
    if (!Number.isFinite(remaining) || remaining < 0) {
      remaining = 0;
    }

    var deadline = Date.now() + remaining * 1000;
    var submitting = false;
    var saveTimer = null;
    var lastFocused = null;

    var answeredCount = document.getElementById("answeredCount");
    var totalCount = document.getElementById("totalCount");
    var progressBar = document.getElementById("examProgressBar");
    var autosaveStatus = document.getElementById("autosaveStatus");
    var submitButton = document.getElementById("examSubmitBtn");
    var submitModalElement = document.getElementById("submitExamModal");
    var confirmSubmitButton = document.getElementById("confirmSubmitBtn");
    var unansweredCount = document.getElementById("unansweredCount");
    var overlay = document.getElementById("examSubmitOverlay");

    function formatTime(seconds) {
      seconds = Math.max(0, Math.floor(seconds));
      var hours = Math.floor(seconds / 3600);
      var minutes = Math.floor((seconds % 3600) / 60);
      var secs = seconds % 60;
      if (hours > 0) {
        return hours + ":" + String(minutes).padStart(2, "0") + ":" + String(secs).padStart(2, "0");
      }
      return String(minutes).padStart(2, "0") + ":" + String(secs).padStart(2, "0");
    }

    function setSaveStatus(state, message) {
      if (!autosaveStatus) {
        return;
      }
      autosaveStatus.className = "autosave-status " + state;
      autosaveStatus.innerHTML = message;
    }

    function totalQuestions() {
      return form.querySelectorAll(".question-card").length;
    }

    function answeredQuestions() {
      return form.querySelectorAll(".question-card input[type='radio']:checked").length;
    }

    function refreshProgress() {
      var total = totalQuestions();
      var answered = answeredQuestions();
      if (answeredCount) {
        answeredCount.textContent = String(answered);
      }
      if (totalCount) {
        totalCount.textContent = String(total);
      }
      if (progressBar) {
        var percent = total ? Math.round((answered / total) * 100) : 0;
        progressBar.style.width = percent + "%";
        progressBar.setAttribute("aria-valuenow", String(percent));
      }
      form.querySelectorAll(".question-nav-btn").forEach(function (link) {
        var card = document.getElementById("question-" + link.dataset.questionId);
        if (!card) {
          return;
        }
        link.classList.toggle(
          "answered",
          Boolean(card.querySelector("input[type='radio']:checked"))
        );
      });
    }

    function updateTimer() {
      var seconds = Math.max(0, (deadline - Date.now()) / 1000);
      timer.textContent = formatTime(seconds);
      timer.classList.toggle("warning", seconds <= 300 && seconds > 60);
      timer.classList.toggle("danger", seconds <= 60);
      if (seconds <= 0) {
        window.clearInterval(timerInterval);
        submitExam(true);
      }
    }

    function saveAnswers() {
      if (submitting || !saveUrl) {
        return;
      }
      setSaveStatus("saving", '<i class="bi bi-arrow-repeat"></i> Saving…');
      var data = new FormData(form);
      fetch(saveUrl, {
        method: "POST",
        body: data,
        credentials: "same-origin",
        headers: { "X-Requested-With": "XMLHttpRequest" }
      })
        .then(function (response) {
          return response.json().catch(function () {
            return { ok: false, error: "Save failed." };
          }).then(function (payload) {
            return { response: response, payload: payload };
          });
        })
        .then(function (result) {
          if (result.payload && result.payload.ok) {
            var savedAt = result.payload.saved_at || "";
            setSaveStatus(
              "saved",
              '<i class="bi bi-cloud-check"></i> Saved' + (savedAt ? " at " + savedAt.split(" ").pop() : "")
            );
          } else if (result.payload && result.payload.redirect) {
            setSaveStatus("failed", '<i class="bi bi-exclamation-triangle"></i> ' + (result.payload.error || "Attempt closed."));
            window.location.href = result.payload.redirect;
          } else {
            setSaveStatus(
              "failed",
              '<i class="bi bi-exclamation-triangle"></i> ' +
                ((result.payload && result.payload.error) || "Save failed. Your final submit still counts.")
            );
          }
        })
        .catch(function () {
          setSaveStatus(
            "failed",
            '<i class="bi bi-exclamation-triangle"></i> Save failed. Your final submit still counts.'
          );
        });
    }

    function scheduleSave() {
      window.clearTimeout(saveTimer);
      saveTimer = window.setTimeout(saveAnswers, 500);
    }

    function showSubmitOverlay() {
      if (overlay) {
        overlay.classList.add("show");
        overlay.setAttribute("aria-hidden", "false");
      }
    }

    function submitExam(automatic) {
      if (submitting) {
        return;
      }
      submitting = true;
      window.clearTimeout(saveTimer);
      if (submitButton) {
        submitButton.disabled = true;
      }
      showSubmitOverlay();
      if (automatic && unansweredCount) {
        unansweredCount.textContent = "Time is up. Submitting your saved answers.";
      }
      // Native submit avoids re-opening the confirmation modal and still
      // sends every selected radio plus the CSRF token.
      form.submit();
    }

    form.querySelectorAll("input[type='radio']").forEach(function (input) {
      input.addEventListener("change", function () {
        refreshProgress();
        scheduleSave();
      });
    });

    form.querySelectorAll(".question-nav-btn").forEach(function (link) {
      link.addEventListener("click", function (event) {
        event.preventDefault();
        var card = document.getElementById("question-" + link.dataset.questionId);
        if (card) {
          card.scrollIntoView({ behavior: "smooth", block: "start" });
          var firstInput = card.querySelector("input[type='radio']");
          if (firstInput) {
            lastFocused = firstInput;
          }
        }
      });
    });

    if (submitButton) {
      submitButton.addEventListener("click", function (event) {
        event.preventDefault();
        if (submitting) {
          return;
        }
        var total = totalQuestions();
        var answered = answeredQuestions();
        if (unansweredCount) {
          unansweredCount.textContent = String(Math.max(0, total - answered));
        }
        if (submitModalElement && window.bootstrap) {
          window.bootstrap.Modal.getOrCreateInstance(submitModalElement).show();
        } else if (window.confirm("Submit this examination?")) {
          submitExam(false);
        }
      });
    }

    if (confirmSubmitButton) {
      confirmSubmitButton.addEventListener("click", function () {
        submitExam(false);
      });
    }

    window.addEventListener("beforeunload", function (event) {
      if (!submitting) {
        event.preventDefault();
        event.returnValue = "";
      }
    });

    var timerInterval = window.setInterval(updateTimer, 250);
    updateTimer();
    refreshProgress();

    if (lastFocused) {
      lastFocused.focus();
    }
  });
})();
