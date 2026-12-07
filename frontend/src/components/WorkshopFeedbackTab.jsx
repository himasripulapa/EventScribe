import { useCallback, useEffect, useState } from "react";
import apiClient, { extractApiError } from "../api/client";
import { formatDateTimeDisplay } from "../utils/dates";
import RatingInputs from "./RatingInputs";
import {
  EmptyState,
  ErrorAlert,
  LoadingState,
  Modal,
  SuccessAlert,
} from "./StateViews";

function FeedbackForm({ initialData = null, onSubmit, onCancel, submitLabel }) {
  const [form, setForm] = useState({
    overall_rating: initialData?.overall_rating ?? 5,
    content_rating: initialData?.content_rating ?? 5,
    speaker_rating: initialData?.speaker_rating ?? 5,
    organization_rating: initialData?.organization_rating ?? 5,
    would_recommend:
      initialData?.would_recommend !== undefined ? initialData.would_recommend : true,
    comments: initialData?.comments || "",
    highlights: initialData?.highlights || "",
    suggestions: initialData?.suggestions || "",
  });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  function updateField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      await onSubmit({
        overall_rating: Number(form.overall_rating),
        content_rating: Number(form.content_rating),
        speaker_rating: Number(form.speaker_rating),
        organization_rating: Number(form.organization_rating),
        would_recommend: form.would_recommend,
        comments: form.comments.trim() || null,
        highlights: form.highlights.trim() || null,
        suggestions: form.suggestions.trim() || null,
      });
    } catch (err) {
      setError(extractApiError(err, "Unable to save feedback."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <ErrorAlert message={error} />
      <RatingInputs values={form} onChange={updateField} idPrefix="fb-modal" />

      <div className="form-group">
        <label className="checkbox-row" htmlFor="fb-recommend">
          <input
            id="fb-recommend"
            type="checkbox"
            checked={form.would_recommend}
            onChange={(e) => updateField("would_recommend", e.target.checked)}
          />
          <span>Would recommend this workshop</span>
        </label>
      </div>

      <div className="form-group">
        <label className="form-label" htmlFor="fb-comments">
          Comments
        </label>
        <textarea
          id="fb-comments"
          className="form-textarea"
          value={form.comments}
          onChange={(e) => updateField("comments", e.target.value)}
        />
      </div>

      <div className="form-group">
        <label className="form-label" htmlFor="fb-highlights">
          Highlights
        </label>
        <textarea
          id="fb-highlights"
          className="form-textarea"
          value={form.highlights}
          onChange={(e) => updateField("highlights", e.target.value)}
        />
      </div>

      <div className="form-group">
        <label className="form-label" htmlFor="fb-suggestions">
          Suggestions for Improvement
        </label>
        <textarea
          id="fb-suggestions"
          className="form-textarea"
          value={form.suggestions}
          onChange={(e) => updateField("suggestions", e.target.value)}
        />
      </div>

      <div className="form-actions">
        <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={saving}>
          Cancel
        </button>
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Saving..." : submitLabel}
        </button>
      </div>
    </form>
  );
}

export default function WorkshopFeedbackTab({ workshopId, onOpenImport }) {
  const [entries, setEntries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [statusMessage, setStatusMessage] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [editingEntry, setEditingEntry] = useState(null);
  const [deletingEntry, setDeletingEntry] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  const loadFeedback = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiClient.get(`/workshops/${workshopId}/feedback`);
      setEntries(res.data);
    } catch (err) {
      setError(extractApiError(err, "Unable to load feedback entries."));
    } finally {
      setLoading(false);
    }
  }, [workshopId]);

  useEffect(() => {
    loadFeedback();
  }, [loadFeedback]);

  async function handleAdd(payload) {
    const res = await apiClient.post(`/workshops/${workshopId}/feedback`, payload);
    setEntries((prev) => [res.data, ...prev]);
    setAddOpen(false);
    setStatusMessage("Feedback entry added.");
  }

  async function handleEdit(payload) {
    const res = await apiClient.put(
      `/workshops/${workshopId}/feedback/${editingEntry.id}`,
      payload
    );
    setEntries((prev) => prev.map((f) => (f.id === res.data.id ? res.data : f)));
    setEditingEntry(null);
    setStatusMessage("Feedback entry updated.");
  }

  async function handleDelete() {
    if (!deletingEntry) return;
    setDeleting(true);
    setDeleteError("");
    try {
      await apiClient.delete(`/workshops/${workshopId}/feedback/${deletingEntry.id}`);
      setEntries((prev) => prev.filter((f) => f.id !== deletingEntry.id));
      setStatusMessage("Feedback entry deleted.");
      setDeletingEntry(null);
    } catch (err) {
      setDeleteError(extractApiError(err, "Unable to delete feedback entry."));
    } finally {
      setDeleting(false);
    }
  }

  if (loading) {
    return <LoadingState message="Loading feedback entries..." />;
  }

  return (
    <div>
      <div className="section-toolbar">
        <h2 style={{ margin: 0 }}>Feedback ({entries.length})</h2>
        <div className="toolbar-actions">
          {onOpenImport ? (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onOpenImport("feedback")}
            >
              Import CSV / XLSX
            </button>
          ) : null}
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => setAddOpen(true)}
          >
            + Add Feedback
          </button>
        </div>
      </div>

      <SuccessAlert message={statusMessage} />
      <ErrorAlert message={error} onRetry={loadFeedback} />

      {entries.length === 0 && !error ? (
        <EmptyState
          title="No feedback recorded yet"
          description="Add feedback manually, import a CSV/Excel file, or share the public feedback link with participants."
          action={
            <button type="button" className="btn btn-primary" onClick={() => setAddOpen(true)}>
              Add First Feedback
            </button>
          }
        />
      ) : (
        <div className="item-list">
          {entries.map((item) => (
            <article key={item.id} className="card item-row">
              <div style={{ flex: "1 1 320px" }}>
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: "0.5rem",
                    flexWrap: "wrap",
                    marginBottom: "0.35rem",
                  }}
                >
                  <span className="badge">{item.source.replace("_", " ")}</span>
                  <span className="badge badge-muted">
                    {item.would_recommend ? "Recommends" : "Does not recommend"}
                  </span>
                  <span style={{ fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
                    {formatDateTimeDisplay(item.submitted_at)}
                  </span>
                </div>

                <div className="rating-pills">
                  <span className="rating-pill">Overall: {item.overall_rating}/5</span>
                  <span className="rating-pill">Content: {item.content_rating}/5</span>
                  <span className="rating-pill">Speaker: {item.speaker_rating}/5</span>
                  <span className="rating-pill">Organization: {item.organization_rating}/5</span>
                </div>

                {item.comments ? (
                  <p style={{ margin: "0.45rem 0 0" }}>
                    <strong>Comments:</strong> {item.comments}
                  </p>
                ) : null}
                {item.highlights ? (
                  <p style={{ margin: "0.25rem 0 0", fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
                    <strong>Highlights:</strong> {item.highlights}
                  </p>
                ) : null}
                {item.suggestions ? (
                  <p style={{ margin: "0.25rem 0 0", fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
                    <strong>Suggestions:</strong> {item.suggestions}
                  </p>
                ) : null}
              </div>

              <div className="toolbar-actions">
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setEditingEntry(item)}
                >
                  Edit
                </button>
                <button
                  type="button"
                  className="btn btn-danger btn-sm"
                  onClick={() => {
                    setDeleteError("");
                    setDeletingEntry(item);
                  }}
                >
                  Delete
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      {addOpen ? (
        <Modal title="Add Feedback Entry" onClose={() => setAddOpen(false)}>
          <FeedbackForm
            submitLabel="Add Feedback"
            onSubmit={handleAdd}
            onCancel={() => setAddOpen(false)}
          />
        </Modal>
      ) : null}

      {editingEntry ? (
        <Modal title="Edit Feedback Entry" onClose={() => setEditingEntry(null)}>
          <FeedbackForm
            initialData={editingEntry}
            submitLabel="Save Changes"
            onSubmit={handleEdit}
            onCancel={() => setEditingEntry(null)}
          />
        </Modal>
      ) : null}

      {deletingEntry ? (
        <Modal title="Delete Feedback" onClose={() => setDeletingEntry(null)}>
          <ErrorAlert message={deleteError} />
          <p style={{ marginTop: 0 }}>Are you sure you want to delete this feedback entry?</p>
          <div className="form-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setDeletingEntry(null)}
              disabled={deleting}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={handleDelete}
              disabled={deleting}
            >
              {deleting ? "Deleting..." : "Delete Feedback"}
            </button>
          </div>
        </Modal>
      ) : null}
    </div>
  );
}
