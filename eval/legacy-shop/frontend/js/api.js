// Minimal API client: sends the access token and sends the user to the
// login page when the session is over.
const API = "/api";

function token() {
  return localStorage.getItem("access_token");
}

async function api(method, path, body) {
  const res = await fetch(API + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token() ? { Authorization: "Bearer " + token() } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401) {
    localStorage.removeItem("access_token");
    window.location.href = "index.html";
    throw new Error("Session expired");
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data.error || "Request failed");
  }
  return res.status === 204 ? null : res.json();
}

function logout() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
  window.location.href = "index.html";
}

document.addEventListener("DOMContentLoaded", () => {
  const link = document.getElementById("logout");
  if (link) link.addEventListener("click", (e) => { e.preventDefault(); logout(); });
});
