import { useState } from "react";

export default function SpeakerCard3D({ speaker, onEdit, onDelete }) {
  const [tilt, setTilt] = useState({ rx: 0, ry: 0 });
  const [flipped, setFlipped] = useState(false);

  function handleMouseMove(e) {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width - 0.5;
    const py = (e.clientY - rect.top) / rect.height - 0.5;
    setTilt({
      rx: Number((-py * 10).toFixed(2)),
      ry: Number((px * 12).toFixed(2)),
    });
  }

  function handleMouseLeave() {
    setTilt({ rx: 0, ry: 0 });
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      setFlipped((f) => !f);
    }
  }

  return (
    <article className="speaker-3d-shell">
      <div
        className={`speaker-flip-scene${flipped ? " is-flipped" : ""}`}
        tabIndex={0}
        role="button"
        aria-pressed={flipped}
        aria-label={`${speaker.name} speaker card. Focus or hover to view bio.`}
        onMouseMove={handleMouseMove}
        onMouseLeave={handleMouseLeave}
        onClick={() => setFlipped((f) => !f)}
        onKeyDown={handleKeyDown}
      >
        <div
          className="speaker-flip-tilt"
          style={{ transform: `rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg)` }}
        >
          <div className="speaker-flip-inner">
            <div className="speaker-face">
              <div>
                <span className="badge" style={{ marginBottom: "0.5rem" }}>
                  Speaker
                </span>
                <h3 className="card-title">{speaker.name}</h3>
                <p style={{ margin: "0.3rem 0 0", color: "var(--text-muted)", fontSize: "var(--text-sm)" }}>
                  {[speaker.title, speaker.organization].filter(Boolean).join(" • ") || "Resource Person"}
                </p>
                {speaker.expertise ? (
                  <p style={{ margin: "0.5rem 0 0", fontSize: "var(--text-sm)" }}>
                    <strong>Expertise:</strong> {speaker.expertise}
                  </p>
                ) : null}
              </div>
              <span style={{ fontSize: "var(--text-sm)", color: "var(--primary)", fontWeight: 600 }}>
                Hover, focus, or click to read bio →
              </span>
            </div>

            <div className="speaker-face speaker-face-back">
              <div>
                <h4 style={{ margin: "0 0 0.4rem", color: "var(--primary)", fontSize: "1.2rem" }}>
                  {speaker.name} — Bio
                </h4>
                <p style={{ margin: 0, fontSize: "var(--text-sm)", lineHeight: 1.5 }}>
                  {speaker.bio || "No bio provided yet."}
                </p>
              </div>
              {speaker.email ? (
                <span style={{ fontSize: "var(--text-sm)", color: "var(--text-muted)", marginTop: "0.5rem" }}>
                  {speaker.email}
                </span>
              ) : null}
            </div>
          </div>
        </div>
      </div>

      <div className="toolbar-actions">
        <button type="button" className="btn btn-secondary btn-sm" onClick={() => onEdit(speaker)}>
          Edit
        </button>
        <button type="button" className="btn btn-danger btn-sm" onClick={() => onDelete(speaker)}>
          Delete
        </button>
      </div>
    </article>
  );
}
