import React, { useState } from "react";

export function RecoveryKit({ workspace, verified }) {
  const [busy, working] = useState(false);
  const [message, report] = useState("");
  async function download(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const phrase = form.elements.phrase.value;
    if (phrase !== form.elements.repeat.value || phrase.trim().length < 16) {
      report("اكتب عبارة من ١٦ حرف على الأقل وكررها بنفس الشكل");
      return;
    }
    working(true);
    report("");
    try {
      const response = await fetch("/api/recovery", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Workspace": workspace,
        },
        body: JSON.stringify({ phrase }),
      });
      if (!response.ok) throw Error();
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download =
        "stocklith-" + new Date().toISOString().slice(0, 10) + ".stocklith";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
      report(
        "بدأ التنزيل. احفظ الملف على وسيط منفصل واحتفظ بعبارة الاسترداد في مكان تاني.",
      );
    } catch {
      report("تعذر تجهيز الملف. اتأكد من جلسة صاحب المحل وحاول تاني.");
    } finally {
      form.reset();
      working(false);
    }
  }
  return (
    <details>
      <summary>استرداد المحل على جهاز جديد</summary>
      <p>آخر استرداد تم التحقق منه • {verified || "مفيش استرداد مسجّل"}</p>
      <p>
        ملف مشفّر للأصناف والحركات والمحادثات وبيانات المحل. ملفات الصور المنفصلة
        ومسودات الأجهزة وكلمات المرور مش ضمن الملف. هتحتاج تضيف الموظفين وتربط
        الأجهزة تاني.
      </p>
      <form onSubmit={download}>
        <label>
          عبارة استرداد قوية تحفظها عندك
          <input
            type="password"
            name="phrase"
            autoComplete="new-password"
            minLength={16}
            maxLength={256}
            required
          />
        </label>
        <label>
          كرر العبارة
          <input
            type="password"
            autoComplete="new-password"
            name="repeat"
            required
          />
        </label>
        <button disabled={busy}>
          {busy ? "جاري التشفير…" : "تنزيل ملف استرداد مشفّر"}
        </button>
        <p role="status">{message}</p>
      </form>
    </details>
  );
}
