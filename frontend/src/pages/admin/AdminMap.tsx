import { useEffect } from 'react';
import {
  Circle,
  CircleMarker,
  MapContainer,
  Polygon,
  Popup,
  TileLayer,
  useMap,
  useMapEvents,
} from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import type { SimulationExercise } from '../../api/adminClient';

function Recenter({ lat, lon, zoom }: { lat: number; lon: number; zoom?: number }) {
  const map = useMap();
  useEffect(() => {
    map.setView([lat, lon], zoom ?? map.getZoom(), { animate: true });
  }, [lat, lon, zoom, map]);
  return null;
}

function ClickHandler({
  onMapClick,
}: {
  onMapClick?: (lat: number, lon: number) => void;
}) {
  useMapEvents({
    click(e) {
      if (onMapClick) {
        onMapClick(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)));
      }
    },
  });
  return null;
}

const SEVERITY_COLORS: Record<string, string> = {
  low: '#0E4F4A',
  moderate: '#B45309',
  high: '#C2410C',
  severe: '#B42318',
};

export interface AdminSimulationMapProps {
  centerLat: number;
  centerLon: number;
  zoom?: number;
  heightClass?: string;
  exercises?: SimulationExercise[];
  draftCircle?: { lat: number; lon: number; radiusMeters: number; severity?: string };
  draftPolygon?: Array<[number, number]>; // [lat, lon] pairs for Leaflet UI
  onMapClick?: (lat: number, lon: number) => void;
  recenterKey?: string | number;
}

export function AdminSimulationMap({
  centerLat,
  centerLon,
  zoom = 12,
  heightClass = 'h-[380px]',
  exercises = [],
  draftCircle,
  draftPolygon,
  onMapClick,
  recenterKey,
}: AdminSimulationMapProps) {
  return (
    <div className={`w-full ${heightClass} rounded-2xl overflow-hidden border border-[#C9D0C8] bg-[#E8ECE7]`}>
      <MapContainer
        center={[centerLat, centerLon]}
        zoom={zoom}
        scrollWheelZoom
        className="w-full h-full z-0"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <Recenter key={recenterKey} lat={centerLat} lon={centerLon} zoom={zoom} />
        <ClickHandler onMapClick={onMapClick} />

        {exercises.map((ex) => {
          const coords = ex.center?.coordinates;
          if (!coords || coords.length !== 2) return null;
          const [lon, lat] = coords;
          const color = SEVERITY_COLORS[ex.severity] || '#0E4F4A';
          const isActive = ex.status === 'active';
          const dashArray = isActive ? undefined : '6 6';
          const geomCoords = ex.geometry?.coordinates;
          const polyPositions: Array<[number, number]> | null =
            ex.geometry?.type === 'Polygon' && Array.isArray(geomCoords?.[0])
              ? geomCoords[0].map((c: [number, number]) => [c[1], c[0]] as [number, number])
              : null;

          return (
            <div key={ex.id}>
              {polyPositions && polyPositions.length >= 3 ? (
                <Polygon
                  positions={polyPositions}
                  pathOptions={{
                    color,
                    fillColor: color,
                    fillOpacity: isActive ? 0.22 : 0.08,
                    weight: isActive ? 3 : 2,
                    dashArray,
                  }}
                >
                  <Popup>
                    <div className="text-[12.5px] space-y-1">
                      <div className="font-bold text-[#B42318]">SIMULATION — NO REAL EMERGENCY</div>
                      <div className="font-semibold text-[#0C302A]">{ex.name}</div>
                      <div className="text-[#526762]">
                        {ex.hazardType.replace('_', ' ')} · {ex.severity} · {ex.status}
                      </div>
                    </div>
                  </Popup>
                </Polygon>
              ) : ex.radiusMeters ? (
                <Circle
                  center={[lat, lon]}
                  radius={ex.radiusMeters}
                  pathOptions={{
                    color,
                    fillColor: color,
                    fillOpacity: isActive ? 0.22 : 0.08,
                    weight: isActive ? 3 : 2,
                    dashArray,
                  }}
                >
                  <Popup>
                    <div className="text-[12.5px] space-y-1">
                      <div className="font-bold text-[#B42318]">SIMULATION — NO REAL EMERGENCY</div>
                      <div className="font-semibold text-[#0C302A]">{ex.name}</div>
                      <div className="text-[#526762]">
                        {ex.hazardType.replace('_', ' ')} · {(ex.radiusMeters / 1000).toFixed(2)} km · {ex.status}
                      </div>
                    </div>
                  </Popup>
                </Circle>
              ) : null}
              <CircleMarker
                center={[lat, lon]}
                radius={6}
                pathOptions={{ color: '#FFFFFF', fillColor: color, fillOpacity: 1, weight: 2 }}
              />
            </div>
          );
        })}

        {draftPolygon && draftPolygon.length >= 2 && (
          <Polygon
            positions={draftPolygon}
            pathOptions={{
              color: '#0E4F4A',
              fillColor: '#0E4F4A',
              fillOpacity: 0.2,
              weight: 3,
              dashArray: '5 5',
            }}
          />
        )}

        {draftPolygon &&
          draftPolygon.map((pt, idx) => (
            <CircleMarker
              key={`${pt[0]}-${pt[1]}-${idx}`}
              center={pt}
              radius={5}
              pathOptions={{ color: '#FFFFFF', fillColor: '#0E4F4A', fillOpacity: 1, weight: 2 }}
            />
          ))}

        {draftCircle && (!draftPolygon || draftPolygon.length < 3) && (
          <>
            <Circle
              center={[draftCircle.lat, draftCircle.lon]}
              radius={draftCircle.radiusMeters}
              pathOptions={{
                color: SEVERITY_COLORS[draftCircle.severity || 'moderate'] || '#0E4F4A',
                fillColor: SEVERITY_COLORS[draftCircle.severity || 'moderate'] || '#0E4F4A',
                fillOpacity: 0.2,
                weight: 3,
              }}
            />
            <CircleMarker
              center={[draftCircle.lat, draftCircle.lon]}
              radius={7}
              pathOptions={{
                color: '#FFFFFF',
                fillColor: SEVERITY_COLORS[draftCircle.severity || 'moderate'] || '#0E4F4A',
                fillOpacity: 1,
                weight: 2,
              }}
            />
          </>
        )}
      </MapContainer>
    </div>
  );
}
