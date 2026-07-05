import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { isPasswordWithinByteLimit, PASSWORD_BYTE_LIMIT } from "../services/api";

function validate(
  username: string,
  password: string,
  repeat: string,
): string | null {
  if (username.trim().length < 3) {
    return "Имя пользователя должно быть не короче 3 символов";
  }
  if (password.length < 8) {
    return "Пароль должен быть не короче 8 символов";
  }
  // bcrypt only hashes the first 72 bytes, so reject longer passwords.
  if (!isPasswordWithinByteLimit(password)) {
    return `Пароль не должен превышать ${PASSWORD_BYTE_LIMIT} байта в UTF-8`;
  }
  if (password !== repeat) {
    return "Пароли не совпадают";
  }
  return null;
}

export default function RegisterPage() {
  const { user, initializing, register } = useAuth();
  const navigate = useNavigate();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!initializing && user !== null) {
    return <Navigate to="/" replace />;
  }

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const validationError = validate(username, password, repeat);
    if (validationError) {
      setError(validationError);
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      await register(username.trim(), password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось зарегистрироваться");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="auth-page">
      <div className="auth-brand">
        <h1 className="auth-brand__title">База знаний университета</h1>
        <p className="auth-brand__subtitle">
          Поиск по учебным и внутренним документам
        </p>
      </div>

      <form className="auth-card" onSubmit={handleSubmit} noValidate>
        <h2 className="auth-card__heading">Создание учётной записи</h2>

        {error && (
          <p className="auth-card__error" role="alert">
            {error}
          </p>
        )}

        <label className="field">
          <span className="field__label">Имя пользователя</span>
          <input
            className="field__input"
            type="text"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            autoComplete="username"
            minLength={3}
            required
          />
        </label>

        <label className="field">
          <span className="field__label">Пароль</span>
          <input
            className="field__input"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="new-password"
            minLength={8}
            required
          />
        </label>

        <label className="field">
          <span className="field__label">Повторите пароль</span>
          <input
            className="field__input"
            type="password"
            value={repeat}
            onChange={(event) => setRepeat(event.target.value)}
            autoComplete="new-password"
            minLength={8}
            required
          />
        </label>

        <button type="submit" className="button button--primary" disabled={submitting}>
          <UserPlus size={18} aria-hidden="true" />
          {submitting ? "Создание…" : "Создать учётную запись"}
        </button>

        <p className="auth-card__hint">
          Уже есть учётная запись? <Link to="/login">Войти</Link>
        </p>
      </form>
    </main>
  );
}
