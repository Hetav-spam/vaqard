import { describe, expect, it } from "vitest";
import { BANDS, CHECKOUT, FX, PRICING, bandForCountry, bandPrices, buyHref, maxYearlyOff, rupees, usdCents, yearlyOff, type Band } from "./content";
import { renderPage } from "./layout";
import { checkPage } from "./plugin";
import { fileFor, notFoundPage, sitePages, sitemapXml } from "./pages";

const pages = sitePages();
const paths = new Set(pages.map((p) => p.path));

describe("website", () => {
  it("renders every page with one h1, the frame and no inline script or style", () => {
    for (const p of [...pages, notFoundPage()]) expect(() => checkPage(p, renderPage(p))).not.toThrow();
  });
  it("has the pages the design lists", () => {
    for (const p of ["/", "/security", "/features", "/features/roles", "/pricing", "/download", "/help", "/privacy", "/terms", "/refunds", "/about", "/security-disclosure"])
      expect(paths.has(p)).toBe(true);
  });
  it("only links to pages that exist, the dashboard or the API", () => {
    for (const p of pages) {
      for (const [, href] of renderPage(p).matchAll(/href="(\/[^"#?]*)/g)) {
        const ok = paths.has(href) || href.startsWith("/app") || href.startsWith("/site/") || /^\/(favicon|apple-touch|site\.webmanifest)/.test(href);
        expect(ok, `${p.path} links to ${href}`).toBe(true);
      }
    }
  });
  it("shows prices from the one data file only once they are published", () => {
    const html = pages.map(renderPage).join("");
    for (const plan of PRICING.plans) {
      expect(html.includes(`data-yearly="${rupees(plan.yearly)}"`)).toBe(PRICING.published);
    }
    for (const plan of PRICING.plans) expect(html.includes(`data-yearly="${rupees(plan.extraYearly)}"`)).toBe(PRICING.published);
  });
  it("shows the yearly discount per plan and the best one on the toggle, never rounded up", () => {
    const html = renderPage(pages.find((p) => p.path === "/pricing")!);
    for (const plan of PRICING.plans) {
      const off = yearlyOff(plan);
      expect(plan.yearly).toBeLessThanOrEqual(plan.monthly * (1 - off / 100));
      expect(html).toContain(`${off}% off yearly`);
    }
    expect(html).toContain(`Up to ${maxYearlyOff()}% off`);
    expect(PRICING.plans.map(yearlyOff)).toEqual([10, 12, 14, 16, 18]); // steps up by 2 points per plan
    expect(maxYearlyOff()).toBe(18);
  });
  it("uses one rule: ranges touch without overlapping and the bill only grows", () => {
    const bill = (p: (typeof PRICING.plans)[number], n: number) => p.monthly + Math.max(0, n - p.min) * p.extra;
    const plans = PRICING.plans;
    for (let i = 1; i < plans.length; i++) {
      const top = Number(plans[i - 1].seats.replace(/,/g, "").match(/(\d+) employees$/)![1]);
      expect(plans[i].min).toBe(top + 1);
      expect(bill(plans[i], plans[i].min)).toBeGreaterThan(bill(plans[i - 1], top));
      if (plans[i].id !== "enterprise" && plans[i].id !== "enterprise_plus") {
        // up to Business the price per employee falls as the company grows
        expect(plans[i].extra).toBeLessThan(plans[i - 1].extra);
        expect(bill(plans[i], plans[i].min) / plans[i].min).toBeLessThan(bill(plans[i - 1], top) / top);
      }
    }
  });
  it("prices other countries in US dollars by band, as Invaq, never below India and matching the billing server", () => {
    expect([bandForCountry("us"), bandForCountry("ES"), bandForCountry("BR"), bandForCountry("PK"), bandForCountry("ZZ")]).toEqual(["A", "B", "C", "D", "A"]);
    const [starter, basic, , , plus] = PRICING.plans;
    expect(bandPrices(starter, "A", yearlyOff(starter))).toEqual({ monthly: "$139", yearly: "$125", extra: "$1.69", extraYearly: "$1.52" });
    expect(bandPrices(basic, "A", yearlyOff(basic))).toMatchObject({ yearly: "$183", extraYearly: "$1.31" }); // control-plane test_billing
    expect(bandPrices(plus, "D", yearlyOff(plus))).toMatchObject({ monthly: "$2,499", extra: "$0.99" });
    for (const p of PRICING.plans) {
      const cents = (Object.keys(BANDS) as Band[]).map((b) => usdCents(p.monthly, b));
      expect(cents).toEqual([...cents].sort((a, b) => b - a)); // A > B > C > D
      expect((usdCents(p.monthly, "D") / 100) * FX).toBeGreaterThanOrEqual(p.monthly);
      expect((usdCents(p.extra, "D") / 100) * FX).toBeGreaterThanOrEqual(p.extra);
    }
    const html = renderPage(pages.find((p) => p.path === "/pricing")!);
    expect(html.includes("data-region-label")).toBe(PRICING.published);
    expect(html.includes("<select data-region")).toBe(false); // no country picker, as Invaq
    expect(html.includes(`"A":["$139"`)).toBe(PRICING.published);
  });
  it("gives every plan a buy button that goes to the checkout once it is live, else the contact form", () => {
    const html = renderPage(pages.find((p) => p.path === "/pricing")!);
    for (const plan of PRICING.plans) expect(html).toContain(`href="${buyHref(plan.id, "monthly")}" data-buy="${plan.id}"`);
    expect(buyHref("business", "yearly")).toBe(CHECKOUT.live ? `${CHECKOUT.origin}/signup?plan=business&cycle=yearly` : "/contact?plan=business");
  });
  it("keeps the 404 page out of the sitemap and maps paths to files", () => {
    expect(sitemapXml(pages)).not.toContain("/404");
    expect(fileFor("/")).toBe("index.html");
    expect(fileFor("/features/roles")).toBe("features/roles.html");
  });
});
