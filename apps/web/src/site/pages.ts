// Every page of the public website (design: W-Home, W-Security, SiteHero, SiteSections). Static HTML strings,
// pre-rendered at build time by plugin.ts. Copy lives in content.ts and ../articles.ts.
import { ARTICLES, runs } from "../articles";
import { BANDS, CHECKOUT, FAQ, FEATURES, PRICING, SITE, bandPrices, buyHref, featureBySlug, maxYearlyOff, minYearlyOff, rupees, yearlyOff, type Band, type Feature } from "./content";
import { icon } from "./icons";
import { esc, type SitePage } from "./layout";

// ---------------------------------------------------------------- building blocks

const md = (line: string) =>
  runs(line).map((r) => (r.kind === "bold" ? `<b>${esc(r.text)}</b>` : r.kind === "code" ? `<code>${esc(r.text)}</code>` : esc(r.text))).join("");

const head = (kicker: string, title: string, lead?: string) =>
  `<div class="kv-section-head"><span class="kv-kicker">${esc(kicker)}</span><h2>${esc(title)}</h2>${lead ? `<p>${esc(lead)}</p>` : ""}</div>`;

const section = (inner: string, variant: "" | "tint" | "navy" = "", id?: string) =>
  `<section class="kv-sitesec${variant ? ` kv-sitesec--${variant}` : ""}"${id ? ` id="${id}"` : ""}><div class="kv-wrap">${inner}</div></section>`;

const btn = (href: string, label: string, kind: "primary" | "secondary" | "on-brand" | "outline-brand", arrow = false) =>
  `<a class="kv-btn kv-btn--lg kv-btn--${kind}" href="${href}">${esc(label)}${arrow ? ` ${icon("arrow")}` : ""}</a>`;

const ctaBand = (second: [string, string] = ["/security", "Security details"]) =>
  section(`<div class="kv-ctaband"><div class="kv-ctaband-copy"><h2>Put your HR documents behind armour.</h2><p>Sign in to the dashboard, or read exactly how your files are protected.</p></div><div class="kv-hero-cta">${btn(SITE.dashboard, "Open dashboard", "on-brand", true)}${btn(second[0], second[1], "outline-brand")}</div></div>`);

/** Inner pages: one-column navy hero, optional facts row (design: SiteHero, inner version). */
const innerHero = (eyebrow: string, title: string, lead: string, facts?: [string, string][], cta = "") =>
  `<section class="kv-site-hero kv-site-hero--inner"><div class="kv-wrap"><div><span class="kv-eyebrow-gold">${esc(eyebrow)}</span><h1>${esc(title)}</h1><p class="kv-lead">${esc(lead)}</p>${cta ? `<div class="kv-hero-cta">${cta}</div>` : ""}${
    facts ? `<dl class="kv-hero-facts">${facts.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>` : ""
  }</div></div></section>`;

const featureCard = (f: Feature) =>
  `<a class="kv-feature" href="/features/${f.slug}"><span class="kv-tile">${icon(f.icon)}</span><h3>${esc(f.title)}</h3><p>${esc(f.blurb)}</p><span class="kv-more">Learn more ${icon("arrow")}</span></a>`;

const steps = (items: [string, string][]) =>
  `<ol class="kv-steps kv-steps--${items.length}">${items.map(([t, p]) => `<li class="kv-step"><h3>${esc(t)}</h3><p>${esc(p)}</p></li>`).join("")}</ol>`;

const faq = (items: [string, string][]) =>
  `<div class="kv-faq">${items.map(([q, a]) => `<details><summary>${esc(q)}</summary><p>${esc(a)}</p></details>`).join("")}</div>`;

const PIPELINE: [string, string, string][] = [
  ["1 · File", "AES-256-GCM", "A new 256-bit key per file. Encrypted in memory, so the plain file never touches the disk."],
  ["2 · Key", "ML-KEM-768 + X25519", "The file key is wrapped with a hybrid post-quantum key exchange."],
  ["3 · Master key", "Your Recovery Kit", "Made on your server and handed to you once. It never enters the database or the logs, and Harkeswanen keeps no copy."],
  ["4 · Log", "SHA3-256 + ML-DSA-65", "Hash-chained audit entries, with signed checkpoints to prove the log later."],
];
const pipeline = (rows = PIPELINE) =>
  `<div class="kv-pipeline">${rows.map(([s, b, p]) => `<div class="kv-pipe"><small>${esc(s)}</small><b>${esc(b)}</b><p>${esc(p)}</p></div>`).join("")}</div>`;

const ROLES: [string, string[]][] = [
  ["Employees", ["Open and download their own documents", "See exactly who opened their files, and when", "Upload to their own record when HR asks"]],
  ["HR", ["Upload and search files for their own department", "Correct a detected document type", "Add people below their own level"]],
  ["Top of your ladder", ["See every department and the full audit log", "Verify the chain and seal signed checkpoints", "Define roles, permissions and approval rules"]],
];
const roles = () =>
  `<div class="kv-roles">${ROLES.map(([t, items]) => `<div><h3>${t}</h3><ul>${items.map((i) => `<li>${icon("check")}<span>${esc(i)}</span></li>`).join("")}</ul></div>`).join("")}</div>`;

/** The hero's proof card: one file from the fictional sample vault, values as the product shows them. */
const proofCard = () => `<figure class="kv-proofcard" aria-label="A sample file as Vaqard stores it">
  <div class="kv-proofcard-head"><span class="kv-tile">${icon("lock")}</span><div><b>offer_EMP0142.scan.pdf</b><span>Offer letter · Riya Sharma · EMP0142</span></div><span class="kv-badge kv-badge--success">Encrypted</span></div>
  <dl>
    <dt>Contents</dt><dd>AES-256-GCM, own key</dd>
    <dt>Key wrap</dt><dd>ML-KEM-768 + X25519</dd>
    <dt>Stored hash</dt><dd>sha3-256 of the ciphertext</dd>
    <dt>Text</dt><dd>Read by OCR at upload</dd>
    <dt>Visible to</dt><dd>Riya, HR Operations, admins</dd>
  </dl>
  <div class="kv-proofcard-chain"><span>view     hr.ops   offer_EMP0142.scan.pdf</span><span>search   hr.ops   q="relocation bonus"</span><span>upload   hr.ops   offer_EMP0142.scan.pdf</span></div>
  <figcaption>Sample data: ${esc(SITE.sampleCompany)}</figcaption>
</figure>`;

/** A price that follows the billing toggle and the region picker: India in rupees, other bands in US dollars. */
type PriceKey = "monthly" | "yearly" | "extra" | "extraYearly";
const priced = (p: (typeof PRICING.plans)[number], m: PriceKey, y: PriceKey, tag = "span", attrs = "") => {
  const bands: Record<string, [string, string]> = { IN: [rupees(p[m]), rupees(p[y])] };
  for (const b of Object.keys(BANDS) as Band[]) {
    const bp = bandPrices(p, b, yearlyOff(p));
    bands[b] = [bp[m], bp[y]];
  }
  return `<${tag}${attrs} data-monthly="${rupees(p[m])}" data-yearly="${rupees(p[y])}" data-bands='${JSON.stringify(bands)}'>${rupees(p[m])}</${tag}>`;
};
// Not a choice, as Invaq: the billing server names the visitor's region from their connection (client.ts).
const regionNote = () => `<p class="kv-region">Prices for <span data-region-label>India (₹)</span></p>`;

const planCards = (compact: boolean) =>
  `<div class="kv-plans">${PRICING.plans
    .map(
      (p) => `<div class="kv-plan${p.featured ? " kv-plan--featured" : ""}">
  <div class="kv-plan-head"><h3>${p.name}</h3>${p.featured ? `<span class="kv-badge kv-badge--accent">Recommended</span>` : ""}</div>
  <p class="kv-plan-fit">${esc(p.fit)}</p>
  ${PRICING.published
    ? `<p class="kv-price">${priced(p, "monthly", "yearly", "b")}${priced(p, "monthly", "monthly", "s", ' class="kv-price-was" data-yearly-only hidden')}<span>/ month for ${p.min.toLocaleString("en-IN")} employees</span></p>
  <p class="kv-plan-off"><span class="kv-badge kv-badge--success">${yearlyOff(p)}% off yearly</span><span data-monthly-only>${priced(p, "yearly", "yearly")} if billed yearly</span><span data-yearly-only hidden>Billed yearly</span></p>
  <p>${esc(p.seats)}. Each employee above ${p.min.toLocaleString("en-IN")}: ${priced(p, "extra", "extraYearly")}/month. Server included.</p>
  ${compact ? "" : `<a class="kv-btn kv-btn--lg kv-btn--${p.featured ? "primary" : "secondary"} kv-plan-buy" href="${buyHref(p.id, "monthly")}" data-buy="${p.id}"${CHECKOUT.live ? ` data-buy-live` : ""}>${CHECKOUT.live ? "Buy now" : "Get started"}</a>`}`
    : `<p class="kv-price"><b>${esc(p.size)}</b><span>employees</span></p>
  <p class="kv-plan-bill">Base price + each extra employee, server included</p>`}
  ${compact ? "" : `<ul>${[`Own server (${p.server})`, "Own master key and backups", "All security features", "Monthly or yearly billing"].map((i) => `<li>${icon("check")}<span>${esc(i)}</span></li>`).join("")}</ul>`}
</div>`,
    )
    .join("")}</div>`;

// ---------------------------------------------------------------- pages

function home(): SitePage {
  const body = `
<section class="kv-site-hero"><div class="kv-wrap">
  <div>
    <span class="kv-eyebrow-gold">Encrypted HR document vault</span>
    <h1>HR documents, encrypted and searchable, with proof.</h1>
    <p class="kv-lead">Vaqard locks every offer letter, payslip and scan before it is saved, reads the text so HR can find it in seconds, and records every view in a log nobody can quietly edit.</p>
    <div class="kv-hero-cta">${btn(SITE.dashboard, "Open dashboard", "on-brand", true)}${btn("/security", "See how it's protected", "outline-brand")}</div>
    <ul class="kv-ticks"><li>${icon("check")}Encrypted before it touches the disk</li><li>${icon("check")}Scanned pages become searchable</li><li>${icon("check")}Every view in a hash-chained log</li></ul>
  </div>
  ${proofCard()}
</div></section>
${section(`<div class="kv-site-facts">
  <div><b>AES-256-GCM</b><p>Every file gets its own key and is encrypted in memory before anything is written to disk.</p></div>
  <div><b>ML-KEM-768 + X25519</b><p>File keys are wrapped with a NIST post-quantum algorithm, paired with X25519 the way modern TLS does it.</p></div>
  <div><b>SHA3-256 chain</b><p>Each audit entry carries the hash of the one before it, and ML-DSA-65 signed checkpoints prove the log later.</p></div>
</div>`)}
${section(`${head("Features", "Everything an HR vault needs, nothing it shouldn't.", "Built for HR teams who handle offer letters, payslips, appraisals and relieving letters every day.")}
<div class="kv-features">${FEATURES.slice(0, 6).map(featureCard).join("")}</div>
<p class="kv-section-foot"><a href="/features">All features, including two-person deletion and retention rules ${icon("arrow")}</a></p>`, "tint")}
${section(`${head("How it works", "From upload to proof in four steps.", "What happens to a file the moment HR drops it into Vaqard.")}
${steps([
  ["Upload", "HR adds a PDF, Word file, image or phone scan and picks the employee."],
  ["Encrypt", "A fresh AES-256 key encrypts it in memory; the key is wrapped with ML-KEM-768 + X25519."],
  ["Read and classify", "OCR reads the text, rules or the AI model suggest the type, and the text index is updated."],
  ["Search and prove", "The right people find it in seconds. Every view lands in the hash-chained audit log."],
])}`)}
${section(`${head("The dashboard", "Calm on the surface. Precise underneath.", "The dashboard shows each person only what their role can open, with the encryption facts in plain sight.")}
<figure class="kv-shot"><img src="/site/shot-documents.png" alt="The Vaqard Documents page for an admin: the navy vault card with cipher, key wrap and audit-chain facts above the document list" width="1280" height="800" loading="lazy"></figure>`, "tint")}
${section(`${head("Who sees what", "Your roles. No accidental access.", "Start with Employee, Clerk, HR and Head of department, then shape the ladder to your company. The server checks every request, search result and download.")}${roles()}`)}
${section(`${head("Security", "Proof, not promises.", "Vaqard uses standard, published cryptography from the open-source Python cryptography library, and shows you the facts instead of slogans.")}
${pipeline()}
<p class="kv-section-foot">${btn("/security", "Read the security details", "outline-brand")}</p>`, "navy")}
${section(`${head("Pricing", "One private server per company.", "Each company gets its own server, its own master key and its own backups. A base price per plan plus each extra employee, billed monthly or yearly.")}
${planCards(true)}
<p class="kv-section-foot"><a href="/pricing">Compare plans ${icon("arrow")}</a> · ${PRICING.published ? `Prices exclude GST. Yearly billing saves up to ${maxYearlyOff()}%.` : "Prices are published once the plans are final."}</p>`, "tint")}
${section(`${head("Platforms", "Open it where you work.", "Use it in the browser, or install it as an app on your computer or phone. One account, one vault.")}${platforms()}`)}
${section(`${head("FAQ", "Questions HR and IT ask first.", "Short, honest answers. The Guide inside the dashboard goes deeper.")}${faq(FAQ)}`, "tint", "faq")}
${ctaBand()}`;
  return {
    path: "/",
    title: "Vaqard · Encrypted HR document vault with proof",
    description: "Vaqard encrypts every HR document with its own key, makes scanned pages searchable, and records every view in a tamper-evident audit log.",
    body,
    head: `<script type="application/ld+json">${JSON.stringify({ "@context": "https://schema.org", "@type": "FAQPage", mainEntity: FAQ.map(([q, a]) => ({ "@type": "Question", name: q, acceptedAnswer: { "@type": "Answer", text: a } })) })}</script>`,
  };
}

function platforms(): string {
  const card = (ic: "globe" | "laptop" | "phone", title: string, text: string, steps: string[], action: string) =>
    `<div><span class="kv-tile">${icon(ic)}</span><h3>${title}</h3><p>${esc(text)}</p>${steps.length ? `<ol class="kv-install">${steps.map((x) => `<li>${esc(x)}</li>`).join("")}</ol>` : ""}${action}</div>`;
  const open = btn(SITE.dashboard, "Open dashboard", "primary", true);
  return `<div class="kv-deploy">
  ${card("globe", "Web", "Chrome, Edge, Safari or Firefox. Nothing to install.", [], open)}
  ${card("laptop", "Desktop app", "Windows, macOS and Linux. On Windows, screenshots and screen sharing show the window black.", ["Your HR admin shares the installer.", "Open the app and enter your company's address once."], "")}
  ${card("phone", "Android, iPhone and iPad", "On Android, screenshots and recordings of documents come out black. iPhone and iPad apps follow.", ["Android: from Google Play (coming soon).", "Sign in with the same account as on the web."], "")}
</div>
<p class="kv-section-foot">The apps are native apps with screenshot protection. Your company can choose to open documents only in the apps.</p>`;
}

const MATRIX: [string, string, string, string][] = [
  ["Open their own documents", "Yes", "Yes", "Yes"],
  ["Open documents of their department", "No", "Yes", "Yes"],
  ["Open documents of every department", "No", "No", "Yes"],
  ["Upload and correct document types", "No", "Yes", "Yes"],
  ["See who opened their own files", "Yes", "Yes", "Yes"],
  ["Read the full audit log, verify and seal", "No", "No", "Yes"],
  ["Delete a document", "No", "Request only", "Approve a request from someone else"],
];

function security(): SitePage {
  const body = `
${innerHero("Security", "How Vaqard protects every file.", "The algorithms, where the keys live, who can open what, and how you can check the audit log yourself. No \"military-grade\", just the facts.", [
  ["Contents", "AES-256-GCM"], ["Key wrap", "ML-KEM-768 + X25519"], ["Audit hash", "SHA3-256 chain"], ["Checkpoints", "ML-DSA-65"],
])}
${section(`${head("Encryption at rest", "The plain file never touches the disk.", "From the moment HR uploads a document to the moment someone opens it.")}
<div class="kv-pipeline kv-pipeline--light">${[
  ["1 · Upload", "In memory", "The upload is held in memory. OCR reads the text from that copy."],
  ["2 · Encrypt", "AES-256-GCM", "A fresh 256-bit key and nonce per file; GCM also detects any change."],
  ["3 · Wrap", "ML-KEM-768 + X25519", "The file key is sealed under the master key; only the sealed form is stored."],
  ["4 · Store", "Ciphertext + hash", "The encrypted bytes and their SHA3-256 hash are saved. Admins can inspect the stored file."],
].map(([s, b, p]) => `<div class="kv-pipe"><small>${s}</small><b>${b}</b><p>${p}</p></div>`).join("")}</div>`)}
${section(`${head("Access control", "Who can open what.", "The server checks the signed-in role on every request. Search results and counts never reveal files you can't open.")}
<div class="kv-tablewrap"><table class="kv-matrix"><thead><tr><th scope="col">What</th><th scope="col">Employee</th><th scope="col">HR</th><th scope="col">Top role</th></tr></thead><tbody>${MATRIX.map(
  ([w, ...cells]) => `<tr><th scope="row">${w}</th>${cells.map((c) => `<td class="${c === "Yes" ? "yes" : c === "No" ? "no" : ""}">${c}</td>`).join("")}</tr>`,
).join("")}</tbody></table></div>`, "tint")}
${section(`${head("Audit log", "Check the log yourself.", "Every upload, view, download, search, type change and deletion request is an entry. Each entry stores the SHA3-256 hash of the one before, so any edit breaks the chain. Admins can verify the whole chain in one click and seal a checkpoint signed with ML-DSA-65.")}
<div class="kv-chainsample" aria-label="Sample audit chain"><span class="kv-chainsample-head">Audit chain · Operations (sample)</span><code>#41  view    hr.ops  offer_EMP0142.scan.pdf   prev 3a9e…  hash 7c21…</code><code>#40  search  hr.ops  q="relocation bonus"     prev d04b…  hash 3a9e…</code><code>#39  upload  hr.ops  offer_EMP0142.scan.pdf   prev 91fe…  hash d04b…</code></div>`)}
${section(`${head("What we don't claim", "Plain limits, stated up front.", "Security pages that promise everything are hard to trust. Here is what Vaqard does not do.")}
<div class="kv-features">${[
  ["AES itself isn't \"post-quantum\"", "It doesn't need to be: AES-256 is already considered quantum-safe. The post-quantum parts are the key wrap and the checkpoint signatures."],
  ["The top role is trusted", "Whoever sits at the top of your ladder can open every department. That is why every view is logged, actions can need approval from above, and deletions need a second person."],
  ["A watermark deters, it doesn't prevent", "Every copy carries the person's name and time. It discourages leaks and traces them; it can't stop a photo of a screen."],
  ["We can't recover a lost key", "Your master key exists only on your server and in your Recovery Kit. If both are lost, the documents can't be decrypted, by us or anyone."],
].map(([t, p]) => `<div class="kv-feature"><h3>${t}</h3><p>${p}</p></div>`).join("")}</div>`, "tint")}
${ctaBand(["/#faq", "Read the FAQ"])}`;
  return { path: "/security", title: "Security", description: "How Vaqard encrypts every HR document (AES-256-GCM, ML-KEM-768 + X25519), who can open what, and how to verify the audit log yourself.", body };
}

function featuresIndex(): SitePage {
  const body = `
${innerHero("Features", "Everything an HR vault needs.", "Encrypted storage, search inside scans, automatic types, roles and a log nobody can quietly edit.", undefined, btn(SITE.dashboard, "Open dashboard", "on-brand", true))}
${section(`<div class="kv-features">${FEATURES.map(featureCard).join("")}</div>`, "tint")}
${ctaBand()}`;
  return { path: "/features", title: "Features", description: "Every Vaqard feature: encrypted storage, OCR search, automatic document types, your own roles, audit log, watermarks, two-person deletion, retention, your own key, insider alerts and the breach kit.", body };
}

function featurePage(f: Feature): SitePage {
  const related = f.related.map((s) => featureBySlug(s)).filter((x): x is Feature => !!x);
  const body = `
${innerHero("Feature", f.title, f.lead, undefined, btn(SITE.dashboard, "Open dashboard", "on-brand", true) + btn("/features", "All features", "outline-brand"))}
${section(`${head("How it works", `${f.title} in ${f.steps.length} steps.`)}${steps(f.steps)}`)}
${section(`${head("Details", "What else to know.")}<ul class="kv-detail-list">${f.details.map((d) => `<li>${icon("check")}<span>${esc(d)}</span></li>`).join("")}</ul>`, "tint")}
${section(`${head("Related", "Works together with.")}<div class="kv-features">${related.map(featureCard).join("")}</div>`)}
${ctaBand()}`;
  return { path: `/features/${f.slug}`, title: f.title, description: `${f.blurb}`, body };
}

function pricing(): SitePage {
  const all = (v: string) => PRICING.plans.map(() => v);
  const rows: string[][] = [
    ["Employees", ...PRICING.plans.map((p) => p.seats)],
    ["Base price covers", ...PRICING.plans.map((p) => `${p.min.toLocaleString("en-IN")} employees`)],
    ["Each extra employee", ...PRICING.plans.map((p) => (PRICING.published ? `${rupees(p.extra)}/month` : "Per month"))],
    ["Server", ...all("Included")],
    ["Own server", ...PRICING.plans.map((p) => p.server)],
    ["Own master key and backups", ...all("Yes")],
    ["Encryption, OCR search, roles, audit log", ...all("Yes")],
    ["Your own roles, permissions and approvals", ...all("Yes")],
    ["Watermark on every copy, two-person deletion, retention", ...all("Yes")],
  ];
  const body = `
${innerHero("Pricing", "One private server per company.", "Each company gets its own server, its own master key and its own backups. One base price per plan plus each extra employee, excluding taxes.", undefined,
  `<a class="kv-btn kv-btn--lg kv-btn--on-brand" href="/contact" data-exp="pricing_cta" data-exp-b="Get a quote for your team">Talk to sales</a>`)}
${section(`${PRICING.published ? `<div class="kv-billing" role="group" aria-label="Billing period"><button type="button" class="kv-billing-opt" aria-pressed="true" data-billing="monthly">Monthly</button><button type="button" class="kv-billing-opt" aria-pressed="false" data-billing="yearly">Yearly <span class="kv-billing-off">Up to ${maxYearlyOff()}% off</span></button></div>${regionNote()}` : ""}
${planCards(false)}
<p class="kv-section-foot">${PRICING.published ? "Prices exclude taxes (GST in India). Yearly prices are per month, billed yearly. Outside India prices are in US dollars by region. Each plan's base price covers its first employees and the server; you pay only for employees above that. Private Cloud, in your own cloud or data centre, is quoted." : "Prices are published once the plans are final."}</p>`, "tint")}
${section(`${head("Compare", "What each plan includes.")}<div class="kv-tablewrap"><table class="kv-matrix"><thead><tr><th scope="col">Plan</th>${PRICING.plans.map((p) => `<th scope="col">${p.name}</th>`).join("")}</tr></thead><tbody>${rows.map(([w, ...c]) => `<tr><th scope="row">${w}</th>${c.map((x) => `<td>${x}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`)}
${section(`${head("FAQ", "Pricing questions.")}${faq([
  ["How is the price worked out?", "Every plan works the same way: a base price that covers the plan's first employees and your own private server, plus a fixed price for each employee above that. The ranges never overlap, and moving up a plan never costs less than staying."],
  ["We have fewer than 50 employees.", "Starter is made for you: the base price covers 10 employees, and each one after that adds a little until 49."],
  ["Larger than Enterprise Plus, or regulated?", "Private Cloud runs Vaqard in your own cloud account or data centre under a yearly licence. Contact sales for a quote."],
  ...(CHECKOUT.live ? [["How do we pay?", "Press Buy now and pay online with UPI, cards or net banking through Razorpay. Your private server is created after the payment, renewals can run on UPI AutoPay, and GST invoices are emailed."] as [string, string]] : []),
  ["Is there a free plan?", "No. Each install runs on its own paid server, so there is no shared free tier."],
  ["Can we pay yearly?", `Yes. Yearly billing takes ${minYearlyOff()} to ${maxYearlyOff()}% off the base price, more on bigger plans: ${PRICING.plans.map((p) => `${p.name} ${yearlyOff(p)}%`).join(", ")}.`],
])}`, "tint")}
${ctaBand()}`;
  const description = PRICING.published
    ? `Vaqard plans from ${rupees(Math.min(...PRICING.plans.map((p) => p.yearly)))} a month, one private server per company.`
    : "Vaqard plans: one private server per company, a base price plus each extra employee.";
  return { path: "/pricing", title: "Pricing", description, body };
}

/** Contact sales. The form shows only when the install has VAQARD_FEATURES=contact_sales (site.js checks). */
function contact(): SitePage {
  const field = (name: string, label: string, attrs: string) =>
    `<label class="kv-field"><span>${label}</span><input name="${name}" ${attrs}></label>`;
  const plans: [string, string][] = [["not_sure", "Not sure yet"], ...PRICING.plans.filter((p) => p.id !== "enterprise_plus").map((p) => [p.id, `${p.name} (${p.size} employees)`] as [string, string]), ["scale", "Enterprise Plus or Private Cloud"]];
  const body = `
${innerHero("Contact sales", "Talk to Harkeswanen.", "Tell us about your company. We reply by email within one working day with a quote for your own Vaqard server.")}
${section(`<div class="kv-contact">
<form class="kv-form" data-contact hidden>
  ${field("name", "Your name", 'required minlength="2" maxlength="80" autocomplete="name"')}
  ${field("email", "Work email", 'type="email" required maxlength="254" autocomplete="email"')}
  ${field("company", "Company", 'required minlength="2" maxlength="120" autocomplete="organization"')}
  ${field("employees", "Number of employees", 'type="number" required min="1" max="5000000" inputmode="numeric"')}
  ${field("phone", "Phone (optional)", 'type="tel" maxlength="20" autocomplete="tel"')}
  <label class="kv-field"><span>Plan</span><select name="plan">${plans.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join("")}</select></label>
  <label class="kv-field kv-field--wide"><span>Anything we should know? (optional)</span><textarea name="message" rows="4" maxlength="2000"></textarea></label>
  <label class="kv-hp" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label>
  <div class="kv-field--wide"><button class="kv-btn kv-btn--lg kv-btn--primary" type="submit">Send</button> <span class="kv-form-status" role="status" data-contact-status></span></div>
  <p class="kv-field--wide kv-form-note">We use these details only to reply to you. See the <a href="/privacy">privacy policy</a>.</p>
</form>
<p data-contact-off>To talk about a Vaqard server for your company, contact Harkeswanen through your Vaqard account manager.</p>
</div>`, "tint")}`;
  return { path: "/contact", title: "Contact sales", description: "Ask Harkeswanen for a Vaqard quote: one private, encrypted HR document server for your company.", body };
}

function download(): SitePage {
  const body = `
${innerHero("Download", "Open Vaqard where you work.", "Use Vaqard in any modern browser, or in the native apps for Windows, macOS, Linux, Android, iPhone and iPad.")}
${section(platforms(), "tint")}
${ctaBand()}`;
  return { path: "/download", title: "Download", description: "Use Vaqard in your browser, or in the native apps for desktop, Android, iPhone and iPad.", body };
}

function help(): SitePage {
  const body = `
${innerHero("Help", "How Vaqard works.", "The same articles as the Guide inside the dashboard. Press ? in the dashboard to open it.")}
${section(`<div class="kv-help">${ARTICLES.map(
  (a) => `<article id="${a.id}" class="kv-help-article"><h2>${esc(a.title)}</h2><p>${md(a.intro)}</p>${a.points ? `<ul>${a.points.map((p) => `<li>${md(p)}</li>`).join("")}</ul>` : ""}${a.outro ? `<p>${md(a.outro)}</p>` : ""}</article>`,
).join("")}</div>`, "tint")}
${section(`${head("FAQ", "Questions HR and IT ask first.")}${faq(FAQ)}`)}
${ctaBand()}`;
  return { path: "/help", title: "Help", description: "How Vaqard protects files, who can see what, searching scanned documents and proving the audit log.", body };
}

function legal(path: string, title: string, description: string, sections: [string, string[]][]): SitePage {
  const body = `
${innerHero("Legal", title, description)}
${section(`<div class="kv-prose">${sections.map(([h, ps]) => `<h2>${esc(h)}</h2>${ps.map((p) => `<p>${esc(p)}</p>`).join("")}`).join("")}</div>`)}`;
  return { path, title, description, body };
}

const privacy = () =>
  legal("/privacy", "Privacy policy", "What Vaqard stores, where it is kept, and who can see it.", [
    ["Who controls the data", ["Each company runs its own Vaqard install on its own server. The company is responsible for the documents and accounts in it; Harkeswanen, which makes Vaqard, processes them only to provide the service."]],
    ["What is stored", [
      "Documents uploaded by HR, encrypted with a per-file key, and the text read from them for search.",
      "Accounts: name, username, role, department, employee ID and a password hash (never the password).",
      "The audit log: who signed in, viewed, downloaded, searched or changed what, and when.",
    ]],
    ["Where it is kept", ["On the company's own server, with its own master key and backups. Data is not shared between companies."]],
    ["AI models", ["If the company turns on an AI model for document types, the text of a document whose type the rules could not detect is sent to that model's provider. With no model configured, nothing leaves the server."]],
    ["Your rights", ["Employees can see who opened their files from the dashboard. For access, correction or deletion requests, contact your company's HR administrator."]],
  ]);

const terms = () =>
  legal("/terms", "Terms of service", "The basics of using Vaqard.", [
    ["The service", ["Vaqard is a product of Harkeswanen: an encrypted document vault installed per company. Plans and prices are on the pricing page; the company's order form is the agreement that applies."]],
    ["Accounts", ["Each person uses their own account. Admins are responsible for adding and removing people and for choosing who has which role."]],
    ["Acceptable use", ["Use Vaqard for your company's HR and employee documents. Do not try to access files your role does not allow; every attempt is logged."]],
    ["Availability and backups", ["Each install has its own server and its own backups."]],
  ]);

// Rules from docs/PRICING.md and the control plane's cancel flow; payment gateways check for this page.
const refunds = () =>
  legal("/refunds", "Refund and cancellation policy", "How cancelling a Vaqard plan and getting a refund work.", [
    ["First purchase", ["The first payment for a new Vaqard server can be refunded in full within 14 days of payment. Ask by replying to your invoice email. This applies once per company, to the first purchase only."]],
    ["How refunds are paid", ["Refunds go back to the card, UPI account or bank account used to pay, through Razorpay. Banks usually credit them within 5 to 7 working days. If you paid with a card issued outside India, your bank converts the refund, so the amount can differ slightly because of exchange rates."]],
    ["Cancelling", ["The company owner can cancel at any time from the billing page. The plan keeps running until the end of the period already paid, and UPI AutoPay or card mandates are stopped at once, so nothing more is charged. Apart from the first-purchase refund, payments for a period already started are not refunded."]],
    ["Changing plans and seats", ["Upgrades and added employees are charged pro rata for the rest of the period. Downgrades and removed employees take effect at the next renewal, and never below the plan's minimum."]],
    ["After a plan ends", ["The vault becomes read-only 7 days after an unpaid end date, the server stops on day 30 and is deleted on day 90, with a signed deletion certificate. You can export your documents until then."]],
    ["Failed or duplicate payments", ["If money left your account but the payment failed, or you were charged twice, it is refunded automatically by Razorpay or your bank. If it has not arrived within 7 working days, contact Harkeswanen with the payment ID."]],
  ]);

const about = () =>
  legal("/about", "About Vaqard", "Who makes Vaqard and what it is for.", [
    ["What Vaqard is", ["Vaqard is an encrypted HR document vault. It keeps offer letters, payslips, appraisals and scans encrypted, makes scanned pages searchable, shows each person only what their role allows, and records every view in a tamper-evident audit log."]],
    ["Who makes it", ["Vaqard is built, sold and supported by Harkeswanen."]],
    ["How it is sold", ["Each company gets its own private server, its own master key and its own backups. Each plan has a base price that covers its first employees and the server, plus a fixed price per extra employee, billed monthly or yearly; see the pricing page."]],
  ]);

const disclosure = () =>
  legal("/security-disclosure", "Security disclosure", "How to report a security issue in Vaqard.", [
    ["Reporting", ["If you find a vulnerability, report it privately to Harkeswanen through your Vaqard contact, with steps to reproduce. Please do not access other people's data or disrupt the service while testing."]],
    ["What happens next", ["We confirm receipt, investigate, fix confirmed issues and tell you when the fix is released."]],
    ["Scope", ["Vaqard installs, the dashboard and this website. Social engineering and denial-of-service tests are out of scope."]],
  ]);

export function sitePages(): SitePage[] {
  return [home(), security(), featuresIndex(), ...FEATURES.map(featurePage), pricing(), contact(), download(), help(), about(), privacy(), terms(), refunds(), disclosure()];
}

export function notFoundPage(): SitePage {
  return {
    path: "/404",
    title: "Page not found",
    description: "This page does not exist.",
    noindex: true,
    body: `${innerHero("404", "This page does not exist.", "The link may be old or mistyped.", undefined, btn("/", "Go to the home page", "on-brand") + btn(SITE.dashboard, "Open dashboard", "outline-brand", true))}`,
  };
}

export function sitemapXml(pages: SitePage[]): string {
  const urls = pages.filter((p) => !p.noindex).map((p) => `  <url><loc>${SITE.origin}${p.path}</loc></url>`).join("\n");
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`;
}

export const robotsTxt = () => `User-agent: *\nAllow: /\nDisallow: /app\nDisallow: /api/\nSitemap: ${SITE.origin}/sitemap.xml\n`;

/** URL path → file under dist/site/. */
export const fileFor = (path: string) => (path === "/" ? "index.html" : `${path.slice(1)}.html`);
