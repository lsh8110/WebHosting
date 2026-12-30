(() => {
  "use strict";

  const form = document.getElementById("hosting-request-form");
  if (!form) return;
  const settings = document.getElementById("ai-settings");
  const gravGuide = document.getElementById("grav-guide");
  const image = form.elements.image_file;

  image.addEventListener("change", () => {
    const file = image.files[0];
    image.setCustomValidity("");
    if (!file) return;
    const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
    if (!image.accept.split(",").includes(extension)) {
      image.setCustomValidity("JPG, JPEG, PNG, WebP 이미지만 첨부할 수 있습니다.");
    } else if (file.size === 0 || file.size > Number(image.dataset.maxBytes)) {
      image.setCustomValidity("비어 있지 않은 4MB 이하의 이미지를 첨부해 주세요.");
    }
    image.reportValidity();
  });

  function updateSiteType() {
    const grav = form.elements.site_type.value === "grav";
    settings.hidden = grav;
    settings.disabled = grav;
    gravGuide.hidden = !grav;
    for (const name of ["purpose", "headline", "description", "body", "primary_color", "secondary_color", "background_color"]) {
      form.elements[name].required = !grav;
    }
  }

  const validColor = /^#[0-9a-fA-F]{6}$/;
  for (const picker of form.querySelectorAll("[data-color-picker]")) {
    const hex = form.elements[picker.dataset.colorPicker + "_color"];
    if (validColor.test(hex.value)) picker.value = hex.value;
    if (!hex.value && form.elements.site_type.value === "grav") hex.value = picker.value.toUpperCase();
    picker.addEventListener("input", () => {
      hex.value = picker.value.toUpperCase();
    });
    hex.addEventListener("input", () => {
      if (validColor.test(hex.value)) picker.value = hex.value;
    });
    hex.addEventListener("blur", () => {
      if (validColor.test(hex.value)) hex.value = hex.value.toUpperCase();
    });
  }

  for (const radio of form.elements.site_type) {
    radio.addEventListener("change", updateSiteType);
  }
  updateSiteType();
})();
