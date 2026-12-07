import { useCallback, useEffect, useState } from "react";
import apiClient, { extractApiError } from "../api/client";
import { formatDateTimeDisplay } from "../utils/dates";
import {
  EmptyState,
  ErrorAlert,
  LoadingState,
  Modal,
  SuccessAlert,
} from "./StateViews";

const MAX_DOC_BYTES = 5 * 1024 * 1024;

function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function WorkshopDocumentsTab({ workshopId }) {
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [fileInputKey, setFileInputKey] = useState(0);
  const [error, setError] = useState("");
  const [statusMessage, setStatusMessage] = useState("");

  const [expandedId, setExpandedId] = useState(null);
  const [renamingDoc, setRenamingDoc] = useState(null);
  const [newName, setNewName] = useState("");
  const [renaming, setRenaming] = useState(false);
  const [renameError, setRenameError] = useState("");

  const [deletingDoc, setDeletingDoc] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiClient.get(`/workshops/${workshopId}/documents`);
      setDocs(res.data);
    } catch (err) {
      setError(extractApiError(err, "Unable to load uploaded documents."));
    } finally {
      setLoading(false);
    }
  }, [workshopId]);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  function handleFileSelect(e) {
    const file = e.target.files?.[0] || null;
    setError("");
    setStatusMessage("");
    if (file && file.size > MAX_DOC_BYTES) {
      setError("File exceeds maximum allowed size of 5 MB.");
      setSelectedFile(null);
      e.target.value = "";
      return;
    }
    setSelectedFile(file);
  }

  async function handleUpload(e) {
    e.preventDefault();
    if (!selectedFile) {
      setError("Select a .pdf, .docx, or .txt file to upload.");
      return;
    }
    setUploading(true);
    setError("");
    setStatusMessage("");
    try {
      const formData = new FormData();
      formData.append("file", selectedFile);
      const res = await apiClient.post(`/workshops/${workshopId}/documents`, formData);
      setDocs((prev) => [res.data, ...prev]);
      setSelectedFile(null);
      setFileInputKey((k) => k + 1);
      setStatusMessage(
        `Uploaded "${res.data.original_filename}" (${res.data.char_count} extracted characters).`
      );
    } catch (err) {
      setError(extractApiError(err, "Unable to upload document."));
    } finally {
      setUploading(false);
    }
  }

  async function handleRenameSubmit(e) {
    e.preventDefault();
    if (!renamingDoc) return;
    setRenaming(true);
    setRenameError("");
    try {
      const res = await apiClient.put(
        `/workshops/${workshopId}/documents/${renamingDoc.id}`,
        { original_filename: newName.trim() }
      );
      setDocs((prev) => prev.map((d) => (d.id === res.data.id ? res.data : d)));
      setStatusMessage(`Renamed document to "${res.data.original_filename}".`);
      setRenamingDoc(null);
    } catch (err) {
      setRenameError(extractApiError(err, "Unable to rename document."));
    } finally {
      setRenaming(false);
    }
  }

  async function handleDeleteConfirm() {
    if (!deletingDoc) return;
    setDeleting(true);
    setDeleteError("");
    try {
      await apiClient.delete(`/workshops/${workshopId}/documents/${deletingDoc.id}`);
      setDocs((prev) => prev.filter((d) => d.id !== deletingDoc.id));
      setStatusMessage(`Deleted "${deletingDoc.original_filename}".`);
      setDeletingDoc(null);
    } catch (err) {
      setDeleteError(extractApiError(err, "Unable to delete document."));
    } finally {
      setDeleting(false);
    }
  }

  if (loading) {
    return <LoadingState message="Loading workshop documents..." />;
  }

  return (
    <div>
      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <h2 style={{ margin: "0 0 0.25rem" }}>
          Upload Reference Document
        </h2>
        <p className="page-subtitle" style={{ marginBottom: "1rem" }}>
          Upload brochures, agendas, or concept notes (.pdf, .docx, .txt up to 5 MB). Extracted text
          is passed as context when generating AI reports.
        </p>

        <form onSubmit={handleUpload}>
          <div className="form-group">
            <label className="form-label" htmlFor="doc-upload-input">
              Document File (.pdf, .docx, .txt)
            </label>
            <input
              id="doc-upload-input"
              key={fileInputKey}
              type="file"
              accept=".pdf,.docx,.txt"
              className="form-input"
              onChange={handleFileSelect}
            />
          </div>
          <button
            type="submit"
            className="btn btn-primary"
            disabled={!selectedFile || uploading}
          >
            {uploading ? "Uploading & Extracting Text..." : "Upload Document"}
          </button>
        </form>
      </div>

      <SuccessAlert message={statusMessage} />
      <ErrorAlert message={error} onRetry={loadDocuments} />

      <h3 style={{ margin: "0 0 0.75rem" }}>
        Uploaded Documents ({docs.length})
      </h3>

      {docs.length === 0 && !error ? (
        <EmptyState
          title="No documents uploaded yet"
          description="Upload a PDF, DOCX, or TXT reference file to enrich AI-drafted report sections."
        />
      ) : (
        <div className="item-list">
          {docs.map((doc) => {
            const isExpanded = expandedId === doc.id;
            return (
              <article key={doc.id} className="card">
                <div className="item-row">
                  <div style={{ flex: "1 1 280px" }}>
                    <h4 className="card-title">{doc.original_filename}</h4>
                    <p
                      style={{
                        margin: "0.25rem 0 0",
                        fontSize: "var(--text-sm)",
                        color: "var(--text-muted)",
                      }}
                    >
                      {formatBytes(doc.file_size_bytes)} • {doc.char_count.toLocaleString()}{" "}
                      characters • Uploaded {formatDateTimeDisplay(doc.uploaded_at)}
                    </p>
                  </div>

                  <div className="toolbar-actions">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => setExpandedId(isExpanded ? null : doc.id)}
                    >
                      {isExpanded ? "Hide Text" : "View Extracted Text"}
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => {
                        setRenameError("");
                        setNewName(doc.original_filename);
                        setRenamingDoc(doc);
                      }}
                    >
                      Rename
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={() => {
                        setDeleteError("");
                        setDeletingDoc(doc);
                      }}
                    >
                      Delete
                    </button>
                  </div>
                </div>

                {isExpanded ? (
                  <pre
                    style={{
                      margin: "0.85rem 0 0",
                      padding: "0.75rem",
                      background: "var(--surface-muted)",
                      borderRadius: "8px",
                      fontSize: "var(--text-sm)",
                      whiteSpace: "pre-wrap",
                      maxHeight: "260px",
                      overflowY: "auto",
                    }}
                  >
                    {doc.extracted_text}
                  </pre>
                ) : null}
              </article>
            );
          })}
        </div>
      )}

      {renamingDoc ? (
        <Modal title="Rename Document" onClose={() => setRenamingDoc(null)}>
          <ErrorAlert message={renameError} />
          <form onSubmit={handleRenameSubmit}>
            <div className="form-group">
              <label className="form-label" htmlFor="doc-rename-input">
                Filename
              </label>
              <input
                id="doc-rename-input"
                type="text"
                className="form-input"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                required
              />
            </div>
            <div className="form-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setRenamingDoc(null)}
                disabled={renaming}
              >
                Cancel
              </button>
              <button type="submit" className="btn btn-primary" disabled={renaming}>
                {renaming ? "Saving..." : "Save Filename"}
              </button>
            </div>
          </form>
        </Modal>
      ) : null}

      {deletingDoc ? (
        <Modal title="Delete Document" onClose={() => setDeletingDoc(null)}>
          <ErrorAlert message={deleteError} />
          <p style={{ marginTop: 0 }}>
            Delete <strong>{deletingDoc.original_filename}</strong>?
          </p>
          <div className="form-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setDeletingDoc(null)}
              disabled={deleting}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={handleDeleteConfirm}
              disabled={deleting}
            >
              {deleting ? "Deleting..." : "Delete Document"}
            </button>
          </div>
        </Modal>
      ) : null}
    </div>
  );
}
