import { CheckCircle2, FileText, Loader } from "lucide-react";
import type { DocumentItem } from "../types";

interface DocumentSummaryProps {
  documents: DocumentItem[];
}

/**
 * A compact three-metric strip summarising the current user's documents.
 *
 * All values are derived from the already-loaded document list, so no extra
 * request is made and the numbers always reflect real data.
 */
export default function DocumentSummary({ documents }: DocumentSummaryProps) {
  const total = documents.length;
  const ready = documents.filter((doc) => doc.status === "ready").length;
  const processing = documents.filter(
    (doc) => doc.status === "uploading" || doc.status === "indexing",
  ).length;

  const cards = [
    { key: "total", label: "Документов", value: total, icon: FileText },
    { key: "ready", label: "Готово к поиску", value: ready, icon: CheckCircle2 },
    { key: "processing", label: "В обработке", value: processing, icon: Loader },
  ];

  return (
    <section className="summary" aria-label="Сводка по документам">
      {cards.map(({ key, label, value, icon: Icon }) => (
        <div key={key} className={`summary-card summary-card--${key}`}>
          <span className="summary-card__icon" aria-hidden="true">
            <Icon size={18} />
          </span>
          <span className="summary-card__value">{value}</span>
          <span className="summary-card__label">{label}</span>
        </div>
      ))}
    </section>
  );
}
