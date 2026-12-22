# SPDX-License-Identifier: MIT
"""Core exchange eligibility + money settlement logic. Stdlib only.

Author: Abu Samet Ibna Haque
"""
from __future__ import annotations
import csv, io, re
from collections import Counter
from dataclasses import dataclass, field, asdict
from datetime import date

SELLER_FAULT = {"wrong_item","wrong_size_sent","wrong_color_sent","damaged","defective","not_as_described"}
CUSTOMER_CHOICE = {"size","color","change_mind","fit"}
BAD_CONDITION = {"worn","washed","damaged_by_customer","used"}
REASONS = SELLER_FAULT | CUSTOMER_CHOICE

def _f(v, default=0.0):
    try: return float(str(v).replace(",","").replace("tk","").strip() or default)
    except (TypeError, ValueError): return default

def _d(v):
    try: return date.fromisoformat(str(v).strip()[:10])
    except (TypeError, ValueError): return None

def mask_phone(p):
    digits = re.sub(r"\D","",str(p or ""))
    if len(digits) < 7: return "***" if digits else ""
    return digits[:3] + "***" + digits[-3:]

def norm_phone(p):
    d = re.sub(r"\D","",str(p or ""))
    # Bangla digits
    bn = str.maketrans("০১২৩৪৫৬৭৮৯","0123456789")
    d = re.sub(r"\D","",str(p or "").translate(bn))
    if d.startswith("880"): d = d[3:]
    if d and not d.startswith("0"): d = "0"+d
    return d

@dataclass
class Policy:
    window_days: int = 7
    allow_tag_missing: bool = False
    customer_pays_courier_for_choice: bool = True
    max_exchanges_per_order: int = 1

@dataclass
class Exchange:
    exchange_id: str = ""
    order_id: str = ""
    customer_name: str = ""
    phone: str = ""
    delivered_date: str = ""
    request_date: str = ""
    reason: str = ""
    original_sku: str = ""
    original_variant: str = ""
    original_price: float = 0.0
    replacement_sku: str = ""
    replacement_variant: str = ""
    replacement_price: float = 0.0
    replacement_stock: int = 0
    condition: str = "unknown"
    courier_charge: float = 0.0
    amount_collected: float = 0.0

    @classmethod
    def from_row(cls, row):
        g = lambda k: (row.get(k) or "").strip()
        return cls(
            exchange_id=g("exchange_id"), order_id=g("order_id"),
            customer_name=g("customer_name"), phone=g("phone"),
            delivered_date=g("delivered_date"), request_date=g("request_date"),
            reason=g("reason").lower().replace(" ","_").replace("-","_"),
            original_sku=g("original_sku"), original_variant=g("original_variant"),
            original_price=_f(g("original_price")),
            replacement_sku=g("replacement_sku"), replacement_variant=g("replacement_variant"),
            replacement_price=_f(g("replacement_price")),
            replacement_stock=int(_f(g("replacement_stock"))),
            condition=(g("condition") or "unknown").lower().replace(" ","_"),
            courier_charge=_f(g("courier_charge")),
            amount_collected=_f(g("amount_collected")),
        )

@dataclass
class Result:
    exchange_id: str
    order_id: str
    customer_name: str
    phone_masked: str
    reason: str
    verdict: str
    flags: list = field(default_factory=list)
    days_since_delivery: int | None = None
    courier_payer: str = ""
    price_difference: float = 0.0
    customer_payable: float = 0.0
    refund_due: float = 0.0
    settlement: str = ""
    draft_en: str = ""
    draft_bn: str = ""
    def to_dict(self): return asdict(self)

def settle(ex: Exchange, policy: Policy = Policy(), prior_for_order: int = 0) -> Result:
    flags = []
    delivered, requested = _d(ex.delivered_date), _d(ex.request_date)
    days = (requested - delivered).days if delivered and requested else None
    if days is None: flags.append("missing_dates")
    elif days < 0: flags.append("request_before_delivery")
    elif days > policy.window_days: flags.append("out_of_window")
    if ex.reason not in REASONS: flags.append("unknown_reason")
    if ex.condition in BAD_CONDITION: flags.append("condition_not_exchangeable")
    if ex.condition == "tag_missing" and not policy.allow_tag_missing:
        flags.append("tag_missing")
    if ex.condition == "unknown": flags.append("condition_unknown")
    if prior_for_order >= policy.max_exchanges_per_order:
        flags.append("repeat_exchange_limit")
    if ex.replacement_stock <= 0: flags.append("replacement_out_of_stock")
    if ex.original_price <= 0 or ex.replacement_price <= 0:
        flags.append("missing_price")

    seller_fault = ex.reason in SELLER_FAULT
    courier_payer = "seller" if seller_fault or not policy.customer_pays_courier_for_choice else "customer"
    diff = round(ex.replacement_price - ex.original_price, 2)
    courier_due = ex.courier_charge if courier_payer == "customer" else 0.0
    payable = round(max(diff, 0.0) + courier_due, 2)
    refund = round(max(-diff, 0.0), 2)
    # Net the refund against courier owed before asking for cash.
    if refund and courier_due:
        net = round(courier_due - refund, 2)
        payable = round(max(diff,0.0) + max(net,0.0), 2)
        refund = round(max(-net,0.0), 2)

    if refund == 0: refund = 0.0
    if payable == 0: payable = 0.0
    blocking = {"out_of_window","condition_not_exchangeable","tag_missing",
                "repeat_exchange_limit","request_before_delivery"}
    if blocking & set(flags):
        verdict = "REJECTED"
    elif "replacement_out_of_stock" in flags:
        verdict = "WAITLIST_OUT_OF_STOCK"
    elif {"missing_dates","unknown_reason","condition_unknown","missing_price"} & set(flags):
        verdict = "NEEDS_INFO"
    elif seller_fault:
        verdict = "APPROVED_SELLER_PAYS"
    else:
        verdict = "APPROVED"

    if verdict.startswith("APPROVED"):
        balance = round(payable - ex.amount_collected, 2)
        if refund > 0: settlement = "refund_due"
        elif balance > 0: settlement = "under_collected"
        elif balance < 0: settlement = "over_collected"
        else: settlement = "settled"
    else:
        settlement = "not_applicable"
        payable, refund = (payable, refund) if verdict == "WAITLIST_OUT_OF_STOCK" else (0.0, 0.0)

    name = ex.customer_name or "Customer"
    if verdict.startswith("APPROVED"):
        draft_en = (f"Hello {name}, your exchange {ex.exchange_id} is approved: "
                    f"{ex.original_variant or ex.original_sku} -> {ex.replacement_variant or ex.replacement_sku}. "
                    f"Please keep the item unworn with tags. Amount to pay on delivery: Tk {payable:.0f}"
                    + (f"; refund due to you: Tk {refund:.0f}." if refund else "."))
        draft_bn = (f"আসসালামু আলাইকুম {name}, আপনার এক্সচেঞ্জ {ex.exchange_id} অনুমোদিত হয়েছে: "
                    f"{ex.original_variant or ex.original_sku} -> {ex.replacement_variant or ex.replacement_sku}। "
                    f"পণ্যটি ট্যাগসহ অব্যবহৃত রাখুন। ডেলিভারিতে পরিশোধযোগ্য: Tk {payable:.0f}"
                    + (f"; আপনার ফেরত পাওনা: Tk {refund:.0f}।" if refund else "।"))
    elif verdict == "WAITLIST_OUT_OF_STOCK":
        draft_en = f"Hello {name}, the replacement variant is out of stock right now. We have waitlisted exchange {ex.exchange_id} and will confirm as soon as it is available."
        draft_bn = f"আসসালামু আলাইকুম {name}, বদলি ভ্যারিয়েন্টটি এখন স্টকে নেই। আপনার এক্সচেঞ্জ {ex.exchange_id} ওয়েটলিস্টে রাখা হয়েছে, স্টক এলেই জানাবো।"
    elif verdict == "NEEDS_INFO":
        draft_en = f"Hello {name}, to process exchange {ex.exchange_id} we still need: {', '.join(flags)}. Please share a clear photo of the item with its tag."
        draft_bn = f"আসসালামু আলাইকুম {name}, এক্সচেঞ্জ {ex.exchange_id} প্রসেস করতে আরও তথ্য লাগবে: {', '.join(flags)}। ট্যাগসহ পণ্যের পরিষ্কার ছবি পাঠান।"
    else:
        draft_en = f"Hello {name}, we cannot approve exchange {ex.exchange_id} under our exchange policy ({', '.join(flags)}). Please message us if any detail above is wrong."
        draft_bn = f"আসসালামু আলাইকুম {name}, আমাদের এক্সচেঞ্জ নীতিমালা অনুযায়ী {ex.exchange_id} অনুমোদন করা যাচ্ছে না ({', '.join(flags)})। কোনো তথ্য ভুল থাকলে জানাবেন।"

    return Result(ex.exchange_id, ex.order_id, ex.customer_name, mask_phone(ex.phone),
                  ex.reason, verdict, flags, days, courier_payer, diff,
                  payable, refund, settlement, draft_en, draft_bn)

def settle_all(exchanges, policy: Policy = Policy()):
    seen = Counter()
    results = []
    for ex in exchanges:
        key = ex.order_id or ex.exchange_id
        results.append(settle(ex, policy, prior_for_order=seen[key]))
        seen[key] += 1
    return results

def summarize(exchanges, results):
    verdicts = Counter(r.verdict for r in results)
    reasons = Counter(r.reason for r in results)
    pairs = Counter()
    for ex, r in zip(exchanges, results):
        if ex.original_variant and ex.replacement_variant:
            pairs[f"{ex.original_variant}->{ex.replacement_variant}"] += 1
    phones = Counter(norm_phone(e.phone) for e in exchanges if e.phone)
    approved = [r for r in results if r.verdict.startswith("APPROVED")]
    return {
        "total": len(results),
        "verdicts": dict(verdicts),
        "reasons": dict(reasons),
        "approval_rate_pct": round(100*len(approved)/len(results),1) if results else 0.0,
        "customer_payable_total": round(sum(r.customer_payable for r in approved),2),
        "refund_due_total": round(sum(r.refund_due for r in approved),2),
        "under_collected": sum(1 for r in approved if r.settlement=="under_collected"),
        "seller_courier_cost": round(sum(e.courier_charge for e,r in zip(exchanges,results)
                                         if r.verdict=="APPROVED_SELLER_PAYS"),2),
        "top_variant_swaps": pairs.most_common(5),
        "repeat_customers": sum(1 for c in phones.values() if c > 1),
    }

def read_csv(text):
    return [Exchange.from_row(r) for r in csv.DictReader(io.StringIO(text))]

def results_csv(results):
    buf = io.StringIO()
    fields = ["exchange_id","order_id","customer_name","phone_masked","reason","verdict",
              "flags","days_since_delivery","courier_payer","price_difference",
              "customer_payable","refund_due","settlement"]
    w = csv.DictWriter(buf, fieldnames=fields); w.writeheader()
    for r in results:
        d = r.to_dict(); d["flags"] = ";".join(r.flags)
        w.writerow({k: d[k] for k in fields})
    return buf.getvalue()
