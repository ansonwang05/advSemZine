// Mobile navigation and dropdown behavior for the Duo header.
const mobileQuery = window.matchMedia("(max-width: 900px)");

const menuToggle = document.querySelector(".menu-toggle");
const nav = document.getElementById("primary-nav");

menuToggle.addEventListener("click", () => {
  const isOpen = nav.classList.toggle("open");
  menuToggle.setAttribute("aria-expanded", String(isOpen));
  menuToggle.setAttribute("aria-label", isOpen ? "Close menu" : "Open menu");
});

// On small screens, tapping a dropdown heading expands it like an accordion.
document.querySelectorAll(".has-dropdown > .nav-link").forEach((link) => {
  link.addEventListener("click", (event) => {
    if (!mobileQuery.matches) return;
    event.preventDefault();
    const item = link.parentElement;
    const isOpen = item.classList.toggle("open");
    link.setAttribute("aria-expanded", String(isOpen));
  });
});

// Reset menu state when resizing back up to desktop.
mobileQuery.addEventListener("change", (event) => {
  if (event.matches) return;
  nav.classList.remove("open");
  menuToggle.setAttribute("aria-expanded", "false");
  document.querySelectorAll(".has-dropdown.open").forEach((item) => {
    item.classList.remove("open");
    item.querySelector(".nav-link").setAttribute("aria-expanded", "false");
  });
});

// Keep the footer year current.
document.getElementById("year").textContent = new Date().getFullYear();
