import { useState } from "react";
import { Download, History } from "lucide-react";
import type { SearchHistoryItem } from "../types";
import { exportSearchHistory } from "../services/api";

interface SearchHistoryProps {
  history: SearchHistoryItem[];
  onSelect: (query: string) => void;
}

/** Decline the Russian noun "результат" to agree with a count. */
function resultsLabel(count: number): string {
  const mod100 = count % 100;
  const mod10 = count % 10;
  if (mod100 >= 11 && mod100 <= 14) {
    return `${count} результатов`;
  }
  if (mod10 === 1) {
    return `${count} результат`;
  }
  if (mod10 >= 2 && mod10 <= 4) {
    return `${count} результата`;
  }
  return `${count} результатов`;
}

/**
 * Collapse consecutive identical queries, keeping the most recent record.
 *
 * The backend intentionally keeps every executed query, but repeating the same
 * term back-to-back in the UI adds no value, so neighbouring duplicates are
 * merged here without touching the stored history.
 */
function dedupeConsecutive(history: SearchHistoryItem[]): SearchHistoryItem[] {
  return history.filter(
    (item, index) => index === 0 || item.query !== history[index - 1].query,
  );
}

export default function SearchHistory({
  history,
  onSelect,
}: SearchHistoryProps) {
  const items = dedupeConsecutive(history);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  if (items.length === 0) {
    return null;
  }

  // Export the full stored history (not the de-duplicated view) as a CSV file
  // built entirely on the client from the Blob the backend returns.
  const handleExport = async () => {
    setExporting(true);
    setExportError(null);
    try {
      const blob = await exportSearchHistory();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "search_history.csv";
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (error) {
      setExportError(
        error instanceof Error ? error.message : "Не удалось выгрузить историю",
      );
    } finally {
      setExporting(false);
    }
  };

  return (
    <section className="card history">
      <div className="history__header">
        <h3 className="history__title">
          <History size={16} aria-hidden="true" />
          Последние запросы
        </h3>
        <button
          type="button"
          className="button button--ghost history__export"
          onClick={() => void handleExport()}
          disabled={exporting}
          aria-label="Экспортировать историю поиска в CSV"
        >
          <Download size={15} aria-hidden="true" />
          {exporting ? "Экспорт…" : "Экспорт CSV"}
        </button>
      </div>
      {exportError && (
        <p className="history__export-error" role="alert">
          {exportError}
        </p>
      )}
      <ul className="history__list">
        {items.map((item, index) => (
          <li key={`${item.query}-${index}`}>
            <button
              type="button"
              className="history__item"
              onClick={() => onSelect(item.query)}
            >
              <span className="history__query">{item.query}</span>
              <span className="history__count">
                {resultsLabel(item.results_count)}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
