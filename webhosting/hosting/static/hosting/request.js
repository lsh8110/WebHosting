(() => {
  "use strict";

  const form = document.getElementById("hosting-request-form");
  const preview = document.getElementById("live-preview");
  if (!form || !preview) return;

  const settings = document.getElementById("ai-settings");
  const aiPreview = document.getElementById("ai-preview");
  const gravGuide = document.getElementById("grav-guide");
  const byId = id => document.getElementById(id);

  function updateSiteType() {
    const grav = form.elements.site_type.value === "grav";
    settings.hidden = grav;
    settings.disabled = grav;
    aiPreview.hidden = grav;
    gravGuide.hidden = !grav;
    for (const field of settings.querySelectorAll("input, textarea, select")) {
      field.disabled = grav;
    }
    for (const field of ["purpose", "headline", "description", "body", "primary_color", "secondary_color", "background_color"]) {
      form.elements[field].required = !grav;
    }
  }

  const defaults = { primary: "#2563EB", secondary: "#F1F5F9", background: "#FFFFFF" };
  const validColor = /^#[0-9a-fA-F]{6}$/;
  const name = form.elements.service_name;
  const subdomain = form.elements.subdomain;
  function contrastingText(hex) {
    const rgb = hex.slice(1).match(/../g).map(value => parseInt(value, 16) / 255);
    const linear = rgb.map(value => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);
    const luminance = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
    return luminance > 0.179 ? "#171321" : "#ffffff";
  }

  function setColor(kind, value) {
    if (!validColor.test(value)) return;
    preview.style.setProperty("--site-" + kind, value);
    preview.style.setProperty("--on-" + kind, contrastingText(value));
  }

  Object.keys(defaults).forEach(kind => {
    const hex = form.elements[kind + "_color"];
    const picker = form.querySelector('[data-color-picker="' + kind + '"]');
    const initial = validColor.test(hex.value) ? hex.value : defaults[kind];
    if (!hex.value && form.elements.site_type.value === "grav") hex.value = initial;
    picker.value = initial;
    setColor(kind, initial);

    picker.addEventListener("input", () => {
      hex.value = picker.value.toUpperCase();
      setColor(kind, hex.value);
    });

    hex.addEventListener("input", () => {
      if (validColor.test(hex.value)) {
        picker.value = hex.value;
        setColor(kind, hex.value);
      }
    });

    hex.addEventListener("blur", () => {
      if (validColor.test(hex.value)) hex.value = hex.value.toUpperCase();
    });
  });

  function updateContent() {
    const phone = form.elements.phone.value.trim();
    byId("preview-phone").textContent = phone;
    byId("preview-contact").hidden = !phone;
    byId("preview-title").textContent = form.elements.headline.value.trim() || "메인 제목";
    byId("preview-description").textContent = form.elements.description.value.trim() || "소개글";
    const body = byId("preview-body");
    body.textContent = form.elements.body.value.trim();
    body.hidden = !body.textContent;
  }

  const imageInput = form.elements.image_file;
  const image = byId("preview-image");
  let imageUrl;
  function updateImage() {
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    image.removeAttribute("src");
    image.hidden = true;
    const file = imageInput.files[0];
    imageUrl = null;
    if (file && file.size <= 4 * 1024 * 1024 && imageInput.accept.split(",").includes(file.type)) {
      imageUrl = URL.createObjectURL(file);
      image.src = imageUrl;
      image.hidden = false;
    }
  }
  image.addEventListener("error", () => { image.hidden = true; });
  imageInput.addEventListener("change", updateImage);

  function updateProject() {
    document.getElementById("preview-site-name").textContent = name.value.trim() || "나의 웹사이트";
    const requested = subdomain.value.trim().toLowerCase();
    const validSubdomain = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(requested);
    document.getElementById("preview-address").textContent = (validSubdomain ? requested : "myportfolio") + "." + preview.dataset.domain;
  }

  for (const radio of form.elements.site_type) {
    radio.addEventListener("change", updateSiteType);
  }
  for (const name of ["headline", "description", "body", "phone"]) {
    form.elements[name].addEventListener("input", updateContent);
  }
  updateSiteType();
  name.addEventListener("input", updateProject);
  subdomain.addEventListener("input", updateProject);
  updateContent();
  updateImage();
  updateProject();
})();
