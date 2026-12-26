import { useEffect } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import {
  Circle,
  MapContainer,
  Marker,
  Polygon,
  Popup,
  TileLayer,
  useMap,
  useMapEvents,
} from 'react-leaflet';
import type {
  DisasterAlertDoc,
  EmergencyFacility,
  SharedMemberLocation,
} from '../../api/safetyClient';

function initialsIcon(label: string, color: string, ringColor = '#FFFFFF') {
  const init = (label || 'M')
    .split(/\s+/)
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();
  return L.divIcon({
    className: 'saathi-map-marker',
    html: `<div style="width:36px;height:36px;border-radius:9999px;background:${color};border:2.5px solid ${ringColor};color:#fff;font-weight:700;font-size:12px;display:flex;align-items:center;justify-content:center;box-shadow:0 3px 10px rgba(8,47,41,0.28);font-family:Inter Variable,sans-serif;">${init}</div>`,
    iconSize: [36, 36],
    iconAnchor: [18, 18],
  });
}

function facilityIcon(type: string) {
  const map: Record<string, { bg: string; ch: string }> = {
    hospital: { bg: '#B42318', ch: 'H' },
    police: { bg: '#1D4ED8', ch: 'P' },
    fire_station: { bg: '#C2410C', ch: 'F' },
    shelter: { bg: '#0E4F4A', ch: 'S' },
    community_centre: { bg: '#475569', ch: 'C' },
  };
  const cfg = map[type] || { bg: '#0E4F4A', ch: '+' };
  return L.divIcon({
    className: 'saathi-fac-marker',
    html: `<div style="width:26px;height:26px;border-radius:8px;background:${cfg.bg};border:2px solid #fff;color:#fff;font-weight:700;font-size:12px;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 6px rgba(0,0,0,0.22);">${cfg.ch}</div>`,
    iconSize: [26, 26],
    iconAnchor: [13, 13],
  });
}

function memberMarkerColor(m: SharedMemberLocation): string {
  if (m.sosActive) return '#B42318';
  if (m.safetyStatus === 'help_needed' || m.safetyStatus === 'cannot_move') return '#B42318';
  if (m.safetyStatus === 'contact_me') return '#854A0E';
  if (m.isStale) return '#64748B';
  if (m.safetyStatus === 'safe') return '#0E4F4A';
  return '#2563EB';
}

function Recenter({ center, zoom }: { center: [number, number] | null; zoom?: number }) {
  const map = useMap();
  useEffect(() => {
    if (center) {
      map.setView(center, zoom ?? map.getZoom(), { animate: true });
    }
  }, [center, zoom, map]);
  return null;
}

function ClickPicker({ onPick }: { onPick?: (lat: number, lon: number) => void }) {
  useMapEvents({
    click(e) {
      if (onPick) onPick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

function toLeafletPolygon(geometry: any): [number, number][][] {
  if (!geometry || !geometry.coordinates) return [];
  if (geometry.type === 'Polygon') {
    const outer = geometry.coordinates[0] || [];
    return [outer.map((c: [number, number]) => [c[1], c[0]] as [number, number])];
  }
  if (geometry.type === 'MultiPolygon') {
    return geometry.coordinates.map((poly: any) =>
      (poly[0] || []).map((c: [number, number]) => [c[1], c[0]] as [number, number])
    );
  }
  return [];
}

function alertColor(alert: DisasterAlertDoc): string {
  if (alert.isDemo) return '#D97706';
  const sev = (alert.severity || '').toLowerCase();
  if (sev === 'extreme' || sev === 'severe') return '#B42318';
  return '#B45309';
}

export function SafetyMap({
  center = [17.71, 83.28],
  zoom = 12,
  focusPoint = null,
  members = [],
  alerts = [],
  facilities = [],
  showWarnings = true,
  showFacilities = true,
  pickedPoint = null,
  heightClass = 'h-[420px] lg:h-[540px]',
  onMemberClick,
  onAlertClick,
  onMapClick,
}: {
  center?: [number, number];
  zoom?: number;
  focusPoint?: [number, number] | null;
  members?: SharedMemberLocation[];
  alerts?: DisasterAlertDoc[];
  facilities?: EmergencyFacility[];
  showWarnings?: boolean;
  showFacilities?: boolean;
  pickedPoint?: [number, number] | null;
  heightClass?: string;
  onMemberClick?: (member: SharedMemberLocation) => void;
  onAlertClick?: (alert: DisasterAlertDoc) => void;
  onMapClick?: (lat: number, lon: number) => void;
}) {
  return (
    <div className={`w-full rounded-2xl overflow-hidden border border-[#DCE2DC] bg-[#E6ECE8] relative z-0 ${heightClass}`}>
      <MapContainer
        center={center}
        zoom={zoom}
        scrollWheelZoom
        className="w-full h-full"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <Recenter center={focusPoint} />
        <ClickPicker onPick={onMapClick} />

        {showWarnings &&
          alerts.map((al) => {
            const color = alertColor(al);
            const polys = toLeafletPolygon(al.geometry);
            return (
              <span key={al.id}>
                {polys.map((positions, idx) => (
                  <Polygon
                    key={`${al.id}-p-${idx}`}
                    positions={positions}
                    pathOptions={{
                      color,
                      fillColor: color,
                      fillOpacity: al.isDemo ? 0.2 : 0.16,
                      weight: 2.2,
                      dashArray: al.isDemo ? '6 5' : undefined,
                    }}
                    eventHandlers={onAlertClick ? { click: () => onAlertClick(al) } : undefined}
                  >
                    <Popup>
                      <strong>{al.headline}</strong>
                      <br />
                      <span>{al.issuer}</span>
                    </Popup>
                  </Polygon>
                ))}
                {al.circle && (
                  <Circle
                    center={[al.circle.lat, al.circle.lon]}
                    radius={al.circle.radiusKm * 1000}
                    pathOptions={{ color, fillColor: color, fillOpacity: 0.15, weight: 2 }}
                    eventHandlers={onAlertClick ? { click: () => onAlertClick(al) } : undefined}
                  >
                    <Popup>
                      <strong>{al.headline}</strong>
                      <br />
                      <span>{al.issuer}</span>
                    </Popup>
                  </Circle>
                )}
              </span>
            );
          })}

        {showFacilities &&
          facilities.map((fac) => (
            <Marker
              key={fac.id}
              position={[fac.lat, fac.lon]}
              icon={facilityIcon(fac.type)}
            >
              <Popup>
                <div style={{ minWidth: 160 }}>
                  <strong>{fac.name}</strong>
                  <div style={{ fontSize: 12, color: '#526762', textTransform: 'capitalize' }}>
                    {fac.type.replace('_', ' ')} · {(fac.distanceMeters / 1000).toFixed(1)} km
                  </div>
                  {fac.address && <div style={{ fontSize: 12 }}>{fac.address}</div>}
                  <a
                    href={fac.externalMapUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={{ fontSize: 12, color: '#0E4F4A', fontWeight: 600 }}
                  >
                    Open in OpenStreetMap
                  </a>
                </div>
              </Popup>
            </Marker>
          ))}

        {members
          .filter((m) => m.sharingEnabled && m.lat != null && m.lon != null)
          .map((m) => (
            <Marker
              key={m.userId}
              position={[m.lat!, m.lon!]}
              icon={initialsIcon(m.displayName, memberMarkerColor(m))}
              eventHandlers={onMemberClick ? { click: () => onMemberClick(m) } : undefined}
            >
              <Popup>
                <div style={{ minWidth: 150 }}>
                  <strong>{m.displayName}</strong>
                  <div style={{ fontSize: 12, color: '#526762' }}>
                    {m.sosActive
                      ? 'SOS active'
                      : m.safetyStatus
                      ? `Status: ${m.safetyStatus.replace('_', ' ')}`
                      : 'Location shared'}
                  </div>
                  {m.accuracyMeters != null && (
                    <div style={{ fontSize: 12 }}>Accuracy: ±{Math.round(m.accuracyMeters)} m</div>
                  )}
                  {m.isStale && (
                    <div style={{ fontSize: 12, color: '#B45309' }}>Location update is stale</div>
                  )}
                </div>
              </Popup>
            </Marker>
          ))}

        {pickedPoint && (
          <Marker position={pickedPoint} icon={initialsIcon('SL', '#0E4F4A', '#D9B35F')}>
            <Popup>Selected saved location</Popup>
          </Marker>
        )}
      </MapContainer>
    </div>
  );
}
