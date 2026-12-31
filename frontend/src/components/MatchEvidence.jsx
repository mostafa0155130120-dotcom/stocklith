import React from "react";

export function MatchEvidence({ item }) {
  const reason = item.duplicateCode
    ? "كود مكرر • راجع الوصف والعربية"
    : item.similar || item.semantic
      ? "اقتراح • التوافق غير مؤكد"
      : item.fitmentSource === "اسم القطعة"
        ? "من الاسم • راجع التوافق"
        : item.fitmentSource
          ? "من " + item.fitmentSource
          : "";
  return reason ? <span title={reason}> · {reason}</span> : null;
}
