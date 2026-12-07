import { useEffect, useState } from "react";
import apiClient, { extractApiError, extractBlobApiError } from "../api/client";
import { EmptyState, ErrorAlert, LoadingState, SuccessAlert } from "./StateViews";

const ENTITY_OPTIONS = [
  { value: "participants", label: "Participants" },
  { value: "feedback", label: "Feedback" },
  { value: "speakers", label: "Speakers" },
  { value: "sessions", label: "Sessions" },
];

const MAX_IMPORT_BYTES = 2 * 1024 * 1024;

export default function WorkshopImportTab({
  workshopId,
  initialEntity = "participants",
  onImported,
}) {
  const [entityType, setEntityType] = useState(initialEntity);
  const [file, setFile] = useState(null);
  const [importValidOnly, setImportValidOnly] = useState(false);
  const [previewing, setPreviewing] = useState(false);
  const [importing, setImporting] = useState(false);
  const [downloadingTemplate, setDownloadingTemplate] = useState(null);
  const [previewData, setPreviewData] = useState(null);
  const [importResult, setImportResult] = useState(null);
  const [error, setError] = useState("");
  const [statusMessage, setStatusMessage] = useState("");

  useEffect(() => {
    setEntityType(initialEntity);
    setPreviewData(null);
    setImportResult(null);
    setError("");
    setStatusMessage("");
  }, [initialEntity]);

  function handleEntityChange(nextEntity) {
    setEntityType(nextEntity);
    setFile(null);
    setPreviewData(null);
    setImportResult(null);
    setError("");
    setStatusMessage("");
  }

  function handleFileChange(e) {
    const selected = e.target.files?.[0] || null;
    setPreviewData(null);
    setImportResult(null);
    setError("");
    setStatusMessage("");

    if (selected && selected.size > MAX_IMPORT_BYTES) {
      setError("Selected file exceeds the 2 MB import limit.");
      setFile(null);
      e.target.value = "";
      return;
    }
    setFile(selected);
  }

  async function handleDownloadTemplate(fmt) {
    setDownloadingTemplate(fmt);
    setError("");
    try {
      const res = await apiClient.get(`/templates/${entityType}`, {
        params: { format: fmt },
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${entityType}_template.${fmt}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(await extractBlobApiError(err, `Unable to download ${fmt.toUpperCase()} template.`));
    } finally {
      setDownloadingTemplate(null);
    }
  }

  async function handlePreview() {
    if (!file) {
      setError("Please select a .csv or .xlsx file first.");
      return;
    }
    setPreviewing(true);
    setError("");
    setStatusMessage("");
    setImportResult(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await apiClient.post(
        `/workshops/${workshopId}/${entityType}/preview-import`,
        formData
      );
      setPreviewData(res.data);
    } catch (err) {
      setPreviewData(null);
      setError(extractApiError(err, "Unable to preview import file."));
    } finally {
      setPreviewing(false);
    }
  }

  async function handleCommitImport() {
    if (!file) {
      setError("Please select a .csv or .xlsx file first.");
      return;
    }
    setImporting(true);
    setError("");
    setStatusMessage("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await apiClient.post(
        `/workshops/${workshopId}/${entityType}/import`,
        formData,
        { params: { import_valid_only: importValidOnly } }
      );
      setImportResult(res.data);
      setStatusMessage(
        `Import finished: ${res.data.imported_count} imported, ${res.data.skipped_count} skipped.`
      );
      if (typeof onImported === "function") {
        onImported(entityType);
      }
    } catch (err) {
      setError(extractApiError(err, "Import failed. Review row errors or enable 'Import valid rows only'."));
    } finally {
      setImporting(false);
    }
  }

  const previewColumns =
    previewData?.valid_rows?.length > 0 ? Object.keys(previewData.valid_rows[0]) : [];

  return (
    <div>
      <div className="card" style={{ marginBottom: "1rem" }}>
        <div className="section-toolbar">
          <div>
            <h2 style={{ margin: 0 }}>Bulk CSV / Excel Import</h2>
            <p className="page-subtitle" style={{ marginTop: "0.2rem" }}>
              Download a template, preview row-level validation without saving, and import clean rows.
            </p>
          </div>
          <div className="toolbar-actions">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => handleDownloadTemplate("csv")}
              disabled={Boolean(downloadingTemplate)}
            >
              {downloadingTemplate === "csv" ? "Downloading..." : "Download CSV Template"}
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => handleDownloadTemplate("xlsx")}
              disabled={Boolean(downloadingTemplate)}
            >
              {downloadingTemplate === "xlsx" ? "Downloading..." : "Download XLSX Template"}
            </button>
          </div>
        </div>

        <div className="form-grid">
          <div className="form-group">
            <label className="form-label" htmlFor="imp-entity">
              Data Type
            </label>
            <select
              id="imp-entity"
              className="form-select"
              value={entityType}
              onChange={(e) => handleEntityChange(e.target.value)}
            >
              {ENTITY_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="imp-file">
              Upload File (.csv or .xlsx, max 2 MB, max 5000 rows)
            </label>
            <input
              id="imp-file"
              key={entityType}
              type="file"
              accept=".csv,.xlsx"
              className="form-input"
              onChange={handleFileChange}
            />
          </div>
        </div>

        <div className="form-group">
          <label className="checkbox-row" htmlFor="imp-valid-only">
            <input
              id="imp-valid-only"
              type="checkbox"
              checked={importValidOnly}
              onChange={(e) => setImportValidOnly(e.target.checked)}
            />
            <span>Import valid rows only (skip rows with errors)</span>
          </label>
        </div>

        <div className="toolbar-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handlePreview}
            disabled={!file || previewing || importing}
          >
            {previewing ? "Validating..." : "Preview Import"}
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={handleCommitImport}
            disabled={!file || previewing || importing}
          >
            {importing ? "Importing..." : `Import ${entityType}`}
          </button>
        </div>
      </div>

      {previewing ? <LoadingState message="Validating uploaded file..." /> : null}
      {importing ? <LoadingState message="Importing rows into database..." /> : null}

      <SuccessAlert message={statusMessage} />
      <ErrorAlert message={error} />

      {importResult ? (
        <div className="card" style={{ marginBottom: "1rem" }}>
          <h3 style={{ margin: "0 0 0.75rem" }}>Import Summary</h3>
          <div className="kpi-grid" style={{ marginBottom: importResult.errors.length ? "1rem" : 0 }}>
            <div className="kpi-card">
              <div className="kpi-label">Total Rows</div>
              <div className="kpi-value">{importResult.total_rows}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Imported</div>
              <div className="kpi-value" style={{ color: "var(--success)" }}>
                {importResult.imported_count}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Skipped</div>
              <div className="kpi-value" style={{ color: "var(--danger)" }}>
                {importResult.skipped_count}
              </div>
            </div>
          </div>

          {importResult.errors.length > 0 ? (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Row</th>
                    <th>Field</th>
                    <th>Error</th>
                  </tr>
                </thead>
                <tbody>
                  {importResult.errors.map((err, idx) => (
                    <tr key={`${err.row}-${err.field}-${idx}`}>
                      <td>{err.row}</td>
                      <td>{err.field || "—"}</td>
                      <td>{err.message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </div>
      ) : null}

      {previewData ? (
        <div className="card">
          <h3 style={{ margin: "0 0 0.75rem" }}>
            Validation Preview ({previewData.filename})
          </h3>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Total Rows</div>
              <div className="kpi-value">{previewData.total_rows}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Valid Rows</div>
              <div className="kpi-value" style={{ color: "var(--success)" }}>
                {previewData.valid_count}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Row Errors</div>
              <div
                className="kpi-value"
                style={{ color: previewData.error_count > 0 ? "var(--danger)" : "var(--primary)" }}
              >
                {previewData.error_count}
              </div>
            </div>
          </div>

          {previewData.errors.length > 0 ? (
            <div style={{ marginBottom: "1.25rem" }}>
              <h4 style={{ margin: "0 0 0.5rem", color: "var(--danger)" }}>Row-Level Errors</h4>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Row</th>
                      <th>Field</th>
                      <th>Message</th>
                    </tr>
                  </thead>
                  <tbody>
                    {previewData.errors.map((err, idx) => (
                      <tr key={`${err.row}-${err.field}-${idx}`}>
                        <td>{err.row}</td>
                        <td>{err.field || "—"}</td>
                        <td>{err.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}

          <h4 style={{ margin: "0 0 0.5rem" }}>Valid Rows Preview</h4>
          {previewData.valid_rows.length === 0 ? (
            <EmptyState
              title="No valid rows found"
              description="Fix the errors above or check your template headers and try previewing again."
            />
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    {previewColumns.map((col) => (
                      <th key={col}>{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {previewData.valid_rows.slice(0, 50).map((row, idx) => (
                    <tr key={idx}>
                      {previewColumns.map((col) => (
                        <td key={col}>
                          {typeof row[col] === "boolean"
                            ? row[col]
                              ? "Yes"
                              : "No"
                            : row[col] ?? "—"}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
}
