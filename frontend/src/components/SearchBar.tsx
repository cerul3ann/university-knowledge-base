import { useEffect, useId, useRef, useState } from "react";
import type { RefObject } from "react";
import { Search } from "lucide-react";
import type { DocumentItem } from "../types";
import { fetchSuggestions } from "../services/api";

interface SearchBarProps {
  value: string;
  onChange: (value: string) => void;
  onSearch: () => void;
  loading: boolean;
  /** Ready documents the user can restrict the search to. */
  documents: DocumentItem[];
  /** Currently selected document id, or null for "all documents". */
  selectedDocumentId: string | null;
  onDocumentChange: (documentId: string | null) => void;
  /** Source page filter, or null for "all pages". Only used within a document. */
  sourcePage: number | null;
  onSourcePageChange: (page: number | null) => void;
  /** Ref to the text input so other components can focus it. */
  inputRef: RefObject<HTMLInputElement>;
}

// Suggestions are only requested once the user has typed a meaningful prefix,
// and the request is debounced to avoid a call on every keystroke.
const MIN_PREFIX_LENGTH = 2;
const DEBOUNCE_MS = 300;

export default function SearchBar({
  value,
  onChange,
  onSearch,
  loading,
  documents,
  selectedDocumentId,
  onDocumentChange,
  sourcePage,
  onSourcePageChange,
  inputRef,
}: SearchBarProps) {
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  // Set right after a suggestion is picked so the dropdown does not immediately
  // reopen with the very query the user just accepted.
  const [dismissed, setDismissed] = useState(false);
  const fieldRef = useRef<HTMLDivElement>(null);
  const listboxId = useId();

  const trimmed = value.trim();

  // Debounced, best-effort fetch of history-based suggestions.
  useEffect(() => {
    if (dismissed || trimmed.length < MIN_PREFIX_LENGTH) {
      setSuggestions([]);
      setOpen(false);
      return;
    }
    let active = true;
    const timer = window.setTimeout(async () => {
      const items = await fetchSuggestions(trimmed);
      if (!active) {
        return;
      }
      setSuggestions(items);
      setOpen(items.length > 0);
      setActiveIndex(-1);
    }, DEBOUNCE_MS);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [trimmed, dismissed]);

  // Close the dropdown when the user clicks outside the search field.
  useEffect(() => {
    if (!open) {
      return;
    }
    const onPointerDown = (event: MouseEvent) => {
      if (fieldRef.current && !fieldRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [open]);

  const submit = () => {
    if (trimmed.length > 0) {
      setOpen(false);
      onSearch();
    }
  };

  const applySuggestion = (suggestion: string) => {
    // Fill the field but never auto-run the search; the user stays in control.
    onChange(suggestion);
    setDismissed(true);
    setOpen(false);
    setActiveIndex(-1);
    inputRef.current?.focus();
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (open && suggestions.length > 0) {
      if (event.key === "ArrowDown") {
        event.preventDefault();
        setActiveIndex((index) => (index + 1) % suggestions.length);
        return;
      }
      if (event.key === "ArrowUp") {
        event.preventDefault();
        setActiveIndex((index) =>
          index <= 0 ? suggestions.length - 1 : index - 1,
        );
        return;
      }
      if (event.key === "Escape") {
        setOpen(false);
        setDismissed(true);
        return;
      }
      if (event.key === "Enter" && activeIndex >= 0) {
        event.preventDefault();
        applySuggestion(suggestions[activeIndex]);
        return;
      }
    }
    if (event.key === "Enter") {
      submit();
    }
  };

  return (
    <div className="search-panel">
      <div className="search-bar">
        <div
          className="search-bar__field"
          ref={fieldRef}
          role="combobox"
          aria-expanded={open}
          aria-owns={listboxId}
          aria-haspopup="listbox"
        >
          <Search className="search-bar__icon" size={18} aria-hidden="true" />
          <input
            ref={inputRef}
            type="text"
            className="search-bar__input"
            placeholder="Введите тему, термин или фразу"
            value={value}
            onChange={(event) => {
              setDismissed(false);
              onChange(event.target.value);
            }}
            onKeyDown={handleKeyDown}
            aria-label="Поисковый запрос"
            aria-autocomplete="list"
            aria-controls={listboxId}
            aria-activedescendant={
              activeIndex >= 0 ? `${listboxId}-option-${activeIndex}` : undefined
            }
            autoComplete="off"
          />
          {open && suggestions.length > 0 && (
            <ul
              className="search-suggestions"
              id={listboxId}
              role="listbox"
              aria-label="Подсказки из истории поиска"
            >
              {suggestions.map((suggestion, index) => (
                <li
                  key={suggestion}
                  id={`${listboxId}-option-${index}`}
                  role="option"
                  aria-selected={index === activeIndex}
                  className={
                    index === activeIndex
                      ? "search-suggestions__item search-suggestions__item--active"
                      : "search-suggestions__item"
                  }
                  onMouseDown={(event) => {
                    // Prevent the input from losing focus before we handle it.
                    event.preventDefault();
                    applySuggestion(suggestion);
                  }}
                  onMouseEnter={() => setActiveIndex(index)}
                >
                  {suggestion}
                </li>
              ))}
            </ul>
          )}
        </div>
        <button
          type="button"
          className="button button--primary search-bar__button"
          onClick={submit}
          disabled={loading}
        >
          {loading ? "Поиск…" : "Найти"}
        </button>
      </div>

      {documents.length > 0 && (
        <div className="search-filters">
          <label className="search-filter">
            <span className="search-filter__label">Искать в:</span>
            <select
              className="search-filter__select"
              value={selectedDocumentId ?? ""}
              onChange={(event) =>
                onDocumentChange(event.target.value || null)
              }
            >
              <option value="">Все документы</option>
              {documents.map((doc) => (
                <option key={doc.id} value={doc.id}>
                  {doc.file_name}
                </option>
              ))}
            </select>
          </label>

          {selectedDocumentId && (
            <label className="search-filter search-filter--page">
              <span className="search-filter__label">Страница:</span>
              <input
                type="number"
                min={1}
                step={1}
                inputMode="numeric"
                className="search-filter__page-input"
                placeholder="Все"
                value={sourcePage ?? ""}
                onChange={(event) => {
                  const raw = event.target.value.trim();
                  if (raw === "") {
                    onSourcePageChange(null);
                    return;
                  }
                  const parsed = Number.parseInt(raw, 10);
                  onSourcePageChange(
                    Number.isFinite(parsed) && parsed >= 1 ? parsed : null,
                  );
                }}
                aria-label="Номер страницы для поиска"
              />
            </label>
          )}
        </div>
      )}
    </div>
  );
}
