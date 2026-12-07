import { useState } from "react";
import apiClient from "../api/client";
import { formatDateTimeDisplay } from "../utils/dates";
import { SuccessAlert } from "./StateViews";
import WorkshopForm from "./WorkshopForm";

export default function WorkshopDetailsTab({ workshop, onWorkshopUpdated }) {
  const [editing, setEditing] = useState(false);
  const [savedMsg, setSavedMsg] = useState("");

  async function handleSave(payload) {
    const res = await apiClient.put(`/workshops/${workshop.id}`, payload);
    onWorkshopUpdated(res.data);
    setEditing(false);
    setSavedMsg("Workshop details updated.");
  }

  return (
    <div className="card">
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
        <h2 style={{ margin: 0 }}>Workshop Details</h2>
        {!editing ? (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => {
              setSavedMsg("");
              setEditing(true);
            }}
          >
            Edit Details
          </button>
        ) : null}
      </div>

      <SuccessAlert message={savedMsg} />

      {editing ? (
        <WorkshopForm
          initialData={workshop}
          submitLabel="Save Workshop Details"
          onSubmit={handleSave}
          onCancel={() => setEditing(false)}
        />
      ) : (
        <dl className="detail-list">
          <div>
            <dt>Title</dt>
            <dd>{workshop.title}</dd>
          </div>
          {workshop.subtitle ? (
            <div>
              <dt>Subtitle</dt>
              <dd>{workshop.subtitle}</dd>
            </div>
          ) : null}
          <div>
            <dt>Mode</dt>
            <dd style={{ textTransform: "capitalize" }}>{workshop.mode}</dd>
          </div>
          {workshop.category ? (
            <div>
              <dt>Category</dt>
              <dd>{workshop.category}</dd>
            </div>
          ) : null}
          <div>
            <dt>Start</dt>
            <dd>{formatDateTimeDisplay(workshop.start_date)}</dd>
          </div>
          <div>
            <dt>End</dt>
            <dd>{formatDateTimeDisplay(workshop.end_date)}</dd>
          </div>
          {workshop.organizer_department ? (
            <div>
              <dt>Department</dt>
              <dd>{workshop.organizer_department}</dd>
            </div>
          ) : null}
          {workshop.institution_name ? (
            <div>
              <dt>Institution</dt>
              <dd>{workshop.institution_name}</dd>
            </div>
          ) : null}
          {workshop.venue ? (
            <div>
              <dt>Venue</dt>
              <dd>{workshop.venue}</dd>
            </div>
          ) : null}
          {workshop.target_audience ? (
            <div>
              <dt>Target Audience</dt>
              <dd>{workshop.target_audience}</dd>
            </div>
          ) : null}
          <div>
            <dt>Public Feedback</dt>
            <dd>{workshop.feedback_enabled ? "Enabled" : "Disabled"}</dd>
          </div>
          {workshop.description ? (
            <div style={{ gridColumn: "1 / -1" }}>
              <dt>Description</dt>
              <dd style={{ whiteSpace: "pre-line" }}>{workshop.description}</dd>
            </div>
          ) : null}
          {workshop.objectives ? (
            <div style={{ gridColumn: "1 / -1" }}>
              <dt>Objectives</dt>
              <dd style={{ whiteSpace: "pre-line" }}>{workshop.objectives}</dd>
            </div>
          ) : null}
        </dl>
      )}
    </div>
  );
}
