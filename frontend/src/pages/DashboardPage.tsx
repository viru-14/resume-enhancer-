import { useAuth } from "../auth/useAuth";

export function DashboardPage() {
  const { user } = useAuth();
  const firstName = user?.full_name.split(" ")[0] ?? "there";

  return (
    <section className="page">
      <header className="page-header">
        <h1>Welcome, {firstName}</h1>
        <p>Improve your resume for placements — score it, fix it, target it.</p>
      </header>

      <div className="card-grid">
        <article className="card">
          <h2>Improve an existing resume</h2>
          <p>
            Upload your resume as a PDF and get an overall score, per-section scores, and
            suggestions you can accept or reject one by one.
          </p>
          <span className="badge">Arrives in Milestone 4</span>
        </article>

        <article className="card">
          <h2>Build from your portfolio</h2>
          <p>
            Let the AI assemble a resume directly from your verified projects, certificates, and
            experience — nothing invented, everything backed by your portfolio.
          </p>
          <span className="badge">Arrives in Milestone 4</span>
        </article>

        <article className="card">
          <h2>Grow your verified portfolio</h2>
          <p>
            Your portfolio is the source of truth behind every resume. Add projects, certificates,
            and experience; each one is verified before it counts.
          </p>
          <span className="badge">Arrives in Milestone 3</span>
        </article>
      </div>
    </section>
  );
}
