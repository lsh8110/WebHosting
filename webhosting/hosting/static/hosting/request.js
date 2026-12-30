(() => {
  "use strict";

  const form = document.getElementById("hosting-request-form");
  if (!form) return;
  const settings = document.getElementById("ai-settings");
  const gravSettings = document.getElementById("grav-settings");
  const gravId = form.elements.grav_admin_id;
  const gravGuide = document.getElementById("grav-guide");
  const image = form.elements.image_file;

  function showWarning(field) {
    const warning = document.getElementById(field.id + "-warning");
    const validity = field.validity;
    let message = field.validationMessage;
    if (validity.valueMissing) {
      message = "필수 입력 항목입니다.";
    } else if (validity.tooShort) {
      message = field.minLength + "자 이상 입력해 주세요.";
    } else if (validity.patternMismatch) {
      message = field.title;
    }
    warning.textContent = message;
    warning.hidden = !message;
    field.setAttribute("aria-invalid", String(Boolean(message)));
  }

  for (const field of form.querySelectorAll(".form-control")) {
    const container = field.closest(".field");
    const warning = document.createElement("p");
    warning.id = field.id + "-warning";
    warning.className = "field-warning";
    warning.setAttribute("aria-live", "polite");
    warning.hidden = true;
    container.insertBefore(warning, container.querySelector("small"));
    const descriptions = field.getAttribute("aria-describedby") || "";
    field.setAttribute("aria-describedby", (descriptions + " " + warning.id).trim());
    field.addEventListener("invalid", () => showWarning(field));
    field.addEventListener("blur", () => {
      if (!field.matches(":disabled")) showWarning(field);
    });
    field.addEventListener("input", () => {
      const serverError = container.querySelector(".errorlist");
      if (serverError) serverError.hidden = true;
      if (field !== image) {
        const blank = field.required && field.value && !field.value.trim();
        field.setCustomValidity(blank ? "공백만 입력할 수 없습니다." : "");
        showWarning(field);
      }
    });
  }

  image.addEventListener("change", () => {
    const file = image.files[0];
    image.setCustomValidity("");
    if (file) {
      const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
      if (!image.accept.split(",").includes(extension)) {
        image.setCustomValidity("JPG, JPEG, PNG, WebP 이미지만 첨부할 수 있습니다.");
      } else if (file.size === 0 || file.size > Number(image.dataset.maxBytes)) {
        image.setCustomValidity("비어 있지 않은 4MB 이하의 이미지를 첨부해 주세요.");
      }
    }
    showWarning(image);
  });

  function updateSiteType() {
    const grav = form.elements.site_type.value === "grav";
    settings.hidden = grav;
    settings.disabled = grav;
    gravGuide.hidden = !grav;
    gravSettings.hidden = !grav;
    gravId.disabled = !grav;
    gravId.required = grav;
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
      hex.dispatchEvent(new Event("input"));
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
