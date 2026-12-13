// Shared helpers for every page that talks to the Python backend.

// Call the API. Sends and receives JSON; throws an Error with .status and .data on failure.
async function api(path, { method = "GET", body } = {}) {
  const options = { method, credentials: "same-origin", headers: {} };
  if (method !== "GET") {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body || {});
  }

  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw Object.assign(new Error("Can't reach the server. Is it running?"), { status: 0, data: {} });
  }
  const data = await response.json().catch(() => ({}));

  // Signed out (or the session expired) while on an app page: go sign in.
  if (response.status === 401 && document.body.classList.contains("app-page")) {
    location.href = "signin.html";
  }
  if (!response.ok) {
    throw Object.assign(new Error(data.error || "Something went wrong. Please try again."), {
      status: response.status,
      data,
    });
  }
  return data;
}

// Escape text before putting it into HTML.
function escapeHTML(value) {
  const div = document.createElement("div");
  div.textContent = value ?? "";
  return div.innerHTML;
}

// Only allow simple hex colors into style attributes.
function safeColor(value, fallback) {
  return /^#[0-9a-f]{6}$/i.test(value) ? value : fallback;
}

// A round avatar with the person's initial on their gradient.
function avatarHTML(person, size = "") {
  const [a, b] = person.colors || [];
  const initial = escapeHTML((person.name || person.firstName || "?").charAt(0).toUpperCase());
  return `<span class="avatar ${size}" style="--a:${safeColor(a, "#e8748f")};--b:${safeColor(b, "#1e7a8c")}" aria-hidden="true">${initial}</span>`;
}

// "9:41 AM" today, "Yesterday", "Mon" this week, otherwise "Dec 3".
function formatTime(iso) {
  const when = new Date(iso);
  const now = new Date();
  const dayStart = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const days = Math.round((dayStart(now) - dayStart(when)) / 86400000);
  if (days <= 0) return when.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  if (days === 1) return "Yesterday";
  if (days < 7) return when.toLocaleDateString([], { weekday: "short" });
  return when.toLocaleDateString([], { month: "short", day: "numeric" });
}

// On app pages: load the signed-in user once, fill in the header avatar, wire up Sign out.
const currentUser = document.body.classList.contains("app-page") ? api("/api/me") : null;

if (currentUser) {
  currentUser
    .then((user) => {
      const slot = document.querySelector("[data-user-avatar]");
      if (slot) slot.outerHTML = avatarHTML(user, "avatar-sm");
    })
    .catch(() => {});

  document.querySelector(".sign-out-link")?.addEventListener("click", async (event) => {
    event.preventDefault();
    await api("/api/signout", { method: "POST" }).catch(() => {});
    location.href = "index.html";
  });
}
