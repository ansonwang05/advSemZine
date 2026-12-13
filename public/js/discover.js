// Discover page: browse one profile at a time, like or pass.
const stage = document.getElementById("card-stage");
const actions = document.getElementById("discover-actions");
const remaining = document.getElementById("remaining");
const dialog = document.getElementById("match-dialog");

let me = null;
let queue = [];
let busy = false;

const pinIcon = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>`;
const jobIcon = `<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/></svg>`;

function cardHTML(p) {
  const e = escapeHTML;
  const [a, b] = p.colors;
  return `
    <article class="profile-card" style="--a:${safeColor(a, "#e8748f")};--b:${safeColor(b, "#1e7a8c")}">
      <div class="profile-photo">
        <span class="profile-initial" aria-hidden="true">${e(p.name.charAt(0).toUpperCase())}</span>
        <div class="photo-overlay">
          ${p.isDemo ? `<span class="demo-badge" title="A sample profile, not a real person">Demo profile</span>` : ""}
          <h2>${e(p.name)}${p.age ? `, ${p.age}` : ""}</h2>
          ${p.city ? `<p>${pinIcon} ${e(p.city)}</p>` : ""}
        </div>
      </div>
      <div class="profile-body">
        ${p.job ? `<p class="profile-job">${jobIcon} ${e(p.job)}</p>` : ""}
        ${p.bio ? `<p class="profile-bio">${e(p.bio)}</p>` : ""}
        ${p.interests.length ? `<ul class="chips">${p.interests.map((i) => `<li>${e(i)}</li>`).join("")}</ul>` : ""}
      </div>
    </article>`;
}

function render() {
  if (!queue.length) {
    stage.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon" aria-hidden="true">✨</div>
        <h2>You're all caught up</h2>
        <p>Check back later for new people, or say hi to your matches.</p>
        <a href="messages.html" class="btn btn-primary">Go to Messages</a>
      </div>`;
    actions.hidden = true;
    remaining.textContent = "No new profiles right now.";
    return;
  }
  actions.hidden = false;
  stage.innerHTML = cardHTML(queue[0]);
  remaining.textContent = `${queue.length} ${queue.length === 1 ? "person" : "people"} to discover`;
}

function showMatch(p) {
  document.getElementById("match-avatars").innerHTML = avatarHTML(me, "avatar-lg") + avatarHTML(p, "avatar-lg");
  document.getElementById("match-text").textContent = `You and ${p.name} liked each other.`;
  document.getElementById("match-message").href = `messages.html?id=${p.id}`;
  dialog.showModal();
}

async function decide(liked) {
  if (busy || !queue.length) return;
  busy = true;
  const p = queue[0];

  try {
    const result = await api("/api/swipe", { method: "POST", body: { targetId: p.id, liked } });
    stage.querySelector(".profile-card").classList.add(liked ? "leave-right" : "leave-left");
    await new Promise((resolve) => setTimeout(resolve, 280));
    queue.shift();
    render();
    if (result.match) showMatch(p);
  } catch (error) {
    remaining.textContent = error.message;
  } finally {
    busy = false;
  }
}

document.getElementById("like-btn").addEventListener("click", () => decide(true));
document.getElementById("pass-btn").addEventListener("click", () => decide(false));
document.getElementById("match-close").addEventListener("click", () => dialog.close());

document.addEventListener("keydown", (event) => {
  if (dialog.open) return;
  if (event.key === "ArrowRight") decide(true);
  if (event.key === "ArrowLeft") decide(false);
});

(async () => {
  try {
    [me, queue] = await Promise.all([currentUser, api("/api/discover")]);
  } catch (error) {
    remaining.textContent = error.message;
    actions.hidden = true;
    return;
  }
  const hour = new Date().getHours();
  const timeOfDay = hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening";
  document.getElementById("greeting").textContent = `Good ${timeOfDay}, ${me.firstName}`;
  render();
})();
