import { lazy, useState } from "react";
import apiClient, { extractApiError } from "../api/client";
import { use3DPreference } from "../hooks/use3DPreference";
import { Scene3DWrapper, ViewModeToggle } from "./Scene3DWrapper";
import { EmptyState, ErrorAlert, Modal, SuccessAlert } from "./StateViews";

const SpeakerCard3D = lazy(() => import("./SpeakerCard3D"));

function SpeakerForm({ initialData = null, onSubmit, onCancel, submitLabel }) {
  const [form, setForm] = useState({
    name: initialData?.name || "",
    title: initialData?.title || "",
    organization: initialData?.organization || "",
    email: initialData?.email || "",
    expertise: initialData?.expertise || "",
    bio: initialData?.bio || "",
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
        name: form.name.trim(),
        title: form.title.trim() || null,
        organization: form.organization.trim() || null,
        email: form.email.trim() || null,
        expertise: form.expertise.trim() || null,
        bio: form.bio.trim() || null,
      });
    } catch (err) {
      setError(extractApiError(err, "Unable to save speaker."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <ErrorAlert message={error} />
      <div className="form-grid">
        <div className="form-group full-width">
          <label className="form-label" htmlFor="sp-name">
            Full Name *
          </label>
          <input
            id="sp-name"
            type="text"
            className="form-input"
            value={form.name}
            onChange={(e) => updateField("name", e.target.value)}
            minLength={2}
            required
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sp-title">
            Title / Role
          </label>
          <input
            id="sp-title"
            type="text"
            className="form-input"
            value={form.title}
            onChange={(e) => updateField("title", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sp-org">
            Organization
          </label>
          <input
            id="sp-org"
            type="text"
            className="form-input"
            value={form.organization}
            onChange={(e) => updateField("organization", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sp-email">
            Email
          </label>
          <input
            id="sp-email"
            type="email"
            className="form-input"
            value={form.email}
            onChange={(e) => updateField("email", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sp-expertise">
            Expertise
          </label>
          <input
            id="sp-expertise"
            type="text"
            className="form-input"
            value={form.expertise}
            onChange={(e) => updateField("expertise", e.target.value)}
          />
        </div>

        <div className="form-group full-width">
          <label className="form-label" htmlFor="sp-bio">
            Bio
          </label>
          <textarea
            id="sp-bio"
            className="form-textarea"
            value={form.bio}
            onChange={(e) => updateField("bio", e.target.value)}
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

export default function WorkshopSpeakersTab({
  workshopId,
  speakers,
  onSpeakersChanged,
  onOpenImport,
}) {
  const [addOpen, setAddOpen] = useState(false);
  const [editingSpeaker, setEditingSpeaker] = useState(null);
  const [deletingSpeaker, setDeletingSpeaker] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [deleteError, setDeleteError] = useState("");

  const { prefer3D, fallbackReason, toggle3D } = use3DPreference({
    requiresWebGL: false,
  });

  async function handleAdd(payload) {
    const res = await apiClient.post(`/workshops/${workshopId}/speakers`, payload);
    onSpeakersChanged([...speakers, res.data]);
    setAddOpen(false);
    setStatusMessage(`Added speaker "${res.data.name}".`);
  }

  async function handleEdit(payload) {
    const res = await apiClient.put(
      `/workshops/${workshopId}/speakers/${editingSpeaker.id}`,
      payload
    );
    onSpeakersChanged(speakers.map((s) => (s.id === res.data.id ? res.data : s)));
    setEditingSpeaker(null);
    setStatusMessage(`Updated speaker "${res.data.name}".`);
  }

  async function handleDelete() {
    if (!deletingSpeaker) return;
    setDeleting(true);
    setDeleteError("");
    try {
      await apiClient.delete(`/workshops/${workshopId}/speakers/${deletingSpeaker.id}`);
      onSpeakersChanged(speakers.filter((s) => s.id !== deletingSpeaker.id));
      setStatusMessage(`Deleted speaker "${deletingSpeaker.name}".`);
      setDeletingSpeaker(null);
    } catch (err) {
      setDeleteError(extractApiError(err, "Unable to delete speaker."));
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
        <h2 style={{ margin: 0 }}>Speakers ({speakers.length})</h2>
        <div className="toolbar-actions">
          <ViewModeToggle
            prefer3D={prefer3D}
            onToggle={toggle3D}
            fallbackReason={fallbackReason}
            webglSupported
          />
          {onOpenImport ? (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onOpenImport("speakers")}
            >
              Import CSV / XLSX
            </button>
          ) : null}
          <button type="button" className="btn btn-primary btn-sm" onClick={() => setAddOpen(true)}>
            + Add Speaker
          </button>
        </div>
      </div>

      <SuccessAlert message={statusMessage} />

      {speakers.length === 0 ? (
        <EmptyState
          title="No speakers added yet"
          description="Add speakers or resource persons so they can be linked to sessions and included in generated reports."
          action={
            <button type="button" className="btn btn-primary" onClick={() => setAddOpen(true)}>
              Add First Speaker
            </button>
          }
        />
      ) : (
        <Scene3DWrapper
          enabled={prefer3D}
          fallback={
            <div className="item-list">
              {speakers.map((sp) => (
                <article key={sp.id} className="card item-row">
                  <div style={{ flex: "1 1 280px" }}>
                    <h3 className="card-title">{sp.name}</h3>
                    <p style={{ margin: "0.2rem 0 0", color: "var(--text-muted)", fontSize: "var(--text-sm)" }}>
                      {[sp.title, sp.organization].filter(Boolean).join(" • ") || "Speaker"}
                    </p>
                    {sp.expertise ? (
                      <p style={{ margin: "0.3rem 0 0", fontSize: "var(--text-sm)" }}>
                        <strong>Expertise:</strong> {sp.expertise}
                      </p>
                    ) : null}
                    {sp.bio ? (
                      <p style={{ margin: "0.45rem 0 0", color: "var(--text)" }}>
                        {sp.bio}
                      </p>
                    ) : null}
                  </div>

                  <div style={{ display: "flex", gap: "0.5rem" }}>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => setEditingSpeaker(sp)}
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={() => {
                        setDeleteError("");
                        setDeletingSpeaker(sp);
                      }}
                    >
                      Delete
                    </button>
                  </div>
                </article>
              ))}
            </div>
          }
        >
          <div className="speaker-3d-grid">
            {speakers.map((sp) => (
              <SpeakerCard3D
                key={sp.id}
                speaker={sp}
                onEdit={setEditingSpeaker}
                onDelete={(speaker) => {
                  setDeleteError("");
                  setDeletingSpeaker(speaker);
                }}
              />
            ))}
          </div>
        </Scene3DWrapper>
      )}

      {addOpen ? (
        <Modal title="Add Speaker" onClose={() => setAddOpen(false)}>
          <SpeakerForm
            submitLabel="Add Speaker"
            onSubmit={handleAdd}
            onCancel={() => setAddOpen(false)}
          />
        </Modal>
      ) : null}

      {editingSpeaker ? (
        <Modal title="Edit Speaker" onClose={() => setEditingSpeaker(null)}>
          <SpeakerForm
            initialData={editingSpeaker}
            submitLabel="Save Changes"
            onSubmit={handleEdit}
            onCancel={() => setEditingSpeaker(null)}
          />
        </Modal>
      ) : null}

      {deletingSpeaker ? (
        <Modal title="Delete Speaker" onClose={() => setDeletingSpeaker(null)}>
          <ErrorAlert message={deleteError} />
          <p style={{ marginTop: 0 }}>
            Delete speaker <strong>{deletingSpeaker.name}</strong>? Any linked sessions will stay in
            the schedule without a linked speaker.
          </p>
          <div className="form-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setDeletingSpeaker(null)}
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
              {deleting ? "Deleting..." : "Delete Speaker"}
            </button>
          </div>
        </Modal>
      ) : null}
    </div>
  );
}
