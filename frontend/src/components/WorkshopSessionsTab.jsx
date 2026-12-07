import { lazy, useState } from "react";
import apiClient, { extractApiError } from "../api/client";
import { use3DPreference } from "../hooks/use3DPreference";
import {
  formatDateTimeDisplay,
  fromDateTimeLocalInput,
  toDateTimeLocalInput,
} from "../utils/dates";
import { Scene3DWrapper, ViewModeToggle } from "./Scene3DWrapper";
import { EmptyState, ErrorAlert, Modal, SuccessAlert } from "./StateViews";

const ScheduleTimeline3D = lazy(() => import("../3d/ScheduleTimeline3D"));

function SessionForm({
  initialData = null,
  speakers = [],
  workshopStart,
  onSubmit,
  onCancel,
  submitLabel,
}) {
  const [form, setForm] = useState({
    title: initialData?.title || "",
    session_type: initialData?.session_type || "talk",
    speaker_id: initialData?.speaker_id ? String(initialData.speaker_id) : "",
    start_time: toDateTimeLocalInput(initialData?.start_time || workshopStart),
    end_time: toDateTimeLocalInput(initialData?.end_time || workshopStart),
    location: initialData?.location || "",
    sort_order: initialData?.sort_order ?? 0,
    description: initialData?.description || "",
  });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  function updateField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    const startIso = fromDateTimeLocalInput(form.start_time);
    const endIso = fromDateTimeLocalInput(form.end_time);
    if (!startIso || !endIso) {
      setError("Please provide valid session start and end times.");
      return;
    }
    if (new Date(endIso) <= new Date(startIso)) {
      setError("Session end time must be after start time.");
      return;
    }

    setSaving(true);
    try {
      await onSubmit({
        title: form.title.trim(),
        session_type: form.session_type,
        speaker_id: form.speaker_id ? Number(form.speaker_id) : null,
        start_time: startIso,
        end_time: endIso,
        location: form.location.trim() || null,
        sort_order: Number(form.sort_order) || 0,
        description: form.description.trim() || null,
      });
    } catch (err) {
      setError(extractApiError(err, "Unable to save session."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <ErrorAlert message={error} />
      <div className="form-grid">
        <div className="form-group full-width">
          <label className="form-label" htmlFor="sess-title">
            Session Title *
          </label>
          <input
            id="sess-title"
            type="text"
            className="form-input"
            value={form.title}
            onChange={(e) => updateField("title", e.target.value)}
            minLength={2}
            required
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sess-type">
            Session Type
          </label>
          <select
            id="sess-type"
            className="form-select"
            value={form.session_type}
            onChange={(e) => updateField("session_type", e.target.value)}
          >
            <option value="keynote">Keynote</option>
            <option value="talk">Talk</option>
            <option value="hands-on">Hands-on</option>
            <option value="panel">Panel</option>
            <option value="break">Break</option>
            <option value="other">Other</option>
          </select>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sess-speaker">
            Speaker (optional)
          </label>
          <select
            id="sess-speaker"
            className="form-select"
            value={form.speaker_id}
            onChange={(e) => updateField("speaker_id", e.target.value)}
          >
            <option value="">No linked speaker</option>
            {speakers.map((sp) => (
              <option key={sp.id} value={sp.id}>
                {sp.name}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sess-start">
            Start Time *
          </label>
          <input
            id="sess-start"
            type="datetime-local"
            className="form-input"
            value={form.start_time}
            onChange={(e) => updateField("start_time", e.target.value)}
            required
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sess-end">
            End Time *
          </label>
          <input
            id="sess-end"
            type="datetime-local"
            className="form-input"
            value={form.end_time}
            onChange={(e) => updateField("end_time", e.target.value)}
            required
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sess-location">
            Location
          </label>
          <input
            id="sess-location"
            type="text"
            className="form-input"
            value={form.location}
            onChange={(e) => updateField("location", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sess-order">
            Sort Order
          </label>
          <input
            id="sess-order"
            type="number"
            min={0}
            className="form-input"
            value={form.sort_order}
            onChange={(e) => updateField("sort_order", e.target.value)}
          />
        </div>

        <div className="form-group full-width">
          <label className="form-label" htmlFor="sess-desc">
            Description
          </label>
          <textarea
            id="sess-desc"
            className="form-textarea"
            value={form.description}
            onChange={(e) => updateField("description", e.target.value)}
          />
        </div>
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

export default function WorkshopSessionsTab({
  workshop,
  speakers,
  sessions,
  onSessionsChanged,
  onOpenImport,
}) {
  const [addOpen, setAddOpen] = useState(false);
  const [editingSession, setEditingSession] = useState(null);
  const [deletingSession, setDeletingSession] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [deleteError, setDeleteError] = useState("");
  const [selectedSession, setSelectedSession] = useState(null);

  const { prefer3D, webglSupported, fallbackReason, toggle3D } = use3DPreference({
    requiresWebGL: true,
  });

  const selectedSpeaker = selectedSession?.speaker_id
    ? speakers.find((sp) => sp.id === selectedSession.speaker_id)
    : null;

  function sortSessions(list) {
    return [...list].sort((a, b) => {
      if (a.sort_order !== b.sort_order) return a.sort_order - b.sort_order;
      return new Date(a.start_time) - new Date(b.start_time);
    });
  }

  async function handleAdd(payload) {
    const res = await apiClient.post(`/workshops/${workshop.id}/sessions`, payload);
    onSessionsChanged(sortSessions([...sessions, res.data]));
    setAddOpen(false);
    setStatusMessage(`Added session "${res.data.title}".`);
  }

  async function handleEdit(payload) {
    const res = await apiClient.put(
      `/workshops/${workshop.id}/sessions/${editingSession.id}`,
      payload
    );
    onSessionsChanged(
      sortSessions(sessions.map((s) => (s.id === res.data.id ? res.data : s)))
    );
    setEditingSession(null);
    setStatusMessage(`Updated session "${res.data.title}".`);
  }

  async function handleDelete() {
    if (!deletingSession) return;
    setDeleting(true);
    setDeleteError("");
    try {
      await apiClient.delete(`/workshops/${workshop.id}/sessions/${deletingSession.id}`);
      onSessionsChanged(sessions.filter((s) => s.id !== deletingSession.id));
      setStatusMessage(`Deleted session "${deletingSession.title}".`);
      setDeletingSession(null);
    } catch (err) {
      setDeleteError(extractApiError(err, "Unable to delete session."));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          marginBottom: "1rem",
          gap: "0.75rem",
          flexWrap: "wrap",
        }}
      >
        <h2 style={{ margin: 0 }}>Schedule Sessions ({sessions.length})</h2>
        <div className="toolbar-actions">
          <ViewModeToggle
            prefer3D={prefer3D}
            onToggle={toggle3D}
            fallbackReason={fallbackReason}
            webglSupported={webglSupported}
          />
          {onOpenImport ? (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onOpenImport("sessions")}
            >
              Import CSV / XLSX
            </button>
          ) : null}
          <button type="button" className="btn btn-primary btn-sm" onClick={() => setAddOpen(true)}>
            + Add Session
          </button>
        </div>
      </div>

      <SuccessAlert message={statusMessage} />

      {sessions.length > 0 ? (
        <Scene3DWrapper enabled={prefer3D} fallback={null}>
          <ScheduleTimeline3D
            sessions={sessions}
            selectedSession={selectedSession}
            onSelectSession={setSelectedSession}
          />
        </Scene3DWrapper>
      ) : null}

      {selectedSession ? (
        <div className="card" style={{ marginBottom: "1rem", borderColor: "var(--primary)" }}>
          <div className="section-toolbar" style={{ marginBottom: "0.35rem" }}>
            <h3 style={{ margin: 0 }}>
              Selected Session: {selectedSession.title}
            </h3>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setSelectedSession(null)}
            >
              Close Inspector
            </button>
          </div>
          <p style={{ margin: "0 0 0.35rem", fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
            {formatDateTimeDisplay(selectedSession.start_time)} —{" "}
            {formatDateTimeDisplay(selectedSession.end_time)}
            {selectedSession.location ? ` • ${selectedSession.location}` : ""}
          </p>
          {selectedSession.description ? (
            <p style={{ margin: "0 0 0.5rem" }}>
              {selectedSession.description}
            </p>
          ) : null}
          {selectedSpeaker ? (
            <div style={{ paddingTop: "0.5rem", borderTop: "1px solid var(--border)" }}>
              <strong>Speaker: {selectedSpeaker.name}</strong>
              {selectedSpeaker.title || selectedSpeaker.organization ? (
                <span style={{ color: "var(--text-muted)", fontSize: "var(--text-sm)" }}>
                  {" "}
                  — {[selectedSpeaker.title, selectedSpeaker.organization].filter(Boolean).join(", ")}
                </span>
              ) : null}
              {selectedSpeaker.bio ? (
                <p style={{ margin: "0.25rem 0 0", fontSize: "var(--text-sm)" }}>{selectedSpeaker.bio}</p>
              ) : null}
            </div>
          ) : (
            <p style={{ margin: 0, fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
              No speaker linked to this session.
            </p>
          )}
        </div>
      ) : null}

      {sessions.length === 0 ? (
        <EmptyState
          title="No sessions scheduled yet"
          description="Add sessions within the workshop's date range to build the event schedule."
          action={
            <button type="button" className="btn btn-primary" onClick={() => setAddOpen(true)}>
              Add First Session
            </button>
          }
        />
      ) : (
        <div className="item-list">
          {sessions.map((sess) => (
            <article key={sess.id} className="card item-row">
              <div style={{ flex: "1 1 280px" }}>
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", marginBottom: "0.3rem" }}>
                  <span className="badge">{sess.session_type}</span>
                  {sess.location ? (
                    <span className="badge badge-muted">{sess.location}</span>
                  ) : null}
                </div>
                <h3 className="card-title">{sess.title}</h3>
                <p style={{ margin: "0.25rem 0 0", fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
                  {formatDateTimeDisplay(sess.start_time)} — {formatDateTimeDisplay(sess.end_time)}
                </p>
                {sess.speaker_name ? (
                  <p style={{ margin: "0.3rem 0 0", fontSize: "var(--text-sm)" }}>
                    <strong>Speaker:</strong> {sess.speaker_name}
                  </p>
                ) : null}
                {sess.description ? (
                  <p style={{ margin: "0.35rem 0 0" }}>{sess.description}</p>
                ) : null}
              </div>

              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setEditingSession(sess)}
                >
                  Edit
                </button>
                <button
                  type="button"
                  className="btn btn-danger btn-sm"
                  onClick={() => {
                    setDeleteError("");
                    setDeletingSession(sess);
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
        <Modal title="Add Session" onClose={() => setAddOpen(false)}>
          <SessionForm
            speakers={speakers}
            workshopStart={workshop.start_date}
            submitLabel="Add Session"
            onSubmit={handleAdd}
            onCancel={() => setAddOpen(false)}
          />
        </Modal>
      ) : null}

      {editingSession ? (
        <Modal title="Edit Session" onClose={() => setEditingSession(null)}>
          <SessionForm
            initialData={editingSession}
            speakers={speakers}
            workshopStart={workshop.start_date}
            submitLabel="Save Changes"
            onSubmit={handleEdit}
            onCancel={() => setEditingSession(null)}
          />
        </Modal>
      ) : null}

      {deletingSession ? (
        <Modal title="Delete Session" onClose={() => setDeletingSession(null)}>
          <ErrorAlert message={deleteError} />
          <p style={{ marginTop: 0 }}>
            Delete session <strong>{deletingSession.title}</strong>?
          </p>
          <div className="form-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setDeletingSession(null)}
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
              {deleting ? "Deleting..." : "Delete Session"}
            </button>
          </div>
        </Modal>
      ) : null}
    </div>
  );
}
