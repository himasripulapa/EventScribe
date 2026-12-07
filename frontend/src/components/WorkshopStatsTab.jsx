import { lazy, useCallback, useEffect, useState } from "react";
import apiClient, { extractApiError } from "../api/client";
import { use3DPreference } from "../hooks/use3DPreference";
import { Scene3DWrapper, ViewModeToggle } from "./Scene3DWrapper";
import {
  EmptyState,
  ErrorAlert,
  LoadingState,
  Modal,
  SuccessAlert,
} from "./StateViews";

const StatsCharts3D = lazy(() => import("../3d/StatsCharts3D"));

function BreakdownTable({ title, rows }) {
  return (
    <div className="card" style={{ marginBottom: "1rem" }}>
      <h3 style={{ margin: "0 0 0.75rem" }}>{title}</h3>
      {!rows || rows.length === 0 ? (
        <p style={{ margin: 0, color: "var(--text-muted)", fontSize: "var(--text-sm)" }}>
          No participant records yet.
        </p>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Group</th>
                <th>Registered</th>
                <th>Attended</th>
                <th>Attendance Rate</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((item) => (
                <tr key={item.label}>
                  <td>
                    <strong>{item.label}</strong>
                  </td>
                  <td>{item.registered}</td>
                  <td>{item.attended}</td>
                  <td>{item.attendance_rate.toFixed(2)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function WorkshopStatsTab({ workshop, onWorkshopUpdated }) {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [qrUrl, setQrUrl] = useState("");
  const [qrLoading, setQrLoading] = useState(true);
  const [qrError, setQrError] = useState("");

  const [copied, setCopied] = useState(false);
  const [rotateOpen, setRotateOpen] = useState(false);
  const [rotating, setRotating] = useState(false);
  const [rotateStatus, setRotateStatus] = useState("");
  const [selectedDepartment, setSelectedDepartment] = useState(null);

  const { prefer3D, webglSupported, fallbackReason, toggle3D } = use3DPreference({
    requiresWebGL: true,
  });

  const publicUrl = `${window.location.origin}/feedback/${workshop.feedback_token}`;

  const loadStats = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiClient.get(`/workshops/${workshop.id}/stats`);
      setStats(res.data);
    } catch (err) {
      setError(extractApiError(err, "Unable to compute workshop statistics."));
    } finally {
      setLoading(false);
    }
  }, [workshop.id]);

  useEffect(() => {
    loadStats();
  }, [loadStats]);

  useEffect(() => {
    let active = true;
    let objectUrl = "";

    async function loadQr() {
      setQrLoading(true);
      setQrError("");
      try {
        const res = await apiClient.get(`/workshops/${workshop.id}/feedback-qr`, {
          responseType: "blob",
        });
        objectUrl = window.URL.createObjectURL(res.data);
        if (active) {
          setQrUrl(objectUrl);
        }
      } catch (err) {
        if (active) {
          setQrError(extractApiError(err, "Unable to load QR code image."));
        }
      } finally {
        if (active) {
          setQrLoading(false);
        }
      }
    }

    loadQr();
    return () => {
      active = false;
      if (objectUrl) {
        window.URL.revokeObjectURL(objectUrl);
      }
    };
  }, [workshop.id, workshop.feedback_token]);

  async function handleCopyLink() {
    try {
      await navigator.clipboard.writeText(publicUrl);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      setRotateStatus(`Copy this link manually: ${publicUrl}`);
    }
  }

  async function handleConfirmRotate() {
    setRotating(true);
    setError("");
    setRotateStatus("");
    try {
      const res = await apiClient.post(`/workshops/${workshop.id}/feedback-token/rotate`);
      onWorkshopUpdated(res.data);
      setRotateOpen(false);
      setRotateStatus("Public feedback token rotated. Previous links and QR codes are now invalid.");
    } catch (err) {
      setError(extractApiError(err, "Unable to rotate feedback token."));
    } finally {
      setRotating(false);
    }
  }

  return (
    <div>
      {/* Public Feedback Link & QR Code Panel */}
      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="section-toolbar">
          <div>
            <h2 style={{ margin: 0 }}>Public Feedback Link & QR Code</h2>
            <p className="page-subtitle" style={{ marginTop: "0.2rem" }}>
              Share this link or QR code with participants to collect anonymous ratings.
            </p>
          </div>
          <span className={`badge ${workshop.feedback_enabled ? "" : "badge-muted"}`}>
            {workshop.feedback_enabled ? "Feedback Enabled" : "Feedback Disabled"}
          </span>
        </div>

        <SuccessAlert message={rotateStatus} />
        <ErrorAlert message={qrError} />

        <div className="qr-box">
          <div>
            {qrLoading ? (
              <div className="qr-image" style={{ display: "grid", placeItems: "center" }}>
                <span style={{ fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>Loading QR...</span>
              </div>
            ) : qrUrl ? (
              <img
                src={qrUrl}
                alt={`QR code for ${workshop.title} public feedback`}
                className="qr-image"
              />
            ) : null}
          </div>

          <div style={{ flex: "1 1 280px" }}>
            <div className="form-group">
              <label className="form-label" htmlFor="public-feedback-url">
                Public Feedback URL
              </label>
              <input
                id="public-feedback-url"
                type="text"
                readOnly
                className="form-input"
                value={publicUrl}
                onFocus={(e) => e.target.select()}
              />
            </div>

            <div className="toolbar-actions">
              <button type="button" className="btn btn-primary btn-sm" onClick={handleCopyLink}>
                {copied ? "Copied!" : "Copy Feedback Link"}
              </button>
              {qrUrl ? (
                <a
                  href={qrUrl}
                  download={`workshop_${workshop.id}_feedback_qr.png`}
                  className="btn btn-secondary btn-sm"
                >
                  Download QR PNG
                </a>
              ) : null}
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={() => setRotateOpen(true)}
              >
                Rotate Token
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* 2D Computed Statistics Tables */}
      <div className="section-toolbar">
        <h2 style={{ margin: 0 }}>Workshop Statistics</h2>
        <div className="toolbar-actions">
          <ViewModeToggle
            prefer3D={prefer3D}
            onToggle={toggle3D}
            fallbackReason={fallbackReason}
            webglSupported={webglSupported}
          />
          <button type="button" className="btn btn-secondary btn-sm" onClick={loadStats}>
            Refresh Stats
          </button>
        </div>
      </div>

      <ErrorAlert message={error} onRetry={loadStats} />

      {loading ? (
        <LoadingState message="Computing workshop statistics..." />
      ) : stats ? (
        <>
          {stats.registered_count > 0 ? (
            <Scene3DWrapper enabled={prefer3D} fallback={null}>
              <StatsCharts3D
                stats={stats}
                selectedDepartment={selectedDepartment}
                onSelectDepartment={setSelectedDepartment}
              />
            </Scene3DWrapper>
          ) : null}

          {selectedDepartment ? (
            <div className="card" style={{ marginBottom: "1rem", borderColor: "var(--primary)" }}>
              <div className="section-toolbar" style={{ marginBottom: "0.35rem" }}>
                <h3 style={{ margin: 0 }}>
                  Department Drill-Down: {selectedDepartment.label}
                </h3>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setSelectedDepartment(null)}
                >
                  Clear Selection
                </button>
              </div>
              <p style={{ margin: 0 }}>
                Registered: <strong>{selectedDepartment.registered}</strong> • Attended:{" "}
                <strong>{selectedDepartment.attended}</strong> • Attendance Rate:{" "}
                <strong>{selectedDepartment.attendance_rate.toFixed(2)}%</strong>
              </p>
            </div>
          ) : null}

          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Registered</div>
              <div className="kpi-value">{stats.registered_count}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Attended</div>
              <div className="kpi-value">{stats.attended_count}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Attendance Rate</div>
              <div className="kpi-value">{stats.attendance_rate.toFixed(2)}%</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Feedback Count</div>
              <div className="kpi-value">{stats.feedback_count}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Combined Rating</div>
              <div className="kpi-value">{stats.average_ratings.combined_average.toFixed(2)} / 5</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Recommend Rate</div>
              <div className="kpi-value">{stats.recommendation_rate.toFixed(2)}%</div>
            </div>
          </div>

          <BreakdownTable title="Breakdown by Department" rows={stats.breakdown_by_department} />
          <BreakdownTable title="Breakdown by Year of Study" rows={stats.breakdown_by_year} />
          <BreakdownTable title="Breakdown by Institution" rows={stats.breakdown_by_institution} />
          <BreakdownTable title="Breakdown by Role" rows={stats.breakdown_by_role} />

          <div className="card" style={{ marginBottom: "1rem" }}>
            <h3 style={{ margin: "0 0 0.75rem" }}>Feedback Rating Averages</h3>
            {stats.feedback_count === 0 ? (
              <EmptyState
                title="No feedback ratings yet"
                description="Rating averages and distributions will appear once feedback is submitted."
              />
            ) : (
              <>
                <div className="table-wrap" style={{ marginBottom: "1rem" }}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Category</th>
                        <th>Average Score</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr>
                        <td>Overall</td>
                        <td>{stats.average_ratings.overall.toFixed(2)} / 5.00</td>
                      </tr>
                      <tr>
                        <td>Content Quality</td>
                        <td>{stats.average_ratings.content.toFixed(2)} / 5.00</td>
                      </tr>
                      <tr>
                        <td>Speaker Effectiveness</td>
                        <td>{stats.average_ratings.speaker.toFixed(2)} / 5.00</td>
                      </tr>
                      <tr>
                        <td>Event Organization</td>
                        <td>{stats.average_ratings.organization.toFixed(2)} / 5.00</td>
                      </tr>
                      <tr>
                        <td>
                          <strong>Combined Average</strong>
                        </td>
                        <td>
                          <strong>{stats.average_ratings.combined_average.toFixed(2)} / 5.00</strong>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>

                <h4 style={{ margin: "0 0 0.5rem", fontSize: "1.12rem" }}>
                  Rating Distribution (1–5)
                </h4>
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Category</th>
                        <th>1 ★</th>
                        <th>2 ★</th>
                        <th>3 ★</th>
                        <th>4 ★</th>
                        <th>5 ★</th>
                      </tr>
                    </thead>
                    <tbody>
                      {["overall", "content", "speaker", "organization"].map((cat) => (
                        <tr key={cat}>
                          <td style={{ textTransform: "capitalize" }}>
                            <strong>{cat}</strong>
                          </td>
                          {["1", "2", "3", "4", "5"].map((score) => (
                            <td key={score}>{stats.rating_distribution[cat]?.[score] ?? 0}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        </>
      ) : null}

      {rotateOpen ? (
        <Modal title="Rotate Public Feedback Token" onClose={() => setRotateOpen(false)}>
          <p style={{ marginTop: 0 }}>
            Rotating the feedback token generates a new link and QR code and{" "}
            <strong>immediately invalidates</strong> the current link. Participants using the old
            QR code will see a &ldquo;Link not available&rdquo; message. Continue?
          </p>
          <div className="form-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setRotateOpen(false)}
              disabled={rotating}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={handleConfirmRotate}
              disabled={rotating}
            >
              {rotating ? "Rotating..." : "Confirm Rotate Token"}
            </button>
          </div>
        </Modal>
      ) : null}
    </div>
  );
}
