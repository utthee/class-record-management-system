/**
 * A failed request. `status` is 0 when the server could not be reached. `code` is a
 * short name for errors that the app reacts to, such as "inactive".
 */
export class ApiError extends Error {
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

async function request(method, path, { query, body } = {}) {
  const url = query ? `${path}?${new URLSearchParams(query)}` : path;
  const isFile = body instanceof FormData;
  const options = { method };
  if (body !== undefined) {
    // The browser sets the content type of file uploads by itself
    if (!isFile) options.headers = { "Content-Type": "application/json" };
    options.body = isFile ? body : JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new ApiError("Could not reach the server. Check your connection.", 0);
  }

  const data = await response.json().catch(() => null);
  if (!response.ok || data === null || data.success === false) {
    const message = data?.error || data?.message || "Something went wrong. Please try again.";
    // Signed out, deactivated, or no longer an admin: App.jsx checks the account again
    if (response.status === 401 || ACCESS_CODES.includes(data?.code)) globalThis.dispatchEvent?.(new Event(ACCESS_CHANGED));
    throw new ApiError(message, response.status, data?.code, data);
  }
  return data;
}

/** Every call returns the response data, or throws an ApiError. */
export const api = {
  get: (path, query) => request("GET", path, { query }),
  post: (path, body, query) => request("POST", path, { body, query }),
  put: (path, body) => request("PUT", path, { body }),
  delete: (path, body) => request("DELETE", path, { body }),
};
