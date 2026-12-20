import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';

const API_BASE = 'http://localhost:8000';

const FALLBACK_SATS = [
  { name: 'ISS (ZARYA)', category: 'station', altitude_km: 418.2, speed_km_s: 7.66, position_km: [6790, 0, 0] },
  { name: 'DEBRIS 25544-NEAR', category: 'debris', altitude_km: 418.1, speed_km_s: 7.66, position_km: [6789, 12, 5] },
  { name: 'STARLINK-1007', category: 'starlink', altitude_km: 547.5, speed_km_s: 7.59, position_km: [-4800, 4900, 1200] },
  { name: 'HST (HUBBLE)', category: 'science', altitude_km: 536.1, speed_km_s: 7.59, position_km: [2200, -5800, 2900] },
];

export default function App() {
  const mountRef = useRef(null);
  const [sats, setSats] = useState(FALLBACK_SATS);
  const [events, setEvents] = useState([]);
  const [sphereKm, setSphereKm] = useState(50);

  useEffect(() => {
    fetch(`${API_BASE}/api/catalog`)
      .then((r) => r.json())
      .then((d) => d.satellites && setSats(d.satellites))
      .catch(() => {});
    fetch(`${API_BASE}/api/conjunctions?screening_sphere_km=${sphereKm}`)
      .then((r) => r.json())
      .then((d) => d.events && setEvents(d.events))
      .catch(() => {});
  }, [sphereKm]);

  useEffect(() => {
    const el = mountRef.current;
    if (!el) return;
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, el.clientWidth / el.clientHeight, 0.1, 100);
    camera.position.set(0, 2.2, 4.2);

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(el.clientWidth, el.clientHeight);
    el.innerHTML = '';
    el.appendChild(renderer.domElement);

    const earth = new THREE.Mesh(
      new THREE.SphereGeometry(1, 32, 32),
      new THREE.MeshBasicMaterial({ color: 0x0f172a, wireframe: true })
    );
    scene.add(earth);

    const scale = 1 / 6378.137;
    sats.forEach((s) => {
      const color = s.category === 'debris' ? 0xef4444 : s.category === 'station' ? 0xfacc15 : 0x38bdf8;
      const dot = new THREE.Mesh(
        new THREE.SphereGeometry(0.035, 12, 12),
        new THREE.MeshBasicMaterial({ color })
      );
      const [x, y, z] = s.position_km || [6790, 0, 0];
      dot.position.set(x * scale, z * scale, y * scale);
      scene.add(dot);
    });

    let raf;
    const animate = () => {
      raf = requestAnimationFrame(animate);
      earth.rotation.y += 0.002;
      renderer.render(scene, camera);
    };
    animate();
    return () => {
      cancelAnimationFrame(raf);
      renderer.dispose();
    };
  }, [sats]);

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 340px', height: '100vh' }}>
      <div ref={mountRef} style={{ position: 'relative', background: '#020617' }} />
      <aside style={{ padding: 20, borderLeft: '1px solid #1e293b', background: '#0f172a', overflowY: 'auto' }}>
        <h2 style={{ margin: '0 0 8px', color: '#38bdf8' }}>OrbitGuard</h2>
        <p style={{ margin: '0 0 16px', fontSize: 13, color: '#94a3b8' }}>
          SGP4 Conjunction Screening &amp; 2D Foster/Chan Pc
        </p>
        <label style={{ display: 'block', fontSize: 12, marginBottom: 12 }}>
          Screening Sphere: {sphereKm} km
          <input
            type="range"
            min="5"
            max="200"
            value={sphereKm}
            onChange={(e) => setSphereKm(Number(e.target.value))}
            style={{ width: '100%' }}
          />
        </label>
        <h3 style={{ fontSize: 14, color: '#e2e8f0' }}>Tracked Objects ({sats.length})</h3>
        <ul style={{ listStyle: 'none', padding: 0, fontSize: 12, color: '#cbd5e1' }}>
          {sats.slice(0, 8).map((s) => (
            <li key={s.name} style={{ padding: '4px 0', borderBottom: '1px solid #1e293b' }}>
              {s.name} — {s.altitude_km} km
            </li>
          ))}
        </ul>
        <h3 style={{ fontSize: 14, color: '#e2e8f0', marginTop: 16 }}>Conjunctions ({events.length})</h3>
        {events.length === 0 ? (
          <p style={{ fontSize: 12, color: '#64748b' }}>Connect FastAPI backend on :8000 for live screening.</p>
        ) : (
          events.slice(0, 5).map((e, i) => (
            <div key={i} style={{ padding: 8, marginBottom: 8, background: '#1e293b', borderRadius: 6, fontSize: 12 }}>
              <div><strong>{e.primary}</strong> vs <strong>{e.secondary}</strong></div>
              <div>Miss: {e.miss_distance_km.toFixed(3)} km | Pc: {e.pc.toExponential(2)}</div>
            </div>
          ))
        )}
      </aside>
    </div>
  );
}
