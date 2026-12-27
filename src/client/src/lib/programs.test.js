import assert from "node:assert/strict";
import { test } from "node:test";

import { cleanProgram, findProgram, programFieldOf, programUrl, validateProgram } from "./programs.js";

const found = (errors) => Object.fromEntries(Object.entries(errors).filter(([, message]) => message));
const program = (...outcomes) => ({ code: "BSCS", name: "Computer Science", outcomes });

test("every missing field has its own message", () => {
  assert.deepEqual(found(validateProgram({ code: " ", name: "", outcomes: ["One", " "] })), {
    code: "Enter the code of the program", name: "Enter the name of the program", outcome1: "Describe this outcome",
  });
  assert.deepEqual(found(validateProgram(program("One"))), {});
});

test("says when a description is too long", () => {
  assert.equal(validateProgram(program("x".repeat(500))).outcome0, undefined);
  assert.equal(validateProgram(program("x".repeat(501))).outcome0, "Use up to 500 characters. This has 501.");
});

test("cleans the program before it is sent, without codes for the outcomes", () => {
  assert.deepEqual(cleanProgram({ code: " bscs ", name: " CS ", outcomes: [" One "] }), {
    code: "BSCS", name: "CS", outcomes: [{ description: "One" }],
  });
});

test("shows an error from Flask beside its field", () => {
  assert.equal(programFieldOf({ status: 409, message: "This program already exists." }), "code");
  assert.equal(programFieldOf({ status: 400, message: "Code can't be longer than 10 characters." }), "code");
  assert.equal(programFieldOf({ status: 400, message: "Name cannot be empty." }), "name");
  assert.equal(programFieldOf({ status: 0, message: "Could not reach the server." }), null);
});

test("an address has the ID of the program, and an old one with its code still works", () => {
  const programs = [{ id: 7, code: "BS/IT" }, { id: 8, code: "7" }];
  assert.equal(programUrl(programs[0], "/setup"), "/admin/programs/7/setup");
  assert.equal(findProgram(programs, "7"), programs[0]);
  assert.equal(findProgram(programs, "bs/it"), programs[0]);
  assert.equal(findProgram(programs, "9"), undefined);
});
