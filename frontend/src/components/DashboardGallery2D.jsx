import { useRef, useState } from "react";
import { PixelHandCursor } from "./PixelHandCursors";

export default function DashboardGallery2D({
  cards,
  onOpenWorkshop,
  overlayControls,
  className = "gallery-hero",
  fixedTitle = null,
  hideDragHint = false,
}) {
  const [activeIndex, setActiveIndex] = useState(0);
  const [hasInteracted, setHasInteracted] = useState(false);
  const touchStartX = useRef(null);

  const safeIndex = cards.length > 0 ? Math.min(activeIndex, cards.length - 1) : 0;
  const focusedCard = cards[safeIndex];

  function step(delta) {
    if (cards.length === 0) return;
    setHasInteracted(true);
    setActiveIndex((prev) => (prev + delta + cards.length) % cards.length);
  }

  function handleKeyDown(e) {
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      step(-1);
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      step(1);
    } else if (e.key === "Enter" && focusedCard?.workshopId) {
      e.preventDefault();
      onOpenWorkshop(focusedCard.workshopId);
    }
  }

  function handleTouchStart(e) {
    touchStartX.current = e.touches?.[0]?.clientX ?? null;
  }

  function handleTouchEnd(e) {
    if (touchStartX.current === null) return;
    const endX = e.changedTouches?.[0]?.clientX ?? touchStartX.current;
    const diff = endX - touchStartX.current;
    touchStartX.current = null;
    if (Math.abs(diff) > 36) {
      step(diff < 0 ? 1 : -1);
    }
  }

  if (!focusedCard) return null;

  const prevCard = cards[(safeIndex - 1 + cards.length) % cards.length];
  const nextCard = cards[(safeIndex + 1) % cards.length];

  return (
    <section
      className={className}
      aria-label="Workshop gallery carousel"
      tabIndex={0}
      onKeyDown={handleKeyDown}
      onTouchStart={handleTouchStart}
      onTouchEnd={handleTouchEnd}
    >
      <div className="gallery-hero-topbar">{overlayControls}</div>

      <div className="gallery-title-overlay" aria-live="polite">
        <h2 className="gallery-outlined-title">{fixedTitle || focusedCard.title}</h2>
      </div>

      <div className="gallery-2d-stage">
        <button
          type="button"
          className="gallery-arrow-btn"
          onClick={() => step(-1)}
          aria-label="Previous gallery card"
        >
          ←
        </button>

        <div className="gallery-2d-track">
          {/* Previous dimmed preview */}
          <button
            type="button"
            className="gallery-2d-card is-dimmed"
            aria-label={`Select previous card: ${prevCard.title}`}
            onClick={() => step(-1)}
          >
            <div className="gallery-2d-accent" style={{ background: prevCard.accentColor }} />
            <div className="gallery-2d-badges">
              <span className="gallery-2d-badge">{prevCard.modeText || prevCard.badge}</span>
              {prevCard.categoryText &&
              prevCard.categoryText.toLowerCase() !== String(prevCard.modeText || "").toLowerCase() ? (
                <span
                  className="gallery-2d-badge is-accent"
                  style={{ background: prevCard.accentColor }}
                >
                  {prevCard.categoryText}
                </span>
              ) : null}
            </div>
            <strong className="gallery-2d-card-title">{prevCard.title}</strong>
            <span className="gallery-2d-card-meta">{prevCard.dateText}</span>
          </button>

          {/* Focused card */}
          <button
            type="button"
            className="gallery-2d-card is-focused"
            aria-label={
              focusedCard.workshopId
                ? `Open workshop ${focusedCard.title}, ${focusedCard.dateText}`
                : `${focusedCard.title} preview card`
            }
            onClick={() => {
              if (focusedCard.workshopId) {
                onOpenWorkshop(focusedCard.workshopId);
              }
            }}
          >
            {focusedCard.imageUrl ? (
              <img
                src={focusedCard.imageUrl}
                alt=""
                className="gallery-2d-cover-img"
                aria-hidden="true"
              />
            ) : null}
            <div className="gallery-2d-accent" style={{ background: focusedCard.accentColor }} />
            <div className="gallery-2d-badges">
              <span className="gallery-2d-badge">{focusedCard.modeText || focusedCard.badge}</span>
              {focusedCard.categoryText &&
              focusedCard.categoryText.toLowerCase() !==
                String(focusedCard.modeText || "").toLowerCase() ? (
                <span
                  className="gallery-2d-badge is-accent"
                  style={{ background: focusedCard.accentColor }}
                >
                  {focusedCard.categoryText}
                </span>
              ) : null}
            </div>
            <strong className="gallery-2d-card-title">{focusedCard.title}</strong>
            <span className="gallery-2d-card-meta">{focusedCard.dateText}</span>
            <span className="gallery-2d-card-meta">{focusedCard.venueText}</span>
            {focusedCard.workshopId ? (
              <span className="gallery-2d-open-cta">Click to open workshop →</span>
            ) : null}
          </button>

          {/* Next dimmed preview */}
          <button
            type="button"
            className="gallery-2d-card is-dimmed"
            aria-label={`Select next card: ${nextCard.title}`}
            onClick={() => step(1)}
          >
            <div className="gallery-2d-accent" style={{ background: nextCard.accentColor }} />
            <div className="gallery-2d-badges">
              <span className="gallery-2d-badge">{nextCard.modeText || nextCard.badge}</span>
              {nextCard.categoryText &&
              nextCard.categoryText.toLowerCase() !== String(nextCard.modeText || "").toLowerCase() ? (
                <span
                  className="gallery-2d-badge is-accent"
                  style={{ background: nextCard.accentColor }}
                >
                  {nextCard.categoryText}
                </span>
              ) : null}
            </div>
            <strong className="gallery-2d-card-title">{nextCard.title}</strong>
            <span className="gallery-2d-card-meta">{nextCard.dateText}</span>
          </button>
        </div>

        <button
          type="button"
          className="gallery-arrow-btn"
          onClick={() => step(1)}
          aria-label="Next gallery card"
        >
          →
        </button>
      </div>

      <div className="gallery-bottom-caption">
        {!hideDragHint ? (
          <div className={`gallery-drag-hint ${hasInteracted ? "is-hidden" : ""}`}>
            <PixelHandCursor direction="left" />
            <span>Swipe or use arrow keys</span>
            <PixelHandCursor direction="right" />
          </div>
        ) : null}
        <span className="gallery-byline">BY EventScribe</span>

        {!fixedTitle && focusedCard?.dateText ? (
          <span className="gallery-focused-date">{focusedCard.dateText}</span>
        ) : null}

        <nav className="gallery-a11y-dots" aria-label="Workshop gallery cards">
          {cards.map((card, idx) => {
            const label = card.workshopId
              ? `${card.title}, ${card.dateText}${card.venueText ? `, ${card.venueText}` : ""}. ${
                  idx === safeIndex ? "Focused card, activate to open workshop." : "Activate to focus."
                }`
              : `Decorative preview card: ${card.title}`;
            return (
              <button
                key={card.id}
                type="button"
                className={`gallery-a11y-dot${idx === safeIndex ? " is-active" : ""}`}
                aria-label={label}
                aria-current={idx === safeIndex ? "true" : undefined}
                onClick={() => {
                  setHasInteracted(true);
                  if (idx === safeIndex && card.workshopId) {
                    onOpenWorkshop(card.workshopId);
                  } else {
                    setActiveIndex(idx);
                  }
                }}
              />
            );
          })}
        </nav>
      </div>
    </section>
  );
}
