import { test, expect } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const fixture = path.resolve(here, "../../backend/tests/fixtures/sample.pdf");

/** Register a fresh user (auto-login) and land on the home page. */
async function registerFreshUser(
  page: import("@playwright/test").Page,
  prefix: string,
) {
  const username = `${prefix}_${Date.now()}`;
  await page.goto("/register");
  await page.getByLabel("Имя пользователя").fill(username);
  await page.getByLabel("Пароль", { exact: true }).fill("password123");
  await page.getByLabel("Повторите пароль").fill("password123");
  await page.getByRole("button", { name: "Создать учётную запись" }).click();
  await expect(
    page.getByRole("heading", { name: "Поиск по документам" }),
  ).toBeVisible();
}

test("page filter adds source_page to the scoped search request", async ({
  page,
}) => {
  await registerFreshUser(page, "e2e_page");

  await page.setInputFiles('input[type="file"]', fixture);
  await expect(page.locator(".document-card .status--ready")).toBeVisible({
    timeout: 30_000,
  });

  // Scope the search to the uploaded document; the page filter only appears
  // once a specific document is chosen.
  await page.getByRole("button", { name: /Искать в документе/ }).click();
  const pageInput = page.getByLabel("Номер страницы для поиска");
  await expect(pageInput).toBeVisible();
  await pageInput.fill("1");

  // The outgoing request must carry both document_id and source_page.
  const [request] = await Promise.all([
    page.waitForRequest(
      (req) =>
        req.url().includes("/api/v1/search?") &&
        req.url().includes("source_page=1"),
    ),
    (async () => {
      await page.getByLabel("Поисковый запрос").fill("search");
      await page.getByLabel("Поисковый запрос").press("Enter");
    })(),
  ]);
  expect(request.url()).toContain("document_id=");
  expect(request.url()).toContain("source_page=1");
});

test("history suggestions fill the field without auto-searching", async ({
  page,
}) => {
  await registerFreshUser(page, "e2e_suggest");

  await page.setInputFiles('input[type="file"]', fixture);
  await expect(page.locator(".document-card .status--ready")).toBeVisible({
    timeout: 30_000,
  });

  // Build a history entry the suggestion endpoint can surface.
  await page.getByLabel("Поисковый запрос").fill("search");
  await page.getByLabel("Поисковый запрос").press("Enter");
  await expect(page.locator(".result-card").first()).toBeVisible({
    timeout: 15_000,
  });

  // Clear and type a matching prefix; the debounced dropdown should appear.
  const input = page.getByLabel("Поисковый запрос");
  await input.fill("");
  await input.fill("sea");

  const option = page.getByRole("option", { name: "search" });
  await expect(option).toBeVisible({ timeout: 5_000 });

  // Selecting a suggestion fills the field but must NOT run a search: no new
  // request should fire from the click alone.
  let searchFired = false;
  page.on("request", (req) => {
    if (req.url().includes("/api/v1/search?")) {
      searchFired = true;
    }
  });
  await option.click();
  await expect(input).toHaveValue("search");
  // Give any (unwanted) request a brief window to appear.
  await page.waitForTimeout(500);
  expect(searchFired).toBe(false);
});
