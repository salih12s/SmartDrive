import React, { Suspense, useCallback, useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { HubConnectionBuilder, HubConnectionState } from '@microsoft/signalr';
import { MapView } from './MapView';
import type { CameraMode, Quality } from './Factory3D';
import { activeStates, duration, labels } from './types';
import type { Grid, Mission, Robot, Snapshot } from './types';
import './style.css';

const Factory3D = React.lazy(() => import('./Factory3D').then(module => ({ default: module.Factory3D })));
const apiBase = import.meta.env.VITE_API_URL ?? '';
const fmt = (value: number | null, digits = 2) => value === null ? 'Mevcut değil' : value.toFixed(digits);
const time = (value: string | null) => value ? new Date(value).toLocaleString('tr-TR') : '—';
const shortId = (id: string) => id.slice(0, 8).toUpperCase();
const emptyRobot: Robot = { id: '', status: 'OFFLINE', backend: '', armed: false, lastSeenAt: null,
  x: null, y: null, yaw: null, linearSpeedMps: null, angularSpeedRadps: null, routeJson: null,
  diagnosticsJson: null, telemetryAt: null };

function webglAvailable(): boolean {
  try {
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('webgl2');
    if (!context) return false;
    context.getExtension('WEBGL_lose_context')?.loseContext();
    return true;
  } catch { return false; }
}

class SceneErrorBoundary extends React.Component<{ onFailure: () => void; children: React.ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() { this.props.onFailure(); }
  render() { return this.state.failed ? null : this.props.children; }
}

function App() {
  const [key, setKey] = useState(() => sessionStorage.getItem('smartdrive-operator-key') || '');
  const [draftKey, setDraftKey] = useState('');
  const [state, setState] = useState<Snapshot | null>(null);
  const [grid, setGrid] = useState<Grid | null>(null);
  const [error, setError] = useState('');
  const [signal, setSignal] = useState(false);
  const [pickup, setPickup] = useState('pickup-west');
  const [dropoff, setDropoff] = useState('dropoff-east');
  const [priority, setPriority] = useState(50);
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState<'3d' | '2d'>(() => window.matchMedia('(max-width: 760px)').matches ? '2d' : '3d');
  const [fallback, setFallback] = useState('');
  const [sceneFault, setSceneFault] = useState(false);
  const [quality, setQuality] = useState<Quality>(() => window.matchMedia('(max-width: 1200px)').matches ? 'low' : 'high');
  const [cameraMode, setCameraMode] = useState<CameraMode>('iso');
  const [focusId, setFocusId] = useState<string | null>(null);
  const [zoomStep, setZoomStep] = useState(0);
  const [resetToken, setResetToken] = useState(0);

  const request = useCallback(async (path: string, method = 'GET', body?: unknown, idempotency?: string) => {
    const response = await fetch(apiBase + path, {
      method, headers: { 'X-Api-Key': key, 'Content-Type': 'application/json',
        ...(idempotency ? { 'Idempotency-Key': idempotency } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body)
    });
    if (response.status === 401) throw new Error('Operatör anahtarı geçersiz.');
    if (!response.ok) {
      const detail = await response.json().catch(() => ({}));
      throw new Error(detail.error || `API yanıtı: ${response.status}`);
    }
    return response.json().catch(() => null);
  }, [key]);

  const refresh = useCallback(async () => {
    if (!key) return;
    try {
      const snapshot = await request('/api/state') as Snapshot;
      setState(snapshot); setError('');
      if (snapshot.mapAvailable) setGrid(await request('/api/map') as Grid);
      else setGrid(null);
    } catch (err) { setError(err instanceof Error ? err.message : 'API bağlantısı kurulamadı.'); }
  }, [key, request]);

  useEffect(() => {
    if (!key) return;
    void refresh();
    const timer = setInterval(() => void refresh(), 5000);
    const hub = new HubConnectionBuilder().withUrl(apiBase + '/hubs/state', {
      accessTokenFactory: () => key
    }).withAutomaticReconnect().build();
    hub.on('changed', () => void refresh());
    hub.on('mapChanged', () => void refresh());
    hub.onreconnecting(() => setSignal(false));
    hub.onreconnected(() => { setSignal(true); void refresh(); });
    void hub.start().then(() => setSignal(true)).catch(() => setSignal(false));
    return () => { clearInterval(timer); if (hub.state !== HubConnectionState.Disconnected) void hub.stop(); };
  }, [key, refresh]);

  useEffect(() => {
    if (view === '3d' && !webglAvailable()) {
      setSceneFault(true); setView('2d');
      setFallback('WebGL2 kullanılamıyor; canlı 2D haritaya geçildi.');
    }
  }, [view]);

  const act = async (path: string, body?: unknown, idempotency?: string) => {
    setBusy(true); setError('');
    try { await request(path, 'POST', body ?? {}, idempotency); await refresh(); }
    catch (err) { setError(err instanceof Error ? err.message : 'İşlem başarısız.'); }
    finally { setBusy(false); }
  };

  const active = state?.missions.find(m => activeStates.has(m.state));
  const queued = state?.missions.filter(m => m.state === 'QUEUED') || [];
  const finished = state?.missions.filter(m => m.state === 'COMPLETED') || [];
  const robot = state?.robot || emptyRobot;
  const online = Boolean(robot.status !== 'OFFLINE' && robot.lastSeenAt &&
    Date.now() - new Date(robot.lastSeenAt).getTime() < 6500);
  const diagnostics = useMemo(() => {
    try { return robot.diagnosticsJson ? JSON.parse(robot.diagnosticsJson) as Record<string, string> : null; }
    catch { return null; }
  }, [robot.diagnosticsJson]);
  const stationName = (id: string) => state?.stations.find(station => station.id === id)?.name || id;
  const focus = state?.stations.find(station => station.id === focusId) || null;
  const backend = state?.backend === 'isaac' ? 'ISAAC SIM' : state?.backend === 'gazebo' ? 'GAZEBO' : 'BEKLENİYOR';

  const selectView = (next: '2d' | '3d') => {
    if (next === '3d' && (sceneFault || !webglAvailable())) {
      setView('2d'); setFallback('WebGL2 kullanılamıyor; canlı 2D harita açık.');
    } else { setView(next); setFallback(''); }
  };
  const selectStation = (id: string) => { setFocusId(id); setCameraMode('iso'); setResetToken(value => value + 1); };
  const resetCamera = () => { setFocusId(null); setCameraMode('iso'); setResetToken(value => value + 1); };

  if (!key) return <div className="auth-screen"><div className="auth-card">
    <div className="brand-mark">S<span>·</span>D</div>
    <p className="eyebrow">SAYDAM TEKNOLOJİ · SMARTDRIVE</p>
    <h1>Mission Control</h1>
    <p className="muted">RevF1 görev yönetimi ve canlı operatör paneli</p>
    <form onSubmit={event => { event.preventDefault(); sessionStorage.setItem('smartdrive-operator-key', draftKey); setKey(draftKey); }}>
      <label>Operatör API anahtarı<input type="password" value={draftKey} onChange={event => setDraftKey(event.target.value)} required minLength={24} autoComplete="off" /></label>
      <button type="submit" className="primary">Panele bağlan <span>→</span></button>
    </form>
    <small>Anahtar yalnız bu tarayıcı oturumunda tutulur. Fiziksel donanım yönetimi bu panelde etkin değildir.</small>
  </div></div>;

  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark">S<span>·</span>D</div><div><strong>SMARTDRIVE</strong><small>MISSION CONTROL</small></div></div>
      <nav aria-label="Ana menü">
        <a className="selected" href="#overview"><span aria-hidden="true">▦</span><span>Genel bakış</span></a>
        <a href="#factory"><span aria-hidden="true">⌗</span><span>Dijital ikiz</span></a>
        <a href="#missions"><span aria-hidden="true">▤</span><span>Görevler</span></a>
        <a href="#telemetry"><span aria-hidden="true">◉</span><span>Telemetri</span></a>
        <a href="#history"><span aria-hidden="true">◷</span><span>Geçmiş</span></a>
      </nav>
      <div className="sidebar-bottom"><span className="micro-label">SİSTEM MODU</span><div className="mode"><span className="mode-icon">⬡</span><div><strong>{backend}</strong><small>Simülasyon backend</small></div></div><p>V1 · Tek RevF1 robotu</p></div>
    </aside>
    <main>
      <header className="topbar"><div><p className="eyebrow">OPERASYON MERKEZİ / REVF1</p><h1>Canlı Operasyon</h1></div>
        <div className="header-actions"><span className="backend-badge">{backend}</span>
          <span className={'connection ' + (online ? 'online' : 'offline')}><i />{online ? 'Robot bağlı' : 'Robot çevrimdışı'}</span>
          <span className={'connection ' + (signal ? 'online' : 'offline')}><i />{signal ? 'Canlı bağlantı' : 'Yeniden bağlanıyor'}</span>
          <button className="text-button" onClick={() => { sessionStorage.removeItem('smartdrive-operator-key'); setKey(''); setState(null); }}>Çıkış</button>
        </div>
      </header>
      {error && <div className="alert" role="alert">{error}</div>}
      <section id="overview" className="metrics">
        <div className="metric"><span>ROBOT DURUMU</span><strong>{labels[robot.status] || robot.status}</strong><small>{robot.armed ? 'Görev kabulüne açık' : 'Operatör etkinleştirmesi gerekiyor'}</small></div>
        <div className="metric"><span>AKTİF GÖREV</span><strong>{active ? shortId(active.id) : '—'}</strong><small>{active ? labels[active.state] : 'Şu anda görev yok'}</small></div>
        <div className="metric"><span>KUYRUKTA</span><strong>{queued.length.toString().padStart(2, '0')}</strong><small>Öncelik sırasına göre atanır</small></div>
        <div className="metric"><span>TAMAMLANAN</span><strong>{finished.length.toString().padStart(2, '0')}</strong><small>PostgreSQL görev geçmişi</small></div>
      </section>
      <div className="operations-grid">
        <section className="card visual-card" id="factory">
          <div className="card-head scene-head"><div><span className="eyebrow">DİJİTAL İKİZ · GÖRSEL KATMAN</span><h2>Fabrika operasyon sahnesi</h2><p className="card-subtitle">Canlı robot pozu, Nav2 rotası ve istasyonlar · Harita koordinatları</p></div>
            <div className="view-tabs" role="tablist" aria-label="Harita görünümü">
              <button role="tab" aria-selected={view === '3d'} className={view === '3d' ? 'selected' : ''} onClick={() => selectView('3d')}>3D sahne</button>
              <button role="tab" aria-selected={view === '2d'} className={view === '2d' ? 'selected' : ''} onClick={() => selectView('2d')}>2D harita</button>
            </div>
          </div>
          <div className="scene-toolbar">
            <div className="scene-actions" aria-label="Kamera kontrolleri">
              <button disabled={view !== '3d'} className={cameraMode === 'iso' ? 'active' : ''} onClick={() => setCameraMode('iso')}>İzometrik</button>
              <button disabled={view !== '3d'} className={cameraMode === 'top' ? 'active' : ''} onClick={() => setCameraMode('top')}>Üstten</button>
              <button disabled={view !== '3d' || robot.x === null} className={cameraMode === 'follow' ? 'active' : ''} onClick={() => { setFocusId(null); setCameraMode('follow'); }}>Robot takibi</button>
              <button disabled={view !== '3d'} onClick={() => setZoomStep(value => value + 1)} title="Yakınlaştır">＋</button>
              <button disabled={view !== '3d'} onClick={() => setZoomStep(value => value - 1)} title="Uzaklaştır">－</button>
              <button disabled={view !== '3d'} onClick={resetCamera}>Sıfırla</button>
            </div>
            <button className="quality-button" disabled={view !== '3d'} onClick={() => setQuality(value => value === 'high' ? 'low' : 'high')}>
              {quality === 'low' ? 'Düşük kalite' : 'Standart kalite'}
            </button>
          </div>
          {fallback && <p className="fallback-note" role="status">{fallback}</p>}
          <div className="scene-frame">
            {view === '3d' ? <SceneErrorBoundary onFailure={() => { setSceneFault(true); setView('2d'); setFallback('3D render hatası; canlı 2D harita açık.'); }}>
              <Suspense fallback={<div className="scene-loading">3D fabrika sahnesi hazırlanıyor…</div>}>
                <Factory3D grid={grid} robot={robot} stations={state?.stations || []} active={active} online={online}
                  quality={quality} cameraMode={cameraMode} focus={focus} zoomStep={zoomStep} resetToken={resetToken}
                  onSelectStation={selectStation} onContextLost={() => { setSceneFault(true); setView('2d'); setFallback('WebGL bağlamı kayboldu; canlı 2D haritaya geçildi.'); }} />
              </Suspense>
            </SceneErrorBoundary> : <MapView grid={grid} robot={robot} stations={state?.stations || []}
              showRoute={active?.state === 'NAVIGATING_TO_PICKUP' || active?.state === 'NAVIGATING_TO_DROPOFF'} />}
          </div>
          <div className="station-strip"><span>İSTASYON ODAĞI</span>{state?.stations.map(station => <button key={station.id}
            className={(focusId === station.id ? 'focused ' : '') + station.kind}
            onClick={() => { if (view === '3d') selectStation(station.id); else if (station.kind === 'pickup') setPickup(station.id); else setDropoff(station.id); }}>
            <i />{station.name}
          </button>)}</div>
          <div className="map-foot"><span>Koordinat çerçevesi: <b>map</b> · Orbit için sürükle, yakınlaştırmak için kaydır</span>
            <span>Son telemetri: <b>{time(robot.telemetryAt)}</b></span></div>
        </section>

        <div className="control-column">
          <section className="card task-card" id="missions"><div className="card-head"><div><span className="eyebrow">GÖREV YÖNETİMİ</span><h2>Taşıma görevi</h2></div><span className="pill">TEK ROBOT</span></div>
            {active && <div className="active-task"><span className="eyebrow">AKTİF · {shortId(active.id)}</span><h3>{labels[active.state]}</h3>
              <p>{stationName(active.pickupStationId)} <span>→</span> {stationName(active.dropoffStationId)}</p>
              <div className="progress"><i style={{ width: active.state === 'WAITING_FOR_UNLOAD' ? '95%' : active.state === 'NAVIGATING_TO_DROPOFF' ? '65%' : active.state === 'WAITING_FOR_LOAD' ? '45%' : '20%' }} /></div>
              <small>Nav2 kalan mesafe: {fmt(active.lastDistanceRemainingM)} m</small>
              <div className="task-actions">{active.state === 'WAITING_FOR_LOAD' && <button className="primary" disabled={busy} onClick={() => void act(`/api/missions/${active.id}/confirm-load`)}>Yüklemeyi onayla</button>}
                {active.state === 'WAITING_FOR_UNLOAD' && <button className="primary" disabled={busy} onClick={() => void act(`/api/missions/${active.id}/confirm-unload`)}>Boşaltmayı onayla</button>}
                <button className="outline danger" disabled={busy} onClick={() => void act(`/api/missions/${active.id}/cancel`)}>Görevi iptal et</button></div>
            </div>}
            {!active && <div className="task-idle"><span className="idle-orbit">◎</span><strong>Görev bekleniyor</strong><small>Yeni taşıma görevi oluşturun veya kuyruktan atanmasını bekleyin.</small></div>}
            <form onSubmit={event => { event.preventDefault(); void act('/api/missions', { pickupStationId: pickup, dropoffStationId: dropoff, priority }, crypto.randomUUID()); }}>
              <div className="form-row"><label>Yükleme istasyonu<select value={pickup} onChange={event => setPickup(event.target.value)}>{state?.stations.filter(station => station.kind === 'pickup').map(station => <option key={station.id} value={station.id}>{station.name}</option>)}</select></label>
                <label>Teslimat istasyonu<select value={dropoff} onChange={event => setDropoff(event.target.value)}>{state?.stations.filter(station => station.kind === 'dropoff').map(station => <option key={station.id} value={station.id}>{station.name}</option>)}</select></label></div>
              <label>Öncelik <span className="field-value">{priority}</span><input type="range" min="0" max="100" value={priority} onChange={event => setPriority(Number(event.target.value))} /></label>
              <button className="primary" type="submit" disabled={busy || !state}>Görev oluştur <span>↗</span></button>
            </form>
            <div className="arm-row"><div><strong>Görev gönderimi</strong><small>Bağlantı sonrası elle etkinleştirilir.</small></div>
              <button disabled={busy || !online} className={robot.armed ? 'outline danger' : 'outline'} onClick={() => void act(robot.armed ? '/api/robot/disarm' : '/api/robot/arm')}>
                {robot.armed ? 'Devre dışı bırak' : 'Robotu etkinleştir'}</button></div>
          </section>
          <section className="card telemetry-card" id="telemetry"><div className="card-head"><div><span className="eyebrow">ROS 2 / CANLI</span><h2>Robot telemetrisi</h2></div><span className="live-dot" /></div>
            <div className="telemetry-grid"><div><span>Konum X / Y</span><strong>{fmt(robot.x)} / {fmt(robot.y)} m</strong></div>
              <div><span>Yön</span><strong>{fmt(robot.yaw)} rad</strong></div>
              <div><span>Doğrusal hız</span><strong>{fmt(robot.linearSpeedMps)} m/s</strong></div>
              <div><span>Açısal hız</span><strong>{fmt(robot.angularSpeedRadps)} rad/s</strong></div>
              <div><span>Batarya / akım</span><strong>Mevcut değil</strong></div>
              <div><span>Fiziksel donanım</span><strong>Doğrulanmadı</strong></div></div>
          </section>
          <section className="card diagnostics-card"><div className="card-head"><div><span className="eyebrow">SAĞLIK VE OLAYLAR</span><h2>Diagnostik</h2></div></div>
            {diagnostics && Object.keys(diagnostics).length ? <div className="diagnostics">{Object.entries(diagnostics).slice(0, 8).map(([name, value]) => <div key={name}><span>{name}</span><strong>{value}</strong></div>)}</div> : <p className="empty">ROS diagnostik verisi mevcut değil.</p>}
            <h3>Son olaylar</h3><div className="event-list">{state?.events.slice(0, 4).map(event => <div key={event.id}><span>{event.type.replaceAll('_', ' ')}</span><small>{time(event.at)}</small></div>)}</div>
          </section>
        </div>
      </div>
      <div className="lower-grid">
        <section className="card queue-card"><div className="card-head"><div><span className="eyebrow">ÖNCELİK SIRASI</span><h2>Görev kuyruğu</h2></div><span className="count">{queued.length}</span></div>
          {queued.length ? <div className="queue-list">{queued.map((mission: Mission) => <div className="queue-item" key={mission.id}><div><strong>#{shortId(mission.id)}</strong><small>{stationName(mission.pickupStationId)} → {stationName(mission.dropoffStationId)}</small></div><span className="priority">P{mission.priority}</span><button className="icon-button" title="Kuyruktan çıkar" onClick={() => void act(`/api/missions/${mission.id}/cancel`)}>×</button></div>)}</div> : <p className="empty">Kuyruk boş. Yeni görevler burada görünecek.</p>}</section>
        <section className="card history-card" id="history"><div className="card-head"><div><span className="eyebrow">KAYITLAR</span><h2>Görev geçmişi</h2></div></div>
          <div className="table-scroll"><table><thead><tr><th>Görev</th><th>Rota</th><th>Durum</th><th>Süre</th><th>Oluşturma</th></tr></thead><tbody>{state?.missions.filter(mission => !activeStates.has(mission.state) && mission.state !== 'QUEUED').slice(0, 20).map(mission => <tr key={mission.id}><td>#{shortId(mission.id)}</td><td>{stationName(mission.pickupStationId)} → {stationName(mission.dropoffStationId)}</td><td><span className={'status ' + mission.state.toLowerCase()}>{labels[mission.state]}</span>{mission.failureReason && <small className="failure">{mission.failureReason}</small>}</td><td>{duration(mission)}</td><td>{time(mission.createdAt)}</td></tr>)}</tbody></table></div>
          {!state?.missions.some(mission => !activeStates.has(mission.state) && mission.state !== 'QUEUED') && <p className="empty">Henüz tamamlanan veya sonlandırılan görev yok.</p>}
        </section>
      </div>
      <footer>SMARTDRIVE MISSION CONTROL · V1 <span>3D sahne görsel katmandır · Sertifikalı acil durdurma sistemi değildir</span></footer>
    </main>
  </div>;
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>);
