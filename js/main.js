
// Enlarge chart images in a modal dialog.
const imgDialog = document.getElementById("imgDialog");
const imgDialogContent = document.getElementById("imgDialogContent");

function openImage(img) {
  if (!imgDialog || !imgDialogContent) return;
  imgDialogContent.src = img.src;
  imgDialogContent.alt = img.alt;
  imgDialog.showModal();
}

document.querySelectorAll(".img-button").forEach(function (button) {
  button.addEventListener("click", function () {
    const img = button.querySelector("img");
    if (img) openImage(img);
  });
});

if (imgDialog) {
  imgDialog.addEventListener("click", function () {
    this.close();
  });
}

// Dark and Light mode
function initTheme() {
  const root = document.documentElement;
  const toggle = document.querySelector(".theme-toggle");

  let theme = "dark";

  try {
    theme = localStorage.getItem("theme") === "light"
      ? "light" : "dark";
  } catch (error) {}

  function applyTheme(value) {
    root.setAttribute("data-theme", value);

    if (toggle) {
      toggle.textContent = value === "dark"
        ? "Light mode" : "Dark mode";
    }

    try {
      localStorage.setItem("theme", value);
    } catch (error) {}
  }

  applyTheme(theme);

  if (toggle) {
    toggle.addEventListener("click", function () {
      const current = root.getAttribute("data-theme");
      applyTheme(current === "dark" ? "light" : "dark");
    });
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initTheme);
} else {
  initTheme();
}


if (imgDialog) {
  imgDialog.addEventListener("click", function () {
    this.close();
  });
}
