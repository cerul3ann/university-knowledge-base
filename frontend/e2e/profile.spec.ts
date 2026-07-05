import { test, expect } from "@playwright/test";

test("profile: display name, username and password changes", async ({ page }) => {
  const suffix = Date.now();
  const username = `e2e_prof_${suffix}`;
  const renamed = `e2e_prof_new_${suffix}`;
  const password = "password123";
  const newPassword = "brand-new-pass-1";
  const displayName = "Тест Профиль";

  await page.goto("/register");
  await page.getByLabel("Имя пользователя").fill(username);
  await page.getByLabel("Пароль", { exact: true }).fill(password);
  await page.getByLabel("Повторите пароль").fill(password);
  await page.getByRole("button", { name: "Создать учётную запись" }).click();
  await expect(
    page.getByRole("heading", { name: "Поиск по документам" }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Меню пользователя" }).click();
  await page.getByRole("menuitem", { name: "Профиль" }).click();
  await expect(
    page.getByRole("heading", { name: "Профиль", exact: true }),
  ).toBeVisible();

  const nameBlock = page.locator("section.profile__block", {
    hasText: "Отображаемое имя",
  });
  await nameBlock.getByLabel("Отображаемое имя").fill(displayName);
  await nameBlock.getByRole("button", { name: "Сохранить имя" }).click();
  await expect(page.locator(".user-menu__name")).toHaveText(displayName);

  // Negative: wrong current password blocks the username change.
  const loginBlock = page.locator("section.profile__block", {
    hasText: "Изменить логин",
  });
  await loginBlock.getByLabel("Новый логин").fill(renamed);
  await loginBlock.getByLabel("Текущий пароль").fill("wrong-password");
  await loginBlock.getByRole("button", { name: "Изменить логин" }).click();
  await expect(loginBlock.getByRole("alert")).toContainText("Неверный текущий пароль");

  await loginBlock.getByLabel("Новый логин").fill(renamed);
  await loginBlock.getByLabel("Текущий пароль").fill(password);
  await loginBlock.getByRole("button", { name: "Изменить логин" }).click();
  await expect(loginBlock.getByRole("status")).toContainText("Логин изменён");

  await page.getByRole("button", { name: "Меню пользователя" }).click();
  await page.getByRole("menuitem", { name: "Выйти" }).click();
  await expect(
    page.getByRole("heading", { name: "Вход в систему" }),
  ).toBeVisible();

  await page.getByLabel("Имя пользователя").fill(username);
  await page.getByLabel("Пароль", { exact: true }).fill(password);
  await page.getByRole("button", { name: /Войти/ }).click();
  await expect(page.getByRole("alert")).toBeVisible();

  await page.getByLabel("Имя пользователя").fill(renamed);
  await page.getByLabel("Пароль", { exact: true }).fill(password);
  await page.getByRole("button", { name: /Войти/ }).click();
  await expect(
    page.getByRole("heading", { name: "Поиск по документам" }),
  ).toBeVisible();
  await expect(page.locator(".user-menu__name")).toHaveText(displayName);

  await page.getByRole("button", { name: "Меню пользователя" }).click();
  await page.getByRole("menuitem", { name: "Профиль" }).click();
  const passwordBlock = page.locator("section.profile__block", {
    hasText: "Изменить пароль",
  });
  await passwordBlock
    .getByLabel("Текущий пароль", { exact: true })
    .fill(password);
  await passwordBlock.getByLabel("Новый пароль", { exact: true }).fill(newPassword);
  await passwordBlock
    .getByLabel("Повторите новый пароль", { exact: true })
    .fill(newPassword);
  await passwordBlock.getByRole("button", { name: "Изменить пароль" }).click();

  await expect(
    page.getByRole("heading", { name: "Вход в систему" }),
  ).toBeVisible();
  await expect(page.getByRole("status")).toContainText(
    "Пароль изменён. Войдите в систему с новым паролем.",
  );

  // The old password fails; the new password works.
  await page.getByLabel("Имя пользователя").fill(renamed);
  await page.getByLabel("Пароль", { exact: true }).fill(password);
  await page.getByRole("button", { name: /Войти/ }).click();
  await expect(page.getByRole("alert")).toBeVisible();

  await page.getByLabel("Имя пользователя").fill(renamed);
  await page.getByLabel("Пароль", { exact: true }).fill(newPassword);
  await page.getByRole("button", { name: /Войти/ }).click();
  await expect(
    page.getByRole("heading", { name: "Поиск по документам" }),
  ).toBeVisible();
  await expect(page.locator(".user-menu__name")).toHaveText(displayName);
});

// Session 2 changes the password, revoking session 1's token; session 1's next action must redirect to login.
test("profile: a revoked session is redirected to login", async ({ browser }) => {
  const suffix = Date.now();
  const username = `e2e_revoke_${suffix}`;
  const password = "password123";
  const newPassword = "brand-new-pass-2";

  // Session 1: register (auto-login) and open the profile page.
  const context1 = await browser.newContext();
  const page1 = await context1.newPage();
  await page1.goto("/register");
  await page1.getByLabel("Имя пользователя").fill(username);
  await page1.getByLabel("Пароль", { exact: true }).fill(password);
  await page1.getByLabel("Повторите пароль").fill(password);
  await page1.getByRole("button", { name: "Создать учётную запись" }).click();
  await expect(
    page1.getByRole("heading", { name: "Поиск по документам" }),
  ).toBeVisible();
  await page1.getByRole("button", { name: "Меню пользователя" }).click();
  await page1.getByRole("menuitem", { name: "Профиль" }).click();
  await expect(
    page1.getByRole("heading", { name: "Профиль", exact: true }),
  ).toBeVisible();

  // Session 2: log in as the same user and change the password.
  const context2 = await browser.newContext();
  const page2 = await context2.newPage();
  await page2.goto("/login");
  await page2.getByLabel("Имя пользователя").fill(username);
  await page2.getByLabel("Пароль", { exact: true }).fill(password);
  await page2.getByRole("button", { name: /Войти/ }).click();
  await expect(
    page2.getByRole("heading", { name: "Поиск по документам" }),
  ).toBeVisible();
  await page2.getByRole("button", { name: "Меню пользователя" }).click();
  await page2.getByRole("menuitem", { name: "Профиль" }).click();
  const passwordBlock2 = page2.locator("section.profile__block", {
    hasText: "Изменить пароль",
  });
  await passwordBlock2
    .getByLabel("Текущий пароль", { exact: true })
    .fill(password);
  await passwordBlock2
    .getByLabel("Новый пароль", { exact: true })
    .fill(newPassword);
  await passwordBlock2
    .getByLabel("Повторите новый пароль", { exact: true })
    .fill(newPassword);
  await passwordBlock2.getByRole("button", { name: "Изменить пароль" }).click();
  await expect(
    page2.getByRole("heading", { name: "Вход в систему" }),
  ).toBeVisible();

  // Session 1: a profile action now hits a revoked token.
  const nameBlock1 = page1.locator("section.profile__block", {
    hasText: "Отображаемое имя",
  });
  await nameBlock1.getByLabel("Отображаемое имя").fill("После отзыва");
  await nameBlock1.getByRole("button", { name: "Сохранить имя" }).click();

  await expect(
    page1.getByRole("heading", { name: "Вход в систему" }),
  ).toBeVisible();
  await expect(page1.getByRole("status")).toContainText(
    "Сессия истекла или была отозвана. Войдите в систему снова.",
  );

  await context1.close();
  await context2.close();
});
