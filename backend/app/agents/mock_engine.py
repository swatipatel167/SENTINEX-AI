"""Deterministic Analytical Risk Engine for mock mode & safe LLM fallback.

Computes dynamic probabilities, INR exposures, health scores, cross-functional
supplier -> inventory -> sales -> finance -> customer_signals cascade chains,
and concrete recommendations directly from the submitted 5-domain signals.
"""
from datetime import datetime, timezone
import math
from typing import Any


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _ts() -> str:
    return datetime.now(timezone.utc).isoformat()


def _severity(prob: int) -> str:
    if prob >= 75:
        return "HIGH"
    if prob >= 45:
        return "MEDIUM"
    return "LOW"


def _compute_pearson_trend(series: list[dict[str, Any]] | None) -> float | None:
    """Computes Pearson r of weekly actual_lakhs against time index when >= 3 points exist."""
    if not series or len(series) < 3:
        return None
    ys = [float(pt.get("actual_lakhs", 0)) for pt in series]
    xs = [float(i + 1) for i in range(len(ys))]
    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    den_x = sum((x - mean_x) ** 2 for x in xs)
    den_y = sum((y - mean_y) ** 2 for y in ys)
    denom = math.sqrt(den_x * den_y)
    if denom == 0:
        return None
    return round(num / denom, 2)


def analyze_supplier(signals: dict[str, Any]) -> dict[str, Any]:
    s = signals.get("supplier")
    if not s:
        return {"skipped": True, "agent": "supplier_agent", "summary": "Supplier domain omitted from payload."}

    lead_time = float(s.get("avg_lead_time_days", 0))
    drift = float(s.get("lead_time_drift_days", 0))
    otd = float(s.get("on_time_delivery_pct", 95))
    vendors = int(s.get("vendor_count", 0))

    prob = int(round(_clamp(22 + drift * 6.2 + max(0.0, 92 - otd) * 0.9, 12, 97)))
    impact_inr = round(max(18000.0, drift * 12500.0 + max(0.0, 95 - otd) * 2100.0), 0)
    horizon = "Next 7–12 days" if drift >= 4 else "Next 14–21 days"

    return {
        "skipped": False,
        "agent": "supplier_agent",
        "domain": "supplier",
        "title": "Supplier Delay" if drift >= 2.0 else "Minor Lead-Time Variance",
        "department": "Procurement & Logistics",
        "severity": _severity(prob),
        "probability_pct": prob,
        "impact_amount_inr": impact_inr,
        "impact_summary": f"₹{impact_inr:,.0f} working-capital / fulfillment drag",
        "forecast_horizon": horizon,
        "metrics": {
            "vendor_count": vendors,
            "avg_lead_time_days": lead_time,
            "lead_time_drift_days": drift,
            "on_time_delivery_pct": otd,
        },
        "contributing_signals": [
            f"+{drift:.1f} days lead-time drift above contractual baseline",
            f"On-time delivery at {otd:.1f}% across {vendors} active vendors",
            f"Average replenishment cycle currently {lead_time:.1f} days",
        ],
        "summary": (
            f"Inbound lead-time drift of +{drift:.1f}d with {otd:.1f}% OTD signals elevated "
            f"replenishment risk for downstream inventory cover."
        ),
        "timestamp": _ts(),
    }


def analyze_inventory(signals: dict[str, Any], supplier_findings: dict[str, Any]) -> dict[str, Any]:
    inv = signals.get("inventory")
    if not inv:
        return {"skipped": True, "agent": "inventory_agent", "summary": "Inventory domain omitted from payload."}

    cover = float(inv.get("stock_cover_days", 15))
    low_skus = int(inv.get("low_stock_skus", 0))
    total_skus = max(1, int(inv.get("total_active_skus", 1)))
    low_ratio = low_skus / total_skus

    upstream_active = not supplier_findings.get("skipped", True)
    upstream_drift = float(supplier_findings.get("metrics", {}).get("lead_time_drift_days", 0)) if upstream_active else 0.0
    upstream_prob = float(supplier_findings.get("probability_pct", 0)) if upstream_active else 0.0

    cover_pressure = max(0.0, 14.0 - cover) * 4.6
    drift_amp = upstream_drift * 3.1 + upstream_prob * 0.08
    prob = int(round(_clamp(18 + cover_pressure + drift_amp + low_ratio * 28, 10, 98)))

    impact_inr = round(max(25000.0, max(0.0, 12.0 - cover) * 16500.0 + low_skus * 2800.0 + upstream_drift * 4500.0), 0)
    horizon = "Next 5–9 days" if cover <= 6 else "Next 10–18 days"

    signals_list = [
        f"{cover:.1f} days of stock cover remaining across active warehouse buffer",
        f"{low_skus} of {total_skus} active SKUs ({low_ratio * 100:.1f}%) below reorder threshold",
    ]
    if upstream_active:
        signals_list.append(
            f"Upstream supplier propagation: +{upstream_drift:.1f}d drift ({int(upstream_prob)}% supplier risk)"
        )

    return {
        "skipped": False,
        "agent": "inventory_agent",
        "domain": "inventory",
        "title": "Inventory Shortage" if cover <= 8 else "Stock Buffer Tightening",
        "department": "Inventory & Warehouse",
        "severity": _severity(prob),
        "probability_pct": prob,
        "impact_amount_inr": impact_inr,
        "impact_summary": f"₹{impact_inr / 100000:.2f} Lakhs projected lost sales",
        "forecast_horizon": horizon,
        "metrics": {
            "stock_cover_days": cover,
            "low_stock_skus": low_skus,
            "total_active_skus": total_skus,
            "low_stock_ratio_pct": round(low_ratio * 100, 1),
            "upstream_supplier_drift_days": upstream_drift,
        },
        "contributing_signals": signals_list,
        "summary": (
            f"With {cover:.1f}d stock cover and {low_skus} low-stock SKUs"
            f"{f' compounded by +{upstream_drift:.1f}d supplier drift' if upstream_active else ''}, "
            f"stock-out risk intensifies over the {horizon.lower()}."
        ),
        "timestamp": _ts(),
    }


def analyze_sales(signals: dict[str, Any], inventory_findings: dict[str, Any]) -> dict[str, Any]:
    sal = signals.get("sales")
    if not sal:
        return {"skipped": True, "agent": "sales_agent", "summary": "Sales domain omitted from payload."}

    actual = float(sal.get("weekly_actual_revenue_inr", 0))
    baseline = max(1.0, float(sal.get("weekly_baseline_revenue_inr", actual or 1)))
    order_change = float(sal.get("order_change_pct", 0))
    unfulfilled = int(sal.get("unfulfilled_orders", 0))

    rev_gap_pct = max(0.0, (baseline - actual) / baseline * 100.0)
    order_drop = max(0.0, -order_change)
    inv_active = not inventory_findings.get("skipped", True)
    inv_prob = float(inventory_findings.get("probability_pct", 0)) if inv_active else 0.0
    inv_cover = float(inventory_findings.get("metrics", {}).get("stock_cover_days", 0)) if inv_active else 0.0

    prob = int(
        round(
            _clamp(
                16 + rev_gap_pct * 2.0 + order_drop * 1.4 + min(unfulfilled, 80) * 0.4 + inv_prob * 0.2,
                10,
                96,
            )
        )
    )
    weekly_compression = max(0.0, baseline - actual)
    inv_drag = float(inventory_findings.get("impact_amount_inr", 0)) * 0.12 if inv_active else 0.0
    impact_inr = round(max(20000.0, (weekly_compression if weekly_compression > 0 else unfulfilled * 2900.0) + inv_drag), 0)

    signals_list = [
        f"Orders shifted {order_change:+.1f}% vs prior baseline run-rate",
        f"{unfulfilled} unfulfilled orders pending allocation",
        f"Weekly actual ₹{actual / 100000:.2f}L vs baseline ₹{baseline / 100000:.2f}L",
    ]
    if inv_active:
        signals_list.append(
            f"Upstream inventory propagation: {inv_cover:.1f}d cover ({int(inv_prob)}% shortage risk)"
        )

    return {
        "skipped": False,
        "agent": "sales_agent",
        "domain": "sales",
        "title": "Revenue Decline" if order_drop >= 5 or rev_gap_pct >= 5 else "Sales Velocity Drift",
        "department": "Sales & Revenue",
        "severity": _severity(prob),
        "probability_pct": prob,
        "impact_amount_inr": impact_inr,
        "impact_summary": f"₹{impact_inr / 100000:.2f} Lakhs weekly run-rate compression",
        "forecast_horizon": "Next 14 days",
        "metrics": {
            "weekly_actual_revenue_inr": actual,
            "weekly_baseline_revenue_inr": baseline,
            "order_change_pct": order_change,
            "unfulfilled_orders": unfulfilled,
            "upstream_inventory_prob_pct": int(inv_prob),
        },
        "contributing_signals": signals_list,
        "summary": (
            f"Order velocity at {order_change:+.1f}% with {unfulfilled} unfulfilled orders "
            f"creates ₹{impact_inr / 100000:.2f}L weekly run-rate compression."
        ),
        "timestamp": _ts(),
    }


def analyze_finance(
    signals: dict[str, Any],
    sales_findings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    fin = signals.get("finance")
    if not fin:
        return {"skipped": True, "agent": "finance_agent", "summary": "Finance domain omitted from payload."}

    overdue = float(fin.get("receivables_overdue_inr", 0))
    lag = float(fin.get("collection_lag_days", 0))
    cash_gap = float(fin.get("cash_gap_inr", 0))

    sales_f = sales_findings or {"skipped": True}
    sales_active = not sales_f.get("skipped", True)
    sales_prob = float(sales_f.get("probability_pct", 0)) if sales_active else 0.0
    unfulfilled = int(sales_f.get("metrics", {}).get("unfulfilled_orders", 0)) if sales_active else 0

    sales_amp = sales_prob * 0.22 + min(unfulfilled, 60) * 0.12
    prob = int(
        round(
            _clamp(
                11 + lag * 1.45 + (overdue / 100000.0) * 6.0 + (cash_gap / 100000.0) * 4.5 + sales_amp,
                10,
                95,
            )
        )
    )
    sales_billing_drag = float(sales_f.get("impact_amount_inr", 0)) * 0.15 if sales_active else 0.0
    impact_inr = round(max(15000.0, (cash_gap if cash_gap > 0 else overdue * 0.45) + sales_billing_drag), 0)

    signals_list = [
        f"₹{overdue / 100000:.2f}L in overdue receivables beyond agreed terms",
        f"Average collection lag expanded to {lag:.0f} days",
        f"Projected working-capital gap of ₹{cash_gap / 100000:.2f}L",
    ]
    if sales_active:
        signals_list.append(
            f"Upstream sales propagation: {unfulfilled} unfulfilled orders delaying invoice conversion"
        )

    return {
        "skipped": False,
        "agent": "finance_agent",
        "domain": "finance",
        "title": "Receivables Collection Lag" if lag >= 10 else "Working-Capital Drift",
        "department": "Finance & Treasury",
        "severity": _severity(prob),
        "probability_pct": prob,
        "impact_amount_inr": impact_inr,
        "impact_summary": f"₹{impact_inr / 100000:.2f} Lakhs cash-flow timing gap",
        "forecast_horizon": "Next 15–30 days",
        "metrics": {
            "receivables_overdue_inr": overdue,
            "collection_lag_days": lag,
            "cash_gap_inr": cash_gap,
            "upstream_sales_prob_pct": int(sales_prob),
        },
        "contributing_signals": signals_list,
        "summary": (
            f"Collection lag of {lag:.0f} days with ₹{overdue / 100000:.2f}L overdue "
            f"pressures liquidity and procurement flexibility."
        ),
        "timestamp": _ts(),
    }


def analyze_customer_signals(
    signals: dict[str, Any],
    sales_findings: dict[str, Any],
    supplier_findings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """5th operational risk domain (CSAT, tickets, churn, LTV). Distinct from client_accounts."""
    cust = signals.get("customer_signals")
    if not cust:
        return {"skipped": True, "agent": "customer_agent", "summary": "Customer signals domain omitted."}

    csat = float(cust.get("csat_score", 85))
    tickets = int(cust.get("open_tickets", 0))
    churn_pct = float(cust.get("churn_risk_pct", 0))
    ltv_risk = float(cust.get("ltv_at_risk_inr", 0))

    sales_active = not sales_findings.get("skipped", True)
    unfulfilled = int(sales_findings.get("metrics", {}).get("unfulfilled_orders", 0)) if sales_active else 0
    sup_f = supplier_findings or {"skipped": True}
    sup_active = not sup_f.get("skipped", True)
    sup_drift = float(sup_f.get("metrics", {}).get("lead_time_drift_days", 0)) if sup_active else 0.0

    prob = int(
        round(
            _clamp(
                14
                + max(0.0, 90 - csat) * 1.4
                + churn_pct * 1.05
                + tickets * 0.78
                + min(unfulfilled, 50) * 0.28
                + sup_drift * 1.25,
                10,
                96,
            )
        )
    )
    service_drag = (unfulfilled * 350.0 if sales_active else 0.0) + (sup_drift * 1800.0 if sup_active else 0.0)
    impact_inr = round(max(12000.0, ltv_risk + service_drag), 0)

    signals_list = [
        f"CSAT score tracking at {csat:.1f}/100 with {tickets} open escalations",
        f"Estimated churn risk signal at {churn_pct:.1f}%",
        f"₹{ltv_risk:,.0f} recurring customer lifetime value exposed",
    ]
    if sales_active or sup_active:
        signals_list.append(
            f"Upstream fulfillment propagation: {unfulfilled} unfulfilled orders, +{sup_drift:.1f}d supplier drift"
        )

    return {
        "skipped": False,
        "agent": "customer_agent",
        "domain": "customer_signals",
        "title": "Customer Churn" if prob >= 50 else "Service Sentiment Drift",
        "department": "Customer Success",
        "severity": _severity(prob),
        "probability_pct": prob,
        "impact_amount_inr": impact_inr,
        "impact_summary": f"₹{impact_inr:,.0f} recurring LTV at risk",
        "forecast_horizon": "Next 21 days",
        "metrics": {
            "csat_score": csat,
            "open_tickets": tickets,
            "churn_risk_pct": churn_pct,
            "ltv_at_risk_inr": ltv_risk,
            "upstream_unfulfilled_orders": unfulfilled,
            "upstream_supplier_drift_days": sup_drift,
        },
        "contributing_signals": signals_list,
        "summary": (
            f"CSAT at {csat:.1f}/100 and {tickets} active escalations point to "
            f"₹{impact_inr:,.0f} recurring LTV exposure over the next 21 days."
        ),
        "timestamp": _ts(),
    }


def build_causal_chain(
    supplier_f: dict[str, Any],
    inventory_f: dict[str, Any],
    sales_f: dict[str, Any],
    finance_f: dict[str, Any],
    customer_f: dict[str, Any],
    revenue_at_risk_lakhs: float,
) -> list[dict[str, Any]]:
    """Constructs causal propagation chain strictly from active (non-skipped) domains."""
    chain: list[dict[str, Any]] = []

    if not supplier_f.get("skipped", True):
        sup_drift = float(supplier_f.get("metrics", {}).get("lead_time_drift_days", 0))
        chain.append(
            {
                "step": len(chain) + 1,
                "node": "Supplier Delay" if sup_drift >= 2 else "Supplier Variance",
                "domain": "supplier",
                "metric": f"+{sup_drift:.1f}d lead-time drift",
                "status": supplier_f.get("severity", "LOW"),
            }
        )
    if not inventory_f.get("skipped", True):
        inv_cover = float(inventory_f.get("metrics", {}).get("stock_cover_days", 0))
        chain.append(
            {
                "step": len(chain) + 1,
                "node": "Inventory Shortage" if inv_cover <= 8 else "Stock Buffer Tightening",
                "domain": "inventory",
                "metric": f"{inv_cover:.1f}d stock cover",
                "status": inventory_f.get("severity", "LOW"),
            }
        )
    if not sales_f.get("skipped", True):
        unfulfilled = int(sales_f.get("metrics", {}).get("unfulfilled_orders", 0))
        chain.append(
            {
                "step": len(chain) + 1,
                "node": "Missed Sales",
                "domain": "sales",
                "metric": f"{unfulfilled} unfulfilled orders (₹{revenue_at_risk_lakhs:.2f}L exposure)",
                "status": sales_f.get("severity", "LOW"),
            }
        )
    if not finance_f.get("skipped", True):
        lag = float(finance_f.get("metrics", {}).get("collection_lag_days", 0))
        chain.append(
            {
                "step": len(chain) + 1,
                "node": "Cash-Flow Pressure",
                "domain": "finance",
                "metric": f"{lag:.0f}d collection lag",
                "status": finance_f.get("severity", "LOW"),
            }
        )
    if not customer_f.get("skipped", True):
        churn_pct = float(customer_f.get("metrics", {}).get("churn_risk_pct", 0))
        chain.append(
            {
                "step": len(chain) + 1,
                "node": "Churn Pressure",
                "domain": "customer_signals",
                "metric": f"{churn_pct:.1f}% churn signal",
                "status": customer_f.get("severity", "LOW"),
            }
        )

    return chain


def orchestrate_risks(
    supplier_f: dict[str, Any],
    inventory_f: dict[str, Any],
    sales_f: dict[str, Any],
    finance_f: dict[str, Any],
    customer_f: dict[str, Any],
    custom_instruction: str | None = None,
    weekly_revenue_series: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    active_findings = [
        f for f in [supplier_f, inventory_f, sales_f, finance_f, customer_f] if not f.get("skipped", True)
    ]

    sup_drift = float(supplier_f.get("metrics", {}).get("lead_time_drift_days", 0)) if not supplier_f.get("skipped", True) else 0.0
    sup_lt = float(supplier_f.get("metrics", {}).get("avg_lead_time_days", 0)) if not supplier_f.get("skipped", True) else 0.0
    inv_cover = float(inventory_f.get("metrics", {}).get("stock_cover_days", 0)) if not inventory_f.get("skipped", True) else 0.0
    unfulfilled = int(sales_f.get("metrics", {}).get("unfulfilled_orders", 0)) if not sales_f.get("skipped", True) else 0
    order_chg = float(sales_f.get("metrics", {}).get("order_change_pct", 0)) if not sales_f.get("skipped", True) else 0.0

    # Correlated 14-day exposure (discounted tail avoids naive double counting of cascading risks)
    raw_impacts = sorted([float(f.get("impact_amount_inr", 0)) for f in active_findings], reverse=True)
    if raw_impacts:
        primary = raw_impacts[0]
        overlap_tail = sum(x * 0.42 for x in raw_impacts[1:4])
        revenue_at_risk_lakhs = round((primary + overlap_tail) / 100000.0, 2)
    else:
        revenue_at_risk_lakhs = 0.0

    # Health Score 0–100 (weighted penalty from active specialist probabilities)
    if active_findings:
        avg_prob = sum(f["probability_pct"] for f in active_findings) / len(active_findings)
        high_count = sum(1 for f in active_findings if f["severity"] == "HIGH")
        health_score = int(round(_clamp(100 - avg_prob * 0.34 - high_count * 3.8 + 8, 28, 96)))
    else:
        health_score = 90

    health_delta = round(_clamp((health_score - 82.0) * 0.35 - 1.2, -12.0, 8.0), 1)

    primary_chain = build_causal_chain(
        supplier_f, inventory_f, sales_f, finance_f, customer_f, revenue_at_risk_lakhs
    )

    risk_items: list[dict[str, Any]] = []
    for f in sorted(active_findings, key=lambda x: x["probability_pct"], reverse=True):
        risk_items.append(
            {
                "title": f["title"],
                "domain": f["domain"],
                "department": f["department"],
                "severity": f["severity"],
                "probability_pct": f["probability_pct"],
                "impact_amount_inr": f["impact_amount_inr"],
                "impact_summary": f["impact_summary"],
                "forecast_horizon": f["forecast_horizon"],
                "contributing_signals": f["contributing_signals"],
                "cascade_chain": primary_chain,
            }
        )

    # Generate concrete, prioritized recommendations tied to active findings
    recommendations: list[dict[str, Any]] = []
    if not inventory_f.get("skipped", True):
        inv_imp = float(inventory_f["impact_amount_inr"])
        recommendations.extend(
            [
                {
                    "title": "Trigger expedited reorder on top fast-moving low-stock SKUs",
                    "rationale": f"Stock cover is {inv_cover:.1f} days with upstream drift compounding stock-out exposure.",
                    "suggested_action": "Issue split PO to secondary approved supplier for 7-day bridge buffer on critical SKUs.",
                    "owner_role": "Inventory Lead",
                    "priority": "HIGH" if inventory_f["severity"] == "HIGH" else "MEDIUM",
                    "estimated_protected_inr": round(inv_imp * 0.62, 0),
                    "domain": "inventory",
                },
                {
                    "title": "Rebalance warehouse safety-stock thresholds dynamically",
                    "rationale": "Static reorder points understate replenishment risk during supplier drift.",
                    "suggested_action": f"Increase reorder buffer by +{max(2, round(sup_drift))} days on Tier-A SKUs until OTD recovers above 92%.",
                    "owner_role": "Operations Manager",
                    "priority": "MEDIUM",
                    "estimated_protected_inr": round(inv_imp * 0.25, 0),
                    "domain": "inventory",
                },
            ]
        )
    if not supplier_f.get("skipped", True):
        sup_imp = float(supplier_f["impact_amount_inr"])
        recommendations.extend(
            [
                {
                    "title": "Escalate SLA variance with delayed primary vendor",
                    "rationale": f"Lead-time drift is +{sup_drift:.1f} days beyond baseline schedule.",
                    "suggested_action": "Request committed dispatch calendar and divert 25% of next PO to backup vendor.",
                    "owner_role": "Procurement Head",
                    "priority": "HIGH" if sup_drift >= 5 else "MEDIUM",
                    "estimated_protected_inr": round(sup_imp * 0.55, 0),
                    "domain": "supplier",
                },
                {
                    "title": "Pre-qualify regional backup supplier for top 10 SKUs",
                    "rationale": "Reduces single-lane delay amplification across downstream orders.",
                    "suggested_action": "Shortlist two regional vendors with <= 4-day emergency dispatch capacity.",
                    "owner_role": "Procurement Head",
                    "priority": "LOW",
                    "estimated_protected_inr": round(sup_imp * 0.3, 0),
                    "domain": "supplier",
                },
            ]
        )
    if not sales_f.get("skipped", True):
        sal_imp = float(sales_f["impact_amount_inr"])
        recommendations.extend(
            [
                {
                    "title": "Prioritize allocation for high-margin backordered accounts",
                    "rationale": f"{unfulfilled} unfulfilled orders and {order_chg:+.1f}% velocity shift threaten weekly revenue.",
                    "suggested_action": "Reserve incoming bridge stock for top-decile LTV accounts and offer partial shipment updates.",
                    "owner_role": "Sales Director",
                    "priority": "HIGH" if sales_f["severity"] == "HIGH" else "MEDIUM",
                    "estimated_protected_inr": round(sal_imp * 0.58, 0),
                    "domain": "sales",
                },
                {
                    "title": "Launch substitute SKU cross-sell script for sales reps",
                    "rationale": "Redirects demand away from constrained inventory lines.",
                    "suggested_action": "Share approved equivalent SKU matrix with inside sales and wholesale reps today.",
                    "owner_role": "Sales Operations",
                    "priority": "MEDIUM",
                    "estimated_protected_inr": round(sal_imp * 0.28, 0),
                    "domain": "sales",
                },
            ]
        )
    if not finance_f.get("skipped", True):
        fin_imp = float(finance_f["impact_amount_inr"])
        recommendations.extend(
            [
                {
                    "title": "Run targeted AR follow-up sprint on 30+ day overdue invoices",
                    "rationale": "Overdue receivables and collection lag widen the working-capital gap.",
                    "suggested_action": "Offer a 1% early-settlement incentive for top 5 overdue accounts paying within 72 hours.",
                    "owner_role": "Finance Controller",
                    "priority": "MEDIUM",
                    "estimated_protected_inr": round(fin_imp * 0.5, 0),
                    "domain": "finance",
                },
                {
                    "title": "Negotiate 10-day payable window cushion for bridge POs",
                    "rationale": "Protects cash runway while expedited stock replenishes.",
                    "suggested_action": "Align payment milestones on emergency reorders with expected receivable collections.",
                    "owner_role": "Finance Controller",
                    "priority": "MEDIUM",
                    "estimated_protected_inr": round(fin_imp * 0.3, 0),
                    "domain": "finance",
                },
            ]
        )
    if not customer_f.get("skipped", True):
        cust_imp = float(customer_f["impact_amount_inr"])
        recommendations.extend(
            [
                {
                    "title": "Send proactive ETA notices to impacted repeat buyers",
                    "rationale": "Transparent delay communication significantly lowers avoidable churn escalations.",
                    "suggested_action": "Trigger automated WhatsApp/email ETA briefings for accounts tied to open tickets.",
                    "owner_role": "Customer Success Lead",
                    "priority": "MEDIUM",
                    "estimated_protected_inr": round(cust_imp * 0.6, 0),
                    "domain": "customer_signals",
                },
                {
                    "title": "Fast-track resolution of top open service escalations",
                    "rationale": "Reduces CSAT erosion during supply-chain compression.",
                    "suggested_action": "Assign senior support owner to clear aging tickets > 48h with service credit guardrails.",
                    "owner_role": "Customer Success Lead",
                    "priority": "LOW",
                    "estimated_protected_inr": round(cust_imp * 0.25, 0),
                    "domain": "customer_signals",
                },
            ]
        )

    if custom_instruction:
        recommendations.append(
            {
                "title": "Owner-requested review focus",
                "rationale": f"Custom instruction attached during dispatch: {custom_instruction[:140]}",
                "suggested_action": "Validate operational assumptions in weekly leadership huddle before closing run.",
                "owner_role": "Platform Owner",
                "priority": "MEDIUM",
                "estimated_protected_inr": 0.0,
                "domain": "orchestrator",
            }
        )

    chain_text = " → ".join(f"{n['node']} ({n['metric']})" for n in primary_chain) or "No active domains"
    exec_summary = (
        f"Synthesized {len(active_findings)} active risk domain(s). "
        f"Propagation path: {chain_text}. "
        f"Correlated 14-day exposure: ₹{revenue_at_risk_lakhs:.2f}L."
    )

    pearson_r = _compute_pearson_trend(weekly_revenue_series)
    coverage_ratio = len(active_findings) / 5.0
    confidence_pct = int(round(_clamp(55 + coverage_ratio * 35 + (5 if pearson_r is not None else 0), 55, 95)))
    lag_days = max(1, int(round(sup_lt + sup_drift))) if (sup_lt + sup_drift) > 0 else 14

    return {
        "health_score": health_score,
        "health_delta": health_delta,
        "revenue_at_risk_lakhs": revenue_at_risk_lakhs,
        "exposure_window_days": 14,
        "correlated_chains": [primary_chain] if primary_chain else [],
        "risk_items": risk_items,
        "recommendations": recommendations,
        "executive_summary": exec_summary,
        "correlation_meta": {
            "confidence_pct": confidence_pct,
            "lag_days": lag_days,
            "pearson_r": pearson_r,
            "propagation_links": max(0, len(primary_chain) - 1),
            "active_domains": len(active_findings),
            "simulated": True,
        },
    }
