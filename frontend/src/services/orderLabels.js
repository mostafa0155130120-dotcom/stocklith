/** @param {number|string|null|undefined} n */
export const money = (n) =>
  n == null || n === ""
    ? "غير مسجل"
    : Number(n).toLocaleString("en-US", { maximumFractionDigits: 2 }) + " ج";
/** @param {{name:string,brand?:string,code?:string,id:number}} x */
export const label = (x) =>
  [x.name, x.brand, x.code, "#" + x.id].filter(Boolean).join(" · ");
