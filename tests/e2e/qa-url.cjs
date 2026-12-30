const url = process.env.MALEK_QA_URL || "http://127.0.0.1:18643";
if (!["http://127.0.0.1:18643", "http://127.0.0.1:18644"].includes(url))
  throw new Error("Use a disposable QA port");
module.exports = url;
