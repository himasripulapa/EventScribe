import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import apiClient, { extractApiError } from "../api/client";
import { ErrorAlert, LoadingState } from "../components/StateViews";
import WorkshopDetailsTab from "../components/WorkshopDetailsTab";
import WorkshopDocumentsTab from "../components/WorkshopDocumentsTab";
import WorkshopFeedbackTab from "../components/WorkshopFeedbackTab";
import WorkshopImportTab from "../components/WorkshopImportTab";
import WorkshopParticipantsTab from "../components/WorkshopParticipantsTab";
import WorkshopReportsTab from "../components/WorkshopReportsTab";
import WorkshopSessionsTab from "../components/WorkshopSessionsTab";
import WorkshopSpeakersTab from "../components/WorkshopSpeakersTab";
import WorkshopStatsTab from "../components/WorkshopStatsTab";
import { formatDateRange } from "../utils/dates";

const TABS = [
  { id: "details", label: "Details" },
  { id: "speakers", label: "Speakers" },
  { id: "sessions", label: "Sessions" },
  { id: "participants", label: "Participants" },
  { id: "feedback", label: "Feedback" },
  { id: "import", label: "Import" },
  { id: "stats", label: "Stats & QR" },
  { id: "documents", label: "Documents" },
  { id: "reports", label: "Reports" },
];

export default function WorkshopDetailPage() {
  const { id } = useParams();
  const [activeTab, setActiveTab] = useState("details");
  const [importEntity, setImportEntity] = useState("participants");
  const [workshop, setWorkshop] = useState(null);
  const [speakers, setSpeakers] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadWorkshopData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [wRes, spRes, sessRes] = await Promise.all([
        apiClient.get(`/workshops/${id}`),
        apiClient.get(`/workshops/${id}/speakers`),
        apiClient.get(`/workshops/${id}/sessions`),
      ]);
      setWorkshop(wRes.data);
      setSpeakers(spRes.data);
      setSessions(sessRes.data);
    } catch (err) {
      setError(extractApiError(err, "Unable to load workshop details."));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadWorkshopData();
  }, [loadWorkshopData]);

  function handleTabKeyDown(e, index) {
    if (e.key === "ArrowRight") {
      e.preventDefault();
      const nextId = TABS[(index + 1) % TABS.length].id;
      setActiveTab(nextId);
      document.getElementById(`tab-${nextId}`)?.focus();
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      const prevId = TABS[(index - 1 + TABS.length) % TABS.length].id;
      setActiveTab(prevId);
      document.getElementById(`tab-${prevId}`)?.focus();
    }
  }

  function openImportFor(entity) {
    setImportEntity(entity);
    setActiveTab("import");
  }

  async function handleImportCompleted(entity) {
    if (entity === "speakers") {
      const res = await apiClient.get(`/workshops/${id}/speakers`);
      setSpeakers(res.data);
    } else if (entity === "sessions") {
      const res = await apiClient.get(`/workshops/${id}/sessions`);
      setSessions(res.data);
    }
  }

  if (loading) {
    return <LoadingState message="Loading workshop..." />;
  }

  if (error) {
    return (
      <div>
        <div style={{ marginBottom: "1rem" }}>
          <Link to="/dashboard" className="btn btn-secondary btn-sm">
            ← Back to Workshops
          </Link>
        </div>
        <ErrorAlert message={error} onRetry={loadWorkshopData} />
      </div>
    );
  }

  if (!workshop) return null;

  return (
    <section aria-labelledby="workshop-heading">
      <div style={{ marginBottom: "0.75rem" }}>
        <Link to="/dashboard" className="btn btn-secondary btn-sm">
          ← Back to Workshops
        </Link>
      </div>

      <div className="page-header">
        <div>
          <h1 id="workshop-heading" className="page-title">
            {workshop.title}
          </h1>
          <p className="page-subtitle">
            {formatDateRange(workshop.start_date, workshop.end_date)}
            {workshop.venue ? ` • ${workshop.venue}` : ""}
          </p>
        </div>
        <span className="badge">{workshop.mode}</span>
      </div>

      <div className="tabs-bar" role="tablist" aria-label="Workshop sections">
        {TABS.map((tab, idx) => (
          <button
            key={tab.id}
            id={`tab-${tab.id}`}
            type="button"
            role="tab"
            className="tab-btn"
            aria-selected={activeTab === tab.id}
            aria-controls={`panel-${tab.id}`}
            tabIndex={activeTab === tab.id ? 0 : -1}
            onClick={() => setActiveTab(tab.id)}
            onKeyDown={(e) => handleTabKeyDown(e, idx)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div
        id={`panel-${activeTab}`}
        role="tabpanel"
        aria-labelledby={`tab-${activeTab}`}
      >
        {activeTab === "details" ? (
          <WorkshopDetailsTab workshop={workshop} onWorkshopUpdated={setWorkshop} />
        ) : null}
        {activeTab === "speakers" ? (
          <WorkshopSpeakersTab
            workshopId={workshop.id}
            speakers={speakers}
            onSpeakersChanged={setSpeakers}
            onOpenImport={openImportFor}
          />
        ) : null}
        {activeTab === "sessions" ? (
          <WorkshopSessionsTab
            workshop={workshop}
            speakers={speakers}
            sessions={sessions}
            onSessionsChanged={setSessions}
            onOpenImport={openImportFor}
          />
        ) : null}
        {activeTab === "participants" ? (
          <WorkshopParticipantsTab
            workshopId={workshop.id}
            onOpenImport={openImportFor}
          />
        ) : null}
        {activeTab === "feedback" ? (
          <WorkshopFeedbackTab
            workshopId={workshop.id}
            onOpenImport={openImportFor}
          />
        ) : null}
        {activeTab === "import" ? (
          <WorkshopImportTab
            workshopId={workshop.id}
            initialEntity={importEntity}
            onImported={handleImportCompleted}
          />
        ) : null}
        {activeTab === "stats" ? (
          <WorkshopStatsTab workshop={workshop} onWorkshopUpdated={setWorkshop} />
        ) : null}
        {activeTab === "documents" ? (
          <WorkshopDocumentsTab workshopId={workshop.id} />
        ) : null}
        {activeTab === "reports" ? (
          <WorkshopReportsTab workshopId={workshop.id} />
        ) : null}
      </div>
    </section>
  );
}
