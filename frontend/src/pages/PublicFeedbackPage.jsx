import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import apiClient, { extractApiError } from "../api/client";
import RatingInputs from "../components/RatingInputs";
import { EmptyState, ErrorAlert, LoadingState } from "../components/StateViews";
import { formatDateRange } from "../utils/dates";

const MAX_TEXT_CHARS = 1000;

export default function PublicFeedbackPage() {
  const { token } = useParams();
  const [workshop, setWorkshop] = useState(null);
  const [loading, setLoading] = useState(true);
  const [notAvailable, setNotAvailable] = useState(false);
  const [networkError, setNetworkError] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");

  const [form, setForm] = useState({
    overall_rating: 5,
    content_rating: 5,
    speaker_rating: 5,
    organization_rating: 5,
    would_recommend: true,
    comments: "",
    highlights: "",
    suggestions: "",
    website: "", // Hidden anti-spam honeypot
  });

  const loadWorkshopInfo = useCallback(async () => {
    setLoading(true);
    setNotAvailable(false);
    setNetworkError("");
    try {
      const res = await apiClient.get(`/public/feedback/${token}`);
      setWorkshop(res.data);
    } catch (err) {
      if (!err?.response) {
        setNetworkError(extractApiError(err, "Unable to reach server."));
      } else {
        setNotAvailable(true);
      }
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    loadWorkshopInfo();
  }, [loadWorkshopInfo]);

  function updateField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSubmitError("");
    setSubmitting(true);
    try {
      await apiClient.post(`/public/feedback/${token}`, {
        overall_rating: Number(form.overall_rating),
        content_rating: Number(form.content_rating),
        speaker_rating: Number(form.speaker_rating),
        organization_rating: Number(form.organization_rating),
        would_recommend: form.would_recommend,
        comments: form.comments.trim() || null,
        highlights: form.highlights.trim() || null,
        suggestions: form.suggestions.trim() || null,
        website: form.website || null,
      });
      setSubmitted(true);
    } catch (err) {
      if (err?.response?.status === 404) {
        setNotAvailable(true);
      } else {
        setSubmitError(extractApiError(err, "Unable to submit feedback right now."));
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="auth-wrapper" style={{ maxWidth: "680px" }}>
        <LoadingState message="Loading workshop feedback form..." />
      </div>
    );
  }

  if (networkError) {
    return (
      <div className="auth-wrapper" style={{ maxWidth: "620px" }}>
        <ErrorAlert message={networkError} onRetry={loadWorkshopInfo} />
      </div>
    );
  }

  if (notAvailable) {
    return (
      <div className="auth-wrapper" style={{ maxWidth: "620px" }}>
        <EmptyState
          title="Link not available"
          description="This workshop feedback link is invalid, expired, or no longer accepting responses."
        />
      </div>
    );
  }

  if (submitted) {
    return (
      <div className="auth-wrapper" style={{ maxWidth: "620px" }}>
        <div className="card" style={{ textAlign: "center", padding: "2.25rem 1.75rem" }}>
          <h1 className="page-title" style={{ color: "var(--success)" }}>
            Thank you for your feedback!
          </h1>
          <p className="page-subtitle" style={{ marginTop: "0.75rem" }}>
            Your response for <strong>{workshop.title}</strong> has been recorded anonymously.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: "740px", margin: "1rem auto" }}>
      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <span className="badge" style={{ marginBottom: "0.5rem" }}>
          Participant Feedback
        </span>
        <h1 className="page-title">{workshop.title}</h1>
        {workshop.subtitle ? <p className="page-subtitle">{workshop.subtitle}</p> : null}
        <p style={{ margin: "0.65rem 0 0", fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
          {formatDateRange(workshop.start_date, workshop.end_date)}
          {workshop.venue ? ` • ${workshop.venue}` : ""}
          {workshop.organizer_department || workshop.institution_name
            ? ` • ${[workshop.organizer_department, workshop.institution_name]
                .filter(Boolean)
                .join(", ")}`
            : ""}
        </p>
      </div>

      <div className="card">
        <ErrorAlert message={submitError} />

        <form onSubmit={handleSubmit}>
          <RatingInputs values={form} onChange={updateField} idPrefix="pub" />

          {/* Hidden anti-spam honeypot field */}
          <div className="sr-only" aria-hidden="true">
            <label htmlFor="pub-website">Leave this field blank</label>
            <input
              id="pub-website"
              type="text"
              name="website"
              tabIndex={-1}
              autoComplete="off"
              value={form.website}
              onChange={(e) => updateField("website", e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="checkbox-row" htmlFor="pub-recommend">
              <input
                id="pub-recommend"
                type="checkbox"
                checked={form.would_recommend}
                onChange={(e) => updateField("would_recommend", e.target.checked)}
              />
              <span>I would recommend this workshop to peers</span>
            </label>
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="pub-comments">
              Overall Comments (optional)
            </label>
            <textarea
              id="pub-comments"
              className="form-textarea"
              maxLength={MAX_TEXT_CHARS}
              value={form.comments}
              onChange={(e) => updateField("comments", e.target.value)}
              placeholder="Share what worked well or your overall impression..."
            />
            <span className="form-hint">
              {form.comments.length} / {MAX_TEXT_CHARS} characters
            </span>
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="pub-highlights">
              Session Highlights (optional)
            </label>
            <textarea
              id="pub-highlights"
              className="form-textarea"
              maxLength={MAX_TEXT_CHARS}
              value={form.highlights}
              onChange={(e) => updateField("highlights", e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="pub-suggestions">
              Suggestions for Improvement (optional)
            </label>
            <textarea
              id="pub-suggestions"
              className="form-textarea"
              maxLength={MAX_TEXT_CHARS}
              value={form.suggestions}
              onChange={(e) => updateField("suggestions", e.target.value)}
            />
          </div>

          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: "100%" }}
            disabled={submitting}
          >
            {submitting ? "Submitting Feedback..." : "Submit Feedback"}
          </button>
        </form>
      </div>
    </div>
  );
}
