// Profile page: edit your own profile and see a live preview of your card.
const form = document.getElementById("profile-form");
const preview = document.getElementById("profile-preview");
const status = document.getElementById("save-status");
const bioCount = document.getElementById("bio-count");
const FIELDS = ["firstName", "birthdate", "city", "job", "gender", "seeking", "bio", "interests"];

let user = null;

function readForm() {
  const data = Object.fromEntries(FIELDS.map((name) => [name, form.elements[name].value.trim()]));
  data.interests = data.interests.split(",").map((s) => s.trim()).filter(Boolean);
  return data;
}

function ageFrom(dateString) {
  if (!dateString) return null;
  const born = new Date(dateString + "T00:00");
  const today = new Date();
  let age = today.getFullYear() - born.getFullYear();
  if (today < new Date(today.getFullYear(), born.getMonth(), born.getDate())) age--;
  return Number.isNaN(age) ? null : age;
}

function renderPreview() {
  const u = readForm();
  const name = u.firstName || "You";
  const age = ageFrom(u.birthdate);
  const e = escapeHTML;
  const [a, b] = user.colors;
  bioCount.textContent = form.elements.bio.value.length;

  preview.innerHTML = `
    <article class="profile-card" style="--a:${safeColor(a, "#e8748f")};--b:${safeColor(b, "#1e7a8c")}">
      <div class="profile-photo">
        <span class="profile-initial" aria-hidden="true">${e(name.charAt(0).toUpperCase())}</span>
        <div class="photo-overlay">
          <h2>${e(name)}${age ? `, ${age}` : ""}</h2>
          ${u.city ? `<p>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>
            ${e(u.city)}</p>` : ""}
        </div>
      </div>
      <div class="profile-body">
        ${u.job ? `<p class="profile-job">
          <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/></svg>
          ${e(u.job)}</p>` : ""}
        <p class="profile-bio">${u.bio ? e(u.bio) : '<span class="placeholder-text">Add a few sentences about yourself.</span>'}</p>
        ${u.interests.length ? `<ul class="chips">${u.interests.map((i) => `<li>${e(i)}</li>`).join("")}</ul>` : ""}
      </div>
    </article>`;
}

form.addEventListener("input", () => {
  status.textContent = "";
  status.classList.remove("error");
  renderPreview();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = form.querySelector('[type="submit"]');
  submit.disabled = true;
  status.classList.remove("error");
  status.textContent = "Saving…";

  try {
    user = await api("/api/me", { method: "PUT", body: readForm() });
    document.querySelector(".app-user .avatar")?.replaceWith(
      document.createRange().createContextualFragment(avatarHTML(user, "avatar-sm"))
    );
    status.textContent = "Profile saved ✓";
  } catch (error) {
    status.classList.add("error");
    const fieldErrors = error.data?.errors;
    status.textContent = fieldErrors ? Object.values(fieldErrors).join(" ") : error.message;
  } finally {
    submit.disabled = false;
  }
});

(async () => {
  try {
    user = await currentUser;
  } catch (error) {
    status.classList.add("error");
    status.textContent = error.message;
    return;
  }
  for (const name of FIELDS) {
    const value = user[name];
    form.elements[name].value = Array.isArray(value) ? value.join(", ") : value ?? "";
  }
  renderPreview();
})();
