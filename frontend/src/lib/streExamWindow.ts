/** Today's date and a window starting now, in IST, for a quick test run. */
export function testWindowNow(now = new Date(), hours = 3) {
  const ist = (d: Date) => new Date(d.getTime() + 5.5 * 3600_000).toISOString();
  const start = new Date(now.getTime() - 5 * 60_000);
  let end = new Date(now.getTime() + hours * 3600_000);
  if (ist(end).slice(0, 10) !== ist(now).slice(0, 10)) end = new Date(Date.parse(`${ist(now).slice(0, 10)}T23:59:00+05:30`));
  return { exam_date: ist(now).slice(0, 10), online_window_start: ist(start).slice(11, 16), online_window_end: ist(end).slice(11, 16) };
}
