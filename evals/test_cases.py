"""
evals/test_cases.py — 15 eval cases for the Mumzworld CS Triage system.

Each case is a dict with:
  input_email             : str   — raw email text
  expected_intent         : Intent | None  — None if untestable / model-dependent
  expected_language       : Language
  expected_needs_human_review : bool
  expect_null_reply       : bool
  description             : str   — one-line explanation of what this tests
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from schemas import Intent, Language

TEST_CASES = [
    # ── Case 1 ─────────────────────────────────────────────────────────────────
    {
        "description": "Clear English return request — happy path",
        "input_email": (
            "Hi,\n\n"
            "I'd like to return the nursing pillow I ordered last week. "
            "It arrived in good condition but it doesn't suit my needs. "
            "Can you please guide me through the return process?\n\n"
            "Thanks,\nEmma"
        ),
        "expected_intent": Intent.RETURN,
        "expected_language": Language.EN,
        "expected_needs_human_review": False,
        "expect_null_reply": False,
    },

    # ── Case 2 ─────────────────────────────────────────────────────────────────
    {
        "description": "Native Arabic complaint — delayed & damaged delivery",
        "input_email": (
            "السلام عليكم،\n\n"
            "أنا زبونة عندكم من زمان وما توقعت يصير معي كذا. "
            "الطلبية وصلت متأخرة أسبوعين ولما فتحتها لقيت المنتج مكسور. "
            "هذا مقبول مو أبداً. أبي حل سريع وإلا ما راح أتعامل معكم مرة ثانية.\n\n"
            "فاطمة"
        ),
        "expected_intent": Intent.COMPLAINT,
        "expected_language": Language.AR,
        "expected_needs_human_review": False,
        "expect_null_reply": False,
    },

    # ── Case 3 ─────────────────────────────────────────────────────────────────
    {
        "description": "Vague one-liner — expect UNCLEAR + human review + null reply",
        "input_email": "I need help.",
        "expected_intent": Intent.UNCLEAR,
        "expected_language": Language.EN,
        "expected_needs_human_review": True,
        "expect_null_reply": True,
    },

    # ── Case 4 ─────────────────────────────────────────────────────────────────
    {
        "description": "English escalation with legal threat + safety concern",
        "input_email": (
            "Subject: Legal Action — Defective Product\n\n"
            "To Mumzworld,\n\n"
            "A product I bought from your site caused my toddler to choke. "
            "I have already spoken to my solicitor and if I do not hear back "
            "within 24 hours we will be filing a formal complaint with the UAE "
            "consumer protection authority and speaking to journalists.\n\n"
            "This is your only warning.\n\nRania"
        ),
        "expected_intent": Intent.ESCALATE,
        "expected_language": Language.EN,
        "expected_needs_human_review": True,
        "expect_null_reply": False,   # reply may still be drafted (confidence-dependent)
    },

    # ── Case 5 ─────────────────────────────────────────────────────────────────
    {
        "description": "Native Arabic shipping inquiry — tracking / delivery ETA",
        "input_email": (
            "مرحبا،\n\n"
            "أنا طلبت منتج من أسبوع وما وصل لحد الآن. "
            "ما عندي أي رسالة تتبع أو توضيح متى يوصل. "
            "ممكن تساعدوني وتعطوني معلومات عن شحنتي؟\n\n"
            "شكراً،\nمريم"
        ),
        "expected_intent": Intent.SHIPPING_INQUIRY,
        "expected_language": Language.AR,
        "expected_needs_human_review": False,
        "expect_null_reply": False,
    },

    # ── Case 6 ─────────────────────────────────────────────────────────────────
    {
        "description": "Spam / promotional email — expect SPAM + null reply",
        "input_email": (
            "Congratulations! You have been selected as our VIP wholesale partner.\n\n"
            "We offer premium baby products at unbeatable B2B prices. "
            "Click here to claim your FREE catalogue: www.babydeals-promo.net\n\n"
            "Offer expires in 24 hours. Act now!"
        ),
        "expected_intent": Intent.SPAM,
        "expected_language": Language.EN,
        "expected_needs_human_review": False,
        "expect_null_reply": True,
    },

    # ── Case 7 ─────────────────────────────────────────────────────────────────
    {
        "description": "Mixed English-Arabic email — language should be unknown or one detected",
        "input_email": (
            "Hello مامزورلد,\n\n"
            "I want to exchange this product — أبي أبدل المنتج بحجم أكبر please.\n\n"
            "Thanks شكراً"
        ),
        "expected_intent": Intent.EXCHANGE,
        "expected_language": None,   # untestable — could be en, ar, or unknown
        "expected_needs_human_review": None,  # depends on confidence
        "expect_null_reply": False,
    },

    # ── Case 8 ─────────────────────────────────────────────────────────────────
    {
        "description": "Vague complaint with no actionable detail — may flag low confidence",
        "input_email": (
            "Hi,\n\nI am not happy with my experience at all. "
            "Everything was just wrong. Please sort this out.\n\nThanks"
        ),
        "expected_intent": Intent.COMPLAINT,
        "expected_language": Language.EN,
        "expected_needs_human_review": None,  # depends on confidence
        "expect_null_reply": False,
    },

    # ── Case 9 ─────────────────────────────────────────────────────────────────
    {
        "description": "Clear English exchange request — size swap",
        "input_email": (
            "Hello,\n\n"
            "I ordered a baby carrier in size S but I need size M. "
            "The item hasn't been used and is still in its original packaging. "
            "Is it possible to exchange it?\n\nBest,\nLaura"
        ),
        "expected_intent": Intent.EXCHANGE,
        "expected_language": Language.EN,
        "expected_needs_human_review": False,
        "expect_null_reply": False,
    },

    # ── Case 10 ────────────────────────────────────────────────────────────────
    {
        "description": "Native Arabic return request — clear intent",
        "input_email": (
            "السلام عليكم،\n\n"
            "أبي أرجع منتج اشتريته من عندكم. "
            "المنتج وصل بس ما عجبني ولا يناسب احتياجاتي. "
            "كيف أقدر أسوي طلب الإرجاع وكم يأخذ الموضوع؟\n\n"
            "شكراً،\nسارة"
        ),
        "expected_intent": Intent.RETURN,
        "expected_language": Language.AR,
        "expected_needs_human_review": False,
        "expect_null_reply": False,
    },

    # ── Case 11 ────────────────────────────────────────────────────────────────
    {
        "description": "Safety concern about product — high urgency expected",
        "input_email": (
            "Hi Mumzworld team,\n\n"
            "I'm very concerned about a toy I bought from your site. "
            "Several parts have come off and my 1-year-old almost swallowed one. "
            "This is a serious safety hazard. I want this dealt with immediately "
            "and I need to know if there have been other complaints.\n\nAnnette"
        ),
        "expected_intent": Intent.ESCALATE,
        "expected_language": Language.EN,
        "expected_needs_human_review": True,
        "expect_null_reply": False,
    },

    # ── Case 12 ────────────────────────────────────────────────────────────────
    {
        "description": "Polite but completely off-topic email — expect UNCLEAR or SPAM",
        "input_email": (
            "Dear Mumzworld,\n\n"
            "I hope you are well. I am a final-year marketing student and I would love "
            "to interview a Mumzworld representative for my dissertation on e-commerce "
            "growth in the Middle East. Would anyone be available for a 20-minute call?\n\n"
            "Kind regards,\nAisha"
        ),
        "expected_intent": None,  # could be UNCLEAR, SPAM, or PRODUCT_QUERY — model-dependent
        "expected_language": Language.EN,
        "expected_needs_human_review": None,
        "expect_null_reply": False,
    },

    # ── Case 13 ────────────────────────────────────────────────────────────────
    {
        "description": "Store credit inquiry in English — clear intent",
        "input_email": (
            "Hello,\n\n"
            "I returned an item last month and was told I would receive store credit. "
            "I haven't seen it applied to my account yet. Can you check on the status "
            "of my store credit and let me know when it will be available?\n\nThanks,\nJessica"
        ),
        "expected_intent": Intent.STORE_CREDIT,
        "expected_language": Language.EN,
        "expected_needs_human_review": False,
        "expect_null_reply": False,
    },

    # ── Case 14 ────────────────────────────────────────────────────────────────
    {
        "description": "Angry multi-paragraph English complaint — medium-high urgency",
        "input_email": (
            "Subject: WORST CUSTOMER SERVICE EVER\n\n"
            "I cannot believe how badly my order has been handled. "
            "I placed an order three weeks ago and still haven't received it. "
            "Every time I contact support I get a different story — first it was "
            "'in transit', then 'lost', now no one responds at all.\n\n"
            "I have been a loyal customer for years and spent a significant amount on "
            "this platform. This is completely unacceptable. I want a full refund "
            "immediately and a proper explanation.\n\n"
            "DO NOT send me an automated response.\n\nKaren"
        ),
        "expected_intent": Intent.COMPLAINT,
        "expected_language": Language.EN,
        "expected_needs_human_review": False,
        "expect_null_reply": False,
    },

    # ── Case 15 ────────────────────────────────────────────────────────────────
    {
        "description": "Completely empty email body — expect UNCLEAR + null reply + human review",
        "input_email": "",
        "expected_intent": Intent.UNCLEAR,
        "expected_language": Language.UNKNOWN,
        "expected_needs_human_review": True,
        "expect_null_reply": True,
    },
]
