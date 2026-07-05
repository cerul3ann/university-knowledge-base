import { FileText } from "lucide-react";
import type { SearchResponse } from "../types";
import Highlight from "./Highlight";

interface SearchResultsProps {
  data: SearchResponse | null;
  query: string;
  loading: boolean;
  error: string | null;
  /** True once the user has run at least one search. */
  searched: boolean;
  /** True when the user has at least one document ready for search. */
  hasReadyDocuments: boolean;
  /** Neutral example queries offered before the first search. */
  suggestions: string[];
  /** Fill the search box with a suggestion without running a search. */
  onSuggestion: (query: string) => void;
  /** Move focus to the upload zone when there is nothing to search yet. */
  onFocusUpload: () => void;
  onPageChange: (page: number) => void;
}

const EMPTY_MESSAGE =
  "По вашему запросу ничего не найдено. Попробуйте изменить формулировку";

export default function SearchResults({
  data,
  query,
  loading,
  error,
  searched,
  hasReadyDocuments,
  suggestions,
  onSuggestion,
  onFocusUpload,
  onPageChange,
}: SearchResultsProps) {
  if (loading) {
    return (
      <p className="muted results__status" role="status">
        Идёт поиск…
      </p>
    );
  }
  if (error) {
    return (
      <p className="results__error" role="alert">
        {error}
      </p>
    );
  }
  if (!searched || !data) {
    // Without a single ready document there is nothing to search yet, so the
    // user is guided straight to the upload zone instead of the search hints.
    if (!hasReadyDocuments) {
      return (
        <div className="empty-state">
          <p className="empty-state__title">Пока нечего искать</p>
          <p className="empty-state__text">
            Загрузите хотя бы один документ, чтобы начать поиск.
          </p>
          <button
            type="button"
            className="button button--secondary empty-state__action"
            onClick={onFocusUpload}
          >
            Перейти к загрузке
          </button>
        </div>
      );
    }
    return (
      <div className="empty-state empty-state--start">
        <p className="empty-state__title">
          Найдите информацию в загруженных документах
        </p>
        <p className="empty-state__text">
          Введите тему, термин или фразу в поисковую строку. Поиск выполняется
          только по вашим документам.
        </p>
        {suggestions.length > 0 && (
          <div
            className="suggestion-chips"
            aria-label="Примеры поисковых запросов"
          >
            {suggestions.map((item) => (
              <button
                key={item}
                type="button"
                className="chip"
                onClick={() => onSuggestion(item)}
              >
                {item}
              </button>
            ))}
          </div>
        )}
      </div>
    );
  }
  if (data.results.length === 0) {
    return (
      <div className="empty-state">
        <p className="empty-state__title">Ничего не найдено</p>
        <p className="empty-state__text">{EMPTY_MESSAGE}</p>
      </div>
    );
  }

  return (
    <div className="results">
      <p className="results__summary">Найдено: {data.total} результатов</p>
      <ul className="result-list">
        {data.results.map((item) => (
          <li key={item.chunk_id} className="result-card">
            <div className="result-card__header">
              <span className="result-card__file">
                <FileText size={16} aria-hidden="true" />
                {item.file_name}
              </span>
              <span className="result-card__page">Страница {item.page}</span>
            </div>
            <p className="result-card__text">
              <Highlight text={item.text} query={query} />
            </p>
            <span className="result-card__score">
              Релевантность: {item.score.toFixed(2)}
            </span>
          </li>
        ))}
      </ul>

      {data.total_pages > 1 && (
        <div className="pagination">
          <button
            type="button"
            className="button button--secondary"
            onClick={() => onPageChange(data.page - 1)}
            disabled={data.page <= 1}
          >
            Назад
          </button>
          <span className="pagination__label">
            Страница {data.page} из {data.total_pages}
          </span>
          <button
            type="button"
            className="button button--secondary"
            onClick={() => onPageChange(data.page + 1)}
            disabled={data.page >= data.total_pages}
          >
            Вперёд
          </button>
        </div>
      )}
    </div>
  );
}
