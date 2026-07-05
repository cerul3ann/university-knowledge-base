import { useRef, useState } from "react";
import { UploadCloud } from "lucide-react";
import { uploadDocument } from "../services/api";
import type { UploadItem } from "../types";

interface UploadZoneProps {
  /** Called after every upload finishes so the document list can refresh. */
  onUploaded: () => void;
}

const ALLOWED_EXTENSIONS = ["pdf", "docx"];
const MAX_SIZE = 20 * 1024 * 1024;

/** Validate a file's extension and size before sending it to the server. */
function validateFile(file: File): string | null {
  const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
  if (!ALLOWED_EXTENSIONS.includes(extension)) {
    return "Поддерживаются только файлы PDF и DOCX";
  }
  if (file.size > MAX_SIZE) {
    return "Размер файла превышает 20 МБ";
  }
  return null;
}

export default function UploadZone({ onUploaded }: UploadZoneProps) {
  const [items, setItems] = useState<UploadItem[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const updateItem = (name: string, patch: Partial<UploadItem>) => {
    setItems((current) =>
      current.map((item) =>
        item.name === name ? { ...item, ...patch } : item,
      ),
    );
  };

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList) {
      return;
    }
    const files = Array.from(fileList);
    setItems((current) => [
      ...current,
      ...files.map<UploadItem>((file) => ({
        name: file.name,
        status: "uploading",
        progress: 0,
        error: null,
      })),
    ]);

    for (const file of files) {
      const clientError = validateFile(file);
      if (clientError) {
        updateItem(file.name, { status: "error", error: clientError });
        continue;
      }
      try {
        const document = await uploadDocument(file, (percent) => {
          updateItem(file.name, {
            progress: percent,
            status: percent >= 100 ? "indexing" : "uploading",
          });
        });
        updateItem(file.name, {
          status: document.status,
          progress: 100,
          error: document.error_message,
        });
      } catch (error) {
        updateItem(file.name, {
          status: "error",
          error: error instanceof Error ? error.message : "Ошибка загрузки",
        });
      }
      onUploaded();
    }
  };

  const onDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragActive(false);
    void handleFiles(event.dataTransfer.files);
  };

  // A finished ("ready") upload is handed over to the permanent document list,
  // so it is filtered out here to avoid showing the file twice.
  const visibleItems = items.filter((item) => item.status !== "ready");

  return (
    <section className="card upload">
      <div
        className={`dropzone${dragActive ? " dropzone--active" : ""}`}
        onDragOver={(event) => {
          event.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
        aria-label="Загрузить документы"
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            inputRef.current?.click();
          }
        }}
      >
        <span className="dropzone__icon" aria-hidden="true">
          <UploadCloud size={32} />
        </span>
        <p className="dropzone__title">Загрузите документы</p>
        <p className="dropzone__hint">
          PDF и DOCX до 20 МБ. Можно выбрать несколько файлов
        </p>
        <span className="button button--secondary dropzone__button">
          Выбрать файлы
        </span>
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx"
          multiple
          hidden
          onChange={(event) => {
            void handleFiles(event.target.files);
            event.target.value = "";
          }}
        />
      </div>

      {/*
        Only files still in progress or failed are shown here. Once a file is
        indexed (status "ready") it disappears from this temporary list and is
        shown exclusively in the permanent "Загруженные документы" list, so the
        same document is never displayed in two places at once.
      */}
      {visibleItems.length > 0 && (
        <ul className="upload-list">
          {visibleItems.map((item, index) => (
            <li key={`${item.name}-${index}`} className="upload-list__item">
              <div className="upload-list__row">
                <span className="upload-list__name">{item.name}</span>
                <span className={`status status--${item.status}`}>
                  {statusLabel(item.status)}
                </span>
              </div>
              {(item.status === "uploading" || item.status === "indexing") && (
                <div className="progress">
                  <div
                    className={`progress__bar progress__bar--${item.status}`}
                    style={{ width: `${item.progress}%` }}
                  />
                </div>
              )}
              {item.error && <p className="upload-list__error">{item.error}</p>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** Map a status code to its Russian label. */
function statusLabel(status: UploadItem["status"]): string {
  switch (status) {
    case "uploading":
      return "Загрузка…";
    case "indexing":
      return "Индексация…";
    case "ready":
      return "Готово";
    case "error":
      return "Ошибка";
  }
}
