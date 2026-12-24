import { getHouseholdTotal, type Plan } from '../types/api';

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export interface ExportOptions {
  includePrivateDetails: boolean;
}

/**
 * Generates a self-contained, A4-printable HTML document for a family emergency plan.
 * Uses clean modern sans-serif typography (Manrope + Inter + Noto Sans Devanagari/Telugu)
 * and excludes private contact phone numbers and meeting point addresses unless opted in.
 */
export function buildSelfContainedPlanHtml(plan: Plan, options: ExportOptions): string {
  const title = escapeHtml(plan.title || plan.input.title || `${plan.input.hazard} Family Plan`);
  const totalMembers = getHouseholdTotal(plan.input.household);
  const supplies = plan.checklist.filter((c) => c.category === 'supply');
  const tasks = plan.checklist.filter((c) => c.category === 'task');

  const privateBlock = options.includePrivateDetails
    ? `
    <section>
      <h2>Private contact &amp; meeting arrangements</h2>
      <p><strong>Meeting point:</strong> ${escapeHtml(plan.input.meetingPoint || 'Not recorded')}</p>
      <p><strong>Backup meeting point:</strong> ${escapeHtml(plan.input.backupMeetingPoint || 'Not recorded')}</p>
      <p><strong>Check-in schedule:</strong> ${escapeHtml(plan.input.checkIn || 'Not recorded')} (${escapeHtml(plan.input.channel || '—')})</p>
      <table>
        <thead><tr><th>Name</th><th>Role</th><th>Phone</th><th>Type</th></tr></thead>
        <tbody>
          ${
            plan.input.contacts.length === 0
              ? '<tr><td colspan="4">No contacts recorded</td></tr>'
              : plan.input.contacts
                  .map(
                    (c) =>
                      `<tr><td>${escapeHtml(c.name)}</td><td>${escapeHtml(c.role || c.relationship || '')}</td><td>${escapeHtml(c.phone)}</td><td>${c.isPrimary ? 'Primary' : 'Backup'}</td></tr>`
                  )
                  .join('')
          }
        </tbody>
      </table>
    </section>`
    : `
    <section>
      <h2>Private details omitted</h2>
      <p>Contact phone numbers and meeting point locations were excluded from this export for privacy. Re-export with explicit consent if you need a printed household copy.</p>
    </section>`;

  return `<!doctype html>
<html lang="${escapeHtml(plan.input.lang)}">
<head>
  <meta charset="UTF-8" />
  <title>${title} — Saathi</title>
  <style>
    @page { size: A4; margin: 16mm; }
    body { font-family: "Inter", "Noto Sans Devanagari", "Noto Sans Telugu", system-ui, -apple-system, sans-serif; color: #0C302A; background: #fff; line-height: 1.6; font-size: 14px; margin: 0; padding: 24px; max-width: 820px; margin-inline: auto; }
    h1 { font-family: "Manrope", "Noto Sans Devanagari", "Noto Sans Telugu", system-ui, sans-serif; font-weight: 800; font-size: 28px; letter-spacing: -0.03em; color: #0C302A; margin: 0 0 8px; }
    h2 { font-family: "Manrope", "Noto Sans Devanagari", "Noto Sans Telugu", system-ui, sans-serif; font-weight: 700; font-size: 18px; letter-spacing: -0.015em; color: #0E4F4A; border-bottom: 1px solid #C9D0C8; padding-bottom: 5px; margin-top: 24px; }
    .meta { color: #526762; font-size: 13px; margin-bottom: 18px; }
    table { width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 13px; }
    th, td { border-bottom: 1px solid #C9D0C8; text-align: left; padding: 8px 6px; }
    th { font-weight: 600; font-size: 12px; color: #526762; }
    ul { padding-left: 20px; }
    li { margin-bottom: 4px; font-size: 14px; }
    .notice { background: #F1EEE8; border-left: 3px solid #0E4F4A; padding: 10px 14px; font-size: 13px; margin-top: 24px; }
  </style>
</head>
<body>
  <header>
    <p class="meta">Saathi — Family preparedness guide · Plan v${plan.version}</p>
    <h1>${title}</h1>
    <p class="meta">Hazard: ${escapeHtml(plan.input.hazard)} &nbsp;|&nbsp; Location: ${escapeHtml(plan.input.locationId)} &nbsp;|&nbsp; Language: ${escapeHtml(plan.input.lang)} &nbsp;|&nbsp; Household: ${totalMembers}</p>
  </header>
  ${privateBlock}
  <section>
    <h2>Emergency supply checklist</h2>
    <ul>
      ${supplies.map((i) => `<li>[${i.done ? 'x' : ' '}] ${escapeHtml(i.label)}${i.note ? ` — ${escapeHtml(i.note)}` : ''}</li>`).join('')}
    </ul>
  </section>
  ${
    tasks.length > 0
      ? `<section><h2>Preparation tasks</h2><ul>${tasks.map((i) => `<li>[${i.done ? 'x' : ' '}] ${escapeHtml(i.label)}</li>`).join('')}</ul></section>`
      : ''
  }
  <section>
    <h2>Reviewed guidance summary</h2>
    <p>${escapeHtml(plan.guide.summary)}</p>
    ${plan.guide.sections.map((s) => `<h3>${escapeHtml(s.title)}</h3><p>${escapeHtml(s.body)}</p>`).join('')}
  </section>
  <p class="notice">In an immediate emergency, dial 112 (India National Emergency) or 1077 (District Control Room) and follow official local authorities. This plan does not guarantee safety.</p>
</body>
</html>`;
}

export function triggerHtmlDownload(filename: string, html: string): void {
  const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
