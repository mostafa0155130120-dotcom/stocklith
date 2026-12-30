module.exports = async function signIn(page, base) {
  if (!process.env.QA_ADMIN)
    throw Error("Set QA_ADMIN for this disposable instance");
  const r = await page.request.post(base + "/api/login", {
    headers: { Origin: base },
    data: { password: process.env.QA_ADMIN },
  });
  if (!r.ok()) throw Error("QA login failed");
};
