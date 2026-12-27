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
  await api.put("/api/classes/1/scores", { score: null, percentage: "27.00" });
  assert.equal(calls[0].method, "PUT");
  assert.equal(calls[0].body, '{"score":null,"percentage":"27.00"}');
  assert.equal(calls[0].headers["Content-Type"], "application/json");
});

test("throws the message from Flask", async () => {
  mockFetch(404, { success: false, error: "Section not found." });
  await assert.rejects(api.get("/api/students"), { name: "ApiError", message: "Section not found.", status: 404 });
});

test("gets a file with its name, or the message from Flask", async () => {
  globalThis.fetch = async () => new Response("PK", { headers: { "Content-Disposition": "attachment; filename=CSC181_CS3_2026-2027_1st-Semester.xlsx" } });
  const { name, blob } = await api.file("/api/classes/1/export");
  assert.equal(name, "CSC181_CS3_2026-2027_1st-Semester.xlsx");
  assert.equal(await blob.text(), "PK");
  mockFetch(409, { success: false, error: "This class has no grades to export yet." });
  await assert.rejects(api.file("/api/classes/1/export"), { message: "This class has no grades to export yet.", status: 409 });
});

test("treats success: false as a failure", async () => {
  mockFetch(200, { success: false, error: "Not enrolled" });
  await assert.rejects(api.post("/api/classes/1/enrollments/1", {}), { message: "Not enrolled", status: 200 });
});

test("handles a reply that is not JSON", async () => {
  mockFetch(500, "<h1>Error</h1>");
  await assert.rejects(api.get("/api/classes"), { message: "Something went wrong. Please try again.", status: 500 });
});

test("reports a lost connection with status 0", async () => {
  globalThis.fetch = async () => {
    throw new TypeError("Failed to fetch");
  };
  await assert.rejects(api.get("/api/classes"), { status: 0 });
});
