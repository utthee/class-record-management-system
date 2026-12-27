/**
 * A failed request. `status` is 0 when the server could not be reached. `code` is a
 * short name for errors that the app reacts to, such as "inactive".
 */
class ApiError extends Error {
  constructor(message, status, code, data) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.data = data; // everything that Flask sent
  }
}

export const ACCESS_CHANGED = "access-changed";
const ACCESS_CODES = ["waiting", "declined", "inactive", "not_admin"];

/** The response of Flask, or an ApiError if it could not be reached. */
async function send(url, options) {
  try {
    return await fetch(url, options);
  } catch {
    throw new ApiError("Could not reach the server. Check your connection.", 0);
  }
}

function errorFrom(response, data) {
  const message = data?.error || data?.message || "Something went wrong. Please try again.";
  // Signed out, deactivated, or no longer an admin: App.jsx checks the account again
  if (response.status === 401 || ACCESS_CODES.includes(data?.code)) globalThis.dispatchEvent?.(new Event(ACCESS_CHANGED));
  return new ApiError(message, response.status, data?.code, data);
}

async function request(method, path, { query, body } = {}) {
  const url = query ? `${path}?${new URLSearchParams(query)}` : path;
  const options = { method };
  if (body !== undefined) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }

  const response = await send(url, options);
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null || data.success === false) throw errorFrom(response, data);
  return data;
}

/** A file from Flask, as { name, blob }. */
async function getFile(path) {
  const response = await send(path, { method: "GET" });
  if (!response.ok) throw errorFrom(response, await response.json().catch(() => null));
  const name = /filename="?([^";]+)"?/.exec(response.headers.get("Content-Disposition"))?.[1] ?? "download";
  return { name, blob: await response.blob() };
}

/** Every call returns the response data, or throws an ApiError. */
export const api = {
  get: (path, query) => request("GET", path, { query }),
  file: getFile,
  post: (path, body, query) => request("POST", path, { body, query }),
  put: (path, body) => request("PUT", path, { body }),
  delete: (path, body) => request("DELETE", path, { body }),
};
