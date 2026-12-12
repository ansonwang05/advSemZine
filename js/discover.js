// Discover page: browse one profile at a time, like or pass.
const stage = document.getElementById("card-stage");
const actions = document.getElementById("discover-actions");
const remaining = document.getElementById("remaining");
const dialog = document.getElementById("match-dialog");

const user = getUser();
const hour = new Date().getHours();
const timeOfDay = hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening";
document.getElementById("greeting").textContent =
  user.firstName === "You" ? `Good ${timeOfDay}` : `Good ${timeOfDay}, ${user.firstName}`;

// Everyone you haven't matched with yet.
const queue = SAMPLE_PROFILES.filter((p) => !getMatches().includes(p.id));
let busy = false;

function cardHTML(p) {
  const [a, b] = p.colors;
  return `
    <article class="profile-card" style="--a:${a};--b:${b}">
      <div class="profile-photo">
        <span class="profile-initial" aria-hidden="true">${p.name.charAt(0)}</span>
        <div class="photo-overlay">
          <h2>${p.name}, ${p.age}</h2>
          <p>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>
            ${p.city}
          </p>
        </div>
      </div>
      <div class="profile-body">
        <p class="profile-job">
          <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/></svg>
          ${p.job}
        </p>
        <p class="profile-bio">${p.bio}</p>
        <ul class="chips">${p.interests.map((i) => `<li>${i}</li>`).join("")}</ul>
      </div>
    </article>`;
}

function render() {
  if (!queue.length) {
    stage.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon" aria-hidden="true">✨</div>
        <h2>You're all caught up</h2>
        <p>Check back tomorrow for new people, or say hi to your matches.</p>
        <a href="messages.html" class="btn btn-primary">Go to Messages</a>
      </div>`;
    actions.hidden = true;
    remaining.textContent = "No new profiles right now.";
    return;
  }
  stage.innerHTML = cardHTML(queue[0]);
  remaining.textContent = `${queue.length} ${queue.length === 1 ? "person" : "people"} to discover today`;
}

function showMatch(p) {
  document.getElementById("match-avatars").innerHTML = avatarHTML(user, "avatar-lg") + avatarHTML(p, "avatar-lg");
  document.getElementById("match-text").textContent = `You and ${p.name} liked each other.`;
  document.getElementById("match-message").href = `messages.html?id=${p.id}`;
  dialog.showModal();
}

function decide(liked) {
  if (busy || !queue.length) return;
  busy = true;
  const p = queue[0];
  stage.querySelector(".profile-card").classList.add(liked ? "leave-right" : "leave-left");

  setTimeout(() => {
    queue.shift();
    if (liked && p.likesYou) {
      addMatch(p.id);
      showMatch(p);
    }
    render();
    busy = false;
  }, 280);
}

document.getElementById("like-btn").addEventListener("click", () => decide(true));
document.getElementById("pass-btn").addEventListener("click", () => decide(false));
document.getElementById("match-close").addEventListener("click", () => dialog.close());

document.addEventListener("keydown", (event) => {
  if (dialog.open) return;
  if (event.key === "ArrowRight") decide(true);
  if (event.key === "ArrowLeft") decide(false);
});

render();
