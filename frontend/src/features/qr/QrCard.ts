import type { Lang } from '../../types/api';

export const QR_MAX_UTF8_BYTES = 280;

export interface QrCardFields {
  alias: string;
  lang: Lang;
  assistancePhrase: string;
  includeContact: boolean;
  contactName: string;
  contactPhone: string;
}

/**
 * Builds strictly allowlisted plain-text payload for the emergency QR card.
 * NEVER includes tokens, diagnoses, full plans, precise addresses, or private URLs.
 */
export function buildQrPlainText(fields: QrCardFields): string {
  const lines: string[] = [];
  const alias = fields.alias.trim();
  if (alias) lines.push(`Alias: ${alias}`);
  if (alias || fields.assistancePhrase.trim() || (fields.includeContact && fields.contactPhone.trim())) {
    lines.push(`Preferred language: ${fields.lang}`);
  }
  const phrase = fields.assistancePhrase.trim();
  if (phrase) lines.push(`Note: ${phrase}`);
  if (fields.includeContact) {
    const cName = fields.contactName.trim();
    const cPhone = fields.contactPhone.trim();
    if (cName || cPhone) {
      lines.push(`Contact: ${[cName, cPhone].filter(Boolean).join(' ')}`);
    }
  }
  return lines.join('\n');
}

export function utf8ByteLength(text: string): number {
  return new TextEncoder().encode(text).length;
}
