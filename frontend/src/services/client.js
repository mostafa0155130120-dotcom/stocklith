let workspace;
export async function api(path, data) {
  let r = await fetch(
    "/api/" + path,
    data === undefined
      ? { headers: workspace ? { "X-Workspace": workspace } : {} }
      : {
          method: "POST",
          headers: {
            ...(workspace ? { "X-Workspace": workspace } : {}),
            "Content-Type": "application/json",
          },
          body: data instanceof File ? data : JSON.stringify(data),
        },
  );
  let value = await r.json().catch(() => ({
    detail: "تعذر الاتصال. افتح البرنامج من الكمبيوتر وجرب تاني.",
  }));
  if (
    workspace &&
    (r.status === 401 ||
      (r.status === 409 && value.detail?.includes("الحساب اتغير")))
  )
    location.replace("/");
  if (path === "info" && r.ok) workspace = value.workspace;
  if (!r.ok) throw Error(value.detail || "راجع العملية");
  return value;
}
export function photo(file, cb) {
  if (!file) return;
  const pic = new Image();
  pic.onload = () => {
    let canvas = document.createElement("canvas"),
      scale = Math.min(1, 900 / pic.width);
    canvas.width = pic.width * scale;
    canvas.height = pic.height * scale;
    canvas.getContext("2d").drawImage(pic, 0, 0, canvas.width, canvas.height);
    cb(canvas.toDataURL("image/jpeg", 0.81));
    URL.revokeObjectURL(pic.src);
  };
  pic.src = URL.createObjectURL(file);
}
