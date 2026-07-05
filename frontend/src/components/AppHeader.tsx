import { useEffect, useRef, useState } from "react";
import { LogOut } from "lucide-react";
import { useAuth } from "../context/AuthContext";

/** Compact application header with brand text and the user menu. */
export default function AppHeader() {
  const { user, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  // Close the dropdown when clicking anywhere outside of it.
  useEffect(() => {
    function onClickOutside(event: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  const initial = user ? user.username.charAt(0).toUpperCase() : "?";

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
            <span className="user-menu__name">{user?.username}</span>
            <span className="user-menu__avatar" aria-hidden="true">
              {initial}
            </span>
          </button>

          {menuOpen && (
            <div className="user-menu__dropdown" role="menu">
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
