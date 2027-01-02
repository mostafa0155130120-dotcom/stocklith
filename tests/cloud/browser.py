"""Synthetic QA only. Start with a disposable workspace."""

from playwright.sync_api import sync_playwright
import os, uuid

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=os.getenv("CHROME"),
        args=["--no-sandbox", "--disable-dev-shm-usage"],
    )
    page = browser.new_page(viewport=dict(width=1280, height=800))
    page.set_default_timeout(5000)
    page.on("pageerror", lambda e: print("ERROR", e))
    page.on("console", lambda e: print(e.text[:200]) if e.type == "error" else None)
    page.goto(os.environ["STOCK_ORIGIN"])

    def click(text):
        page.get_by_text(text, exact=True).first.click()

    def fill(key, value):
        page.locator("[name=" + key + "]").fill(value)

    click("إنشاء حساب لمحل جديد")
    fill("shop", "محل تجريبي")
    fill("login", str(uuid.uuid4()))
    fill("password", str(uuid.uuid4()))
    click("إنشاء الحساب")
    click("صنف جديد")
    fill("name", "فلتر زيت")
    fill("price", "129")
    fill("qty", "6")
    click("تأكيد إضافة صنف")
    page.get_by_label("إغلاق").click()
    click("المخزون")
    click("بيع")
    fill("qty", "2")
    click("تأكيد بيع")
    page.get_by_text("258.00 ج.م", exact=True).first.wait_for()
    page.get_by_label("إغلاق").click()
    click("نظرة عامة")
    page.get_by_text("258.00 ج.م", exact=True).first.wait_for()
    page.set_viewport_size(dict(width=390, height=844))
    assert page.evaluate("document.body.scrollWidth<=390")
    click("المساعد")
    fill("text", "فلتر زيت")
    click("إرسال")
    page.get_by_text("المتاح 4", exact=False).first.wait_for()
    print("PASS browser: signup, add, sale, dashboard, mobile layout and grounded chat")
    click("استيراد البيانات")
    page.get_by_label("ملف الأصناف").set_input_files(
        {
            "name": "sample.csv",
            "mimeType": "text/csv",
            "buffer": b"name,code,qty,price\nFilter,QA222,15,25",
        }
    )
    page.get_by_label("قسم CSV / 2").fill("Filters")
    click("مراجعة التصنيفات والتعارضات (1)")
    click("حفظ المراجعة")
    page.get_by_text("المراجعة محفوظة", exact=True).wait_for()
    page.reload()
    click("استيراد البيانات")
    click("استئناف معاينة محفوظة")
    page.get_by_role("button", name="1 صف").first.click()
    assert page.get_by_label("قسم CSV / 2").input_value() == "Filters"
    assert page.evaluate("document.body.scrollWidth<=390")
    page.once("dialog", lambda dialog: dialog.accept())
    click("اعتماد المحدد")
    page.get_by_label("إغلاق").click()
    page.get_by_text("QA222", exact=True).wait_for()
    click("إدارة")
    page.locator(".modal select").first.select_option("category")
    page.get_by_label("القسم الجديد").fill("فلاتر اختبار")
    click("تأكيد تعديل القسم")
    page.get_by_text("القسم السابق Filters", exact=False).first.wait_for()
    page.get_by_label("إغلاق").click()
    page.get_by_text("فلاتر اختبار", exact=True).first.wait_for()
    print("PASS browser: CSV, review save, reload, approval and audited correction")
    click("الفريق والأجهزة")
    page.once("dialog", lambda dialog: dialog.accept())
    click("تخصيص كاشير التجربة")
    page.get_by_text("طلبات الكاشير", exact=True).first.wait_for()
    click("المخزون")
    click("بيع")
    fill("qty", "1")
    click("إرسال طلب بيع")
    page.get_by_text("بانتظار الكاشير", exact=True).first.wait_for()
    page.reload()
    click("إلغاء الطلب")
    page.get_by_text("ملغي", exact=True).first.wait_for()
    assert page.evaluate("document.body.scrollWidth<=390")
    print("PASS browser: linked sale waits, survives reload and cancels without issuing")
    browser.close()
