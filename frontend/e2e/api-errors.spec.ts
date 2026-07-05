import { test, expect } from "@playwright/test";
import {
  extractErrorCode,
  extractErrorMessage,
  isPasswordWithinByteLimit,
  passwordByteLength,
} from "../src/services/api";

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

test("reads the machine-readable error code from the envelope", () => {
  const revoked = { error: { status_code: 401, code: "invalid_token" } };
  const wrongPass = {
    error: { status_code: 401, code: "invalid_current_password" },
  };
  expect(extractErrorCode(revoked)).toBe("invalid_token");
  expect(extractErrorCode(wrongPass)).toBe("invalid_current_password");
});

test("returns null when no error code is present", () => {
  expect(extractErrorCode({ error: { status_code: 401 } })).toBeNull();
  expect(extractErrorCode({})).toBeNull();
  expect(extractErrorCode(null)).toBeNull();
});

test("measures password length in UTF-8 bytes, not characters", () => {
  // 36 Cyrillic letters are 36 characters but 72 bytes (2 bytes each).
  expect(passwordByteLength("я".repeat(36))).toBe(72);
  expect(isPasswordWithinByteLimit("я".repeat(36))).toBe(true);
  // One more letter tips it over the 72-byte limit.
  expect(isPasswordWithinByteLimit("я".repeat(37))).toBe(false);
  // Exactly 72 ASCII bytes is allowed; 73 is not.
  expect(isPasswordWithinByteLimit("a".repeat(72))).toBe(true);
  expect(isPasswordWithinByteLimit("a".repeat(73))).toBe(false);
});
