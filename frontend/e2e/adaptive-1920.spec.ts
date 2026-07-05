import { test, expect } from "@playwright/test";
import type { Page } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const fixture = path.resolve(here, "../../backend/tests/fixtures/sample.pdf");

// A single wide desktop viewport. The application already ships checks for
// 320 / 768 / 1440; this spec adds the 1920px case (FE-09) so the full-HD
// layout is verified automatically instead of by eye.
const WIDE = { width: 1920, height: 1080 };

/** Fail if the page overflows horizontally at the current viewport. */
async function expectNoHorizontalScroll(page: Page) {
  const overflow = await page.evaluate(() => {
    const doc = document.documentElement;
    // A 1px rounding slack avoids false positives from sub-pixel layout.
    return doc.scrollWidth - doc.clientWidth;
  });
  expect(overflow).toBeLessThanOrEqual(1);
}

/**
 * On a 1920px screen the centred content column must stay readable rather than
 * stretching edge to edge. The layout caps at 1200px + padding, so anything
 * under ~1300px proves the width guard is in effect.
 */
async function expectContentNotStretched(page: Page) {
  const box = await page.locator(".layout").boundingBox();
  expect(box).not.toBeNull();
  expect(box!.width).toBeLessThan(1300);
}

test.describe("1920px full-HD adaptivity", () => {
  test.use({ viewport: WIDE });

  test("auth screens fit the full-HD viewport", async ({ page }) => {
    await page.goto("/login");
    await expect(
      page.getByRole("heading", { name: "Вход в систему" }),
    ).toBeVisible();
    await expect(page.locator(".auth-card")).toBeVisible();
    await expectNoHorizontalScroll(page);

    await page.goto("/register");
    await expect(
      page.getByRole("heading", { name: "Создание учётной записи" }),
    ).toBeVisible();
    await expect(page.locator(".auth-card")).toBeVisible();
    await expectNoHorizontalScroll(page);
  });

  test("home page renders cleanly at 1920px across its key states", async ({
    page,
  }) => {
    const username = `e2e_1920_${Date.now()}`;
    const password = "password123";

    // Register (auto-login) to reach the protected home page.
    await page.goto("/register");
    await page.getByLabel("Имя пользователя").fill(username);
    await page.getByLabel("Пароль", { exact: true }).fill(password);
    await page.getByLabel("Повторите пароль").fill(password);
    await page.getByRole("button", { name: "Создать учётную запись" }).click();

    // --- State 1: empty home ---
    await expect(
      page.getByRole("heading", { name: "Поиск по документам" }),
    ).toBeVisible();
    // Core regions all render at this width.
    await expect(page.locator(".app-header")).toBeVisible();
    await expect(page.getByRole("button", { name: "Меню пользователя" })).toBeVisible();
    await expect(page.locator(".summary")).toBeVisible();
    await expect(page.locator(".dropzone")).toBeVisible();
    await expect(page.getByLabel("Поисковый запрос")).toBeVisible();
    await expect(page.locator(".app-footer")).toBeVisible();
    await expectNoHorizontalScroll(page);
    await expectContentNotStretched(page);

    // --- State 2: a ready document ---
    await page.setInputFiles('input[type="file"]', fixture);
    await expect(page.locator(".document-card .status--ready")).toBeVisible({
      timeout: 30_000,
    });

    // The document-scoped filter is present once a ready document exists.
    await expect(page.locator(".search-filter__select")).toBeVisible();

    // The "search in document" and "delete" controls must not overlap.
    const searchBtn = page.locator(".document-card__search").first();
    const deleteBtn = page.locator(".document-card__delete").first();
    const searchBox = await searchBtn.boundingBox();
    const deleteBox = await deleteBtn.boundingBox();
    expect(searchBox).not.toBeNull();
    expect(deleteBox).not.toBeNull();
    const overlaps =
      searchBox!.x < deleteBox!.x + deleteBox!.width &&
      searchBox!.x + searchBox!.width > deleteBox!.x &&
      searchBox!.y < deleteBox!.y + deleteBox!.height &&
      searchBox!.y + searchBox!.height > deleteBox!.y;
    expect(overlaps).toBe(false);
    await expectNoHorizontalScroll(page);
    await expectContentNotStretched(page);

    // --- State 3: search results ---
    await page.getByLabel("Поисковый запрос").fill("search");
    await page.getByLabel("Поисковый запрос").press("Enter");
    await expect(page.locator(".result-card").first()).toBeVisible({
      timeout: 15_000,
    });
    await expectNoHorizontalScroll(page);
    await expectContentNotStretched(page);
  });
});
