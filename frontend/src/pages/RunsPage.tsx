export function RunsPage() {
  return (
    <section className="page">
      <header className="page-header">
        <h1>Resume Runs</h1>
        <p>Every evaluation run: scores, suggestions, and generated versions.</p>
      </header>

      <div className="empty-state">
        <h2>No runs yet</h2>
        <p>
          Resume evaluation runs — upload or build, then score and improve — start with the
          ingestion pipeline in Milestone 4.
        </p>
      </div>
    </section>
  );
}
