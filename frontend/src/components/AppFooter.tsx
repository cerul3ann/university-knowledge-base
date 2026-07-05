/** A thin, non-intrusive footer shown at the bottom of the main screen. */
export default function AppFooter() {
  return (
    <footer className="app-footer">
      <span>База знаний университета</span>
      <span aria-hidden="true">·</span>
      <span>Учебный проект</span>
      <span aria-hidden="true">·</span>
      <span>Поддерживаются PDF и DOCX до 20 МБ</span>
    </footer>
  );
}
