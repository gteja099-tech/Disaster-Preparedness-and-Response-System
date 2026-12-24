import { describe, expect, it } from 'vitest';
import QRCode from 'qrcode';
import jsQR from 'jsqr';
import { PNG } from 'pngjs';
import { buildQrPlainText, QR_MAX_UTF8_BYTES, utf8ByteLength } from './QrCard';

describe('QrCard local generation & independent decode verification', () => {
  it('encodes only allowlisted fields and omits forbidden sensitive data', async () => {
    const payload = buildQrPlainText({
      alias: 'Asha',
      lang: 'te',
      assistancePhrase: 'Need Telugu help',
      includeContact: true,
      contactName: 'Rao',
      contactPhone: '9800000002',
    });

    const pngBuffer = await QRCode.toBuffer(payload, {
      type: 'png',
      errorCorrectionLevel: 'M',
      width: 280,
      margin: 2,
    });
    const decodedPng = PNG.sync.read(pngBuffer);
    const decoded = jsQR(
      new Uint8ClampedArray(decodedPng.data),
      decodedPng.width,
      decodedPng.height
    );

    expect(decoded).not.toBeNull();
    expect(decoded?.data).toBe(payload);
    expect(decoded?.data).toContain('Alias: Asha');
    expect(decoded?.data).toContain('Preferred language: te');
    expect(decoded?.data).toContain('Note: Need Telugu help');
    expect(decoded?.data).toContain('Contact: Rao 9800000002');
    // Assert excluded fields are strictly absent
    expect(decoded?.data.toLowerCase()).not.toContain('token');
    expect(decoded?.data.toLowerCase()).not.toContain('diagnosis');
    expect(decoded?.data.toLowerCase()).not.toContain('address');
    expect(decoded?.data.toLowerCase()).not.toContain('http');
  });

  it('omits contact details when not opted in and detects oversized payloads', () => {
    const empty = buildQrPlainText({
      alias: '',
      lang: 'en',
      assistancePhrase: '',
      includeContact: false,
      contactName: 'Hidden',
      contactPhone: '9999999999',
    });
    expect(empty).toBe('');

    const huge = buildQrPlainText({
      alias: 'A'.repeat(QR_MAX_UTF8_BYTES + 20),
      lang: 'en',
      assistancePhrase: '',
      includeContact: false,
      contactName: '',
      contactPhone: '',
    });
    expect(utf8ByteLength(huge)).toBeGreaterThan(QR_MAX_UTF8_BYTES);
  });
});
