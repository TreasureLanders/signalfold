"""Part 8 — Earnings estimate (Earnings calculator).

Rough ranges only. Real RPM depends on audience country, niche, season,
watch time and ad settings; YouTube does not publish other channels' revenue.
RPM = creator revenue per 1,000 views (after YouTube's cut).
"""
from __future__ import annotations

# Typical long-form RPM ranges in USD (low, high). Adjust to your own data.
NICHE_RPM = {
    "finance": (8, 25), "business": (6, 18), "tech": (4, 12), "education": (3, 10),
    "health": (3, 9), "howto": (2, 7), "travel": (2, 6), "food": (2, 6),
    "lifestyle": (1.5, 5), "beauty": (1.5, 5), "gaming": (1, 4),
    "entertainment": (1, 4), "music": (0.5, 2), "kids": (0.3, 1.5), "general": (1.5, 5),
}
SHORTS_RPM = (0.03, 0.10)
GEO_FACTOR = {"tier1": 1.0, "mixed": 0.6, "tier3": 0.25}  # tier1 = US/UK/CA/AU/DE etc.


def estimate(views: int, niche: str = "general", shorts: bool = False,
             audience: str = "mixed", monetized_share: float = 0.6) -> dict:
    """monetized_share: fraction of views that actually show ads (often 40–80%)."""
    lo, hi = SHORTS_RPM if shorts else NICHE_RPM.get(niche, NICHE_RPM["general"])
    f = GEO_FACTOR.get(audience, 0.6)
    if shorts:
        monetized_share, f = 1.0, (1.0 if audience == "tier1" else 0.7)
    k = views / 1000 * monetized_share * f
    return {"views": views, "niche": niche, "shorts": shorts, "audience": audience,
            "rpm_range_usd": (round(lo * f, 2), round(hi * f, 2)),
            "estimate_low_usd": round(k * lo, 2), "estimate_high_usd": round(k * hi, 2)}


def channel_monthly(median_views: float, uploads_per_month: float, **kw) -> dict:
    est = estimate(int(median_views * uploads_per_month), **kw)
    est["basis"] = f"{median_views:,.0f} median views × {uploads_per_month} uploads/month"
    return est
