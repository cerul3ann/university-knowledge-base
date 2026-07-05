import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { LogOut, UserRound } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function AppHeader() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onClickOutside(event: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  const displayLabel = user?.display_name?.trim()
    ? user.display_name
    : (user?.username ?? "");
  const initial = displayLabel
    ? displayLabel.charAt(0).toUpperCase()
    : "?";

  return (
    <header className="app-header">
      <div className="app-header__brand">
        <span className="app-header__title">База знаний университета</span>
        <span className="app-header__subtitle">
          Поиск по учебным и внутренним материалам
        </span>
      </div>

      <div className="app-header__actions">
        <span className="app-status" title="Система активна">
          <span className="app-status__dot" aria-hidden="true" />
          Система активна
        </span>

        <div className="user-menu" ref={menuRef}>
          <button
            type="button"
            className="user-menu__trigger"
            onClick={() => setMenuOpen((open) => !open)}
            aria-haspopup="menu"
            aria-expanded={menuOpen}
            aria-label="Меню пользователя"
          >
            <span className="user-menu__name">{displayLabel}</span>
            <span className="user-menu__avatar" aria-hidden="true">
              {initial}
            </span>
          </button>

          {menuOpen && (
            <div className="user-menu__dropdown" role="menu">
              <div className="user-menu__identity">
                <span className="user-menu__identity-name">{displayLabel}</span>
                {user?.display_name?.trim() && (
                  <span className="user-menu__identity-login">
                    @{user.username}
                  </span>
                )}
              </div>
              <button
                type="button"
                className="user-menu__item"
                onClick={() => {
                  setMenuOpen(false);
                  navigate("/profile");
                }}
                role="menuitem"
              >
                <UserRound size={16} aria-hidden="true" />
                Профиль
              </button>
              <button
                type="button"
                className="user-menu__logout"
                onClick={() => void logout()}
                role="menuitem"
              >
                <LogOut size={16} aria-hidden="true" />
                Выйти
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
