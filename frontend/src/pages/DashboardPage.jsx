import { lazy, useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useNavigationType } from "react-router-dom";
import apiClient, { extractApiError } from "../api/client";
import DashboardGallery2D from "../components/DashboardGallery2D";
import { Scene3DWrapper, ViewModeToggle } from "../components/Scene3DWrapper";
import {
  EmptyState,
  ErrorAlert,
  LoadingState,
  Modal,
  SuccessAlert,
} from "../components/StateViews";
import WorkshopForm from "../components/WorkshopForm";
import { use3DPreference } from "../hooks/use3DPreference";
import { formatDateRange } from "../utils/dates";
import { buildGalleryCards } from "../utils/galleryCards";

const DashboardGallery3D = lazy(() => import("../3d/DashboardGallery3D"));

const GALLERY_FLYIN_KEY = "eventscribe_gallery_flyin_id";

export default function DashboardPage() {
  const navigate = useNavigate();
  const navigationType = useNavigationType();
  const [reverseWorkshopId] = useState(() => {
    if (typeof window === "undefined") return null;
    if (navigationType !== "POP") {
      window.sessionStorage.removeItem(GALLERY_FLYIN_KEY);
      return null;
    }
    const raw = window.sessionStorage.getItem(GALLERY_FLYIN_KEY);
    window.sessionStorage.removeItem(GALLERY_FLYIN_KEY);
    return raw ? Number(raw) : null;
  });
  const [workshops, setWorkshops] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [statusMessage, setStatusMessage] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [editingWorkshop, setEditingWorkshop] = useState(null);
  const [deletingWorkshop, setDeletingWorkshop] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  const { prefer3D, webglSupported, fallbackReason, toggle3D } = use3DPreference({
    requiresWebGL: true,
  });

  const galleryCards = useMemo(() => buildGalleryCards(workshops), [workshops]);

  const fetchWorkshops = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiClient.get("/workshops");
      setWorkshops(res.data);
    } catch (err) {
      setError(extractApiError(err, "Unable to load workshops."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchWorkshops();
  }, [fetchWorkshops]);

  async function handleCreate(payload) {
    const res = await apiClient.post("/workshops", payload);
    setWorkshops((prev) => [res.data, ...prev]);
    setCreateOpen(false);
    setStatusMessage(`Created workshop "${res.data.title}".`);
  }

  async function handleUpdate(payload) {
    const res = await apiClient.put(`/workshops/${editingWorkshop.id}`, payload);
    setWorkshops((prev) => prev.map((w) => (w.id === res.data.id ? res.data : w)));
    setEditingWorkshop(null);
    setStatusMessage(`Updated workshop "${res.data.title}".`);
  }

  async function handleConfirmDelete() {
    if (!deletingWorkshop) return;
    setDeleting(true);
    setDeleteError("");
    try {
      await apiClient.delete(`/workshops/${deletingWorkshop.id}`);
      setWorkshops((prev) => prev.filter((w) => w.id !== deletingWorkshop.id));
      setStatusMessage(`Deleted workshop "${deletingWorkshop.title}".`);
      setDeletingWorkshop(null);
    } catch (err) {
      setDeleteError(extractApiError(err, "Unable to delete workshop."));
    } finally {
      setDeleting(false);
    }
  }

  const handleOpenFromGallery = useCallback(
    (wid) => {
      if (typeof window !== "undefined") {
        window.sessionStorage.setItem(GALLERY_FLYIN_KEY, String(wid));
      }
      navigate(`/workshops/${wid}`);
    },
    [navigate]
  );

  const heroControls = (
    <>
      <ViewModeToggle
        prefer3D={prefer3D}
        onToggle={toggle3D}
        fallbackReason={fallbackReason}
        webglSupported={webglSupported}
      />
      <button type="button" className="btn btn-primary btn-sm" onClick={() => setCreateOpen(true)}>
        + New Workshop
      </button>
    </>
  );

  const galleryFallback = (
    <DashboardGallery2D
      cards={galleryCards}
      onOpenWorkshop={handleOpenFromGallery}
      overlayControls={heroControls}
    />
  );

  return (
    <>
      <Scene3DWrapper enabled={prefer3D} fallback={galleryFallback}>
        <DashboardGallery3D
          cards={galleryCards}
          onOpenWorkshop={handleOpenFromGallery}
          overlayControls={heroControls}
          reverseFromWorkshopId={reverseWorkshopId}
        />
      </Scene3DWrapper>

      <section aria-labelledby="dashboard-heading">
        <div className="page-header">
          <div>
            <h1 id="dashboard-heading" className="page-title">
              Your Workshops
            </h1>
            <p className="page-subtitle">
              Create, organize, and prepare post-event documentation for your workshops.
            </p>
          </div>
          <button type="button" className="btn btn-primary" onClick={() => setCreateOpen(true)}>
            + New Workshop
          </button>
        </div>

        <SuccessAlert message={statusMessage} />
        <ErrorAlert message={error} onRetry={fetchWorkshops} />

        {loading ? (
          <LoadingState message="Loading your workshops..." />
        ) : workshops.length === 0 && !error ? (
          <EmptyState
            title="No workshops yet"
            description="Create your first workshop to start adding speakers, sessions, and event details."
            action={
              <button type="button" className="btn btn-primary" onClick={() => setCreateOpen(true)}>
                Create Workshop
              </button>
            }
          />
        ) : (
          <div className="workshop-grid">
            {workshops.map((w) => (
              <article key={w.id} className="card workshop-card">
                <div>
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      gap: "0.5rem",
                      marginBottom: "0.5rem",
                      flexWrap: "wrap",
                    }}
                  >
                    <span className="badge">{w.mode}</span>
                    {w.category ? <span className="badge badge-muted">{w.category}</span> : null}
                  </div>
                  <h2 className="card-title">
                    <Link to={`/workshops/${w.id}`}>{w.title}</Link>
                  </h2>
                  {w.subtitle ? (
                    <p
                      style={{
                        margin: "0.25rem 0 0",
                        fontSize: "var(--text-sm)",
                        color: "var(--text-muted)",
                      }}
                    >
                      {w.subtitle}
                    </p>
                  ) : null}
                  <div className="card-meta">
                    <span>{formatDateRange(w.start_date, w.end_date)}</span>
                    {w.venue ? <span>Venue: {w.venue}</span> : null}
                    {w.institution_name ? (
                      <span>
                        {w.organizer_department
                          ? `${w.organizer_department} • ${w.institution_name}`
                          : w.institution_name}
                      </span>
                    ) : null}
                  </div>
                </div>

                <div className="card-actions">
                  <Link to={`/workshops/${w.id}`} className="btn btn-primary btn-sm">
                    Open
                  </Link>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => setEditingWorkshop(w)}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => {
                      setDeleteError("");
                      setDeletingWorkshop(w);
                    }}
                  >
                    Delete
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}

        {createOpen ? (
          <Modal title="Create Workshop" onClose={() => setCreateOpen(false)}>
            <WorkshopForm
              submitLabel="Create Workshop"
              onSubmit={handleCreate}
              onCancel={() => setCreateOpen(false)}
            />
          </Modal>
        ) : null}

        {editingWorkshop ? (
          <Modal title="Edit Workshop" onClose={() => setEditingWorkshop(null)}>
            <WorkshopForm
              initialData={editingWorkshop}
              submitLabel="Save Changes"
              onSubmit={handleUpdate}
              onCancel={() => setEditingWorkshop(null)}
            />
          </Modal>
        ) : null}

        {deletingWorkshop ? (
          <Modal title="Delete Workshop" onClose={() => setDeletingWorkshop(null)}>
            <ErrorAlert message={deleteError} />
            <p style={{ marginTop: 0 }}>
              Are you sure you want to delete <strong>{deletingWorkshop.title}</strong>? All
              speakers, sessions, participants, feedback, documents, and reports for this workshop
              will be permanently removed.
            </p>
            <div className="form-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setDeletingWorkshop(null)}
                disabled={deleting}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-danger"
                onClick={handleConfirmDelete}
                disabled={deleting}
              >
                {deleting ? "Deleting..." : "Delete Workshop"}
              </button>
            </div>
          </Modal>
        ) : null}
      </section>
    </>
  );
}
