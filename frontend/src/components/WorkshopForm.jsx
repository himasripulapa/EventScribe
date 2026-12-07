import { useState } from "react";
import { extractApiError } from "../api/client";
import { fromDateTimeLocalInput, toDateTimeLocalInput } from "../utils/dates";
import { ErrorAlert } from "./StateViews";

export default function WorkshopForm({
  initialData = null,
  onSubmit,
  onCancel,
  submitLabel = "Save Workshop",
}) {
  const [form, setForm] = useState({
    title: initialData?.title || "",
    subtitle: initialData?.subtitle || "",
    category: initialData?.category || "",
    mode: initialData?.mode || "in-person",
    organizer_department: initialData?.organizer_department || "",
    institution_name: initialData?.institution_name || "",
    venue: initialData?.venue || "",
    target_audience: initialData?.target_audience || "",
    start_date: toDateTimeLocalInput(initialData?.start_date),
    end_date: toDateTimeLocalInput(initialData?.end_date),
    description: initialData?.description || "",
    objectives: initialData?.objectives || "",
    feedback_enabled:
      initialData?.feedback_enabled !== undefined ? initialData.feedback_enabled : true,
  });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  function updateField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    const startIso = fromDateTimeLocalInput(form.start_date);
    const endIso = fromDateTimeLocalInput(form.end_date);
    if (!startIso || !endIso) {
      setError("Please provide valid start and end dates.");
      return;
    }
    if (new Date(endIso) < new Date(startIso)) {
      setError("End date cannot be before start date.");
      return;
    }

    setSaving(true);
    try {
      await onSubmit({
        title: form.title.trim(),
        subtitle: form.subtitle.trim() || null,
        category: form.category.trim() || null,
        mode: form.mode,
        organizer_department: form.organizer_department.trim() || null,
        institution_name: form.institution_name.trim() || null,
        venue: form.venue.trim() || null,
        target_audience: form.target_audience.trim() || null,
        start_date: startIso,
        end_date: endIso,
        description: form.description.trim() || null,
        objectives: form.objectives.trim() || null,
        feedback_enabled: form.feedback_enabled,
      });
    } catch (err) {
      setError(extractApiError(err, "Unable to save workshop."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <ErrorAlert message={error} />
      <div className="form-grid">
        <div className="form-group full-width">
          <label className="form-label" htmlFor="ws-title">
            Workshop Title *
          </label>
          <input
            id="ws-title"
            type="text"
            className="form-input"
            value={form.title}
            onChange={(e) => updateField("title", e.target.value)}
            minLength={2}
            required
          />
        </div>

        <div className="form-group full-width">
          <label className="form-label" htmlFor="ws-subtitle">
            Subtitle
          </label>
          <input
            id="ws-subtitle"
            type="text"
            className="form-input"
            value={form.subtitle}
            onChange={(e) => updateField("subtitle", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="ws-start">
            Start Date & Time *
          </label>
          <input
            id="ws-start"
            type="datetime-local"
            className="form-input"
            value={form.start_date}
            onChange={(e) => updateField("start_date", e.target.value)}
            required
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="ws-end">
            End Date & Time *
          </label>
          <input
            id="ws-end"
            type="datetime-local"
            className="form-input"
            value={form.end_date}
            onChange={(e) => updateField("end_date", e.target.value)}
            required
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="ws-mode">
            Mode
          </label>
          <select
            id="ws-mode"
            className="form-select"
            value={form.mode}
            onChange={(e) => updateField("mode", e.target.value)}
          >
            <option value="in-person">In-person</option>
            <option value="online">Online</option>
            <option value="hybrid">Hybrid</option>
          </select>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="ws-category">
            Category
          </label>
          <input
            id="ws-category"
            type="text"
            className="form-input"
            placeholder="e.g., Technical Workshop"
            value={form.category}
            onChange={(e) => updateField("category", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="ws-dept">
            Organizer Department
          </label>
          <input
            id="ws-dept"
            type="text"
            className="form-input"
            value={form.organizer_department}
            onChange={(e) => updateField("organizer_department", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="ws-inst">
            Institution Name
          </label>
          <input
            id="ws-inst"
            type="text"
            className="form-input"
            value={form.institution_name}
            onChange={(e) => updateField("institution_name", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="ws-venue">
            Venue
          </label>
          <input
            id="ws-venue"
            type="text"
            className="form-input"
            value={form.venue}
            onChange={(e) => updateField("venue", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="ws-audience">
            Target Audience
          </label>
          <input
            id="ws-audience"
            type="text"
            className="form-input"
            value={form.target_audience}
            onChange={(e) => updateField("target_audience", e.target.value)}
          />
        </div>

        <div className="form-group full-width">
          <label className="form-label" htmlFor="ws-desc">
            Description
          </label>
          <textarea
            id="ws-desc"
            className="form-textarea"
            value={form.description}
            onChange={(e) => updateField("description", e.target.value)}
          />
        </div>

        <div className="form-group full-width">
          <label className="form-label" htmlFor="ws-obj">
            Objectives
          </label>
          <textarea
            id="ws-obj"
            className="form-textarea"
            value={form.objectives}
            onChange={(e) => updateField("objectives", e.target.value)}
          />
        </div>

        <div className="form-group full-width">
          <label className="checkbox-row" htmlFor="ws-feedback-enabled">
            <input
              id="ws-feedback-enabled"
              type="checkbox"
              checked={form.feedback_enabled}
              onChange={(e) => updateField("feedback_enabled", e.target.checked)}
            />
            <span>Enable public participant feedback link</span>
          </label>
        </div>
      </div>

      <div className="form-actions">
        {onCancel ? (
          <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={saving}>
            Cancel
          </button>
        ) : null}
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Saving..." : submitLabel}
        </button>
      </div>
    </form>
  );
}
