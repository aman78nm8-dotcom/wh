#!/usr/bin/env python3
"""
سكربت اختبار محلي لتطبيق WhatsApp Helpdesk
============================================
يقوم بمحاكاة إرسال رسائل واتساب واردة عبر الـ Webhook
ويتحقق من أن النظام يُنشئ التذاكر ويربط الرسائل بشكل صحيح.

طريقة التشغيل:
    bench --site [اسم_الموقع] execute whatsapp_helpdesk.whatsapp_helpdesk.test_webhook.run_all_tests

مثال:
    bench --site insta execute whatsapp_helpdesk.whatsapp_helpdesk.test_webhook.run_all_tests
"""

import frappe
import json
import time

# ─────────────────────── ألوان الطباعة ───────────────────────
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"

def log_pass(msg):
    print(f"  {GREEN}✅ PASS:{RESET} {msg}")

def log_fail(msg):
    print(f"  {RED}❌ FAIL:{RESET} {msg}")

def log_info(msg):
    print(f"  {CYAN}ℹ️  INFO:{RESET} {msg}")

def log_header(msg):
    print(f"\n{BOLD}{YELLOW}{'='*60}")
    print(f"  {msg}")
    print(f"{'='*60}{RESET}")

def log_section(msg):
    print(f"\n{BOLD}{CYAN}── {msg} ──{RESET}")


# ─────────────────── تنظيف بيانات الاختبار ───────────────────
TEST_PHONE = "966500099999"
TEST_CHAT_ID = f"{TEST_PHONE}@c.us"
TEST_EMAIL = f"{TEST_PHONE}@whatsapp.local"

def cleanup_test_data():
    """حذف جميع بيانات الاختبار السابقة"""
    log_section("🧹 تنظيف بيانات الاختبار السابقة")

    # حذف Communications المرتبطة بتذاكر الاختبار
    test_tickets = frappe.get_all(
        "HD Ticket",
        filters={"custom_whatsapp_number": TEST_PHONE},
        pluck="name"
    )
    if test_tickets:
        for ticket_name in test_tickets:
            comms = frappe.get_all(
                "Communication",
                filters={"reference_doctype": "HD Ticket", "reference_name": ticket_name},
                pluck="name"
            )
            for c in comms:
                frappe.delete_doc("Communication", c, force=True, ignore_permissions=True)
            frappe.delete_doc("HD Ticket", ticket_name, force=True, ignore_permissions=True)
        log_info(f"تم حذف {len(test_tickets)} تذكرة اختبار سابقة")

    # حذف Contact الاختبار
    test_contacts = frappe.get_all(
        "Contact",
        filters={"first_name": "مستخدم تجريبي"},
        pluck="name"
    )
    for c in test_contacts:
        frappe.delete_doc("Contact", c, force=True, ignore_permissions=True)

    # حذف Communications بـ message_id اختباري
    test_comms = frappe.get_all(
        "Communication",
        filters={"message_id": ["like", "test_msg_%"]},
        pluck="name"
    )
    for c in test_comms:
        frappe.delete_doc("Communication", c, force=True, ignore_permissions=True)

    frappe.db.commit()
    log_info("اكتمل التنظيف")


# ──────────────────── محاكاة الـ Webhook ────────────────────
def simulate_webhook(chat_id, body, msg_id, pushname="مستخدم تجريبي"):
    """محاكاة طلب webhook وارد من WAPilot"""
    from whatsapp_helpdesk.api import webhook

    # بناء الـ payload كما يرسله WAPilot
    payload_data = {
        "payload": {
            "from": chat_id,
            "body": body,
            "id": msg_id,
            "pushname": pushname,
        }
    }

    # محاكاة frappe.request
    class FakeRequest:
        data = json.dumps(payload_data).encode()
        def get_json(self, silent=False):
            return payload_data

    original_request = getattr(frappe, "request", None)
    frappe.request = FakeRequest()

    try:
        result = webhook()
    finally:
        frappe.request = original_request

    return result


# ──────────────────────── الاختبارات ────────────────────────

def test_1_settings_exist():
    """اختبار 1: التحقق من وجود إعدادات WhatsApp Helpdesk Settings"""
    log_section("اختبار 1: فحص الإعدادات")
    passed = True

    try:
        settings = frappe.get_cached_doc("WhatsApp Helpdesk Settings")
        log_pass("تم العثور على WhatsApp Helpdesk Settings")

        log_info(f"Enabled: {settings.enabled}")
        log_info(f"WAPilot Base URL: {settings.wapilot_base_url or '(فارغ)'}")
        log_info(f"Instance ID: {'✓ موجود' if settings.instance_id else '⚠️ فارغ'}")
        log_info(f"API Token: {'✓ موجود' if settings.get_password('api_token', raise_exception=False) else '⚠️ فارغ'}")
        log_info(f"Default Team: {settings.default_team or '(غير محدد)'}")
        log_info(f"Send Acknowledgement: {settings.send_acknowledgement}")

    except Exception as e:
        log_fail(f"لم يتم العثور على الإعدادات: {e}")
        passed = False

    return passed


def test_2_custom_fields():
    """اختبار 2: التحقق من وجود Custom Fields على HD Ticket"""
    log_section("اختبار 2: فحص الحقول المخصصة على HD Ticket")
    passed = True

    for field in ["custom_whatsapp_chat_id", "custom_whatsapp_number"]:
        exists = frappe.db.exists("Custom Field", f"HD Ticket-{field}")
        if exists:
            log_pass(f"الحقل {field} موجود ✓")
        else:
            log_fail(f"الحقل {field} غير موجود! يجب تشغيل: bench --site [site] migrate")
            passed = False

    return passed


def test_3_new_ticket_creation():
    """اختبار 3: إنشاء تذكرة جديدة من رسالة واتساب واردة"""
    log_section("اختبار 3: إنشاء تذكرة جديدة من رسالة واتساب")

    # تعطيل إرسال الـ acknowledgement أثناء الاختبار (لا نريد إرسال رسائل فعلية)
    settings = frappe.get_doc("WhatsApp Helpdesk Settings")
    original_ack = settings.send_acknowledgement
    settings.send_acknowledgement = 0
    settings.save(ignore_permissions=True)
    frappe.db.commit()

    passed = True
    try:
        result = simulate_webhook(
            chat_id=TEST_CHAT_ID,
            body="مرحباً، هذا اختبار محلي للتطبيق",
            msg_id="test_msg_001",
        )

        log_info(f"نتيجة الـ Webhook: {json.dumps(result, ensure_ascii=False, indent=2)}")

        if result.get("success"):
            log_pass("الـ Webhook أرجع success=True")
        else:
            log_fail(f"الـ Webhook فشل: {result.get('message')}")
            passed = False

        if result.get("created"):
            log_pass("تم إنشاء تذكرة جديدة")
        else:
            log_fail("لم يتم إنشاء تذكرة جديدة")
            passed = False

        ticket_name = result.get("ticket")
        if ticket_name:
            ticket = frappe.get_doc("HD Ticket", ticket_name)
            log_pass(f"التذكرة: {ticket_name}")
            log_info(f"  الموضوع: {ticket.subject}")
            log_info(f"  رقم الواتساب: {ticket.custom_whatsapp_number}")
            log_info(f"  Chat ID: {ticket.custom_whatsapp_chat_id}")
            log_info(f"  الحالة: {ticket.status}")

            if ticket.custom_whatsapp_number == TEST_PHONE:
                log_pass("رقم الواتساب مسجل بشكل صحيح على التذكرة")
            else:
                log_fail(f"رقم الواتساب غير صحيح: {ticket.custom_whatsapp_number}")
                passed = False
        else:
            log_fail("لم يتم إرجاع رقم التذكرة")
            passed = False

    finally:
        # إعادة الإعداد الأصلي
        settings.reload()
        settings.send_acknowledgement = original_ack
        settings.save(ignore_permissions=True)
        frappe.db.commit()

    return passed


def test_4_duplicate_message():
    """اختبار 4: رفض الرسالة المكررة (نفس msg_id)"""
    log_section("اختبار 4: اختبار حماية التكرار (Idempotency)")
    passed = True

    settings = frappe.get_doc("WhatsApp Helpdesk Settings")
    original_ack = settings.send_acknowledgement
    settings.send_acknowledgement = 0
    settings.save(ignore_permissions=True)
    frappe.db.commit()

    try:
        result = simulate_webhook(
            chat_id=TEST_CHAT_ID,
            body="نفس الرسالة مرة ثانية",
            msg_id="test_msg_001",  # نفس الـ ID من اختبار 3
        )

        log_info(f"نتيجة الـ Webhook: {json.dumps(result, ensure_ascii=False, indent=2)}")

        if result.get("duplicate"):
            log_pass("تم التعرف على الرسالة كمكررة ولم يتم إنشاء تذكرة جديدة")
        else:
            log_fail("لم يتم التعرف على التكرار! قد تُنشأ تذاكر مزدوجة")
            passed = False

    finally:
        settings.reload()
        settings.send_acknowledgement = original_ack
        settings.save(ignore_permissions=True)
        frappe.db.commit()

    return passed


def test_5_append_to_open_ticket():
    """اختبار 5: إضافة رسالة ثانية لتذكرة مفتوحة (بدلاً من إنشاء جديدة)"""
    log_section("اختبار 5: إضافة رسالة لتذكرة مفتوحة")
    passed = True

    settings = frappe.get_doc("WhatsApp Helpdesk Settings")
    original_ack = settings.send_acknowledgement
    settings.send_acknowledgement = 0
    settings.save(ignore_permissions=True)
    frappe.db.commit()

    try:
        result = simulate_webhook(
            chat_id=TEST_CHAT_ID,
            body="هذه رسالة ثانية على نفس التذكرة",
            msg_id="test_msg_002",
        )

        log_info(f"نتيجة الـ Webhook: {json.dumps(result, ensure_ascii=False, indent=2)}")

        if result.get("success"):
            log_pass("الـ Webhook أرجع success=True")
        else:
            log_fail(f"الـ Webhook فشل: {result.get('message')}")
            passed = False

        if not result.get("created"):
            log_pass("لم يتم إنشاء تذكرة جديدة (تم الإلحاق بالتذكرة المفتوحة)")
        else:
            log_fail("تم إنشاء تذكرة جديدة بدلاً من الإلحاق! هناك خلل")
            passed = False

        # تحقق من وجود Communication جديد
        ticket_name = result.get("ticket")
        if ticket_name:
            comms = frappe.get_all(
                "Communication",
                filters={
                    "reference_doctype": "HD Ticket",
                    "reference_name": ticket_name,
                    "message_id": "test_msg_002",
                },
                pluck="name"
            )
            if comms:
                log_pass(f"تم إضافة Communication جديد على التذكرة {ticket_name}")
            else:
                log_fail("لم يتم العثور على Communication بالـ message_id الجديد")
                passed = False

    finally:
        settings.reload()
        settings.send_acknowledgement = original_ack
        settings.save(ignore_permissions=True)
        frappe.db.commit()

    return passed


def test_6_contact_creation():
    """اختبار 6: التحقق من إنشاء جهة اتصال تلقائياً"""
    log_section("اختبار 6: التحقق من إنشاء جهة الاتصال")
    passed = True

    from whatsapp_helpdesk.api import _find_or_create_contact

    contact_name, email, display = _find_or_create_contact(TEST_PHONE, "مستخدم تجريبي")

    if contact_name:
        log_pass(f"جهة اتصال موجودة: {contact_name}")
    else:
        log_fail("لم يتم العثور على أو إنشاء جهة اتصال")
        passed = False

    if email:
        log_pass(f"البريد: {email}")
    else:
        log_fail("لا يوجد بريد إلكتروني")
        passed = False

    log_info(f"الاسم المعروض: {display}")

    return passed


def test_7_wapilot_module():
    """اختبار 7: التحقق من وحدة WAPilot الأساسية"""
    log_section("اختبار 7: فحص وحدة WAPilot")
    passed = True

    from whatsapp_helpdesk.wapilot import normalize_number, html_to_text

    # اختبار normalize_number
    test_cases = [
        ("966500000001@c.us", "966500000001"),
        ("+966 50 000 0001", "966500000001"),
        ("12345@lid", "12345"),
        (None, None),
        ("", None),
    ]

    for raw, expected in test_cases:
        result = normalize_number(raw)
        if result == expected:
            log_pass(f"normalize_number('{raw}') = '{result}'")
        else:
            log_fail(f"normalize_number('{raw}') = '{result}' (المتوقع: '{expected}')")
            passed = False

    # اختبار html_to_text
    html = "<p>مرحباً <b>بالعالم</b></p>"
    text = html_to_text(html)
    if text and "مرحباً" in text:
        log_pass(f"html_to_text: '{text}'")
    else:
        log_fail(f"html_to_text لم يُرجع النص المتوقع: '{text}'")
        passed = False

    return passed


def test_8_integration_disabled():
    """اختبار 8: التحقق من أن الـ webhook يرفض الطلبات عند التعطيل"""
    log_section("اختبار 8: سلوك الـ Webhook عند التعطيل")
    passed = True

    settings = frappe.get_doc("WhatsApp Helpdesk Settings")
    original_enabled = settings.enabled
    settings.enabled = 0
    settings.save(ignore_permissions=True)
    frappe.db.commit()
    frappe.clear_cache()

    try:
        result = simulate_webhook(
            chat_id="966599999999@c.us",
            body="رسالة أثناء التعطيل",
            msg_id="test_msg_disabled",
        )

        log_info(f"نتيجة الـ Webhook: {json.dumps(result, ensure_ascii=False, indent=2)}")

        if not result.get("success") and "disabled" in result.get("message", ""):
            log_pass("الـ Webhook رفض الطلب بسبب التعطيل")
        else:
            log_fail("الـ Webhook لم يرفض الطلب أثناء التعطيل!")
            passed = False

    finally:
        settings.reload()
        settings.enabled = original_enabled
        settings.save(ignore_permissions=True)
        frappe.db.commit()
        frappe.clear_cache()

    return passed


# ─────────────────────── التشغيل الرئيسي ───────────────────────

def run_all_tests():
    """تشغيل جميع الاختبارات"""
    log_header("🧪 اختبار تطبيق WhatsApp Helpdesk")
    print(f"  الموقع: {frappe.local.site}")
    print(f"  الوقت: {frappe.utils.now()}")

    cleanup_test_data()

    tests = [
        test_1_settings_exist,
        test_2_custom_fields,
        test_7_wapilot_module,       # فحص الدوال الأساسية أولاً
        test_8_integration_disabled, # فحص سلوك التعطيل
        test_3_new_ticket_creation,  # إنشاء تذكرة جديدة
        test_4_duplicate_message,    # حماية التكرار
        test_5_append_to_open_ticket,# إلحاق برسالة مفتوحة
        test_6_contact_creation,     # جهة الاتصال
    ]

    results = []
    for test_fn in tests:
        try:
            passed = test_fn()
            results.append((test_fn.__doc__.strip(), passed))
        except Exception as e:
            log_fail(f"خطأ غير متوقع: {e}")
            import traceback
            traceback.print_exc()
            results.append((test_fn.__doc__.strip(), False))

    # ─── ملخص النتائج ───
    log_header("📊 ملخص نتائج الاختبار")
    total = len(results)
    passed_count = sum(1 for _, p in results if p)
    failed_count = total - passed_count

    for desc, passed in results:
        status = f"{GREEN}✅ PASS{RESET}" if passed else f"{RED}❌ FAIL{RESET}"
        print(f"  {status}  {desc}")

    print(f"\n{BOLD}  النتيجة: {passed_count}/{total} نجح")
    if failed_count:
        print(f"  {RED}⚠️  {failed_count} اختبار فشل{RESET}")
    else:
        print(f"  {GREEN}🎉 جميع الاختبارات نجحت!{RESET}")
    print()

    # تنظيف بيانات الاختبار
    log_section("🧹 تنظيف بيانات الاختبار النهائي")
    cleanup_test_data()
    log_info("تم التنظيف بنجاح")

    return passed_count == total
