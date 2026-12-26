/** A failed request. `status` is 0 when the server could not be reached. */
export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

let send = (url, options) => fetch(url, options);

/** Replace the network, so the preview can run on made-up data. */
export function setTransport(transport) {
  send = transport;
}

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
    response = await send(url, options);
  } catch {
    throw new ApiError("Could not reach the server. Check your connection.", 0);
  }

  const data = await response.json().catch(() => null);
  if (!response.ok || data === null || data.success === false) {
    const message = data?.error || data?.message || "Something went wrong. Please try again.";
    throw new ApiError(message, response.status);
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
