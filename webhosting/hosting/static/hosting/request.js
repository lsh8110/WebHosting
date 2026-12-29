(() => {
  "use strict";

  const form = document.getElementById("hosting-request-form");
  const preview = document.getElementById("live-preview");
  if (!form || !preview) return;

  const templates = JSON.parse(document.getElementById("design-data").textContent);
  const settings = document.getElementById("template-settings");
  const templatePreview = document.getElementById("template-preview");
  const gravGuide = document.getElementById("grav-guide");
  const byId = id => document.getElementById(id);

  function updateSiteType() {
    const grav = form.elements.site_type.value === "grav";
    settings.hidden = grav;
    settings.disabled = grav;
    templatePreview.hidden = grav;
    gravGuide.hidden = !grav;
    for (const field of settings.querySelectorAll("input, textarea, select")) {
      field.disabled = grav;
    }
    for (const field of ["headline", "description", "primary_color", "secondary_color", "background_color"]) {
      form.elements[field].required = !grav;
    }
  }

  const defaults = { primary: "#2563EB", secondary: "#F1F5F9", background: "#FFFFFF" };
  const validColor = /^#[0-9a-fA-F]{6}$/;
  const name = form.elements.service_name;
  const subdomain = form.elements.subdomain;
  const server = form.elements.web_server;
  const serverHelp = document.getElementById("web-server-help");
  const serverDescriptions = {
    nginx: "Nginx — 정적 웹사이트 호스팅에 적합한 기본 선택",
    apache: "Apache — 다양한 웹 서버 설정 및 호환성을 지원하는 선택"
  };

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

    form.querySelectorAll(".design-thumb").forEach(thumb => {
      thumb.style.setProperty("--thumb-" + kind, value);
    });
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

  function setTemplate() {
    const selected = form.querySelector('input[name="template_id"]:checked');
    const key = selected && Object.prototype.hasOwnProperty.call(templates, selected.value) ? selected.value : "basic";
    const [, title, description] = templates[key];
    preview.dataset.template = key;
    const phone = form.elements.phone.value.trim();
    byId("preview-phone").textContent = phone;
    byId("preview-contact").hidden = !phone;
    byId("preview-title").textContent = form.elements.headline.value.trim() || title;
    byId("preview-description").textContent = form.elements.description.value.trim() || description;
    for (let number = 1; number <= 3; number++) {
      const heading = byId("preview-card-" + number);
      const body = byId("preview-body-" + number);
      heading.textContent = form.elements["section_" + number + "_title"].value.trim();
      body.textContent = form.elements["section_" + number + "_body"].value.trim();
      heading.parentElement.hidden = !heading.textContent;
    }
  }

  function updateProject() {
    document.getElementById("preview-site-name").textContent = name.value.trim() || "나의 웹사이트";
    const requested = subdomain.value.trim().toLowerCase();
    const validSubdomain = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(requested);
    document.getElementById("preview-address").textContent = (validSubdomain ? requested : "myportfolio") + "." + preview.dataset.domain;
  }

  function updateServer() {
    serverHelp.textContent = serverDescriptions[server.value] || "사용할 웹 서버 종류를 선택해 주세요.";
  }

  form.querySelectorAll('input[name="template_id"]').forEach(radio => {
    radio.addEventListener("change", setTemplate);
  });
  if (!form.querySelector('input[name="template_id"]:checked') && form.elements.site_type.value === "grav") {
    form.querySelector('input[name="template_id"][value="basic"]').checked = true;
  }
  for (const radio of form.elements.site_type) {
    radio.addEventListener("change", updateSiteType);
  }
  for (const field of settings.querySelectorAll("input[type=text], input[type=tel], textarea")) {
    if (!field.name.endsWith("_color")) field.addEventListener("input", setTemplate);
  }
  updateSiteType();
  name.addEventListener("input", updateProject);
  subdomain.addEventListener("input", updateProject);
  server.addEventListener("change", updateServer);
  setTemplate();
  updateProject();
  updateServer();
})();
