import { formatDateRange } from "./dates";

const PALETTE = [
  "#2563eb",
  "#0f766e",
  "#7c3aed",
  "#db2777",
  "#0284c7",
  "#d97706",
  "#059669",
  "#4f46e5",
];

const DECORATIVE_CARDS = [
  { title: "Executive Summary", subtitle: "Post-Event Report Cover", badge: "Cover", color: "#1e3a8a" },
  { title: "Participation Analytics", subtitle: "Department Attendance Breakdown", badge: "Chart", color: "#0f766e" },
  { title: "Schedule Matrix", subtitle: "Keynotes, Talks & Hands-on Labs", badge: "Schedule", color: "#2563eb" },
  { title: "Speaker Profiles", subtitle: "Resource Person Bios & Expertise", badge: "Speaker", color: "#7c3aed" },
  { title: "Feedback Themes", subtitle: "Participant Ratings & Insights", badge: "Survey", color: "#0284c7" },
  { title: "Key Outcomes", subtitle: "Learning & Technical Impact", badge: "Outcome", color: "#059669" },
  { title: "Recommendations", subtitle: "Actionable Next Steps", badge: "Report", color: "#d97706" },
  { title: "DOCX & PDF Export", subtitle: "Publication-Ready Institutional Format", badge: "Export", color: "#4f46e5" },
  { title: "QR Feedback Link", subtitle: "Instant Mobile Survey Collection", badge: "QR", color: "#0d9488" },
  { title: "Bulk Roster Import", subtitle: "Validated CSV & Excel Ingestion", badge: "Import", color: "#1d4ed8" },
  { title: "Versioned Drafts", subtitle: "Review, Edit & Regenerate Sections", badge: "Draft", color: "#6d28d9" },
  { title: "Approval Sign-Off", subtitle: "Formal Departmental Signatory Block", badge: "Sign-off", color: "#be185d" },
];

export function buildGalleryCards(workshops = []) {
  const galleryImages =
    typeof __GALLERY_IMAGES__ !== "undefined" && Array.isArray(__GALLERY_IMAGES__)
      ? __GALLERY_IMAGES__
      : [];

  const workshopCards = workshops.map((w, idx) => ({
    id: `workshop-${w.id}`,
    workshopId: w.id,
    kind: "workshop",
    title: w.title,
    dateText: formatDateRange(w.start_date, w.end_date),
    venueText: w.venue || w.organizer_department || w.institution_name || "EventScribe Workshop",
    modeText: w.mode || "in-person",
    categoryText: w.category || "",
    badge: w.category || w.mode || "Workshop",
    accentColor: PALETTE[idx % PALETTE.length],
    imageUrl: galleryImages.length > 0 ? galleryImages[idx % galleryImages.length] : null,
  }));

  const targetCount = Math.max(12, workshopCards.length);
  const cards = [...workshopCards];

  let padIdx = 0;
  while (cards.length < targetCount) {
    const deco = DECORATIVE_CARDS[padIdx % DECORATIVE_CARDS.length];
    const imageOffset = workshopCards.length + padIdx;
    cards.push({
      id: `deco-${padIdx}`,
      workshopId: null,
      kind: "decorative",
      title: deco.title,
      dateText: deco.subtitle,
      venueText: "EventScribe Report Page",
      modeText: "Report Page",
      categoryText: deco.badge,
      badge: deco.badge,
      accentColor: deco.color,
      imageUrl:
        galleryImages.length > 0 ? galleryImages[imageOffset % galleryImages.length] : null,
    });
    padIdx += 1;
  }

  return cards;
}
