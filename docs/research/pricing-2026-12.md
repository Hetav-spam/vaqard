# Kavach pricing research (4 Dec 2026)

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

> **Update, 4 Dec (owner decision): one install per company, at least 50% profit after that company's own server.**
> Section 0 below replaces the shared-hosting assumption for this model. Sections 1 to 6 stay as the source of the
> per-employee cost lines.

## 0. Per-install pricing (current)

Each customer gets its own VPS in India (Hostinger, renewal prices), its own master key and its own backups.
Model: [`costing/per_install.py`](costing/per_install.py) (run it to reproduce). Worst case everywhere: renewal price,
full storage and AI quotas on Gemini 3.8 Flash at the 2027 price, overheads as at 10 customers, BillDesk worst card
mix (4.18%), 2% bad debt, 10% contingency, plus ₹300/month per install for backups, uptime alerts and updates (*assumption*).

| Tier | Per employee (monthly / annual) | **Platform fee per install** | Server | Minimum seats | Worst-case margin |
|---|---|---|---|---|---|
| **Starter** | ₹39 / ₹35 | **₹2,699/month** | KVM 1 (1 vCPU, 4 GB), ₹999 | 50 (up to 200) | 50.1% at 50 seats annual; 60.6% at 200 monthly |
| **Business** | ₹79 / ₹67 | **₹2,699/month** | KVM 2 (2 vCPU, 8 GB), ₹1,199 | 75 | 51.5% at 75 seats annual; 65.4% at 1,000 monthly |
| **Enterprise** | ₹129 / ₹110 | **included** | KVM 4 (4 vCPU, 16 GB), ₹2,399 | 300 | 52.5% at 300 seats annual; 64.0% at 1,000 monthly |

Smallest bills (annual, ex-GST): Starter 50 seats ₹4,449/month, Business 75 seats ₹7,724/month, Enterprise 300 seats
₹33,000/month. The platform fee is what makes the server pay for itself at small seat counts; without it Starter at 50
seats would fall below 50%. Hostinger's intro prices (24-month term) and Gemini Flash-Lite are upside, not in the margins.
The old "Dedicated" tier is now the default for everyone and is dropped.

Without a platform fee, Starter would need about 290 seats to reach 50% after its own server, so a fee (or a much
higher per-seat price) is unavoidable for small companies under one-server-per-company. Open for the owner: is
₹2,699/month acceptable for a 50-person company, and confirm customer data stays in India (Hostinger Mumbai).


Product: Vaqard (formerly Kavach), encrypted HR document vault with OCR search, at **vaqard.vaquah.in** (web, Android, iOS, desktop).
Buyer: HR teams at Indian companies first (BPOs with 50 to 1,000 employees), US later.
Method: the same one the owner approved for Invaq (sai-ac-services-micro-app `docs/research/pricing-round-2-2026-11.md`):
costs at **full quota use**, **at least 40% profit margin per tier** after all current and future costs, store and payment
fees, GST handled explicitly, purchasing-power pricing between countries, top-up packs, **no free plan**.

> Status: **proposal, not approved.** Every price below was checked on 4 Dec 2026 unless a source says otherwise.
> Figures marked *assumption* are not from a vendor page. FX ₹88 = $1 (same as Invaq).

## 1. The answer in short

| Tier | ₹ per employee per month (ex-GST) | Annual (per month, billed yearly) | Minimum | Worst-case margin* |
|---|---|---|---|---|
| **Starter** | ₹39 | ₹35 (10% off) | 50 seats (₹1,950/mo); up to 200 employees | 51% to 74% |
| **Business** | ₹79 | ₹67 (15% off) | 75 seats (₹5,925/mo) | 48% to 66% |
| **Enterprise** | ₹129 | ₹110 (15% off) | 300 seats (₹38,700/mo) | 55% to 66% |
| **Dedicated** (custom) | ₹179 + ₹9,499 per dedicated server/mo | ₹152 + server | 500 seats | about 58% to 63% |

\*Lowest to highest across 10, 100 and 1,000 customer companies, at the minimum seat count, monthly and annual billing,
every quota fully used, all AI on the most expensive model we would use, worst BillDesk card mix. Details in section 5.

- **Sell on the web (BillDesk), not in the app.** Kavach is bought by companies for their employees. Google Play allows
  "consumption-only" apps and Apple's guideline 3.1.3(c) covers apps "sold directly by you to organizations ... for their
  employees". So the apps show no prices and no buy buttons, and **no store fee applies**. Selling in-app instead (Play 15%)
  pulls Starter and Business below 40% at small scale.
- **Stay on Hostinger** until roughly 30+ customer companies. Google Cloud VMs cost about 4 to 5 times more for the same
  specs and pull Starter annual to 35% at 10 companies.
- **AI is a small cost.** Classification is about ₹0.18 per document even on Gemini 3.8 Flash at the January 2027 price.
  The future AI Q&A feature is the biggest variable cost line, so it has a quota and is not in Starter.

## 2. What we are pricing

| Fact | Value | Source |
|---|---|---|
| Encryption | AES-256-GCM per file, key wrapped with hybrid ML-KEM-768 + X25519; ML-DSA-65 signed audit checkpoints | README.md, ARCHITECTURE.md |
| OCR | Local Tesseract, in memory (CPU on our server, no per-page API cost) | ARCHITECTURE.md |
| AI | Gemini only when keyword rules fail: about 2,000 chars in, ~30 tokens out. Optional future AI summaries / Q&A | brief |
| Storage | Ciphertext files; assume 400 KB per document, ~10 documents per employee at start, growing | brief (*assumption*) |
| Today's deployment | One container (API + web), SQLite + FTS5, one master key per deployment | ARCHITECTURE.md |

**Architecture assumption behind the costs (flag):** the hosted product runs **one container per customer company** on shared
VPSs, each with its own database and master key, and the encrypted files go to object storage (Cloudflare R2) with an
off-site backup copy. That needs code work (a storage backend for `vault/`, tenant provisioning), but it keeps today's
single-tenant code and gives a strong sales line: every company has its own key.

## 3. Unit costs (inputs)

### 3.1 AI (Gemini, paid tier)

Owner decision: Gemini instead of Ollama for the hosted product, in the **same Google project / billing account as Invaq**
(not a separate project). Use a separate API key and labels per app so Kavach's spend can be seen on its own.

| Model | Price per 1M tokens (in / out) | One classification (900 in, 100 out) | One Q&A or summary (8,000 in, 600 out) |
|---|---|---|---|
| Gemini 3.8 Flash, to 31 Dec 2026 | $0.75 / $3.75 | ₹0.09 | ₹0.73 |
| **Gemini 3.8 Flash, from 1 Jan 2027** (worst case used) | **$1.50 / $7.50** | **₹0.185** | **₹1.45** |
| Gemini 3.5 Flash-Lite (planned default) | $0.30 / $2.50 | ₹0.046 | ₹0.34 |
| Gemini 3.1 Flash-Lite | $0.25 / $1.50 | ₹0.033 | ₹0.26 |

Source: https://aistudio.google.com/docs/pricing (checked 4 Dec 2026; shows the 3.8 Flash price doubling on 1 Jan 2027).
Token counts: 2,000 chars ≈ 500 to 600 tokens plus a ~300-token prompt; output 30 tokens, 100 allowed for safety (*assumption*).

- Plan: classify on 3.5 Flash-Lite, escalate to 3.8 Flash only on low confidence. **Margins assume everything on 3.8 Flash
  at the 2027 price**, so the cheaper route is upside (same rule as Invaq).
- **Never use the free tier:** Google says free-tier content is used to improve its products (https://ai.google.dev/gemini-api/docs/pricing).
- Privacy: OCR text of HR documents (IDs, salaries) leaves our server when AI runs. Send only the first ~2,000 chars, and give
  Enterprise an "AI off" switch (`KAVACH_AI_PROVIDER=none` already exists).

### 3.2 Hosting

| Item | Price | Source |
|---|---|---|
| Hostinger KVM 1 (1 vCPU, 4 GB, 50 GB NVMe) | ₹599/mo intro, **₹999 renewal** | hostinger.com/in/pricing/vps-hosting |
| Hostinger KVM 2 (2 vCPU, 8 GB, 100 GB) | ₹779 intro, **₹1,199 renewal** | same |
| Hostinger KVM 4 (4 vCPU, 16 GB, 200 GB) | ₹1,099 intro, **₹2,399 renewal** | same |
| Hostinger KVM 8 (8 vCPU, 32 GB, 400 GB) | ₹2,199 intro, **₹4,399 renewal** | same |
| Hostinger terms | 24-month upfront term for the intro price; "Prices are listed without GST"; free weekly backups | same; also [Zoutons, 30 Nov 2026](https://zoutons.com/news/hostinger-vps-price-india-2026) |
| Google Cloud e2-standard-2, Mumbai (≈ KVM 2 specs) | $58.75/mo on demand, $37.01 with 1-year commitment | [gcloud-compute.com](https://gcloud-compute.com/e2-standard-2.html) |
| Cloudflare R2 (encrypted files + backups) | $0.015/GB-month, 10 GB free, free egress, Class A $4.50/M, Class B $0.36/M | [developers.cloudflare.com/r2/pricing](https://developers.cloudflare.com/r2/pricing) |

The model uses **renewal** prices (intro prices end after the first term). Storage at full quota is costed at
**$0.035/GB-month all-in** (R2 primary + a second backup copy + operations), i.e. ₹3.08 per GB-month (*assumption built
on the R2 price*). OCR CPU: ~3 CPU-seconds per scanned page with Tesseract (*assumption, measure on real scans*); even
1,000 companies at full OCR quota use under 5% of the server fleet below, so OCR is inside the server line.

**Server fleet by scale** (*assumption*, ~232 employees per company on the mix in 5.1):

| Scale | Hostinger fleet | ₹/month (renewal, ex-GST) | Google Cloud equivalent (on demand) |
|---|---|---|---|
| 10 companies (~2,300 employees) | 1 x KVM 4 + 1 x KVM 1 (staging, backup runner) | ₹3,398 | ≈ $176 = ₹15,500 |
| 100 companies (~23,000) | 3 x KVM 8 + 1 x KVM 2 | ₹14,396 | ≈ $764 = ₹67,200 |
| 1,000 companies (~232,000) | 20 x KVM 8 + 2 x KVM 4 | ₹92,778 | ≈ $4,935 = ₹4.34 L |

Google Cloud sizes assume E2 prices scale linearly with vCPU (e2-standard-8 ≈ 4 x e2-standard-2; *assumption*).
Files stay on R2 in both cases.

### 3.3 Payments and app stores

| Channel | Fee | Source |
|---|---|---|
| **BillDesk** | No public rate card; "contact sales", negotiated per merchant. Indicative: UPI and RuPay debit 0% MDR; other debit 0.40 to 0.90%; credit cards ~1.4 to 2.0%; Amex/Diners ~2.95 to 3.0%; net banking ₹7 to ₹20 flat or 0.9 to 2.0%; 18% GST on the fee (input tax credit if registered) | [Terra Insight, updated 14 Oct 2026](https://www.terra-insight.com/insights/billdesk-mdr-reconciliation-india/); [Qikink, 10 Nov 2026](https://qikink.com/blog/best-payment-gateways-india/); [Taxscan, 9 Jun 2026](https://www.taxscan.in/news-updates/best-cheapest-payment-gateways-for-small-businesses-in-india-2026-5-high-roi-options-compared-1447178) |
| Model uses | **3% MDR on the GST-inclusive amount + 18% GST on the fee = 4.18% of the ex-GST price** (worst card mix, GST not reclaimed) + ₹5,000/yr AMC/setup budget (*assumption*) | |
| Google Play, India | Legacy rates: **15%** on auto-renewing subscriptions; 15% on first $1M then 30% for other items; User Choice Billing = fee minus 4% | [Play Help 112622](https://support.google.com/googleplay/android-developer/answer/112622?hl=en) |
| Google Play, US/UK/EEA (new installs since 30 Jun 2026) | 10% service fee + 5% billing fee on subscriptions | same |
| Google Play B2B rule | Play billing is required for in-app sales of digital services, including "business productivity software". But apps may be **consumption-only**: users log in to content paid for elsewhere, and the app sells nothing | [Play Help 10281818](https://support.google.com/googleplay/android-developer/answer/10281818?hl=en) |
| Apple | 3.1.3(c) Enterprise Services: "If your app is only sold directly by you to organizations or groups for their employees ... you may allow enterprise users to access previously-purchased content or subscriptions. Consumer, single user, or family sales must use in-app purchase." US storefront may also link out | [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) |
| Apple Developer Program | $99/year (≈ ₹726/mo) when iOS launches | [developer.apple.com](https://developer.apple.com/programs/whats-included/) |
| Google Play developer account | Already paid (Invaq's account; Kavach is a separate app) | owner |

**Rule for the apps:** no prices, no "upgrade" buttons, no links to checkout inside Android or iOS (outside the US storefront).
Accounts are created by the company admin (invite only). Billing lives on vaqard.vaquah.in. Then store fees are 0%.
Apple may still question the iOS app at review; App Review notes must explain the B2B contract and give a demo account.

### 3.4 Other fixed costs (per month, ex-GST)

| Item | 10 companies | 100 | 1,000 | Source / note |
|---|---|---|---|---|
| Servers (3.2) | ₹3,398 | ₹14,396 | ₹92,778 | Hostinger |
| Error monitoring (Sentry) | ₹0 (free) | ₹2,288 (Team $26) | ₹7,040 (Business $80) | sentry.io/pricing via Invaq research (2 Dec 2026) |
| Uptime monitoring | ₹0 | ₹0 | ₹0 | free plans (*assumption*) |
| Email (Resend) | ₹0 (free: 3,000/mo, 100/day) | ₹1,760 (Pro $20, 50k) | ₹13,200 (~$150 Scale) | [resend.com/pricing](https://resend.com/pricing) (4 Dec 2026); 1,000-company figure *assumption* |
| Domain | ₹100 | ₹100 | ₹100 | subdomain of vaquah.in; share of renewal (*assumption*) |
| Apple developer | ₹726 | ₹726 | ₹726 | $99/yr |
| Windows code signing (desktop) | ₹2,200 | ₹2,200 | ₹2,200 | ~$300/yr (*assumption*) |
| BillDesk AMC/setup | ₹417 | ₹417 | ₹417 | ₹5,000/yr (*assumption*) |
| CA, GST filing, accounting | ₹3,000 | ₹6,000 | ₹25,000 | *assumption* |
| Security audit (VAPT), yearly | ₹8,333 | ₹16,667 | ₹41,667 | ₹1 L / ₹2 L / ₹5 L a year (*assumption*; HR buyers will ask) |
| Cyber insurance | ₹0 | ₹5,000 | ₹25,000 | *assumption* |
| ISO 27001 | ₹0 | ₹0 | ₹50,000 | ~₹6 L/yr from 1,000 companies (*assumption*) |

Variable lines per tier: support at ₹450/hour loaded (*assumption*), onboarding hours spread over 12 months,
**refunds / bad debt 2%** of price (as Invaq), and a **10% contingency on all costs**.

## 4. Proposed tiers

| | Starter | Business | Enterprise | Dedicated |
|---|---|---|---|---|
| Price (₹/employee/month, + GST) | **₹39** | **₹79** | **₹129** | **₹179** + ₹9,499/mo per server |
| Annual (per month) | ₹35 (-10%) | ₹67 (-15%) | ₹110 (-15%) | ₹152 (-15%) |
| Minimum seats | 50 | 75 | 300 | 500 |
| Seat range | up to 200 | any | any | any |
| Storage (pooled per company) | 250 MB/employee | 500 MB/employee | 1 GB/employee | 2 GB/employee |
| AI classifications (pooled, monthly) | 10/employee | 20/employee | 40/employee | 60/employee |
| AI summaries / Q&A (future, pooled) | none | 5/employee | 10/employee | 15/employee |
| OCR pages (fair use, monthly) | 20/employee | 40/employee | 80/employee | 120/employee |
| Roles | Employee / HR / Admin | + departments, custom document types | + custom roles | same |
| Audit log | Hash-chained, read-only, 1 year online | 3 years + signed (ML-DSA) export | 8 years + signed export + legal hold | same + own key escrow |
| Retention / delete | Manual delete with approval | Retention rules + crypto-shred | + expiry alerts, bulk retention policies | same |
| Download watermark | yes | yes | yes | yes |
| Sign-in | Email + password | + Google / Microsoft | + SAML SSO, IP allow-list | same |
| AI off switch | admin toggle | admin toggle | admin toggle | default off |
| Support | Email, 2 business days | Email + chat, next business day | Named contact, 4 business hours, DPA | + onboarding project |
| Hosting | Shared (own container + key) | Shared | Shared | Own VPS (India), own master key |

Notes:
- 250 MB per employee is about 600 documents at 400 KB; today's estimate is ~4 MB per employee, so quotas are generous.
- 8 years of audit fits typical Indian record-keeping periods for payroll and tax records (*confirm with the CA*).
- New features stay behind `KAVACH_FEATURES` flags until shipped; AI Q&A is sold only once it exists.
- **No free plan.** Offer a **14-day pilot on a sandbox tenant with the fictional sample data** plus up to 25 real documents,
  then it locks (same idea as Invaq's one-bill trial; *proposal*).

### Top-up packs (bought on the web by the company admin)

| Pack | Price (+ GST) | Cost at full use | Margin |
|---|---|---|---|
| Storage +100 GB | ₹799/month | ₹393 | 50.8% |
| Storage +1 TB | ₹6,999/month | ₹3,864 | 44.8% |
| AI pack S: 500 classifications + 50 Q&A | ₹399 one-time | ₹209 | 47.7% |
| AI pack L: 2,000 classifications + 200 Q&A | ₹1,499 one-time | ₹828 | 44.8% |
| Bulk OCR backfill: 10,000 pages (old paper files) | ₹999 one-time | ₹570 (incl. 1 support hour) | 43.0% |

Costs include BillDesk worst case, 2% refunds and 10% contingency. Larger packs are cheaper per unit, as in Invaq's ladder.
Packs only for active subscribers.

## 5. Cost per tier at full usage

### 5.1 Assumptions for the scale tables
- Company mix: 50% Starter (typical 80 employees), 35% Business (250), 15% Enterprise (700) = ~232 employees per company (*assumption*).
- Fixed costs (3.4) are shared over all employees at that scale.
- "Full usage": storage quota full, every AI quota used, all AI on Gemini 3.8 Flash at the 2027 price.
- Margin = (ex-GST price - all costs) / ex-GST price. GST is pass-through (section 6).
- Typical-size columns use the typical company size. The margin rows below each table also show the **minimum seat count**
  (support cost per employee is highest there).

### 5.2 Starter (₹39)

| Cost line (₹ per employee per month) | 10 companies | 100 | 1,000 |
|---|---|---|---|
| Storage at full quota (250 MB) | 0.77 | 0.77 | 0.77 |
| AI classification (10, all 3.8 Flash) | 1.85 | 1.85 | 1.85 |
| AI Q&A | 0.00 | 0.00 | 0.00 |
| Servers, monitoring, email, store accounts | 2.94 | 0.94 | 0.50 |
| Support + onboarding | 1.88 | 1.88 | 1.88 |
| Business overheads (CA, VAPT, insurance, ISO) | 4.87 | 1.19 | 0.61 |
| BillDesk (worst) | 1.63 | 1.63 | 1.63 |
| Refunds / bad debt 2% | 0.78 | 0.78 | 0.78 |
| Contingency 10% | 1.47 | 0.90 | 0.80 |
| **Total cost** | **16.19** | **9.94** | **8.81** |
| **Margin, typical size, monthly** | **58.5%** | **74.5%** | **77.4%** |
| Margin, 50 seats, monthly | 55.3% | 71.3% | 74.2% |
| Margin, 50 seats, annual (₹35) | 51.1% | 68.9% | 72.1% |
| Sensitivity: Google Cloud VMs (50 seats, annual) | 34.8% | 61.8% | 67.5% |
| Sensitivity: sold in-app on Play 15% (50 seats, monthly) | 38.8% | 54.8% | 57.7% |

### 5.3 Business (₹79)

| Cost line (₹ per employee per month) | 10 companies | 100 | 1,000 |
|---|---|---|---|
| Storage at full quota (500 MB) | 1.54 | 1.54 | 1.54 |
| AI classification (20) | 3.70 | 3.70 | 3.70 |
| AI Q&A (5) | 7.26 | 7.26 | 7.26 |
| Servers, monitoring, email, store accounts | 2.94 | 0.94 | 0.50 |
| Support + onboarding | 2.25 | 2.25 | 2.25 |
| Business overheads | 4.87 | 1.19 | 0.61 |
| BillDesk (worst) | 3.30 | 3.30 | 3.30 |
| Refunds / bad debt 2% | 1.58 | 1.58 | 1.58 |
| Contingency 10% | 2.74 | 2.18 | 2.07 |
| **Total cost** | **30.19** | **23.93** | **22.81** |
| **Margin, typical size, monthly** | **61.8%** | **69.7%** | **71.1%** |
| Margin, 75 seats, monthly | 54.5% | 62.4% | 63.8% |
| Margin, 75 seats, annual (₹67) | 47.6% | 57.0% | 58.6% |
| Sensitivity: Google Cloud VMs (75 seats, annual) | 39.1% | 53.2% | 56.2% |
| Sensitivity: sold in-app on Play 15% (75 seats, monthly) | 38.0% | 45.9% | 47.3% |

### 5.4 Enterprise (₹129)

| Cost line (₹ per employee per month) | 10 companies | 100 | 1,000 |
|---|---|---|---|
| Storage at full quota (1 GB) | 3.08 | 3.08 | 3.08 |
| AI classification (40) | 7.39 | 7.39 | 7.39 |
| AI Q&A (10) | 14.52 | 14.52 | 14.52 |
| Servers, monitoring, email, store accounts | 2.94 | 0.94 | 0.50 |
| Support + onboarding | 2.46 | 2.46 | 2.46 |
| Business overheads | 4.87 | 1.19 | 0.61 |
| BillDesk (worst) | 5.39 | 5.39 | 5.39 |
| Refunds / bad debt 2% | 2.58 | 2.58 | 2.58 |
| Contingency 10% | 4.32 | 3.76 | 3.65 |
| **Total cost** | **47.57** | **41.31** | **40.19** |
| **Margin, typical size, monthly** | **63.1%** | **68.0%** | **68.8%** |
| Margin, 300 seats, monthly | 60.3% | 65.2% | 66.0% |
| Margin, 300 seats, annual (₹110) | 54.5% | 60.2% | 61.3% |
| Sensitivity: Google Cloud VMs (300 seats, annual) | 49.3% | 57.9% | 59.8% |
| Sensitivity: sold in-app on Play 15% (300 seats, monthly) | 43.8% | 48.7% | 49.5% |

### 5.5 Dedicated (custom, at 500 seats, 100-company scale)
Per employee: storage 2 GB ₹6.16, AI classification 60 ₹11.09, AI Q&A 15 ₹21.78, shared infra ₹0.94, support 8 h/month
₹7.20, overheads ₹1.19, BillDesk ₹7.48, refunds ₹3.58, contingency ₹5.94 = **₹65.36 → 63.5% margin** (about 58% annual).
Dedicated server billed at ₹9,499/month against KVM 8 at ₹4,399: **42.3% margin** after BillDesk, refunds and contingency.

### 5.6 Whole business by scale (typical sizes, all monthly billing)

| Scale | Revenue / month (ex-GST) | All costs above | Margin | Salaries (*assumption*) | After salaries |
|---|---|---|---|---|---|
| 10 companies | ₹2.20 L | ₹0.83 L | 62.4% | ₹0 (owner unpaid) | 62.4% |
| 100 companies | ₹22.0 L | ₹6.83 L | 69.0% | ₹1.5 L (1 support + 1 developer) | 62.2% |
| 1,000 companies | ₹2.20 Cr | ₹65.7 L | 70.2% | ₹15 L (team) | 63.4% |

Salaries sit outside the per-tier margin, as in Invaq's costing model. Pre-income-tax.

## 6. GST and tax handling

- **Quote prices "+ GST"** (normal for Indian B2B). The customer pays price x 1.18 and claims input tax credit. GST is not our
  revenue and not our cost, so margins are on the ex-GST price.
- The seller must be **GST-registered**: business buyers need a GST invoice to claim credit. Which entity sells Kavach
  (owner, a firm, Vaquah) is an open question.
- GST we pay on Hostinger, BillDesk fees and Google bills is input tax credit once registered. The model still counts the GST on
  BillDesk's fee as a cost (worst case). Google's Gemini bill may come under reverse charge (*confirm with the CA*).
- Card fees are charged on the GST-inclusive amount, so the model applies the BillDesk rate to price x 1.18.
- **TDS:** corporate customers may deduct TDS (likely section 194J) from invoices. This is a cash-flow issue, not a cost
  (credited against income tax), but plan for 2 to 10% less cash per invoice (*confirm with the CA*).
- US customers later: export of services, zero-rated under a Letter of Undertaking; US sales tax on SaaS varies by state.

## 7. Competitors and anchors (checked 4 Dec 2026)

| Product | Price | What you get | Source |
|---|---|---|---|
| Zoho People (India) | ₹48 / ₹96 / ₹144 / ₹192 per employee/month annual (₹60 to ₹240 monthly); free up to 5 employees | Full HRMS; document upload (5 GB stated for Free), document signing from Essential HR | [itforsme.in (Zoho partner)](https://itforsme.in/pricing/zoho-people-india) |
| greytHR | Essential ₹2,495/mo incl. 50 employees + ₹45 each extra; Growth ₹4,495/mo incl. 50 + ₹85 each extra | HR + payroll; documents not stated on the pricing page | [greythr.com/in/pricing](https://www.greythr.com/in/pricing/) |
| Keka | Not public (demo only, setup fee) | Foundation has "Documents & Letters"; Strength adds Keka Sign | [keka.com/pricing-keka](https://www.keka.com/pricing-keka) |
| DigiLocker Entity Locker | Price not stated | Government locker for business documents and verification, not an HR vault | [negd.gov.in](https://negd.gov.in/our_projects/entity-locker/) |
| Box | Business Starter $5 (3 to 10 users, 100 GB), Business $15, Business Plus $25, Enterprise $35 per user/month annual | Generic cloud file storage | [box.com/pricing](https://www.box.com/pricing/) |
| Egnyte | about $22 to $48 per user/month (third-party summary) | Business file storage and governance | [costbench.com](https://costbench.com/compare/box-vs-egnyte/) |

Positioning: Kavach is **not an HRMS**; it is the secure vault next to one. Starter (₹39) sits under Zoho's cheapest paid plan;
Business (₹79) sits next to greytHR Growth's ₹85 per extra employee. The pitch is what HRMS document modules do not show:
per-file encryption with post-quantum key wrap, search inside scans limited by role, and a tamper-evident signed audit log
(useful for DPDP Act 2023 obligations). **Risk:** HRMS buyers may see documents as "already included"; watch pilot
conversion and be ready to drop Starter to ₹29 (42% at 10 companies, 50 seats, monthly; 37% annual, so annual Starter would need a 5% discount).

## 8. US launch later (purchasing-power pricing)

| Tier | India | US price (per employee/month) | Ratio |
|---|---|---|---|
| Starter | ₹39 ($0.44) | **$1.99** | ~4.5x |
| Business | ₹79 ($0.90) | **$3.99** | ~4.4x |
| Enterprise | ₹129 ($1.47) | **$6.99** | ~4.8x |

- Ratio follows a ~4x purchasing-power gap (*assumption*; Invaq used ~2.5x for a consumer app). Box charges $15 to $35 per user,
  so there is room to go higher.
- On the India cost base plus Stripe-style 2.9% fees and double support cost, US margins come out above 80%. US-only costs
  are **not costed yet**: a US data region, US-hours support, SOC 2 (US HR buyers expect it), state sales tax. Treat the gap as
  the buffer for those, and re-run before launch.

## 9. Assumptions to check (biggest first)

1. **Multi-tenant hosting and R2 vault backend** do not exist yet in code (section 2).
2. **Support hours** per company (0.25 / 1 / 3 hours a month) drive small-company margins more than AI does.
3. **BillDesk real rates**: no public card; our 3% worst case may be high (UPI and RuPay are 0%). Get a written quote with AMC.
4. **Tesseract speed** (~3 s/page) and **storage growth** (~4 MB per employee today) are unmeasured.
5. **Gemini 3.8 Flash price** doubles on 1 Jan 2027; already in the model. Shared billing with Invaq needs per-app keys/labels.
6. Overheads (VAPT, insurance, CA, ISO) and salaries are rough Indian estimates.
7. Play "consumption-only" and Apple 3.1.3(c) are applied by reviewers case by case.

## 10. Open questions for the owner

1. OK to **sell only on the web via BillDesk** and keep the apps free, invite-only and price-free (no Play/App Store billing)?
2. Approve **₹39 / ₹79 / ₹129** per employee, **minimums 50 / 75 / 300**, annual discounts **10% / 15% / 15%**? Or start Starter at ₹29?
3. **No free plan, 14-day pilot** on a sandbox with sample data + 25 real documents: OK?
4. Which **entity** sells Kavach and holds GST registration and the BillDesk account (you, Vaquah, or a firm)?
5. Are you OK with HR document text going to **Gemini** at all (with the per-company AI-off switch), or should AI be opt-in?
6. Ship **AI Q&A/summaries** as a Business/Enterprise feature, or keep quotas for classification only for now?
7. Do we budget a **VAPT audit** before the first paid customer (₹1 L/yr assumed)?
8. US launch: which year, and do we need a US data region from day one?

## Sources (all checked 4 Dec 2026 unless noted)
- Gemini prices: https://aistudio.google.com/docs/pricing ; free-tier data use: https://ai.google.dev/gemini-api/docs/pricing
- Hostinger: https://www.hostinger.com/in/pricing/vps-hosting ; https://zoutons.com/news/hostinger-vps-price-india-2026 (30 Nov 2026)
- Google Cloud e2-standard-2 Mumbai: https://gcloud-compute.com/e2-standard-2.html
- Cloudflare R2: https://developers.cloudflare.com/r2/pricing
- BillDesk: https://www.terra-insight.com/insights/billdesk-mdr-reconciliation-india/ ; https://qikink.com/blog/best-payment-gateways-india/ ;
  https://www.taxscan.in/news-updates/best-cheapest-payment-gateways-for-small-businesses-in-india-2026-5-high-roi-options-compared-1447178
- Google Play fees: https://support.google.com/googleplay/android-developer/answer/112622?hl=en ; payments policy:
  https://support.google.com/googleplay/android-developer/answer/10281818?hl=en
- Apple: https://developer.apple.com/app-store/review/guidelines/ ; https://developer.apple.com/programs/whats-included/
- Resend: https://resend.com/pricing ; Sentry (via Invaq costing model, 2 Dec 2026): https://sentry.io/pricing/
- Competitors: https://itforsme.in/pricing/zoho-people-india ; https://www.greythr.com/in/pricing/ ; https://www.keka.com/pricing-keka ;
  https://negd.gov.in/our_projects/entity-locker/ ; https://www.box.com/pricing/ ; https://costbench.com/compare/box-vs-egnyte/
- Method: sai-ac-services-micro-app `docs/research/pricing-round-2-2026-11.md`, `ai-models-and-pricing-2026-11.md`,
  `docs/FUTURE_ASSUMED_COSTINGS_AND_PROFITS.md`, `docs/MASTER_PLAN.md` (Decisions).

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-05 04:14 IST · Pricing for one install per company at >= 50% profit after its own server
- 2026-12-05 02:50 IST · Finale extras behind flags: live security proofs, who opened my file, Aadhaar/PAN masking
<!-- /doc-log:end -->
