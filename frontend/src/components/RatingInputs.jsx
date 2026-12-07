const RATING_FIELDS = [
  { key: "overall_rating", label: "Overall Rating" },
  { key: "content_rating", label: "Content Quality" },
  { key: "speaker_rating", label: "Speaker Effectiveness" },
  { key: "organization_rating", label: "Event Organization" },
];

export default function RatingInputs({ values, onChange, idPrefix = "rating" }) {
  return (
    <div className="form-grid">
      {RATING_FIELDS.map(({ key, label }) => (
        <div className="form-group" key={key}>
          <label className="form-label" htmlFor={`${idPrefix}-${key}`}>
            {label} (1–5) *
          </label>
          <select
            id={`${idPrefix}-${key}`}
            className="form-select"
            value={values[key]}
            onChange={(e) => onChange(key, Number(e.target.value))}
            required
          >
            <option value={5}>5 — Excellent</option>
            <option value={4}>4 — Good</option>
            <option value={3}>3 — Average</option>
            <option value={2}>2 — Fair</option>
            <option value={1}>1 — Poor</option>
          </select>
        </div>
      ))}
    </div>
  );
}
