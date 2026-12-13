// Shared behavior for the sign-in and sign-up forms:
// show/hide password buttons and client-side validation.
// A valid submit is sent to the Python backend (see app.py), then opens the app.

document.querySelectorAll(".toggle-password").forEach((toggle) => {
  const input = document.getElementById(toggle.getAttribute("aria-controls"));
  toggle.addEventListener("click", () => {
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    toggle.textContent = show ? "Hide" : "Show";
    toggle.setAttribute("aria-pressed", String(show));
  });
});

function ageOn(dateString) {
  const birth = new Date(dateString + "T00:00");
  const today = new Date();
  let age = today.getFullYear() - birth.getFullYear();
  const beforeBirthday =
    today.getMonth() < birth.getMonth() ||
    (today.getMonth() === birth.getMonth() && today.getDate() < birth.getDate());
  return beforeBirthday ? age - 1 : age;
}

function errorFor(input) {
  const label = input.labels[0]?.textContent.trim().toLowerCase() ?? "this field";

  if (input.type === "checkbox") {
    return input.required && !input.checked ? "Please accept the terms to continue." : "";
  }
  if (input.validity.valueMissing) {
    if (input.tagName === "SELECT") return "Please choose one.";
    if (input.type === "password" && input.dataset.match) return "Please confirm your password.";
    return `Please enter your ${label}.`;
  }
  if (input.validity.typeMismatch) return "That doesn't look like a valid email.";
  if (input.validity.tooShort) return `Password must be at least ${input.minLength} characters.`;
  if (input.dataset.match) {
    const other = document.getElementById(input.dataset.match);
    if (input.value !== other.value) return "Passwords don't match.";
  }
  if (input.dataset.minAge && ageOn(input.value) < Number(input.dataset.minAge)) {
    return `You must be ${input.dataset.minAge} or older to join.`;
  }
  return "";
}

function validate(input) {
  const error = document.getElementById(`${input.id}-error`);
  const message = errorFor(input);
  if (error) {
    error.textContent = message;
    input.setAttribute("aria-describedby", error.id);
  }
  input.setAttribute("aria-invalid", String(Boolean(message)));
  return !message;
}

document.querySelectorAll(".auth-form").forEach((form) => {
  const fields = [...form.querySelectorAll("input[id], select[id]")].filter(
    (el) => el.required || el.dataset.match
  );
  const status = form.querySelector(".form-status");

  // Check a field when the user leaves it, then live once it has shown an error.
  fields.forEach((input) => {
    input.addEventListener(input.type === "checkbox" || input.tagName === "SELECT" ? "change" : "blur", () =>
      validate(input)
    );
    input.addEventListener("input", () => {
      if (input.getAttribute("aria-invalid") === "true") validate(input);
      // Re-check the confirm field when the original password changes.
      const confirm = form.querySelector(`[data-match="${input.id}"]`);
      if (confirm && confirm.value) validate(confirm);
    });
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const invalid = fields.filter((input) => !validate(input));
    if (invalid.length) {
      status.textContent = "";
      invalid[0].focus();
      return;
    }

    // Send everything except the confirm-password and terms boxes to the server.
    const data = Object.fromEntries(new FormData(form));
    delete data.confirmPassword;
    delete data.terms;
    data.remember = data.remember === "on";

    const submit = form.querySelector('[type="submit"]');
    submit.disabled = true;
    status.classList.remove("error");
    status.textContent = form.dataset.success;

    try {
      const result = await api(form.dataset.endpoint, { method: "POST", body: data });
      if (result.restored) {
        // Signed in during the 30 days after deleting: the account is back.
        status.textContent = "Welcome back! Your account has been restored.";
        await new Promise((resolve) => setTimeout(resolve, 1800));
      }
      location.href = "discover.html";
    } catch (error) {
      submit.disabled = false;
      status.textContent = "";
      const fieldErrors = error.data?.errors;
      if (fieldErrors) {
        // Show each server error under its field, e.g. "email already exists".
        let first = null;
        for (const [name, message] of Object.entries(fieldErrors)) {
          const input = form.elements[name];
          const slot = input && document.getElementById(`${input.id}-error`);
          if (!slot) continue;
          slot.textContent = message;
          input.setAttribute("aria-invalid", "true");
          first ??= input;
        }
        first?.focus();
      } else {
        status.classList.add("error");
        status.textContent = error.message;
      }
    }
  });
});
