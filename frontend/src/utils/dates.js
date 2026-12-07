function isUtcMidnight(date) {
  return (
    date.getUTCHours() === 0 &&
    date.getUTCMinutes() === 0 &&
    date.getUTCSeconds() === 0
  );
}

export function toDateTimeLocalInput(isoValue) {
  if (!isoValue) return "";
  const date = new Date(isoValue);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}

export function fromDateTimeLocalInput(localValue) {
  if (!localValue) return null;
  const date = new Date(localValue);
  if (Number.isNaN(date.getTime())) return null;
  return date.toISOString();
}

export function formatDateTimeDisplay(isoValue) {
  if (!isoValue) return "—";
  const date = new Date(isoValue);
  if (Number.isNaN(date.getTime())) return String(isoValue);

  if (isUtcMidnight(date)) {
    return date.toLocaleDateString(undefined, {
      timeZone: "UTC",
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  }

  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatDateRange(startIso, endIso) {
  if (!startIso && !endIso) return "—";
  if (!endIso) return formatDateTimeDisplay(startIso);

  const startFormatted = formatDateTimeDisplay(startIso);
  const endFormatted = formatDateTimeDisplay(endIso);

  const startDate = new Date(startIso);
  const endDate = new Date(endIso);
  if (
    !Number.isNaN(startDate.getTime()) &&
    !Number.isNaN(endDate.getTime()) &&
    isUtcMidnight(startDate) &&
    isUtcMidnight(endDate) &&
    startFormatted === endFormatted
  ) {
    return startFormatted;
  }

  return `${startFormatted} – ${endFormatted}`;
}
