// Sign-in form: show/hide password and client-side validation.
// There is no backend yet, so a valid submit just shows a status message.
const form = document.getElementById("signin-form");
const email = document.getElementById("email");
const password = document.getElementById("password");
const toggle = document.querySelector(".toggle-password");
const status = document.getElementById("form-status");

toggle.addEventListener("click", () => {
  const show = password.type === "password";
  password.type = show ? "text" : "password";
  toggle.textContent = show ? "Hide" : "Show";
  toggle.setAttribute("aria-pressed", String(show));
});

function validate(input) {
  const error = document.getElementById(`${input.id}-error`);
  let message = "";

  if (input.validity.valueMissing) {
    message = input.id === "email" ? "Please enter your email." : "Please enter your password.";
  } else if (input.validity.typeMismatch) {
    message = "That doesn't look like a valid email.";
  } else if (input.validity.tooShort) {
    message = `Password must be at least ${input.minLength} characters.`;
  }

  error.textContent = message;
  input.setAttribute("aria-invalid", String(Boolean(message)));
  input.setAttribute("aria-describedby", error.id);
  return !message;
}

// Re-check a field once the user leaves it, and live after an error shows.
[email, password].forEach((input) => {
  input.addEventListener("blur", () => validate(input));
  input.addEventListener("input", () => {
    if (input.getAttribute("aria-invalid") === "true") validate(input);
  });
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const emailOk = validate(email);
  const passwordOk = validate(password);

  if (!emailOk) {
    email.focus();
  } else if (!passwordOk) {
    password.focus();
  } else {
    status.textContent = "Sign-in isn't connected to a server yet. Coming soon!";
  }
});
