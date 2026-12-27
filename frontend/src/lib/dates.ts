const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function parseIso(iso: string): { year: string; monthIdx: number; day: string } {
  const [year = "", month = "01", day = "01"] = iso.split("-");
  const idx = Math.max(0, Math.min(11, Number(month) - 1));
  return { year, monthIdx: idx, day };
}

export function formatShortDay(iso: string, includeShortYear = false): string {
  const { year, monthIdx, day } = parseIso(iso);
  return includeShortYear ? `${MONTHS[monthIdx]} ${day} '${year.slice(2)}` : `${MONTHS[monthIdx]} ${day}`;
}

export function formatFullDate(iso: string): string {
  const { year, monthIdx, day } = parseIso(iso);
  return `${MONTHS[monthIdx]} ${day}, ${year}`;
}

export function formatDayRange(startIso: string, endIso: string): string {
  const s = parseIso(startIso);
  const e = parseIso(endIso);
  if (s.year === e.year) {
    return `${MONTHS[s.monthIdx]} ${s.day} – ${MONTHS[e.monthIdx]} ${e.day}, ${e.year}`;
  }
  return `${MONTHS[s.monthIdx]} ${s.day}, ${s.year} – ${MONTHS[e.monthIdx]} ${e.day}, ${e.year}`;
}

export function formatMonthRange(startIso: string, endIso: string): string {
  const s = parseIso(startIso);
  const e = parseIso(endIso);
  if (s.year === e.year) {
    return `${MONTHS[s.monthIdx]} – ${MONTHS[e.monthIdx]} ${e.year}`;
  }
  return `${MONTHS[s.monthIdx]} ${s.year} – ${MONTHS[e.monthIdx]} ${e.year}`;
}
