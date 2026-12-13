# Pricing (current proposal)

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

**Status: approved by the owner on 10 Dec 2026** (redesign: one rule for every plan; replaces the 6 Dec prices). Ex-GST.
Target (owner, 10 Dec): **60–70% profit after every cost, fixed and variable, AI included.**

**The rule.** Every plan has a base price that covers its first employees and the company's own server, plus a fixed
price per month for each employee above that. Employee ranges touch and never overlap, and moving up a plan never costs
less than staying on the monthly price (checked in tests). Up to Business, whose servers sleep after hours, the price
per employee falls as the company grows, both the extra-employee price (₹59 → ₹49 → ₹39) and the average (owner,
10 Dec); Enterprise and Enterprise Plus run always-on servers and are priced on their own. Yearly billing takes 10 / 12 / 14 / 16 / 18% off the base, two points more per plan.

| Plan | Employees | Base, monthly (yearly) | Covers | Each extra employee, monthly (yearly) | Server (Oracle Arm) | Worst-case profit per customer |
|---|---|---|---|---|---|---|
| Starter | up to 49 | ₹4,799 (₹4,319) | 10 | ₹59 (₹53) | 1 OCPU, 4 GB, sleeps after hours | 67.5% at 10 |
| Basic | 50–149 | ₹7,199 (₹6,335) | 50 | ₹49 (₹43) | 1 OCPU, 4 GB, sleeps after hours | 73.0% at 50 |
| Business | 150–499 | ₹12,099 (₹10,405) | 150 | ₹39 (₹33) | 2 OCPU, 8 GB, sleeps after hours | 62.8% at 150 |
| Enterprise | 500–1,499 | ₹59,999 (₹50,399) | 500 | ₹69 (₹57) | 4 OCPU, 16 GB, always on | 66.4% at 500 |
| Enterprise Plus | 1,500–10,000 | ₹2,14,999 (₹1,76,299) | 1,500 | ₹79 (₹64) | 8 OCPU, 32 GB + Hyderabad standby, 99.9% SLA | 64.9% at 10,000 |
| Private Cloud | 2,000+ or regulated | yearly licence, quoted | | | customer's cloud or data centre | 60%+ per deal |

**Whole business, fixed costs included** (worst / typical): 47.5% / 60.1% at 10 customers, **60.3% / 68.2% at 30**,
63.3% / 70.1% at 100, 66.2% / 71.9% at 1,000. The 60–70% band holds from about 30 customers.

Why the redesign (owner, 10 Dec): the 6 Dec prices had no common rule. Per-employee prices went 169 / 49 / 79 / 119 / 105,
server fees 2,199 / 1,999 / 2,499 / included, ranges overlapped (Basic 50–200, Business 75+), yearly discounts were
11 / 10 / 12 / 11 / 9%, and 49 employees on Starter paid ₹10,480 a month while 50 on Basic paid ₹4,449.
In the control plane a plan stores `base_monthly`, `base_yearly`, `per_emp_monthly` and `per_emp_yearly`. Plan keys
never change: `small` = Starter, `starter` = Basic.

**Country price bands** (as Invaq, owner 10 Dec). India pays the rupee prices above. Every other country pays **US
dollars**: the India price ÷ ₹88 × its band's factor, rounded up to a .99 / 9 / 99 price point; yearly takes the same
plan discount off. Countries not listed pay band A. Code: `BAND_*`, `plan_price` in `control-plane/control/pricing.py`
and `BANDS`, `bandPrices` in `apps/web/src/site/content.ts` (tests check both give the same numbers).

| Band | Factor | Countries | Starter base / extra | Basic | Business | Enterprise | Enterprise Plus |
|---|---|---|---|---|---|---|---|
| A | 2.5 | US CA GB IE DE AT CH SE NO DK FI IS BE NL LU FR AU NZ SG AE JP, and unlisted | $139 / $1.69 | $209 / $1.49 | $349 / $1.19 | $1,799 / $1.99 | $6,199 / $2.29 |
| B | 1.75 | ES IT PT PL CZ GR KR SA IL CL | $99 / $1.19 | $149 / $0.99 | $249 / $0.79 | $1,199 / $1.39 | $4,299 / $1.59 |
| C | 1.25 | BR MX CO AR TR ZA ID MY TH PH VN RO | $69 / $0.89 | $109 / $0.79 | $179 / $0.59 | $859 / $0.99 | $3,099 / $1.19 |
| D | 1.0 | PK BD LK NP NG KE EG (India pays ₹) | $59 / $0.69 | $89 / $0.59 | $139 / $0.49 | $689 / $0.79 | $2,499 / $0.99 |

Servers cost the same wherever the customer is, and every USD price is at least the India price at ₹88, so every band
earns at least India's profit (A to C much more). **The buyer does not choose the band** (as Invaq, owner 13 Dec):
checkout charges the pricier of the company country's band and the band of the country the buyer connects from, so
neither picking India nor a VPN alone lowers the price; an unknown connection country counts as band A, and on a tie
the company country decides (India pays rupees). The band is stored on the company at sign-up and every renewal,
upgrade and pack uses it. The billing server reads the connection country from a local IP database (sapics
ip-location-db `user-country`, public domain, fetched in the Docker build: `control/geo.py`), because it has no
Cloudflare in front. The website has no region picker: it asks the billing server (`/prices/region`) and shows that
region's prices, guessing from time zone and language only until the answer arrives. **USD checkout is off** (`CP_INTERNATIONAL`) until Razorpay international payments are
enabled; until then a company outside India is asked to contact sales. USD orders are invoiced in USD with IGST until
an LUT is filed; UPI AutoPay is for rupee payments only; staff totals convert USD at ₹88.

Extras: Always-on add-on (Starter and Basic ₹1,799, Business ₹3,499 a month); after-hours credits, 1 credit = ₹1 (Starter and Basic
0.5/min, Business 1/min; packs ₹500 / ₹2,000 / ₹5,000, monthly cap at the Always-on price); storage +100 GB ₹799/month;
AI pack ₹399; OCR backfill 10,000 pages ₹999 (US dollars by band outside India). No free plan: a 14-day pilot on a shared sandbox with fictional data, and
the first month is refundable within 14 days.

## How the numbers are built
- Model: [research/costing/oracle_per_install.py](research/costing/oracle_per_install.py) (Oracle, scale-to-zero) and the
  earlier [research/costing/per_install.py](research/costing/per_install.py) (Hostinger). Run with `python3 <file>`.
- Worst case per customer: Oracle list prices (₹88 = $1); annual price at the minimum seats; Starter/Business awake 45%
  of the month; full storage and AI quotas, every AI call at the model price + 50%; email ₹0.48 per employee; Razorpay
  worst mix 4.71% (3% + 0.99% subscriptions + GST); 2% bad debt; 5% refunds (fee not returned); 2% monthly churn with
  the server kept to day 30 and the disk to day 90; ₹300 per server for backups, monitoring, wake gate and updates;
  10% contingency.
- Harkeswanen fixed costs (control plane, staging, CI, email and uptime plans, app stores, signing, CA, VAPT, legal,
  insurance, ISO from 100 customers) are about ₹31,000 a month up to 100 customers. Business margin, worst / typical:
  34% / 62% at 10 customers, 52% / 70% at 30, 56% / 71% at 100, 60% / 73% at 1,000.
- Billing rules: the base price covers the plan's first employees, so 3 employees on Starter pay the ₹4,319 base (68.2% profit);
  seat adds are charged pro-rata, removals apply at renewal and never below the minimum; over the plan maximum the app
  asks for an upgrade; the 14-day refund is for the first purchase only.
- CI: the repo is public, so GitHub Actions is free. Private mode is one switch
  ([runbooks/ci-private-mode.md](runbooks/ci-private-mode.md)): own Linux runner on Oracle, native macOS/Windows
  builds on release tags only, CodeQL off (paid on private repos) with Bandit in CI; about ₹1,200 a month. Unchanged,
  today's ~165 runs a day would cost about ₹24,000 a month.
- Raising prices: profit is already 150%+ markup (60% margin). Hitting 60% at only 10 customers would need prices ×1.4
  (Basic at 50 employees ₹8,869 a month against greytHR Essential's ₹2,495), so the target is met from about 30 customers.
- Sensitivities: a Starter/Basic/Business server that never sleeps drops to 52.8% (Starter), 60.2% (Basic) and 57.6% (Business) at minimum size (fair-use guard);
  running every answer on a pricier model (e.g. Gemini 4 Hydrogen) drops Enterprise to about 34%, so the model setting
  is capped at the fallback's price unless prices are revisited.
- Research and competitors: [research/pricing-2026-12.md](research/pricing-2026-12.md).

Update this page in the PR that changes any price, server size, AI model or cost assumption.

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-10 12:44 IST · Country price bands as Invaq: A/B/C/D, USD outside India behind CP_INTERNATIONAL
- 2026-12-10 12:36 IST · Pricing: price per employee falls from Starter to Business (owner, 10 Dec)
- 2026-12-10 12:29 IST · Pricing: website, docs and costing for the one-rule plans
- 2026-12-08 22:33 IST · Pricing: yearly discount badges, Buy now to the Razorpay checkout, Razorpay setup guide
- 2026-12-07 03:46 IST · Approved prices: under-50 Starter, Basic rename, costing re-check, CI private mode (#34)
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-06 23:09 IST · Docs: full project doc set for Vaqard (ADRs, data map, OWASP review, owner guide, roadmap, pricing, runbooks)
<!-- /doc-log:end -->
