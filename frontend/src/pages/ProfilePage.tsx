import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, AtSign, Eye, EyeOff, KeyRound, UserRound } from "lucide-react";
import AppFooter from "../components/AppFooter";
import AppHeader from "../components/AppHeader";
import { useAuth } from "../context/AuthContext";
import {
  isPasswordWithinByteLimit,
  PASSWORD_BYTE_LIMIT,
  SESSION_EXPIRED_MESSAGE,
  SessionExpiredError,
} from "../services/api";

const DISPLAY_NAME_MAX_LENGTH = 60;
const PASSWORD_CHANGED_NOTICE =
  "Пароль изменён. Войдите в систему с новым паролем.";
const OVER_LIMIT_PASSWORD_MESSAGE = `Пароль не должен превышать ${PASSWORD_BYTE_LIMIT} байта в UTF-8`;

function PasswordField({
  id,
  label,
  value,
  onChange,
  autoComplete,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  autoComplete: string;
}) {
  const [visible, setVisible] = useState(false);
  return (
    <label className="field" htmlFor={id}>
      <span className="field__label">{label}</span>
      <span className="field__password">
        <input
          id={id}
          className="field__input"
          type={visible ? "text" : "password"}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          autoComplete={autoComplete}
          required
        />
        <button
          type="button"
          className="field__toggle"
          onClick={() => setVisible((shown) => !shown)}
          aria-label={visible ? "Скрыть пароль" : "Показать пароль"}
          aria-pressed={visible}
        >
          {visible ? (
            <EyeOff size={18} aria-hidden="true" />
          ) : (
            <Eye size={18} aria-hidden="true" />
          )}
        </button>
      </span>
    </label>
  );
}

export default function ProfilePage() {
  const { user, updateDisplayName, changeUsername, changePassword } = useAuth();
  const navigate = useNavigate();

  const goToLoginExpired = () => {
    navigate("/login", {
      replace: true,
      state: { notice: SESSION_EXPIRED_MESSAGE },
    });
  };

  const [displayName, setDisplayName] = useState(user?.display_name ?? "");
  const [nameSaving, setNameSaving] = useState(false);
  const [nameError, setNameError] = useState<string | null>(null);
  const [nameSuccess, setNameSuccess] = useState<string | null>(null);

  const [newUsername, setNewUsername] = useState("");
  const [usernamePassword, setUsernamePassword] = useState("");
  const [usernameSaving, setUsernameSaving] = useState(false);
  const [usernameError, setUsernameError] = useState<string | null>(null);
  const [usernameSuccess, setUsernameSuccess] = useState<string | null>(null);

  const [currentPassword, setCurrentPassword] = useState("");
  const [nextPassword, setNextPassword] = useState("");
  const [repeatPassword, setRepeatPassword] = useState("");
  const [passwordSaving, setPasswordSaving] = useState(false);
  const [passwordError, setPasswordError] = useState<string | null>(null);

  const handleDisplayNameSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setNameError(null);
    setNameSuccess(null);
    setNameSaving(true);
    try {
      await updateDisplayName(displayName);
      setNameSuccess("Отображаемое имя сохранено");
    } catch (err) {
      if (err instanceof SessionExpiredError) {
        goToLoginExpired();
        return;
      }
      setNameError(err instanceof Error ? err.message : "Не удалось сохранить имя");
    } finally {
      setNameSaving(false);
    }
  };

  const handleUsernameSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setUsernameError(null);
    setUsernameSuccess(null);
    setUsernameSaving(true);
    try {
      await changeUsername(newUsername.trim(), usernamePassword);
      setUsernameSuccess("Логин изменён");
      setNewUsername("");
      setUsernamePassword("");
    } catch (err) {
      if (err instanceof SessionExpiredError) {
        goToLoginExpired();
        return;
      }
      setUsernameError(
        err instanceof Error ? err.message : "Не удалось изменить логин",
      );
      setUsernamePassword("");
    } finally {
      setUsernameSaving(false);
    }
  };

  const handlePasswordSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setPasswordError(null);
    if (nextPassword !== repeatPassword) {
      setPasswordError("Новый пароль и его повтор не совпадают");
      return;
    }
    // Mirror the backend's bcrypt byte limit before sending the request.
    if (!isPasswordWithinByteLimit(nextPassword)) {
      setPasswordError(OVER_LIMIT_PASSWORD_MESSAGE);
      return;
    }
    setPasswordSaving(true);
    try {
      await changePassword(currentPassword, nextPassword);
      navigate("/login", {
        replace: true,
        state: { notice: PASSWORD_CHANGED_NOTICE },
      });
    } catch (err) {
      if (err instanceof SessionExpiredError) {
        goToLoginExpired();
        return;
      }
      setPasswordError(
        err instanceof Error ? err.message : "Не удалось изменить пароль",
      );
      setPasswordSaving(false);
    }
  };

  return (
    <div className="app-shell">
      <AppHeader />

      <main className="layout profile">
        <div className="profile__head">
          <div>
            <h1 className="profile__title">Профиль</h1>
            <p className="profile__subtitle">
              Управляйте отображаемым именем, логином и паролем
            </p>
          </div>
          <button
            type="button"
            className="button button--ghost"
            onClick={() => navigate("/")}
          >
            <ArrowLeft size={18} aria-hidden="true" />
            Вернуться к поиску
          </button>
        </div>

        <div className="profile__grid">
          <section className="card profile__block">
            <h2 className="card__title">
              <UserRound size={18} aria-hidden="true" />
              Отображаемое имя
            </h2>
            <form onSubmit={handleDisplayNameSubmit} noValidate>
              {nameError && (
                <p className="auth-card__error" role="alert">
                  {nameError}
                </p>
              )}
              {nameSuccess && !nameError && (
                <p className="auth-card__notice" role="status">
                  {nameSuccess}
                </p>
              )}
              <label className="field" htmlFor="display-name">
                <span className="field__label">Отображаемое имя</span>
                <input
                  id="display-name"
                  className="field__input"
                  type="text"
                  value={displayName}
                  onChange={(event) => setDisplayName(event.target.value)}
                  maxLength={DISPLAY_NAME_MAX_LENGTH}
                  autoComplete="nickname"
                />
              </label>
              <p className="field__readonly">
                Текущий логин: <strong>{user?.username}</strong>
              </p>
              <p className="field__hint">
                Если оставить поле пустым, в интерфейсе будет отображаться логин.
              </p>
              <button
                type="submit"
                className="button button--primary"
                disabled={nameSaving}
              >
                {nameSaving ? "Сохранение…" : "Сохранить имя"}
              </button>
            </form>
          </section>

          <section className="card profile__block">
            <h2 className="card__title">
              <AtSign size={18} aria-hidden="true" />
              Изменить логин
            </h2>
            <form onSubmit={handleUsernameSubmit} noValidate>
              {usernameError && (
                <p className="auth-card__error" role="alert">
                  {usernameError}
                </p>
              )}
              {usernameSuccess && !usernameError && (
                <p className="auth-card__notice" role="status">
                  {usernameSuccess}
                </p>
              )}
              <label className="field" htmlFor="new-username">
                <span className="field__label">Новый логин</span>
                <input
                  id="new-username"
                  className="field__input"
                  type="text"
                  value={newUsername}
                  onChange={(event) => setNewUsername(event.target.value)}
                  autoComplete="username"
                  minLength={3}
                  required
                />
              </label>
              <PasswordField
                id="username-current-password"
                label="Текущий пароль"
                value={usernamePassword}
                onChange={setUsernamePassword}
                autoComplete="current-password"
              />
              <button
                type="submit"
                className="button button--primary"
                disabled={usernameSaving}
              >
                {usernameSaving ? "Сохранение…" : "Изменить логин"}
              </button>
            </form>
          </section>

          <section className="card profile__block">
            <h2 className="card__title">
              <KeyRound size={18} aria-hidden="true" />
              Изменить пароль
            </h2>
            <form onSubmit={handlePasswordSubmit} noValidate>
              {passwordError && (
                <p className="auth-card__error" role="alert">
                  {passwordError}
                </p>
              )}
              <PasswordField
                id="current-password"
                label="Текущий пароль"
                value={currentPassword}
                onChange={setCurrentPassword}
                autoComplete="current-password"
              />
              <PasswordField
                id="next-password"
                label="Новый пароль"
                value={nextPassword}
                onChange={setNextPassword}
                autoComplete="new-password"
              />
              <PasswordField
                id="repeat-password"
                label="Повторите новый пароль"
                value={repeatPassword}
                onChange={setRepeatPassword}
                autoComplete="new-password"
              />
              <p className="field__hint">
                После смены пароля потребуется войти заново с новым паролем.
              </p>
              <button
                type="submit"
                className="button button--primary"
                disabled={passwordSaving}
              >
                {passwordSaving ? "Сохранение…" : "Изменить пароль"}
              </button>
            </form>
          </section>
        </div>
      </main>

      <AppFooter />
    </div>
  );
}
