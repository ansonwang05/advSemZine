// Home page: show a few profiles with a "Chat" button.
// Signed-out visitors are asked to sign up first; everyone matches on Discover before chatting.
const featuredSection = document.getElementById("featured");
const featuredGrid = document.getElementById("featured-grid");
const gate = document.getElementById("chat-gate");
let featured = [];
let signedIn = false;

function featuredCardHTML(p) {
  const e = escapeHTML;
  return `
    <li class="featured-card">
      ${p.isDemo ? '<span class="demo-badge">Demo</span>' : ""}
      <div class="featured-top">
        ${avatarHTML(p)}
        <div>
          <h4>${e(p.name)}, ${p.age}</h4>
          <p class="featured-meta">${[p.job, p.city].filter(Boolean).map(e).join(" · ")}</p>
        </div>
      </div>
      <p class="featured-bio">${e(p.bio)}</p>
      <ul class="chips">${p.interests.slice(0, 3).map((i) => `<li>${e(i)}</li>`).join("")}</ul>
      <button type="button" class="btn btn-primary featured-chat" data-id="${p.id}" aria-label="Chat with ${e(p.name)}">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
        Chat
      </button>
    </li>`;
}

// Signed in: go find them on Discover (you still have to match to chat).
// Signed out: ask them to create an account first.
function startChat(person) {
  if (signedIn) {
    location.href = "discover.html";
    return;
  }
  document.getElementById("chat-gate-avatar").innerHTML = avatarHTML(person, "avatar-lg");
  document.getElementById("chat-gate-title").textContent = `Chat with ${person.name}`;
  document.getElementById("chat-gate-text").textContent =
    `Create a free account, then like ${person.name} on Discover. Once you match, you can start chatting.`;
  gate.showModal();
}

featuredGrid.addEventListener("click", (event) => {
  const button = event.target.closest("[data-id]");
  if (button) startChat(featured.find((p) => p.id === Number(button.dataset.id)));
});

document.getElementById("chat-gate-close").addEventListener("click", () => gate.close());
gate.addEventListener("click", (event) => {
  if (event.target === gate) gate.close(); // click outside the card
});

(async () => {
  try {
    featured = await api("/api/featured");
  } catch {
    return; // keep the section hidden if the server can't be reached
  }
  if (!featured.length) return;
  featuredGrid.innerHTML = featured.map(featuredCardHTML).join("");
  featuredSection.hidden = false;
  signedIn = await api("/api/me").then(() => true, () => false);
})();
