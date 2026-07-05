import { test, expect } from "@playwright/test";
import { extractErrorMessage } from "../src/services/api";

// Pure unit checks for the error-parsing helper the API layer relies on to turn
// backend error bodies into user-facing messages. No browser or running stack
// is required.

test("reads the message from the unified error envelope", () => {
  const body = { error: { status_code: 409, message: "Имя занято" } };
  expect(extractErrorMessage(body)).toBe("Имя занято");
});

test("reads a string FastAPI detail field", () => {
  expect(extractErrorMessage({ detail: "Некорректный запрос" })).toBe(
    "Некорректный запрос",
  );
});

test("reads the first message from a FastAPI detail array", () => {
  const body = { detail: [{ loc: ["body", "username"], msg: "too short" }] };
  expect(extractErrorMessage(body)).toBe("too short");
});

test("returns null when the body carries no usable message", () => {
  expect(extractErrorMessage({})).toBeNull();
  expect(extractErrorMessage(null)).toBeNull();
  expect(extractErrorMessage("<html>502</html>")).toBeNull();
  expect(extractErrorMessage({ error: { status_code: 500 } })).toBeNull();
});
