import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import AppFooter from "../components/AppFooter";
import AppHeader from "../components/AppHeader";
import DocumentList from "../components/DocumentList";
import DocumentSummary from "../components/DocumentSummary";
import SearchBar from "../components/SearchBar";
import SearchHistory from "../components/SearchHistory";
import SearchResults from "../components/SearchResults";
import UploadZone from "../components/UploadZone";
import {
  deleteDocument,
  fetchDocuments,
  fetchSearchHistory,
  search as runSearch,
} from "../services/api";
import type {
  DocumentItem,
  SearchHistoryItem,
  SearchResponse,
} from "../types";

// Neutral example queries offered before the first search. They only prefill
// the search box; they never run a search or fabricate results.
const SUGGESTIONS = ["учебная практика", "документация", "поиск", "Elasticsearch"];

export default function HomePage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [history, setHistory] = useState<SearchHistoryItem[]>([]);

  const [searchText, setSearchText] = useState("");
  const [query, setQuery] = useState("");
  const [selectedDocumentId, setSelectedDocumentId] = useState<string | null>(
    null,
  );
  // Page filter (source page) is only meaningful within a single document.
  const [sourcePage, setSourcePage] = useState<number | null>(null);
  const [searched, setSearched] = useState(false);
  const [results, setResults] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  const searchInputRef = useRef<HTMLInputElement>(null);
  const searchSectionRef = useRef<HTMLElement>(null);
  const uploadSectionRef = useRef<HTMLDivElement>(null);

  const readyDocuments = useMemo(
    () => documents.filter((doc) => doc.status === "ready"),
    [documents],
  );

  const loadDocuments = useCallback(async () => {
    try {
      setDocuments(await fetchDocuments());
    } catch {
      setDocuments([]);
    }
  }, []);

  const loadHistory = useCallback(async () => {
    try {
      setHistory(await fetchSearchHistory());
    } catch {
      setHistory([]);
    }
  }, []);

  // Switching the document filter always clears the page filter: a page number
  // is only meaningful in the context of one specific document.
  const handleDocumentChange = useCallback((documentId: string | null) => {
    setSelectedDocumentId(documentId);
    setSourcePage(null);
  }, []);

  const handleDeleteDocument = useCallback(
    async (id: string) => {
      await deleteDocument(id);
      // If the deleted document was the active filter, fall back to "all" and
      // drop the page filter that only made sense for that document.
      setSelectedDocumentId((current) => {
        if (current === id) {
          setSourcePage(null);
          return null;
        }
        return current;
      });
      await loadDocuments();
    },
    [loadDocuments],
  );

  useEffect(() => {
    void loadDocuments();
    void loadHistory();
  }, [loadDocuments, loadHistory]);

  // Guard against a stale filter: if the selected document is no longer ready
  // (deleted or reprocessing), reset the filter to "all documents".
  useEffect(() => {
    if (
      selectedDocumentId &&
      !readyDocuments.some((doc) => doc.id === selectedDocumentId)
    ) {
      setSelectedDocumentId(null);
      setSourcePage(null);
    }
  }, [readyDocuments, selectedDocumentId]);

  const executeSearch = useCallback(
    async (nextQuery: string, page = 1) => {
      const trimmed = nextQuery.trim();
      if (!trimmed) {
        return;
      }
      setQuery(trimmed);
      setSearched(true);
      setLoading(true);
      setSearchError(null);
      try {
        const data = await runSearch(
          trimmed,
          page,
          10,
          selectedDocumentId,
          selectedDocumentId ? sourcePage : null,
        );
        setResults(data);
        void loadHistory();
      } catch (error) {
        setResults(null);
        setSearchError(
          error instanceof Error ? error.message : "Ошибка поиска",
        );
      } finally {
        setLoading(false);
      }
    },
    [loadHistory, selectedDocumentId, sourcePage],
  );

  const focusSearch = useCallback(() => {
    searchSectionRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
    searchInputRef.current?.focus();
  }, []);

  const focusUpload = useCallback(() => {
    uploadSectionRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }, []);

  const handleSearchInDocument = useCallback(
    (document: DocumentItem) => {
      setSelectedDocumentId(document.id);
      // Start from "all pages" so the scoped search is not silently narrowed.
      setSourcePage(null);
      focusSearch();
    },
    [focusSearch],
  );

  return (
    <div className="app-shell">
      <AppHeader />

      <main className="layout">
        <DocumentSummary documents={documents} />

        <div className="layout__columns">
          <div className="column">
            <div ref={uploadSectionRef}>
              <UploadZone onUploaded={loadDocuments} />
            </div>
            <section className="card">
              <h2 className="card__title">Загруженные документы</h2>
              <DocumentList
                documents={documents}
                onDelete={handleDeleteDocument}
                onSearchInDocument={handleSearchInDocument}
              />
            </section>
          </div>

          <div className="column">
            <section className="card" ref={searchSectionRef}>
              <h2 className="card__title">Поиск по документам</h2>
              <SearchBar
                value={searchText}
                onChange={setSearchText}
                onSearch={() => void executeSearch(searchText, 1)}
                loading={loading}
                documents={readyDocuments}
                selectedDocumentId={selectedDocumentId}
                onDocumentChange={handleDocumentChange}
                sourcePage={sourcePage}
                onSourcePageChange={setSourcePage}
                inputRef={searchInputRef}
              />
              <SearchResults
                data={results}
                query={query}
                loading={loading}
                error={searchError}
                searched={searched}
                hasReadyDocuments={readyDocuments.length > 0}
                suggestions={SUGGESTIONS}
                onSuggestion={(value) => {
                  setSearchText(value);
                  searchInputRef.current?.focus();
                }}
                onFocusUpload={focusUpload}
                onPageChange={(page) => void executeSearch(query, page)}
              />
            </section>
            <SearchHistory
              history={history}
              onSelect={(value) => {
                setSearchText(value);
                void executeSearch(value, 1);
              }}
            />
          </div>
        </div>
      </main>

      <AppFooter />
    </div>
  );
}
