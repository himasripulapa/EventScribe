import { useMemo, useState } from "react";

export default function ReportBookPreview({ report }) {
  const pages = useMemo(() => {
    const sec = report?.sections || {};
    const stats = report?.stats_snapshot || {};
    const speakerBios = Array.isArray(sec.speaker_bios) ? sec.speaker_bios : [];

    const biosBody =
      speakerBios.length === 0
        ? "No speaker profiles in this report version."
        : speakerBios
            .map((b) => `${b.name}:\n${b.polished_bio || "No bio provided."}`)
            .join("\n\n");

    const statsBody = [
      `Total Participants: ${stats.total_participants ?? 0}`,
      `Registered: ${stats.registered_count ?? 0}`,
      `Attended: ${stats.attended_count ?? 0} (${Number(stats.attendance_rate ?? 0).toFixed(2)}%)`,
      `Feedback Responses: ${stats.feedback_count ?? 0}`,
      `Recommendation Rate: ${Number(stats.recommendation_rate ?? 0).toFixed(2)}%`,
      `Average Overall Rating: ${Number(stats.average_ratings?.overall ?? 0).toFixed(2)} / 5.00`,
      `Combined Rating Average: ${Number(stats.average_ratings?.combined_average ?? 0).toFixed(2)} / 5.00`,
    ].join("\n");

    return [
      {
        title: "Cover Page",
        body: `EventScribe Post-Event Report\n\n${report.title}\n\nVersion ${report.version} • Status: ${String(
          report.status || "draft"
        ).toUpperCase()}\n${
          report.signatory_name ? `Signatory: ${report.signatory_name}` : ""
        }${report.signatory_title ? ` (${report.signatory_title})` : ""}`,
      },
      { title: "Executive Summary", body: sec.executive_summary || "No content." },
      {
        title: "Background and Objectives",
        body: sec.background_and_objectives || "No content.",
      },
      { title: "Speaker Profiles", body: biosBody },
      { title: "Participation & Feedback Snapshot", body: statsBody },
      { title: "Feedback Themes", body: sec.feedback_themes || "No content." },
      { title: "Key Outcomes", body: sec.key_outcomes || "No content." },
      { title: "Recommendations", body: sec.recommendations || "No content." },
      { title: "Conclusion", body: sec.conclusion || "No content." },
    ];
  }, [report]);

  const [spreadIndex, setSpreadIndex] = useState(0);
  const [flipDir, setFlipDir] = useState("");

  const maxSpread = Math.max(0, Math.ceil(pages.length / 2) - 1);
  const safeSpread = Math.min(spreadIndex, maxSpread);
  const leftPage = pages[safeSpread * 2];
  const rightPage = pages[safeSpread * 2 + 1] || null;

  function goPrev() {
    if (safeSpread <= 0) return;
    setFlipDir("flip-prev");
    setSpreadIndex((s) => Math.max(0, s - 1));
    window.setTimeout(() => setFlipDir(""), 380);
  }

  function goNext() {
    if (safeSpread >= maxSpread) return;
    setFlipDir("flip-next");
    setSpreadIndex((s) => Math.min(maxSpread, s + 1));
    window.setTimeout(() => setFlipDir(""), 380);
  }

  function handleKeyDown(e) {
    if (e.key === "ArrowRight") {
      e.preventDefault();
      goNext();
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      goPrev();
    }
  }

  return (
    <div className="card" style={{ marginBottom: "1rem" }}>
      <div className="section-toolbar" style={{ marginBottom: "0.75rem" }}>
        <div>
          <h3 style={{ margin: 0 }}>3D Page-Flip Report Preview</h3>
          <span style={{ fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
            Use Next/Previous buttons or Left/Right arrow keys when focused.
          </span>
        </div>

        <div className="toolbar-actions">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={goPrev}
            disabled={safeSpread === 0}
          >
            ← Previous Page
          </button>
          <span style={{ fontSize: "var(--text-sm)", color: "var(--text-muted)", fontWeight: 600 }}>
            Spread {safeSpread + 1} / {maxSpread + 1}
          </span>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={goNext}
            disabled={safeSpread >= maxSpread}
          >
            Next Page →
          </button>
        </div>
      </div>

      <div
        className="book-stage"
        tabIndex={0}
        aria-label="3D Report Book Preview. Press Left or Right arrow keys to turn pages."
        onKeyDown={handleKeyDown}
      >
        <div className={`book-spread ${flipDir}`}>
          <div className="book-page book-page-left">
            <div>
              <h4 style={{ margin: "0 0 0.6rem", color: "var(--primary)", fontSize: "1.2rem" }}>
                {leftPage.title}
              </h4>
              <p style={{ margin: 0, fontSize: "var(--text-sm)", whiteSpace: "pre-line", lineHeight: 1.55 }}>
                {leftPage.body}
              </p>
            </div>
            <div className="book-page-footer">
              <span>EventScribe</span>
              <span>Page {safeSpread * 2 + 1} of {pages.length}</span>
            </div>
          </div>

          <div className="book-page book-page-right">
            {rightPage ? (
              <>
                <div>
                  <h4 style={{ margin: "0 0 0.6rem", color: "var(--primary)", fontSize: "1.2rem" }}>
                    {rightPage.title}
                  </h4>
                  <p style={{ margin: 0, fontSize: "var(--text-sm)", whiteSpace: "pre-line", lineHeight: 1.55 }}>
                    {rightPage.body}
                  </p>
                </div>
                <div className="book-page-footer">
                  <span>EventScribe</span>
                  <span>Page {safeSpread * 2 + 2} of {pages.length}</span>
                </div>
              </>
            ) : (
              <div style={{ display: "grid", placeItems: "center", height: "100%", color: "var(--text-muted)" }}>
                <span>End of Report</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
