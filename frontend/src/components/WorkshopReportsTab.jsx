import { lazy, useCallback, useEffect, useState } from "react";
import apiClient, { extractApiError, extractBlobApiError } from "../api/client";
import { use3DPreference } from "../hooks/use3DPreference";
import { formatDateTimeDisplay } from "../utils/dates";
import { Scene3DWrapper, ViewModeToggle } from "./Scene3DWrapper";
import {
  EmptyState,
  ErrorAlert,
  LoadingState,
  Modal,
  SuccessAlert,
} from "./StateViews";

const ReportBookPreview = lazy(() => import("./ReportBookPreview"));

const NARRATIVE_SECTIONS = [
  { key: "executive_summary", label: "Executive Summary", rows: 5 },
  { key: "background_and_objectives", label: "Background and Objectives", rows: 4 },
  { key: "key_outcomes", label: "Key Outcomes", rows: 4 },
  { key: "feedback_themes", label: "Feedback Themes", rows: 4 },
  { key: "recommendations", label: "Recommendations", rows: 4 },
  { key: "conclusion", label: "Conclusion", rows: 4 },
];

function extractFilenameFromDisposition(headerValue, fallbackName) {
  if (!headerValue) return fallbackName;
  const match = /filename\*?=(?:UTF-8'')?"?([^";\n]+)"?/i.exec(headerValue);
  return match && match[1] ? match[1].trim() : fallbackName;
}

export default function WorkshopReportsTab({ workshopId }) {
  const [reports, setReports] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [draft, setDraft] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [regenSection, setRegenSection] = useState(null);
  const [refreshStatsOnSecRegen, setRefreshStatsOnSecRegen] = useState(false);
  const [exportingFormat, setExportingFormat] = useState(null);
  const [error, setError] = useState("");
  const [statusMessage, setStatusMessage] = useState("");
  const [deletingReport, setDeletingReport] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [genForm, setGenForm] = useState({
    title: "",
    signatory_name: "",
    signatory_title: "",
  });

  const { prefer3D, fallbackReason, toggle3D } = use3DPreference({
    requiresWebGL: false,
  });

  const syncDraftFromReport = useCallback((report) => {
    if (!report) {
      setDraft(null);
      return;
    }
    setDraft({
      id: report.id,
      version: report.version,
      title: report.title || "",
      status: report.status || "draft",
      signatory_name: report.signatory_name || "",
      signatory_title: report.signatory_title || "",
      ai_model_used: report.ai_model_used || "",
      stats_snapshot: report.stats_snapshot || {},
      created_at: report.created_at,
      sections: {
        executive_summary: report.sections?.executive_summary || "",
        background_and_objectives: report.sections?.background_and_objectives || "",
        key_outcomes: report.sections?.key_outcomes || "",
        feedback_themes: report.sections?.feedback_themes || "",
        recommendations: report.sections?.recommendations || "",
        conclusion: report.sections?.conclusion || "",
        speaker_bios: Array.isArray(report.sections?.speaker_bios)
          ? report.sections.speaker_bios.map((b) => ({ ...b }))
          : [],
      },
    });
  }, []);

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiClient.get(`/workshops/${workshopId}/reports`);
      setReports(res.data);
      if (res.data.length > 0) {
        setSelectedId((prevId) => {
          const match = res.data.find((r) => r.id === prevId) || res.data[0];
          syncDraftFromReport(match);
          return match.id;
        });
      } else {
        setSelectedId(null);
        syncDraftFromReport(null);
      }
    } catch (err) {
      setError(extractApiError(err, "Unable to load reports."));
    } finally {
      setLoading(false);
    }
  }, [workshopId, syncDraftFromReport]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  function handleSelectReport(report) {
    setSelectedId(report.id);
    syncDraftFromReport(report);
    setStatusMessage("");
    setError("");
  }

  async function handleGenerateNew() {
    setGenerating(true);
    setError("");
    setStatusMessage("");
    try {
      const payload = {};
      if (genForm.title.trim()) payload.title = genForm.title.trim();
      if (genForm.signatory_name.trim()) payload.signatory_name = genForm.signatory_name.trim();
      if (genForm.signatory_title.trim()) payload.signatory_title = genForm.signatory_title.trim();

      const res = await apiClient.post(
        `/workshops/${workshopId}/reports/generate`,
        payload,
        { timeout: 90000 }
      );
      const created = res.data;
      setReports((prev) => [created, ...prev]);
      setSelectedId(created.id);
      syncDraftFromReport(created);
      setStatusMessage(
        `Generated report version ${created.version} using ${created.ai_model_used || "Groq AI"}.`
      );
    } catch (err) {
      setError(extractApiError(err, "Report generation failed. Please try again."));
    } finally {
      setGenerating(false);
    }
  }

  async function handleRegenerateWholeVersion() {
    if (!draft) return;
    setGenerating(true);
    setError("");
    setStatusMessage("");
    try {
      const res = await apiClient.post(
        `/reports/${draft.id}/regenerate`,
        {
          title: draft.title.trim() || null,
          signatory_name: draft.signatory_name.trim() || null,
          signatory_title: draft.signatory_title.trim() || null,
        },
        { timeout: 90000 }
      );
      const created = res.data;
      setReports((prev) => [created, ...prev]);
      setSelectedId(created.id);
      syncDraftFromReport(created);
      setStatusMessage(
        `Regenerated fresh report as version ${created.version} (older versions preserved).`
      );
    } catch (err) {
      setError(extractApiError(err, "Unable to regenerate report version."));
    } finally {
      setGenerating(false);
    }
  }

  async function handleSaveReport(e) {
    e.preventDefault();
    if (!draft) return;
    setSaving(true);
    setError("");
    setStatusMessage("");
    try {
      const res = await apiClient.put(`/reports/${draft.id}`, {
        title: draft.title.trim(),
        status: draft.status,
        signatory_name: draft.signatory_name.trim() || null,
        signatory_title: draft.signatory_title.trim() || null,
        sections: draft.sections,
      });
      const updated = res.data;
      setReports((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      syncDraftFromReport(updated);
      setStatusMessage(`Saved changes to version ${updated.version}.`);
    } catch (err) {
      setError(extractApiError(err, "Unable to save report edits."));
    } finally {
      setSaving(false);
    }
  }

  async function handleRegenerateSection(sectionName) {
    if (!draft) return;
    setRegenSection(sectionName);
    setError("");
    setStatusMessage("");
    try {
      const res = await apiClient.post(
        `/reports/${draft.id}/sections/${sectionName}/regenerate`,
        { refresh_stats: refreshStatsOnSecRegen },
        { timeout: 90000 }
      );
      const updated = res.data;
      setReports((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      syncDraftFromReport(updated);
      setStatusMessage(`Regenerated "${sectionName.replace(/_/g, " ")}" section.`);
    } catch (err) {
      setError(extractApiError(err, `Unable to regenerate section "${sectionName}".`));
    } finally {
      setRegenSection(null);
    }
  }

  async function handleExport(fmt) {
    if (!draft) return;
    setExportingFormat(fmt);
    setError("");
    try {
      const res = await apiClient.get(`/reports/${draft.id}/export`, {
        params: { format: fmt },
        responseType: "blob",
        timeout: 60000,
      });
      const fallback = `EventScribe_Report_v${draft.version}.${fmt}`;
      const filename = extractFilenameFromDisposition(
        res.headers["content-disposition"],
        fallback
      );
      const url = window.URL.createObjectURL(res.data);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(await extractBlobApiError(err, `Unable to export ${fmt.toUpperCase()} report.`));
    } finally {
      setExportingFormat(null);
    }
  }

  async function handleDeleteConfirmed() {
    if (!deletingReport) return;
    setDeleting(true);
    setError("");
    try {
      await apiClient.delete(`/reports/${deletingReport.id}`);
      const remaining = reports.filter((r) => r.id !== deletingReport.id);
      setReports(remaining);
      if (remaining.length > 0) {
        setSelectedId(remaining[0].id);
        syncDraftFromReport(remaining[0]);
      } else {
        setSelectedId(null);
        syncDraftFromReport(null);
      }
      setStatusMessage(`Deleted report version ${deletingReport.version}.`);
      setDeletingReport(null);
    } catch (err) {
      setError(extractApiError(err, "Unable to delete report version."));
    } finally {
      setDeleting(false);
    }
  }

  if (loading) {
    return <LoadingState message="Loading report versions..." />;
  }

  return (
    <div>
      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="section-toolbar" style={{ marginBottom: "0.75rem" }}>
          <div>
            <h2 style={{ margin: 0 }}>Generate New Report Version</h2>
            <p className="page-subtitle" style={{ marginTop: "0.2rem" }}>
              Computes fresh statistics in Python and drafts narrative sections with Groq AI.
            </p>
          </div>
          <button
            type="button"
            className="btn btn-primary"
            onClick={handleGenerateNew}
            disabled={generating || Boolean(regenSection)}
          >
            {generating ? "Generating with Groq AI..." : "+ Generate Report"}
          </button>
        </div>

        <div className="form-grid">
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label className="form-label" htmlFor="gen-title">
              Custom Report Title (optional)
            </label>
            <input
              id="gen-title"
              type="text"
              className="form-input"
              placeholder="Defaults to workshop title"
              value={genForm.title}
              onChange={(e) => setGenForm((p) => ({ ...p, title: e.target.value }))}
            />
          </div>
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label className="form-label" htmlFor="gen-sig-name">
              Signatory Name (optional)
            </label>
            <input
              id="gen-sig-name"
              type="text"
              className="form-input"
              placeholder="Defaults to your organizer name"
              value={genForm.signatory_name}
              onChange={(e) => setGenForm((p) => ({ ...p, signatory_name: e.target.value }))}
            />
          </div>
          <div className="form-group full-width" style={{ marginBottom: 0 }}>
            <label className="form-label" htmlFor="gen-sig-title">
              Signatory Title / Role (optional)
            </label>
            <input
              id="gen-sig-title"
              type="text"
              className="form-input"
              placeholder="e.g., Head of Department / Workshop Coordinator"
              value={genForm.signatory_title}
              onChange={(e) => setGenForm((p) => ({ ...p, signatory_title: e.target.value }))}
            />
          </div>
        </div>
      </div>

      {generating ? (
        <LoadingState message="Drafting narrative sections with Groq AI... This may take 15–45 seconds." />
      ) : null}

      <SuccessAlert message={statusMessage} />
      <ErrorAlert message={error} onRetry={loadReports} />

      {reports.length === 0 && !generating ? (
        <EmptyState
          title="No reports generated yet"
          description="Click Generate Report above to create your first AI-drafted report version."
        />
      ) : null}

      {reports.length > 0 && draft ? (
        <>
          <div className="card" style={{ marginBottom: "1rem" }}>
            <div className="section-toolbar" style={{ marginBottom: "0.75rem" }}>
              <div className="toolbar-actions">
                <label className="form-label" htmlFor="report-version-select">
                  Report Version:
                </label>
                <select
                  id="report-version-select"
                  className="form-select"
                  style={{ width: "auto", minWidth: "280px" }}
                  value={selectedId || ""}
                  onChange={(e) => {
                    const chosen = reports.find((r) => r.id === Number(e.target.value));
                    if (chosen) handleSelectReport(chosen);
                  }}
                >
                  {reports.map((r) => (
                    <option key={r.id} value={r.id}>
                      v{r.version} — {r.status.toUpperCase()} ({formatDateTimeDisplay(r.created_at)})
                    </option>
                  ))}
                </select>
                <span className="badge">{draft.status}</span>
                {draft.ai_model_used ? (
                  <span className="badge badge-muted">{draft.ai_model_used}</span>
                ) : null}
              </div>

              <div className="toolbar-actions">
                <ViewModeToggle
                  prefer3D={prefer3D}
                  onToggle={toggle3D}
                  fallbackReason={fallbackReason}
                  webglSupported
                />
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => handleExport("docx")}
                  disabled={Boolean(exportingFormat)}
                >
                  {exportingFormat === "docx" ? "Exporting..." : "Export DOCX"}
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => handleExport("pdf")}
                  disabled={Boolean(exportingFormat)}
                >
                  {exportingFormat === "pdf" ? "Exporting..." : "Export PDF"}
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={handleRegenerateWholeVersion}
                  disabled={generating || Boolean(regenSection)}
                >
                  Regenerate New Version (Fresh Stats)
                </button>
                <button
                  type="button"
                  className="btn btn-danger btn-sm"
                  onClick={() => setDeletingReport(draft)}
                >
                  Delete v{draft.version}
                </button>
              </div>
            </div>

            <p style={{ margin: 0, fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
              <strong>Frozen Stats Snapshot:</strong> Registered{" "}
              {draft.stats_snapshot?.registered_count ?? 0} • Attended{" "}
              {draft.stats_snapshot?.attended_count ?? 0} (
              {draft.stats_snapshot?.attendance_rate ?? 0}%) • Feedback Responses{" "}
              {draft.stats_snapshot?.feedback_count ?? 0} • Overall Avg{" "}
              {draft.stats_snapshot?.average_ratings?.overall ?? 0}/5
            </p>
          </div>

          <Scene3DWrapper enabled={prefer3D} fallback={null}>
            <ReportBookPreview key={draft.id} report={draft} />
          </Scene3DWrapper>

          <form onSubmit={handleSaveReport}>
            <div className="card" style={{ marginBottom: "1rem" }}>
              <div className="section-toolbar" style={{ marginBottom: "0.75rem" }}>
                <h3 style={{ margin: 0 }}>Report Metadata & Approval</h3>
                <label className="checkbox-row" htmlFor="refresh-stats-toggle">
                  <input
                    id="refresh-stats-toggle"
                    type="checkbox"
                    checked={refreshStatsOnSecRegen}
                    onChange={(e) => setRefreshStatsOnSecRegen(e.target.checked)}
                  />
                  <span style={{ fontSize: "var(--text-sm)" }}>
                    Refresh stats when regenerating a single section
                  </span>
                </label>
              </div>

              <div className="form-grid">
                <div className="form-group">
                  <label className="form-label" htmlFor="rep-title">
                    Report Title
                  </label>
                  <input
                    id="rep-title"
                    type="text"
                    className="form-input"
                    value={draft.title}
                    onChange={(e) => setDraft((p) => ({ ...p, title: e.target.value }))}
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="rep-status">
                    Status
                  </label>
                  <select
                    id="rep-status"
                    className="form-select"
                    value={draft.status}
                    onChange={(e) => setDraft((p) => ({ ...p, status: e.target.value }))}
                  >
                    <option value="draft">Draft</option>
                    <option value="reviewed">Reviewed</option>
                    <option value="final">Final</option>
                  </select>
                </div>
                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label className="form-label" htmlFor="rep-sig-name">
                    Signatory Name
                  </label>
                  <input
                    id="rep-sig-name"
                    type="text"
                    className="form-input"
                    value={draft.signatory_name}
                    onChange={(e) => setDraft((p) => ({ ...p, signatory_name: e.target.value }))}
                  />
                </div>
                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label className="form-label" htmlFor="rep-sig-title">
                    Signatory Title
                  </label>
                  <input
                    id="rep-sig-title"
                    type="text"
                    className="form-input"
                    value={draft.signatory_title}
                    onChange={(e) => setDraft((p) => ({ ...p, signatory_title: e.target.value }))}
                  />
                </div>
              </div>
            </div>

            {NARRATIVE_SECTIONS.map(({ key, label, rows }) => (
              <div className="editor-section-card" key={key}>
                <div className="section-toolbar" style={{ marginBottom: "0.5rem" }}>
                  <label className="form-label" htmlFor={`sec-${key}`}>
                    {label}
                  </label>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => handleRegenerateSection(key)}
                    disabled={generating || Boolean(regenSection)}
                  >
                    {regenSection === key ? "Regenerating..." : "Regenerate Section"}
                  </button>
                </div>
                <textarea
                  id={`sec-${key}`}
                  rows={rows}
                  className="form-textarea"
                  value={draft.sections[key]}
                  onChange={(e) =>
                    setDraft((p) => ({
                      ...p,
                      sections: { ...p.sections, [key]: e.target.value },
                    }))
                  }
                />
              </div>
            ))}

            <div className="editor-section-card">
              <div className="section-toolbar" style={{ marginBottom: "0.5rem" }}>
                <h3 style={{ margin: 0 }}>Polished Speaker Bios</h3>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => handleRegenerateSection("speaker_bios")}
                  disabled={generating || Boolean(regenSection)}
                >
                  {regenSection === "speaker_bios" ? "Regenerating..." : "Regenerate Speaker Bios"}
                </button>
              </div>
              {draft.sections.speaker_bios.length === 0 ? (
                <p style={{ margin: 0, color: "var(--text-muted)", fontSize: "var(--text-sm)" }}>
                  No speaker bios in this report version.
                </p>
              ) : (
                draft.sections.speaker_bios.map((item, idx) => (
                  <div className="form-group" key={item.speaker_id || idx}>
                    <label className="form-label" htmlFor={`bio-${item.speaker_id || idx}`}>
                      {item.name}
                    </label>
                    <textarea
                      id={`bio-${item.speaker_id || idx}`}
                      rows={3}
                      className="form-textarea"
                      value={item.polished_bio || ""}
                      onChange={(e) => {
                        const updatedBios = draft.sections.speaker_bios.map((b, bIdx) =>
                          bIdx === idx ? { ...b, polished_bio: e.target.value } : b
                        );
                        setDraft((p) => ({
                          ...p,
                          sections: { ...p.sections, speaker_bios: updatedBios },
                        }));
                      }}
                    />
                  </div>
                ))
              )}
            </div>

            <div className="form-actions">
              <button
                type="submit"
                className="btn btn-primary"
                disabled={saving || generating || Boolean(regenSection)}
              >
                {saving ? "Saving..." : `Save Report v${draft.version}`}
              </button>
            </div>
          </form>
        </>
      ) : null}

      {deletingReport ? (
        <Modal title="Delete Report Version" onClose={() => setDeletingReport(null)}>
          <p style={{ marginTop: 0 }}>
            Permanently delete <strong>v{deletingReport.version}</strong> ({deletingReport.title})?
          </p>
          <div className="form-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setDeletingReport(null)}
              disabled={deleting}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={handleDeleteConfirmed}
              disabled={deleting}
            >
              {deleting ? "Deleting..." : "Delete Version"}
            </button>
          </div>
        </Modal>
      ) : null}
    </div>
  );
}
