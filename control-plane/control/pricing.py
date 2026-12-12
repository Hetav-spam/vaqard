"""Plans, add-ons, credit packs and GST, in paise (1 rupee = 100 paise). Source: production plan §3c and §7 and
docs/research/costing/oracle_per_install.py (6 Dec 2026). Prices are ex-GST; GST (18%) is added on every order.

Credits: 1 credit = Rs 1, stored in paise like money, so 0.5 credits a minute is 50 units.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil, floor
import re

GST_RATE_BP = 1800  # 18.00% in basis points
MONTHS = {"monthly": 1, "yearly": 12}


@dataclass(frozen=True)
class Plan:
    key: str
    name: str
    base_monthly: int         # paise per month for the first min_seats employees (server included), billed monthly
    base_yearly: int          # the same, per month, billed yearly
    per_emp_monthly: int      # paise per month for each employee above min_seats, billed monthly
    per_emp_yearly: int       # the same, billed yearly
    min_seats: int
    max_seats: int
    ocpus: int
    memory_gb: int
    disk_gb: int
    sleeps: bool              # scale-to-zero with office hours (Starter, Basic, Business)
    always_on_price: int      # paise per month for the Always-on add-on (0 = included / not offered)
    credit_rate: int          # after-hours credit units (paise) per started minute
    rank: int                 # for upgrade/downgrade


# Keys are stored on subscriptions, so they never change: "starter" is the 50-149 plan, shown as Basic since the owner
# added the under-50 Starter ("small") on 6 Dec. One rule for every plan (owner, 10 Dec): a base price that covers the
# plan's first min_seats employees and its server, plus a fixed price per extra employee; the employee ranges do not
# overlap and the bill only grows with the company. Up to Business (servers that sleep) the price per employee falls
# as the company grows; Enterprise and Enterprise Plus (always-on servers) are priced on their own. Yearly is 10/12/14/16/18% off the base (docs/PRICING.md).
PLANS: dict[str, Plan] = {
    "small": Plan("small", "Starter", 479900, 431900, 5900, 5300, 10, 49, 1, 4, 50, True, 179900, 50, 0),
    "starter": Plan("starter", "Basic", 719900, 633500, 4900, 4300, 50, 149, 1, 4, 50, True, 179900, 50, 1),
    "business": Plan("business", "Business", 1209900, 1040500, 3900, 3300, 150, 499, 2, 8, 100, True, 349900, 100, 2),
    "enterprise": Plan("enterprise", "Enterprise", 5999900, 5039900, 6900, 5700, 500, 1499, 4, 16, 200, False, 0, 0, 3),
    "enterprise_plus": Plan("enterprise_plus", "Enterprise Plus", 21499900, 17629900, 7900, 6400, 1500, 10000, 8, 32, 500,
                            False, 0, 0, 4),
}


@dataclass(frozen=True)
class CreditPack:
    key: str
    price: int    # paise, ex-GST
    credits: int  # credit units (paise)


CREDIT_PACKS: dict[str, CreditPack] = {
    "small": CreditPack("small", 50000, 50000),
    "medium": CreditPack("medium", 200000, 220000),   # +10%
    "large": CreditPack("large", 500000, 575000),     # +15%
}
CREDIT_VALID_DAYS = 365


def rupees(paise: int) -> str:
    """Indian grouping: 142500000 -> 'Rs 14,25,000' style digits (without the symbol)."""
    neg, paise = paise < 0, abs(paise)
    r, p = divmod(paise, 100)
    s = str(r)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    out = s if p == 0 else f"{s}.{p:02d}"
    return ("-" if neg else "") + out


def billable_seats(plan: Plan, employees: int) -> int:
    """Seats billed: the company's employees, but never fewer than the plan minimum (10 employees on Basic pay for 50)."""
    return max(employees, plan.min_seats)


def check_seats(plan: Plan, seats: int) -> None:
    if seats < 1:
        raise ValueError("Number of employees must be at least 1")
    if seats > plan.max_seats:
        raise ValueError(f"{plan.name} is for up to {plan.max_seats} employees: choose a bigger plan")


# -- country price bands (as Invaq, owner 10 Dec) ----------------------------------------------------------------
# India pays the rupee prices above. Every other country pays US dollars at the India price converted at FX and
# multiplied by its band's factor, rounded up to a .99 / 9 / 99 price point; yearly takes the plan's discount off
# that. Countries not listed pay band A. USD checkout stays off until Razorpay international payments are on
# (CP_INTERNATIONAL=1).
FX = 88  # rupees per US dollar
BAND_FACTOR = {"A": 2.5, "B": 1.75, "C": 1.25, "D": 1.0}
BAND_COUNTRIES = {
    "A": "US CA GB IE DE AT CH SE NO DK FI IS BE NL LU FR AU NZ SG AE JP",
    "B": "ES IT PT PL CZ GR KR SA IL CL",
    "C": "BR MX CO AR TR ZA ID MY TH PH VN RO",
    "D": "IN PK BD LK NP NG KE EG",
}
COUNTRY_BAND = {c: band for band, cs in BAND_COUNTRIES.items() for c in cs.split()}
COUNTRY = re.compile(r"^[A-Z]{2}$")


def band_for_country(code: str) -> tuple[str, str]:
    """(band, currency) for an ISO 3166-1 alpha-2 code: India is band D in INR, everyone else pays USD."""
    code = code.strip().upper()
    band = COUNTRY_BAND.get(code, "A")
    return band, "INR" if code == "IN" else "USD"


def checkout_band(business: str, ip: str | None) -> tuple[str, str]:
    """(band, currency) as Invaq's web checkout: the pricier of the business country's band and the band of the
    country the buyer connects from, so neither picking a country nor a VPN alone lowers the price. An unknown
    connection country counts as band A. On a tie the business country decides (India pays INR)."""
    b, i = band_for_country(business), band_for_country(ip or "XX")
    return b if b[0] <= i[0] else i


def yearly_off(plan: Plan) -> int:
    """Yearly discount in percent: 10, 12, 14, 16, 18 from the smallest plan up."""
    return 10 + 2 * plan.rank


def _usd_up(paise: int, band: str) -> int:
    """A rupee price in US cents for the band, rounded up (never down) to x.x9 under $20, x9 under $1,000, else x99."""
    d = paise / 100 / FX * BAND_FACTOR[band]
    if d < 20:
        c = ceil(round(d * 100, 6))
        return ceil((c + 1) / 10) * 10 - 1
    step = 10 if d < 1000 else 100
    return (ceil((ceil(round(d, 6)) + 1) / step) * step - 1) * 100


def _off(cents: int, pct: int) -> int:
    """Take pct off, rounded down to whole dollars (to the cent under $20)."""
    v = cents * (100 - pct) / 100
    return floor(v) if cents < 2000 else floor(v / 100) * 100


@dataclass(frozen=True)
class Price:
    """A plan's unit prices in one currency (minor units: paise or cents)."""
    base_monthly: int
    base_yearly: int
    per_emp_monthly: int
    per_emp_yearly: int
    always_on: int


def plan_price(plan: Plan, currency: str = "INR", band: str = "D") -> Price:
    if currency == "INR":
        return Price(plan.base_monthly, plan.base_yearly, plan.per_emp_monthly, plan.per_emp_yearly,
                     plan.always_on_price)
    bm, pm = _usd_up(plan.base_monthly, band), _usd_up(plan.per_emp_monthly, band)
    pct = yearly_off(plan)
    return Price(bm, _off(bm, pct), pm, _off(pm, pct), _usd_up(plan.always_on_price, band) if plan.always_on_price else 0)


def pack_price(pack: CreditPack, currency: str = "INR", band: str = "D") -> int:
    return pack.price if currency == "INR" else _usd_up(pack.price, band)


def to_inr(minor: int, currency: str) -> int:
    """Paise, converting US cents at FX: for staff totals only (customers are billed in their own currency)."""
    return minor if currency == "INR" else minor * FX


def money(minor: int, currency: str = "INR") -> str:
    """'Rs 4,799' or 'USD 1,799.00' style, for pages, emails and invoices."""
    return f"Rs {rupees(minor)}" if currency == "INR" else f"USD {minor // 100:,}.{minor % 100:02d}"


def monthly_subtotal(plan: Plan, seats: int, cycle: str, always_on: bool, currency: str = "INR",
                     band: str = "D") -> int:
    """Ex-GST minor units per month: the base for the first min_seats employees plus each extra employee
    (yearly rates if yearly), in the company's currency."""
    pr = plan_price(plan, currency, band)
    base, per = (pr.base_yearly, pr.per_emp_yearly) if cycle == "yearly" else (pr.base_monthly, pr.per_emp_monthly)
    return base + per * max(0, seats - plan.min_seats) + (pr.always_on if always_on and plan.sleeps else 0)


def period_subtotal(plan: Plan, seats: int, cycle: str, always_on: bool, currency: str = "INR",
                    band: str = "D") -> int:
    return monthly_subtotal(plan, seats, cycle, always_on, currency, band) * MONTHS[cycle]


@dataclass(frozen=True)
class Tax:
    subtotal: int
    cgst: int
    sgst: int
    igst: int

    @property
    def gst(self) -> int:
        return self.cgst + self.sgst + self.igst

    @property
    def total(self) -> int:
        return self.subtotal + self.gst


def tax(subtotal: int, seller_state: str, buyer_state: str) -> Tax:
    """Intra-state supply: CGST 9% + SGST 9%; otherwise IGST 18%. Rounded to the paisa."""
    gst = (subtotal * GST_RATE_BP + 5000) // 10000
    if seller_state and buyer_state == seller_state:
        half = gst // 2
        return Tax(subtotal, half, gst - half, 0)
    return Tax(subtotal, 0, 0, gst)


def prorate(amount_per_period: int, remaining_seconds: float, period_seconds: float) -> int:
    if period_seconds <= 0 or remaining_seconds <= 0:
        return 0
    return ceil(amount_per_period * min(1.0, remaining_seconds / period_seconds))


def after_hours_units(seconds: float, plan: Plan) -> int:
    """Per started minute, 1-minute minimum (matches Oracle's per-second billing with a 1-minute minimum)."""
    if seconds <= 0 or plan.credit_rate == 0:
        return 0
    return max(1, ceil(seconds / 60)) * plan.credit_rate


# GST state codes (place of supply). Kept short: code -> name.
OUTSIDE_INDIA = "96"
STATES = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh", "05": "Uttarakhand",
    "06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim",
    "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur", "15": "Mizoram", "16": "Tripura", "17": "Meghalaya",
    "18": "Assam", "19": "West Bengal", "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh",
    "24": "Gujarat", "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra", "29": "Karnataka",
    "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry",
    "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh", "38": "Ladakh",
    # GST portal code for a buyer outside India (export of services). IGST 18% is charged, like any inter-state
    # sale, until Harkeswanen files a Letter of Undertaking and the CA confirms zero-rating (RAZORPAY_SETUP.md).
    OUTSIDE_INDIA: "Outside India (export)",
}
