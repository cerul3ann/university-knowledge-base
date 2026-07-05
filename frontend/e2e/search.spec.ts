import { test, expect } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const fixture = path.resolve(
  here,
  "../../backend/tests/fixtures/sample.pdf",
);

test("register, upload a document and find it via search", async ({ page }) => {
  const username = `e2e_${Date.now()}`;
  const password = "password123";

  await page.goto("/register");
  await expect(
    page.getByRole("heading", { name: "Создание учётной записи" }),
  ).toBeVisible();

  await page.getByLabel("Имя пользователя").fill(username);
  await page.getByLabel("Пароль", { exact: true }).fill(password);
  await page.getByLabel("Повторите пароль").fill(password);
  await page
    .getByRole("button", { name: "Создать учётную запись" })
    .click();

  await expect(
    page.getByRole("heading", { name: "Поиск по документам" }),
  ).toBeVisible();

  await page.setInputFiles('input[type="file"]', fixture);
  await expect(page.locator(".status--ready").first()).toBeVisible({
    timeout: 30_000,
  });

  await page.getByLabel("Поисковый запрос").fill("search");
  await page.getByLabel("Поисковый запрос").press("Enter");

  const firstCard = page.locator(".result-card").first();
  await expect(firstCard).toBeVisible({ timeout: 15_000 });
  await expect(firstCard.locator("mark").first()).toBeVisible();

  await page.getByRole("button", { name: "Меню пользователя" }).click();
  await page.getByRole("menuitem", { name: "Выйти" }).click();
  await expect(
    page.getByRole("heading", { name: "Вход в систему" }),
  ).toBeVisible();

  // The protected home page is not reachable without a session.
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Вход в систему" }),
  ).toBeVisible();
});

test("document summary, filter and 'search in document' work together", async ({
  page,
}) => {
  const username = `e2e_filter_${Date.now()}`;
  const password = "password123";

  await page.goto("/register");
  await page.getByLabel("Имя пользователя").fill(username);
  await page.getByLabel("Пароль", { exact: true }).fill(password);
  await page.getByLabel("Повторите пароль").fill(password);
  await page.getByRole("button", { name: "Создать учётную запись" }).click();

  await expect(
    page.getByRole("heading", { name: "Поиск по документам" }),
  ).toBeVisible();

  await expect(page.getByText("Пока нечего искать")).toBeVisible();

  await page.setInputFiles('input[type="file"]', fixture);
  await expect(page.locator(".document-card .status--ready")).toBeVisible({
    timeout: 30_000,
  });

  await expect(page.locator(".summary-card--ready")).toContainText("1");

  // The "search in document" button preselects the filter and focuses input.
  await page.getByRole("button", { name: /Искать в документе/ }).click();
  await expect(page.locator(".search-filter__select")).not.toHaveValue("");
  await expect(page.getByLabel("Поисковый запрос")).toBeFocused();

  await page.getByLabel("Поисковый запрос").fill("search");
  await page.getByLabel("Поисковый запрос").press("Enter");
  await expect(page.locator(".result-card").first()).toBeVisible({
    timeout: 15_000,
  });
});
