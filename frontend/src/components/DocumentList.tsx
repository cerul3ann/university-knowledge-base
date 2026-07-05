import { useState } from "react";
import { FileText, Search, Trash2 } from "lucide-react";
import type { DocumentItem, DocumentStatus } from "../types";

interface DocumentListProps {
  documents: DocumentItem[];
  onDelete: (id: string) => Promise<void>;
  /** Select the document as the search filter and focus the search box. */
  onSearchInDocument: (document: DocumentItem) => void;
}

const STATUS_LABELS: Record<DocumentStatus, string> = {
  uploading: "Загрузка…",
  indexing: "Индексация…",
  ready: "Готово",
  error: "Ошибка",
};

/** Derive an uppercase format label (PDF/DOCX) from a file name. */
function formatLabel(fileName: string): string {
  const extension = fileName.split(".").pop()?.toUpperCase() ?? "";
  return extension || "ФАЙЛ";
}

/** Format an ISO timestamp as a localized date and time string. */
function formatDate(iso: string): string {
  return new Date(iso).toLocaleString("ru-RU");
}

export default function DocumentList({
  documents,
  onDelete,
  onSearchInDocument,
}: DocumentListProps) {
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleDelete = async (doc: DocumentItem) => {
    if (!window.confirm(`Удалить документ «${doc.file_name}»?`)) {
      return;
    }
    setDeletingId(doc.id);
    setError(null);
    try {
      await onDelete(doc.id);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Не удалось удалить документ",
      );
    } finally {
      setDeletingId(null);
    }
  };

  if (documents.length === 0) {
    return (
      <div className="empty-state empty-state--compact">
        <p className="empty-state__title">Документы ещё не загружены</p>
        <p className="empty-state__text">
          Загрузите PDF или DOCX, чтобы начать поиск по их содержимому.
        </p>
      </div>
    );
  }

  return (
    <>
      {error && (
        <p className="document-card__error" role="alert">
          {error}
        </p>
      )}
      <ul className="document-list">
        {documents.map((doc) => (
          <li key={doc.id} className="document-card">
            <span className="document-card__icon" aria-hidden="true">
              <FileText size={20} />
              <span className="document-card__format">
                {formatLabel(doc.file_name)}
              </span>
            </span>
            <div className="document-card__body">
              <span className="document-card__name">{doc.file_name}</span>
              <span className="document-card__date">
                {formatDate(doc.uploaded_at)}
              </span>
              {doc.error_message && (
                <span className="document-card__error">{doc.error_message}</span>
              )}
            </div>
            <div className="document-card__side">
              <span className={`status status--${doc.status}`}>
                {STATUS_LABELS[doc.status]}
              </span>
              <div className="document-card__actions">
                {doc.status === "ready" && (
                  <button
                    type="button"
                    className="button button--secondary document-card__search"
                    onClick={() => onSearchInDocument(doc)}
                    aria-label={`Искать в документе ${doc.file_name}`}
                  >
                    <Search size={16} aria-hidden="true" />
                    Искать в документе
                  </button>
                )}
                <button
                  type="button"
                  className="button button--danger-ghost document-card__delete"
                  onClick={() => void handleDelete(doc)}
                  disabled={deletingId === doc.id}
                  aria-label={`Удалить документ ${doc.file_name}`}
                >
                  <Trash2 size={16} aria-hidden="true" />
                  {deletingId === doc.id ? "Удаление…" : "Удалить"}
                </button>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}
