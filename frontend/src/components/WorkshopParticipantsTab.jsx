import { useCallback, useEffect, useState } from "react";
import apiClient, { extractApiError } from "../api/client";
import {
  EmptyState,
  ErrorAlert,
  LoadingState,
  Modal,
  SuccessAlert,
} from "./StateViews";

function ParticipantForm({ initialData = null, onSubmit, onCancel, submitLabel }) {
  const [form, setForm] = useState({
    full_name: initialData?.full_name || "",
    email: initialData?.email || "",
    department: initialData?.department || "",
    year_of_study: initialData?.year_of_study || "",
    institution: initialData?.institution || "",
    role: initialData?.role || "student",
    registered: initialData?.registered !== undefined ? initialData.registered : true,
    attended: initialData?.attended !== undefined ? initialData.attended : false,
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
        full_name: form.full_name.trim(),
        email: form.email.trim() || null,
        department: form.department.trim() || null,
        year_of_study: form.year_of_study.trim() || null,
        institution: form.institution.trim() || null,
        role: form.role,
        registered: form.registered,
        attended: form.attended,
      });
    } catch (err) {
      setError(extractApiError(err, "Unable to save participant."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <ErrorAlert message={error} />
      <div className="form-grid">
        <div className="form-group full-width">
          <label className="form-label" htmlFor="part-name">
            Full Name *
          </label>
          <input
            id="part-name"
            type="text"
            className="form-input"
            value={form.full_name}
            onChange={(e) => updateField("full_name", e.target.value)}
            minLength={2}
            required
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="part-email">
            Email (optional)
          </label>
          <input
            id="part-email"
            type="email"
            className="form-input"
            value={form.email}
            onChange={(e) => updateField("email", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="part-role">
            Role
          </label>
          <select
            id="part-role"
            className="form-select"
            value={form.role}
            onChange={(e) => updateField("role", e.target.value)}
          >
            <option value="student">Student</option>
            <option value="faculty">Faculty</option>
            <option value="researcher">Researcher</option>
            <option value="industry">Industry</option>
            <option value="other">Other</option>
          </select>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="part-dept">
            Department
          </label>
          <input
            id="part-dept"
            type="text"
            className="form-input"
            value={form.department}
            onChange={(e) => updateField("department", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="part-year">
            Year / Level
          </label>
          <input
            id="part-year"
            type="text"
            className="form-input"
            placeholder="e.g., 3rd Year, Faculty"
            value={form.year_of_study}
            onChange={(e) => updateField("year_of_study", e.target.value)}
          />
        </div>

        <div className="form-group full-width">
          <label className="form-label" htmlFor="part-inst">
            Institution
          </label>
          <input
            id="part-inst"
            type="text"
            className="form-input"
            value={form.institution}
            onChange={(e) => updateField("institution", e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="checkbox-row" htmlFor="part-registered">
            <input
              id="part-registered"
              type="checkbox"
              checked={form.registered}
              onChange={(e) => updateField("registered", e.target.checked)}
            />
            <span>Registered</span>
          </label>
        </div>

        <div className="form-group">
          <label className="checkbox-row" htmlFor="part-attended">
            <input
              id="part-attended"
              type="checkbox"
              checked={form.attended}
              onChange={(e) => updateField("attended", e.target.checked)}
            />
            <span>Attended</span>
          </label>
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

export default function WorkshopParticipantsTab({ workshopId, onOpenImport }) {
  const [participants, setParticipants] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [statusMessage, setStatusMessage] = useState("");
  const [togglingId, setTogglingId] = useState(null);
  const [addOpen, setAddOpen] = useState(false);
  const [editingParticipant, setEditingParticipant] = useState(null);
  const [deletingParticipant, setDeletingParticipant] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  const loadParticipants = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiClient.get(`/workshops/${workshopId}/participants`);
      setParticipants(res.data);
    } catch (err) {
      setError(extractApiError(err, "Unable to load participants."));
    } finally {
      setLoading(false);
    }
  }, [workshopId]);

  useEffect(() => {
    loadParticipants();
  }, [loadParticipants]);

  async function handleAdd(payload) {
    const res = await apiClient.post(`/workshops/${workshopId}/participants`, payload);
    setParticipants((prev) => [...prev, res.data]);
    setAddOpen(false);
    setStatusMessage(`Added participant "${res.data.full_name}".`);
  }

  async function handleEdit(payload) {
    const res = await apiClient.put(
      `/workshops/${workshopId}/participants/${editingParticipant.id}`,
      payload
    );
    setParticipants((prev) => prev.map((p) => (p.id === res.data.id ? res.data : p)));
    setEditingParticipant(null);
    setStatusMessage(`Updated participant "${res.data.full_name}".`);
  }

  async function handleToggleAttended(participant) {
    setTogglingId(participant.id);
    setError("");
    try {
      const res = await apiClient.put(
        `/workshops/${workshopId}/participants/${participant.id}`,
        { attended: !participant.attended }
      );
      setParticipants((prev) => prev.map((p) => (p.id === res.data.id ? res.data : p)));
    } catch (err) {
      setError(extractApiError(err, "Unable to update attendance status."));
    } finally {
      setTogglingId(null);
    }
  }

  async function handleDelete() {
    if (!deletingParticipant) return;
    setDeleting(true);
    setDeleteError("");
    try {
      await apiClient.delete(`/workshops/${workshopId}/participants/${deletingParticipant.id}`);
      setParticipants((prev) => prev.filter((p) => p.id !== deletingParticipant.id));
      setStatusMessage(`Deleted participant "${deletingParticipant.full_name}".`);
      setDeletingParticipant(null);
    } catch (err) {
      setDeleteError(extractApiError(err, "Unable to delete participant."));
    } finally {
      setDeleting(false);
    }
  }

  if (loading) {
    return <LoadingState message="Loading participants..." />;
  }

  return (
    <div>
      <div className="section-toolbar">
        <h2 style={{ margin: 0 }}>
          Participants ({participants.length})
        </h2>
        <div className="toolbar-actions">
          {onOpenImport ? (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onOpenImport("participants")}
            >
              Import CSV / XLSX
            </button>
          ) : null}
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => setAddOpen(true)}
          >
            + Add Participant
          </button>
        </div>
      </div>

      <SuccessAlert message={statusMessage} />
      <ErrorAlert message={error} onRetry={loadParticipants} />

      {participants.length === 0 && !error ? (
        <EmptyState
          title="No participants yet"
          description="Add participants manually or import a CSV/Excel roster."
          action={
            <button type="button" className="btn btn-primary" onClick={() => setAddOpen(true)}>
              Add First Participant
            </button>
          }
        />
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Department</th>
                <th>Year</th>
                <th>Institution</th>
                <th>Role</th>
                <th>Registered</th>
                <th>Attended</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {participants.map((p) => (
                <tr key={p.id}>
                  <td>
                    <strong>{p.full_name}</strong>
                  </td>
                  <td>{p.email || "—"}</td>
                  <td>{p.department || "—"}</td>
                  <td>{p.year_of_study || "—"}</td>
                  <td>{p.institution || "—"}</td>
                  <td style={{ textTransform: "capitalize" }}>{p.role}</td>
                  <td>{p.registered ? "Yes" : "No"}</td>
                  <td>
                    <label className="checkbox-row">
                      <input
                        type="checkbox"
                        checked={p.attended}
                        disabled={togglingId === p.id}
                        aria-label={`Mark ${p.full_name} as attended`}
                        onChange={() => handleToggleAttended(p)}
                      />
                      <span>{p.attended ? "Yes" : "No"}</span>
                    </label>
                  </td>
                  <td>
                    <div className="toolbar-actions">
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => setEditingParticipant(p)}
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        onClick={() => {
                          setDeleteError("");
                          setDeletingParticipant(p);
                        }}
                      >
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {addOpen ? (
        <Modal title="Add Participant" onClose={() => setAddOpen(false)}>
          <ParticipantForm
            submitLabel="Add Participant"
            onSubmit={handleAdd}
            onCancel={() => setAddOpen(false)}
          />
        </Modal>
      ) : null}

      {editingParticipant ? (
        <Modal title="Edit Participant" onClose={() => setEditingParticipant(null)}>
          <ParticipantForm
            initialData={editingParticipant}
            submitLabel="Save Changes"
            onSubmit={handleEdit}
            onCancel={() => setEditingParticipant(null)}
          />
        </Modal>
      ) : null}

      {deletingParticipant ? (
        <Modal title="Delete Participant" onClose={() => setDeletingParticipant(null)}>
          <ErrorAlert message={deleteError} />
          <p style={{ marginTop: 0 }}>
            Remove <strong>{deletingParticipant.full_name}</strong> from this workshop?
          </p>
          <div className="form-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setDeletingParticipant(null)}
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
              {deleting ? "Deleting..." : "Delete Participant"}
            </button>
          </div>
        </Modal>
      ) : null}
    </div>
  );
}
