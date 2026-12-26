import assert from "node:assert/strict";
import { afterEach, test } from "node:test";

import { api } from "./client.js";

const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
});

function mockFetch(status, body) {
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url, ...options });
    return new Response(typeof body === "string" ? body : JSON.stringify(body), { status });
  };
  return calls;
}

test("encodes query values", async () => {
  const calls = mockFetch(200, { ok: 1 });
  assert.deepEqual(await api.get("/api/students", { sec_code: "A/B #1", sem: "1st Semester" }), { ok: 1 });
  assert.equal(calls[0].url, "/api/students?sec_code=A%2FB+%231&sem=1st+Semester");
  assert.equal(calls[0].body, undefined);
});

test("sends JSON without changing the values", async () => {
  const calls = mockFetch(200, { message: "Saved" });
  await api.put("/api/v2/class_record", { asmtScore: null, percentage: "27.00" });
  assert.equal(calls[0].method, "PUT");
  assert.equal(calls[0].body, '{"asmtScore":null,"percentage":"27.00"}');
  assert.equal(calls[0].headers["Content-Type"], "application/json");
});

test("leaves file uploads as they are", async () => {
  const calls = mockFetch(200, { viable_data: [] });
  const form = new FormData();
  await api.post("/api/import/student", form, { sem: "1" });
  assert.equal(calls[0].body, form);
  assert.equal(calls[0].headers, undefined);
  assert.equal(calls[0].url, "/api/import/student?sem=1");
});

test("throws the message from Flask", async () => {
  mockFetch(404, { success: false, error: "Section not found." });
  await assert.rejects(api.get("/api/students"), { name: "ApiError", message: "Section not found.", status: 404 });
});

test("treats success: false as a failure", async () => {
  mockFetch(200, { success: false, error: "Not enrolled" });
  await assert.rejects(api.post("/api/unenroll", {}), { message: "Not enrolled", status: 200 });
});

test("handles a reply that is not JSON", async () => {
  mockFetch(500, "<h1>Error</h1>");
  await assert.rejects(api.get("/api/section"), { message: "Something went wrong. Please try again.", status: 500 });
});

test("reports a lost connection with status 0", async () => {
  globalThis.fetch = async () => {
    throw new TypeError("Failed to fetch");
  };
  await assert.rejects(api.get("/api/section"), { status: 0 });
});
