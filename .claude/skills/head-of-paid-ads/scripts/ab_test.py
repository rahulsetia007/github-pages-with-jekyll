#!/usr/bin/env python3
"""A/B test maths for Google Ads. Standard library only.

compare --control CLICKS CONVERSIONS COST --variant CLICKS CONVERSIONS COST
size    --rate BASE_CONVERSION_RATE --lift RELATIVE_LIFT   (e.g. --rate 0.05 --lift 0.2)
"""
import argparse
import math
from statistics import NormalDist

N = NormalDist()


def sample_size(p1, p2, alpha=0.05, power=0.8):
    """Clicks needed per arm, two-sided."""
    za, zb = N.inv_cdf(1 - alpha / 2), N.inv_cdf(power)
    return math.ceil((za + zb) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2)) / (p1 - p2) ** 2)


def compare(control, variant, alpha=0.05):
    (n1, c1, s1), (n2, c2, s2) = control, variant
    p1, p2 = c1 / n1, c2 / n2
    pooled = (c1 + c2) / (n1 + n2)
    se0 = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    p_value = 2 * (1 - N.cdf(abs(p2 - p1) / se0)) if se0 else 1.0
    margin = N.inv_cdf(1 - alpha / 2) * math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    return p1, p2, p_value, (p2 - p1 - margin, p2 - p1 + margin)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--alpha", type=float, default=0.05)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("compare")
    for arm in ("--control", "--variant"):
        c.add_argument(arm, nargs=3, type=float, required=True, metavar=("CLICKS", "CONVERSIONS", "COST"))
    s = sub.add_parser("size")
    s.add_argument("--rate", type=float, required=True)
    s.add_argument("--lift", type=float, required=True)
    a = ap.parse_args()
    if not 0 < a.alpha < 1:
        ap.error("alpha must be between 0 and 1")

    if a.cmd == "size":
        p2 = a.rate * (1 + a.lift)
        if not (0 < a.rate < 1 and 0 < p2 < 1) or a.lift == 0:
            ap.error("rates must be between 0 and 1 (5% is 0.05), and lift not zero")
        n = sample_size(a.rate, p2, a.alpha)
        print(f"Clicks per arm: {n:,}  (total {2 * n:,}; {a.rate:.2%} -> {p2:.2%}, 80% power)")
        return

    for n, conv, cost in (a.control, a.variant):
        if n <= 0 or not 0 <= conv <= n or cost < 0:
            ap.error("need clicks > 0, conversions between 0 and clicks, cost >= 0")
    p1, p2, pv, (lo, hi) = compare(a.control, a.variant, a.alpha)
    for name, rate, (_, conv, cost) in (("Control", p1, a.control), ("Variant", p2, a.variant)):
        print(f"{name}: conversion rate {rate:.2%}, CPA {f'{cost / conv:,.2f}' if conv else 'n/a (no conversions)'}")
    if a.control[1] and a.variant[1]:
        cpa1, cpa2 = a.control[2] / a.control[1], a.variant[2] / a.variant[1]
        if cpa1:
            print(f"CPA change: {cpa2 / cpa1 - 1:+.1%}")
    print(f"Conversion rate difference: {p2 - p1:+.2%} points ({1 - a.alpha:.0%} CI {lo:+.2%} to {hi:+.2%})")
    print(f"p-value: {pv:.4f} -> {'significant' if pv < a.alpha else 'NOT significant'} at {a.alpha}")
    if min(a.control[1], a.variant[1]) < 15:
        print("WARNING: under 15 conversions in an arm; treat as directional only")
    if pv >= a.alpha and p1 != p2 and 0 < p1 < 1 and 0 < p2 < 1:
        print(f"Clicks per arm to confirm a difference this size: {sample_size(p1, p2, a.alpha):,}")


if __name__ == "__main__":
    main()
