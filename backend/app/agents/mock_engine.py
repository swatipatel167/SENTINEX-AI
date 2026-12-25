"""Deterministic Analytical Risk Engine for AGENT_MODE=mock.

Computes dynamic probabilities, INR exposures, health scores, cross-functional
cascade chains, and concrete recommendations directly from the submitted
5-domain operational signal values. Zero external API keys required.
"""
from datetime import datetime, timezone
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


def analyze_supplier(signals: dict[str, Any]) -> dict[str, Any]:
    s = signals.get("supplier")
    if not s:
        return {"skipped": True, "agent": "supplier_agent", "summary": "Supplier domain omitted from payload."}

    lead_time = float(s.get("avg_lead_time_days", 0))
    drift = float(s.get("lead_time_drift_days", 0))
    otd = float(s.get("on_time_delivery_pct", 95))
    vendors = int(s.get("vendor_count", 0))

    # Dynamic probability responds strongly to lead_time_drift & on-time delivery drop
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

    upstream_drift = float(supplier_findings.get("metrics", {}).get("lead_time_drift_days", 0))
    # Stock cover shortfall + supplier drift amplification
    cover_pressure = max(0.0, 14.0 - cover) * 4.8
    drift_amp = upstream_drift * 3.1
    prob = int(round(_clamp(20 + cover_pressure + drift_amp + low_ratio * 28, 10, 98)))

    impact_inr = round(max(25000.0, max(0.0, 12.0 - cover) * 16500.0 + low_skus * 2800.0), 0)
    horizon = "Next 5–9 days" if cover <= 6 else "Next 10–18 days"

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
        },
        "contributing_signals": [
            f"{cover:.1f} days of stock cover remaining across active warehouse buffer",
            f"{low_skus} of {total_skus} active SKUs ({low_ratio * 100:.1f}%) below reorder threshold",
            f"Upstream supplier drift amplification: +{upstream_drift:.1f} days",
        ],
        "summary": (
            f"With {cover:.1f}d stock cover and {low_skus} low-stock SKUs, "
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
    inv_prob = float(inventory_findings.get("probability_pct", 30))

    prob = int(round(_clamp(18 + rev_gap_pct * 2.1 + order_drop * 1.45 + min(unfulfilled, 80) * 0.42 + inv_prob * 0.14, 10, 96)))
    weekly_compression = max(0.0, baseline - actual)
    impact_inr = round(max(20000.0, weekly_compression if weekly_compression > 0 else unfulfilled * 2900.0), 0)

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
        },
        "contributing_signals": [
            f"Orders shifted {order_change:+.1f}% vs prior baseline run-rate",
            f"{unfulfilled} unfulfilled orders pending allocation",
            f"Weekly actual ₹{actual / 100000:.2f}L vs baseline ₹{baseline / 100000:.2f}L",
        ],
        "summary": (
            f"Order velocity at {order_change:+.1f}% with {unfulfilled} unfulfilled orders "
            f"creates ₹{impact_inr / 100000:.2f}L weekly run-rate compression."
        ),
        "timestamp": _ts(),
    }


def analyze_finance(signals: dict[str, Any]) -> dict[str, Any]:
    fin = signals.get("finance")
    if not fin:
        return {"skipped": True, "agent": "finance_agent", "summary": "Finance domain omitted from payload."}

    overdue = float(fin.get("receivables_overdue_inr", 0))
    lag = float(fin.get("collection_lag_days", 0))
    cash_gap = float(fin.get("cash_gap_inr", 0))

    prob = int(round(_clamp(18 + lag * 1.55 + (overdue / 100000.0) * 6.5 + (cash_gap / 100000.0) * 5.0, 10, 94)))
    impact_inr = round(max(15000.0, cash_gap if cash_gap > 0 else overdue * 0.45), 0)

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
        },
        "contributing_signals": [
            f"₹{overdue / 100000:.2f}L in overdue receivables beyond agreed terms",
            f"Average collection lag expanded to {lag:.0f} days",
            f"Projected working-capital gap of ₹{cash_gap / 100000:.2f}L",
        ],
        "summary": (
            f"Collection lag of {lag:.0f} days with ₹{overdue / 100000:.2f}L overdue "
            f"pressures liquidity and procurement flexibility."
        ),
        "timestamp": _ts(),
    }


def analyze_customer_signals(signals: dict[str, Any], sales_findings: dict[str, Any]) -> dict[str, Any]:
    """5th operational risk domain (CSAT, tickets, churn, LTV). Distinct from client_accounts."""
    cust = signals.get("customer_signals")
    if not cust:
        return {"skipped": True, "agent": "customer_agent", "summary": "Customer signals domain omitted."}

    csat = float(cust.get("csat_score", 85))
    tickets = int(cust.get("open_tickets", 0))
    churn_pct = float(cust.get("churn_risk_pct", 0))
    ltv_risk = float(cust.get("ltv_at_risk_inr", 0))
    unfulfilled = int(sales_findings.get("metrics", {}).get("unfulfilled_orders", 0))

    prob = int(round(_clamp(16 + max(0.0, 90 - csat) * 1.45 + churn_pct * 1.1 + tickets * 0.8 + min(unfulfilled, 50) * 0.25, 10, 95)))
    impact_inr = round(max(12000.0, ltv_risk), 0)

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
        },
        "contributing_signals": [
            f"CSAT score tracking at {csat:.1f}/100 with {tickets} open escalations",
            f"Estimated churn risk signal at {churn_pct:.1f}%",
            f"₹{ltv_risk:,.0f} recurring customer lifetime value exposed",
        ],
        "summary": (
            f"CSAT at {csat:.1f}/100 and {tickets} active escalations point to "
            f"₹{ltv_risk:,.0f} recurring LTV exposure over the next 21 days."
        ),
        "timestamp": _ts(),
    }


def orchestrate_risks(
    supplier_f: dict[str, Any],
    inventory_f: dict[str, Any],
    sales_f: dict[str, Any],
    finance_f: dict[str, Any],
    customer_f: dict[str, Any],
    custom_instruction: str | None = None,
) -> dict[str, Any]:
    active_findings = [
        f for f in [supplier_f, inventory_f, sales_f, finance_f, customer_f] if not f.get("skipped")
    ]

    # Build primary causal cascade chain dynamically from actual signal values
    sup_drift = float(supplier_f.get("metrics", {}).get("lead_time_drift_days", 0))
    inv_cover = float(inventory_f.get("metrics", {}).get("stock_cover_days", 0))
    unfulfilled = int(sales_f.get("metrics", {}).get("unfulfilled_orders", 0))
    order_chg = float(sales_f.get("metrics", {}).get("order_change_pct", 0))
    churn_pct = float(customer_f.get("metrics", {}).get("churn_risk_pct", 0))

    # Correlated 14-day exposure (NOT naive sum because cascading risks overlap!)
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

    primary_chain = [
        {
            "step": 1,
            "node": "Supplier Delay",
            "domain": "supplier",
            "metric": f"+{sup_drift:.1f}d lead-time drift",
            "status": supplier_f.get("severity", "LOW"),
        },
        {
            "step": 2,
            "node": "Inventory Shortage",
            "domain": "inventory",
            "metric": f"{inv_cover:.1f}d stock cover",
            "status": inventory_f.get("severity", "LOW"),
        },
        {
            "step": 3,
            "node": "Missed Sales",
            "domain": "sales",
            "metric": f"{unfulfilled} unfulfilled orders",
            "status": sales_f.get("severity", "LOW"),
        },
        {
            "step": 4,
            "node": "Revenue Decline",
            "domain": "sales",
            "metric": f"₹{revenue_at_risk_lakhs:.2f}L exposure",
            "status": "HIGH" if revenue_at_risk_lakhs >= 3.0 else "MEDIUM",
        },
    ]
    if churn_pct >= 8 and not customer_f.get("skipped"):
        primary_chain.append(
            {
                "step": 5,
                "node": "Churn Pressure",
                "domain": "customer_signals",
                "metric": f"{churn_pct:.1f}% churn signal",
                "status": customer_f.get("severity", "MEDIUM"),
            }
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

    # Always include a subtle Low-severity operational drift signal when supplier & inventory are active
    if not supplier_f.get("skipped") and len(risk_items) == 5:
        pkg_impact = round(max(14000.0, sup_drift * 3400.0), 0)
        risk_items.append(
            {
                "title": "Packaging Cost Drift",
                "domain": "supplier",
                "department": "Procurement & Ops",
                "severity": "LOW",
                "probability_pct": int(_clamp(20 + sup_drift * 1.7, 18, 40)),
                "impact_amount_inr": pkg_impact,
                "impact_summary": f"₹{pkg_impact:,.0f} margin variance",
                "forecast_horizon": "Next 30 days",
                "contributing_signals": [
                    "Spot corrugated carton rates trending modestly above contract",
                    "Secondary vendor freight surcharges observed on short-run lots",
                ],
                "cascade_chain": primary_chain[:2],
            }
        )

    # Generate concrete, prioritized recommendations tied to findings
    recommendations: list[dict[str, Any]] = []
    if not inventory_f.get("skipped"):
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
    if not supplier_f.get("skipped"):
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
    if not sales_f.get("skipped"):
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
    if not finance_f.get("skipped"):
        fin_imp = float(finance_f["impact_amount_inr"])
        recommendations.extend(
            [
                {
                    "title": "Run targeted AR follow-up sprint on 30+ day overdue invoices",
                    "rationale": f"Overdue receivables and collection lag widen the working-capital gap.",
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
    if not customer_f.get("skipped"):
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

    exec_summary = (
        f"Synthesized {len(active_findings)} specialist domains. Primary risk corridor traces "
        f"Supplier (+{sup_drift:.1f}d drift) → Inventory ({inv_cover:.1f}d cover) → "
        f"Sales ({unfulfilled} unfulfilled orders) with ₹{revenue_at_risk_lakhs:.2f}L correlated 14-day exposure. "
        f"(Illustrative simulated correlation indicators unless backed by validated historical ERP data.)"
    )

    return {
        "health_score": health_score,
        "health_delta": health_delta,
        "revenue_at_risk_lakhs": revenue_at_risk_lakhs,
        "exposure_window_days": 14,
        "correlated_chains": [primary_chain],
        "risk_items": risk_items,
        "recommendations": recommendations,
        "executive_summary": exec_summary,
    }
