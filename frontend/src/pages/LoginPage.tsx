import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { LogIn } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { user, initializing, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const notice =
    (location.state as { notice?: string } | null)?.notice ?? null;

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!initializing && user !== null) {
    return <Navigate to="/" replace />;
  }

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(username.trim(), password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось войти");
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
        <h2 className="auth-card__heading">Вход в систему</h2>

        {notice && !error && (
          <p className="auth-card__notice" role="status">
            {notice}
          </p>
        )}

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
            autoComplete="current-password"
            required
          />
        </label>

        <button type="submit" className="button button--primary" disabled={submitting}>
          <LogIn size={18} aria-hidden="true" />
          {submitting ? "Вход…" : "Войти"}
        </button>

        <p className="auth-card__hint">
          Нет учётной записи? <Link to="/register">Создать учётную запись</Link>
        </p>
      </form>
    </main>
  );
}
