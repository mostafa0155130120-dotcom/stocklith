/** @typedef {{qty:number|string,item?:{qty:number|null,price:number|null}}} SaleLine */
/** @param {SaleLine} line */
export function saleError({ item, qty }) {
  if (!item) return "اختار الصنف";
  if (item.qty == null) return "راجع الرصيد";
  if (!item.price) return "راجع السعر";
  if (!Number.isInteger(+qty) || +qty < 1) return "اكتب عدد صحيح للبيع";
  return +qty > item.qty ? "المتاح " + item.qty + " بس" : "";
}
