// Profile page: edit your own profile and see a live preview of your card.
const form = document.getElementById("profile-form");
const preview = document.getElementById("profile-preview");
const status = document.getElementById("save-status");
const bioCount = document.getElementById("bio-count");

let user = getUser();

// Fill the form with what's saved.
for (const [key, value] of Object.entries(user)) {
  const field = form.elements[key];
  if (field) field.value = Array.isArray(value) ? value.join(", ") : value;
}

function readForm() {
  const data = Object.fromEntries(new FormData(form));
  data.interests = data.interests.split(",").map((s) => s.trim()).filter(Boolean);
  data.firstName = data.firstName.trim() || "You";
  return { ...user, ...data };
}

function renderPreview() {
  const u = readForm();
  const age = ageFrom(u.birthdate);
  const e = escapeHTML;
  bioCount.textContent = form.elements.bio.value.length;

  preview.innerHTML = `
    <article class="profile-card" style="--a:#e8748f;--b:#1e7a8c">
      <div class="profile-photo">
        <span class="profile-initial" aria-hidden="true">${e(u.firstName.charAt(0).toUpperCase())}</span>
        <div class="photo-overlay">
          <h2>${e(u.firstName)}${age ? `, ${age}` : ""}</h2>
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
  renderPreview();
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  user = readForm();
  saveUser(user);
  document.querySelector(".app-user .avatar").outerHTML = avatarHTML(user, "avatar-sm");
  status.textContent = "Profile saved ✓";
});

renderPreview();
