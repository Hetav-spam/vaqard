import { BANDS, CHECKOUT, type Band } from "./content";

// The website's only script (served as /site/site.js): menus, the signed-in swap, the pricing toggle, the contact-sales
// form (VAQARD_FEATURES=contact_sales) and A/B tests (VAQARD_FEATURES=experiments).
// Kept as a string so the build writes it as a file; the pages carry no inline script.
export const SITE_JS = `(() => {
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  // Features mega menu and the phone menu: buttons with aria-controls toggle their panel.
  for (const b of $$("[aria-controls]")) {
    const panel = document.getElementById(b.getAttribute("aria-controls"));
    if (!panel) continue;
    b.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = b.getAttribute("aria-expanded") !== "true";
      b.setAttribute("aria-expanded", String(open));
      panel.hidden = !open;
    });
  }
  const closeAll = () => {
    for (const b of $$("[aria-controls][aria-expanded=true]")) {
      b.setAttribute("aria-expanded", "false");
      const p = document.getElementById(b.getAttribute("aria-controls"));
      if (p) p.hidden = true;
    }
  };
  document.addEventListener("click", (e) => { if (!e.target.closest(".kv-megamenu, .kv-sitemenu")) closeAll(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeAll(); });
  // Signed in on this device: hide "Sign in", keep "Dashboard".
  let token = null;
  try { token = sessionStorage.getItem("vaqard.token"); } catch (e) {}
  if (token) {
    fetch("/api/me", { headers: { Authorization: "Bearer " + token } }).then((r) => {
      if (r.ok) for (const el of $$("[data-signed-out]")) el.hidden = true;
    }).catch(() => {});
  }
  // Pricing: monthly / yearly, and the region (India in rupees; other countries in US dollars by price band, as Invaq).
  // The region is not the visitor's choice: the billing server names it from their connection, as checkout charges it.
  let period = "monthly";
  const paint = () => {
    for (const p of $$("[data-monthly]")) p.textContent = p.dataset[period];
    for (const el of $$("[data-yearly-only]")) el.hidden = period !== "yearly";
    for (const el of $$("[data-monthly-only]")) el.hidden = period !== "monthly";
  };
  const setRegion = (r) => {
    for (const el of $$("[data-bands]")) {
      const v = JSON.parse(el.dataset.bands)[r];
      if (v) { el.dataset.monthly = v[0]; el.dataset.yearly = v[1]; }
    }
    const names = ${JSON.stringify({ IN: "India (₹)", ...Object.fromEntries((Object.keys(BANDS) as Band[]).map((b) => [b, `${BANDS[b].label} ($)`])) })};
    for (const el of $$("[data-region-label]")) el.textContent = names[r] || names.A;
    paint();
  };
  const guessRegion = () => {
    const bands = ${JSON.stringify(Object.fromEntries((Object.keys(BANDS) as Band[]).map((b) => [b, BANDS[b].countries])))};
    let tz = "";
    try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (e) {}
    if (tz === "Asia/Kolkata" || tz === "Asia/Calcutta") return "IN";
    const cc = (navigator.languages || [navigator.language || ""]).map((l) => (l.split("-")[1] || "").toUpperCase()).find(Boolean) || "";
    if (cc === "IN") return "IN";
    for (const b in bands) if (bands[b].split(" ").includes(cc)) return b;
    return cc ? "A" : "IN";
  };
  if ($$("[data-bands]").length) {
    setRegion(guessRegion());
    fetch(${JSON.stringify(CHECKOUT.origin + "/prices/region")}).then((r) => r.ok ? r.json() : null)
      .then((d) => { if (d && /^(IN|[ABCD])$/.test(d.region)) setRegion(d.region); }).catch(() => {});
  }
  for (const b of $$("[data-billing]")) {
    b.addEventListener("click", () => {
      period = b.dataset.billing;
      for (const o of $$("[data-billing]")) o.setAttribute("aria-pressed", String(o === b));
      paint();
      // Buy now carries the chosen billing period to the checkout.
      for (const a of $$("[data-buy-live]")) {
        const u = new URL(a.href);
        u.searchParams.set("cycle", period);
        a.href = u.toString();
      }
    });
  }
  // Contact form: "Get started" on a plan card opens it with that plan chosen.
  const wanted = new URLSearchParams(location.search).get("plan");
  const planSelect = document.querySelector("[data-contact] select[name=plan]");
  if (wanted && planSelect && Array.from(planSelect.options).some((o) => o.value === wanted)) planSelect.value = wanted;
  const needsApi = $$("[data-exp]").length || document.querySelector("[data-contact]");
  if (!needsApi) return;
  fetch("/api/config").then((r) => (r.ok ? r.json() : null)).then((cfg) => {
    const f = (cfg && cfg.features) || {};
    if (f.contact_sales) contactForm();
    if (f.experiments) experiments();
  }).catch(() => {});

  function contactForm() {
    const form = document.querySelector("[data-contact]");
    if (!form) return;
    const shown = Date.now();
    form.hidden = false;
    for (const el of $$("[data-contact-off]")) el.hidden = true;
    const status = form.querySelector("[data-contact-status]");
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const d = new FormData(form);
      const body = { name: d.get("name"), email: d.get("email"), company: d.get("company"),
        employees: Number(d.get("employees")), phone: d.get("phone") || "", plan: d.get("plan"),
        message: d.get("message") || "", website: d.get("website") || "", started_at: shown };
      const button = form.querySelector("button");
      button.disabled = true;
      status.textContent = "Sending...";
      fetch("/api/sales/contact", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
        .then((r) => r.ok ? null : r.json().then((j) => { throw new Error((j && typeof j.detail === "string" && j.detail) || "Please check the form."); }))
        .then(() => { form.reset(); status.textContent = "Thanks. Harkeswanen's team will reply by email within one working day."; })
        .catch((err) => { status.textContent = err.message || "Could not send. Please try again."; })
        .finally(() => { button.disabled = false; });
    });
  }

  // A/B tests: a random id per browser (no cookie), a stable variant per test, one view and one conversion counted.
  function experiments() {
    if (navigator.globalPrivacyControl || navigator.doNotTrack === "1") return;
    let visitor = null;
    try {
      visitor = localStorage.getItem("vaqard.visitor") || localStorage.getItem("kavach.visitor");
      if (!visitor) {
        visitor = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
        localStorage.setItem("vaqard.visitor", visitor);
      }
    } catch (e) { return; }
    const send = (experiment, variant, kind) => fetch("/api/x/event", { method: "POST", keepalive: true,
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ experiment, variant, visitor, kind }) }).catch(() => {});
    for (const el of $$("[data-exp]")) {
      const name = el.dataset.exp;
      const variants = ["a"].concat(["b", "c", "d"].filter((v) => el.dataset["exp" + v.toUpperCase()]));
      let h = 0;
      for (const ch of visitor + name) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
      const variant = variants[h % variants.length];
      if (variant !== "a") el.textContent = el.dataset["exp" + variant.toUpperCase()];
      el.dataset.expShown = variant;
      send(name, variant, "view");
      el.addEventListener("click", () => send(name, variant, "convert"));
    }
  }
})();
`;
