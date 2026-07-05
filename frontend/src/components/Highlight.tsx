import { Fragment } from "react";

interface HighlightProps {
  text: string;
  query: string;
}

/** Escape characters that have a special meaning inside a regular expression. */
function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * Render text with every occurrence of a query term wrapped in <mark>.
 *
 * Highlighting is done by splitting the string and rendering React nodes, so
 * the original text is never injected as raw HTML (no XSS risk).
 */
export default function Highlight({ text, query }: HighlightProps) {
  const terms = query
    .trim()
    .split(/\s+/)
    .filter((term) => term.length > 0);

  if (terms.length === 0) {
    return <>{text}</>;
  }

  const pattern = new RegExp(`(${terms.map(escapeRegExp).join("|")})`, "gi");
  const parts = text.split(pattern);
  const lowerTerms = new Set(terms.map((t) => t.toLowerCase()));

  return (
    <>
      {parts.map((part, index) =>
        lowerTerms.has(part.toLowerCase()) ? (
          <mark key={index}>{part}</mark>
        ) : (
          <Fragment key={index}>{part}</Fragment>
        ),
      )}
    </>
  );
}
