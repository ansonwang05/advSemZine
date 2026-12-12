// Shared behavior for the sign-in and sign-up forms:
// show/hide password buttons and client-side validation.
// There is no backend yet, so a valid submit saves the details locally and opens the app.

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

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const invalid = fields.filter((input) => !validate(input));
    if (invalid.length) {
      status.textContent = "";
      invalid[0].focus();
    } else {
      // Demo only: no server yet, so remember the profile details locally
      // (never the password) and go straight into the app.
      const data = Object.fromEntries(new FormData(form));
      delete data.password;
      delete data.confirmPassword;
      delete data.terms;
      delete data.remember;
      const saved = JSON.parse(localStorage.getItem("duo-user") || "{}");
      localStorage.setItem("duo-user", JSON.stringify({ ...saved, ...data }));

      status.textContent = form.dataset.success;
      setTimeout(() => (location.href = "discover.html"), 600);
    }
  });
});
