import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from exchange_settler.core import Exchange, Policy, settle, settle_all, summarize, read_csv, mask_phone

def ex(**kw):
    base = dict(exchange_id="EX-1", order_id="ORD-1", customer_name="Test Buyer",
                phone="01711000001", delivered_date="2026-12-18", request_date="2026-12-20",
                reason="size", original_sku="TEE-01", original_variant="M",
                original_price=850, replacement_sku="TEE-01", replacement_variant="L",
                replacement_price=850, replacement_stock=3, condition="unworn",
                courier_charge=100, amount_collected=100)
    base.update(kw); return Exchange(**base)

def test_size_exchange_customer_pays_courier():
    r = settle(ex())
    assert r.verdict == "APPROVED" and r.courier_payer == "customer"
    assert r.customer_payable == 100 and r.settlement == "settled"

def test_seller_fault_seller_pays():
    r = settle(ex(reason="wrong_color_sent", amount_collected=0))
    assert r.verdict == "APPROVED_SELLER_PAYS" and r.customer_payable == 0

def test_out_of_window_rejected():
    r = settle(ex(request_date="2026-12-28"))
    assert r.verdict == "REJECTED" and "out_of_window" in r.flags

def test_washed_rejected():
    assert settle(ex(condition="washed")).verdict == "REJECTED"

def test_tag_missing_policy_switch():
    assert settle(ex(condition="tag_missing")).verdict == "REJECTED"
    assert settle(ex(condition="tag_missing"), Policy(allow_tag_missing=True)).verdict == "APPROVED"

def test_out_of_stock_waitlist():
    r = settle(ex(replacement_stock=0))
    assert r.verdict == "WAITLIST_OUT_OF_STOCK"

def test_price_difference_payable():
    r = settle(ex(replacement_price=1050, amount_collected=0))
    assert r.price_difference == 200 and r.customer_payable == 300
    assert r.settlement == "under_collected"

def test_cheaper_replacement_refund_nets_courier():
    r = settle(ex(original_price=950, replacement_price=850, amount_collected=0))
    assert r.customer_payable == 0 and r.refund_due == 0  # Tk100 refund offsets Tk100 courier

def test_big_refund_due():
    r = settle(ex(original_price=2000, replacement_price=850, amount_collected=0))
    assert r.refund_due == 1050 and r.settlement == "refund_due"

def test_unknown_condition_needs_info():
    assert settle(ex(condition="unknown")).verdict == "NEEDS_INFO"

def test_repeat_exchange_limit():
    rs = settle_all([ex(), ex(exchange_id="EX-2")])
    assert rs[1].verdict == "REJECTED" and "repeat_exchange_limit" in rs[1].flags

def test_over_collected():
    assert settle(ex(amount_collected=150)).settlement == "over_collected"

def test_phone_masked():
    assert mask_phone("01711000001") == "017***001"
    assert "01711000001" not in settle(ex()).phone_masked

def test_drafts_bilingual():
    r = settle(ex())
    assert "approved" in r.draft_en and "অনুমোদিত" in r.draft_bn

def test_summary_and_csv():
    rows = read_csv(open(os.path.join(os.path.dirname(__file__),"..","examples","exchanges.csv"),
                         encoding="utf-8").read())
    results = settle_all(rows)
    s = summarize(rows, results)
    assert s["total"] == 6 and s["verdicts"]["REJECTED"] == 2
    assert s["verdicts"]["WAITLIST_OUT_OF_STOCK"] == 1
