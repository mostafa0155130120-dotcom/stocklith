import React from "react";
import { Minus, Plus, Star } from "lucide-react";
export function PartCard({ x, info, saving, open, save, onChange, money }) {
  return (
    <article key={x.id}>
      <button className="product" onClick={() => open(x)}>
        <span>
          <strong>{x.name || "اسم ناقص"}</strong>
          <small>
            {[x.brand, x.origin].filter(Boolean).join(" · ") ||
              "النوع غير محدد"}
            <br />
            {[x.vehicle, x.model, x.years].filter(Boolean).join(" ") || "—"}
            <br />
            <bdi>{x.code || "#" + x.id}</bdi>
            {x.semantic
              ? " • قريب في المعنى"
              : x.similar
                ? " • اسم مشابه"
                : ""}{" "}
            {x.place ? " • " + x.place : ""}
          </small>
        </span>
      </button>
      <b>{money(x.price)}</b>
      <span className={"pill " + (!x.qty ? "empty" : x.qty < 3 ? "low" : "")}>
        {x.qty == null ? "مراجعة" : x.qty === 0 ? "نفد" : x.qty + " متاح"}
      </span>
      {x.need && (
        <small>
          رصيد المجموعة {x.need.total} • حد {x.need.threshold} • اطلب{" "}
          {x.need.order}
        </small>
      )}
      <div className="flex adjust">
        <button
          aria-label="زيادة واحدة"
          disabled={info.role !== "manager" || saving || x.qty == null}
          onClick={() => onChange({ change: x, op: "زيادة", n: 1 })}
        >
          <Plus />
        </button>
        <b>{x.qty ?? "؟"}</b>
        <button
          aria-label="خصم واحدة"
          disabled={info.role === "viewer" || saving || !x.qty}
          onClick={() => onChange({ change: x, op: "خصم", n: 1 })}
        >
          <Minus />
        </button>
      </div>
      <button
        aria-label="مفضلة"
        disabled={info.role !== "manager"}
        className="plain"
        onClick={() => save(x, "مفضلة")}
      >
        <Star
          color={x.fav ? "#df930c" : "#889697"}
          fill={x.fav ? "#ffcb51" : "none"}
        />
      </button>
    </article>
  );
}
