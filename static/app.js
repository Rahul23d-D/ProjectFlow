const menuButton = document.getElementById("mobile-menu");
const sidebar = document.getElementById("sidebar");
if (menuButton && sidebar) {
  menuButton.addEventListener("click", () => sidebar.classList.toggle("sidebar-open"));
}
document.querySelectorAll(".flash").forEach((item) => {
  window.setTimeout(() => item.classList.add("flash-hide"), 4200);
});
