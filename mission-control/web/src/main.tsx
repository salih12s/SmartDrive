import { ShiftView } from './ShiftView';
import { DeliveryView } from './DeliveryView';
import React, { Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { HubConnectionBuilder, HubConnectionState } from '@microsoft/signalr';
import { MapView } from './MapView';
import { Icon } from './Icon';
import type { CameraMode, Quality } from './Factory3D';
import { activeStates, duration, labels, routeToStation } from './types';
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
  const [collapsed, setCollapsed] = useState(false);
  const [inspector, setInspector] = useState<'tasks' | 'robot' | 'health'>('tasks');
  const [records, setRecords] = useState<'queue' | 'history' | 'events'>('queue');
  const [recordsOpen, setRecordsOpen] = useState(true);
  const [full, setFull] = useState(false);
  const factory = useRef<HTMLElement>(null);
  const inspectorPanel = useRef<HTMLElement>(null);
  const recordsPanel = useRef<HTMLElement>(null);

  useEffect(() => {
    function syncFullscreen() { if (!document.fullscreenElement) setFull(false); }
    function escape(event: KeyboardEvent) { if (event.key === 'Escape') setFull(false); }
    document.addEventListener('fullscreenchange', syncFullscreen);
    window.addEventListener('keydown', escape);
    return () => {
      document.removeEventListener('fullscreenchange', syncFullscreen);
      window.removeEventListener('keydown', escape);
    };
  }, []);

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
  const shift = state?.backend === 'gazebo-v3' || state?.backend === 'isaac-v3';
  const mobileArm = shift || state?.backend === 'gazebo-v2';
  const source = shift ? state?.nextSource ?? 'v3-a' : mobileArm ? 'v2-a' : pickup;
  const target = shift ? (dropoff.startsWith('v3-') && dropoff !== source ? dropoff :
    source === 'v3-a' ? 'v3-b' : source === 'v3-b' ? 'v3-c' : 'v3-a') : mobileArm ? 'v2-b' : dropoff;
  // A new V2 job creates a new Gazebo world. Do not show the previous
  // robot pose as a live reading while waiting for the first trace sample.
  const deliverySample = active?.startedAt && (!robot.telemetryAt ||
    Date.parse(robot.telemetryAt) < Date.parse(active.startedAt)) ? null : diagnostics;
  const backend = shift ? state!.backend.toUpperCase() : mobileArm ? 'GAZEBO V2' : state?.backend === 'isaac' ? 'ISAAC SIM' : state?.backend === 'gazebo' ? 'GAZEBO' : 'BEKLENİYOR';

  const selectView = (next: '2d' | '3d') => {
    if (next === '3d' && (sceneFault || !webglAvailable())) {
      setView('2d'); setFallback('WebGL2 kullanılamıyor; canlı 2D harita açık.');
    } else { setView(next); setFallback(''); }
  };
  const selectStation = (id: string) => { setFocusId(id); setCameraMode('iso'); setResetToken(value => value + 1); };
  const resetCamera = () => { setFocusId(null); setCameraMode('iso'); setResetToken(value => value + 1); };


  // The manifest is selected only after the API identifies the simulation backend.
  const backendId = state?.backend === 'gazebo' || state?.backend === 'isaac' ? state.backend : null;
  const navigating = active?.state === 'NAVIGATING_TO_PICKUP' || active?.state === 'NAVIGATING_TO_DROPOFF';
  const routeTarget = navigating && state?.stations.find(station =>
    station.id === (active.state === 'NAVIGATING_TO_PICKUP' ? active.pickupStationId : active.dropoffStationId));
  const points = useMemo(() => routeToStation(robot.routeJson, routeTarget || undefined), [robot.routeJson, routeTarget]);
  const history = state?.missions.filter(mission => !activeStates.has(mission.state) && mission.state !== 'QUEUED') ?? [];
  const mobileScroll = (node: HTMLElement | null) => {
    if (window.matchMedia('(max-width: 880px)').matches) node?.scrollIntoView({ block: 'start' });
  };
  const openInspector = (tab: typeof inspector) => {
    setInspector(tab);
    mobileScroll(inspectorPanel.current);
  };
  const openRecords = (tab: typeof records) => {
    setRecords(tab);
    setRecordsOpen(true);
    mobileScroll(recordsPanel.current);
  };
  const toggleFullscreen = async () => {
    if (full) {
      if (document.fullscreenElement) await document.exitFullscreen().catch(() => {});
      setFull(false);
      return;
    }
    setFull(true);
    await factory.current?.requestFullscreen?.().catch(() => {});
  };
  const setCamera = (mode: CameraMode) => {
    setFocusId(null);
    setCameraMode(mode);
    setResetToken(value => value + 1);
  };
  const logout = () => {
    sessionStorage.removeItem('smartdrive-operator-key');
    setKey('');
    setState(null);
    setGrid(null);
    setSignal(false);
  };
  const brand = <><span className="brand-mark"><Icon name="cube" /></span>
    <span className="brand-type"><strong>SmartDrive</strong><small>Saydam Teknoloji</small></span></>;

  if (!key) return <div className="auth-screen">
    <section className="auth-card">
      <div className="brand">{brand}</div>
      <h1>Mission Control</h1>
      <p>RevF1 operatör istasyonu</p>
      <form onSubmit={event => {
        event.preventDefault();
        sessionStorage.setItem('smartdrive-operator-key', draftKey);
        setKey(draftKey);
      }}>
        <label>Operatör API anahtarı<input type="password" value={draftKey} onChange={event => setDraftKey(event.target.value)}
          required minLength={24} autoComplete="off" /></label>
        <button type="submit" className="primary">Panele bağlan <Icon name="arrow" /></button>
      </form>
    </section>
  </div>;

  return <div className={`shell ${collapsed ? 'rail-collapsed' : ''} ${recordsOpen ? '' : 'records-collapsed'}`}>
    <aside className="sidebar">
      <div className="brand">{brand}</div>
      <nav aria-label="Ana menü">
        <button className="nav-map" title="Operasyon" onClick={() => { resetCamera(); mobileScroll(factory.current); }}>
          <Icon name="layout" /><span>Operasyon</span>
        </button>
        <button title="Görevler" onClick={() => openInspector('tasks')}><Icon name="tasks" /><span>Görevler</span></button>
        <button title="RevF1" onClick={() => openInspector('robot')}><Icon name="robot" /><span>RevF1</span></button>
        <button title="Diagnostik" onClick={() => openInspector('health')}><Icon name="pulse" /><span>Diagnostik</span></button>
        <button title="Geçmiş" onClick={() => openRecords('history')}><Icon name="clock" /><span>Geçmiş</span></button>
      </nav>
      <div className="rail-end">
        <button className="rail-toggle" aria-label={collapsed ? 'Menüyü genişlet' : 'Menüyü daralt'} aria-expanded={!collapsed}
          onClick={() => setCollapsed(value => !value)}><Icon name="chevron" /><span>Daralt</span></button>
        <button title="Oturumu kapat" onClick={logout}><Icon name="exit" /><span>Çıkış</span></button>
      </div>
    </aside>

    <header className="topbar">
      <h1>Canlı Operasyon</h1>
      {error && <div className="alert" role="alert">{error}</div>}
      <div className="system-status">
        <span className="backend-badge"><Icon name="layers" /><strong>{backend}</strong></span>
        <span className="connection"><i className={online ? 'online' : 'offline'} />{online ? 'Robot bağlı' : 'Robot çevrimdışı'}</span>
        <span className="connection signal"><i className={signal ? 'online' : 'offline'} />{signal ? 'SignalR canlı' : 'SignalR bekleniyor'}</span>
      </div>
    </header>

    <main className="workspace">
      <section className={`visual-card ${full ? 'is-full' : ''}`} ref={factory} id="factory" aria-label="Dijital ikiz">
        <header className="scene-header">
          {mobileArm ? <div><h2>İstasyonlar arası taşıma</h2><small>{shift ? 'A · B · C · D şarj' : 'Gazebo · A → B · 80 g'}</small></div> : <div><h2>Fabrika sahası</h2><small>{backendId === 'isaac' ? 'Isaac / USD' : backendId === 'gazebo' ? 'Gazebo / SDF' : 'Backend bekleniyor'} <span>·</span> map</small></div>}
          <div className="scene-actions">
            {!mobileArm && <div className="switch" role="tablist" aria-label="Harita görünümü">
              <button role="tab" aria-selected={view === '3d'} aria-label="3D sahne" onClick={() => selectView('3d')}>3B</button>
              <button role="tab" aria-selected={view === '2d'} aria-label="2D harita" onClick={() => selectView('2d')}>2B</button>
            </div>}
            <button className="icon-button fullscreen" aria-label={full ? 'Tam ekrandan çık' : 'Tam ekran'}
              title={full ? 'Tam ekrandan çık' : 'Tam ekran'} onClick={() => void toggleFullscreen()}>
              <Icon name={full ? 'close' : 'expand'} />
            </button>
          </div>
        </header>
        {!mobileArm && fallback && <p className="fallback-note" role="status">{fallback}</p>}
        <div className="scene-frame">
          {shift ? <ShiftView robot={robot} stations={state!.stations} sample={diagnostics} online={online} /> : mobileArm ? <DeliveryView robot={robot} stations={state.stations} sample={deliverySample} online={online} active={!!active} />
            : view === '3d' ? backendId
            ? <SceneErrorBoundary onFailure={() => { setSceneFault(true); setView('2d'); setFallback('3B görüntüleme hatası. Canlı 2B harita açık.'); }}>
              <Suspense fallback={<div className="scene-loading">3B sahne hazırlanıyor…</div>}>
                <Factory3D grid={grid} robot={robot} stations={state?.stations ?? []} active={active} online={online} points={points}
                  quality={quality} cameraMode={cameraMode} focus={focus} zoomStep={zoomStep} resetToken={resetToken}
                  backend={backendId} onSelectStation={selectStation}
                  onSelectRobot={() => { if (full) void toggleFullscreen(); openInspector('robot'); }}
                  onContextLost={() => { setSceneFault(true); setView('2d'); setFallback('WebGL bağlamı kayboldu. Canlı 2B harita açık.'); }} />
              </Suspense>
            </SceneErrorBoundary>
            : <div className="scene-loading">Simülasyon backend’i bekleniyor</div>
            : <MapView grid={grid} robot={robot} stations={state?.stations ?? []} route={points} />}
          {view === '3d' && backendId && <div className="viewport-tools">
            <button className="icon-button" aria-label="Yakınlaştır" title="Yakınlaştır" onClick={() => setZoomStep(v => v + 1)}><Icon name="plus" /></button>
            <button className="icon-button" aria-label="Uzaklaştır" title="Uzaklaştır" onClick={() => setZoomStep(v => v - 1)}><Icon name="minus" /></button>
            <button className="icon-button" aria-label="Kamerayı sıfırla" title="Kamerayı sıfırla" onClick={resetCamera}><Icon name="reset" /></button>
          </div>}
        </div>
        <div className="scene-footer">
          {shift ? <small>Turuncu küp · Sarı forklift · Pembe yaya</small> : mobileArm ? <small>Üstten görünüm · Turuncu küp · Kesikli çizgi koridor eksenini gösterir</small> : view === '3d' && <><div className="camera-modes" aria-label="Kamera modu">
            {([['iso', 'İzometrik'], ['top', 'Üstten'], ['follow', 'Robot takibi'], ['free', 'Serbest']] as const).map(([mode, name]) =>
              <button key={mode} disabled={mode === 'follow' && robot.x === null} aria-pressed={cameraMode === mode}
                onClick={() => setCamera(mode)}>{name}</button>)}
          </div>
          <button className="quality-button" onClick={() => setQuality(value => value === 'high' ? 'low' : 'high')}>
            {quality === 'high' ? 'Yüksek kalite' : 'Düşük kalite'}
          </button>
          <select aria-label="İstasyona odaklan" value={focusId ?? ''} onChange={event => event.target.value ? selectStation(event.target.value) : resetCamera()}>
            <option value="">İstasyon odağı</option>
            {state?.stations.map(station => <option key={station.id} value={station.id}>{station.name}</option>)}
          </select></>}
          {!mobileArm && view === '2d' && <small>ROS doluluk haritası · map</small>}
        </div>
      </section>

      <aside className="inspector" ref={inspectorPanel} aria-label="Robot ve görev yönetimi">
        <header className="inspector-header"><span className="inspector-mark"><Icon name="robot" /></span>
          <div><h2>SmartDrive RevF1</h2><small>{labels[robot.status] ?? robot.status}</small></div>
          <span className="status-light"><i className={online ? 'online' : 'offline'} /></span>
        </header>
        <div className="panel-tabs" role="tablist" aria-label="Robot ve görev detayları">
          <button role="tab" aria-selected={inspector === 'tasks'} onClick={() => setInspector('tasks')}>Görev</button>
          <button role="tab" aria-selected={inspector === 'robot'} onClick={() => setInspector('robot')}>Telemetri</button>
          <button role="tab" aria-selected={inspector === 'health'} onClick={() => setInspector('health')}>Diagnostik</button>
        </div>
        <div className="inspector-body">
          {inspector === 'tasks' && <div className="task-card">
            <div className="section-title"><h3>Aktif görev</h3>{active && <code>#{shortId(active.id)}</code>}</div>
            {active ? <div className="active-task">
              <strong>{labels[active.state] ?? active.state}</strong>
              <div className="active-route"><span>{stationName(active.pickupStationId)}</span><Icon name="arrow" /><span>{stationName(active.dropoffStationId)}</span></div>
              {active.lastDistanceRemainingM !== null && <small>Kalan mesafe <b>{fmt(active.lastDistanceRemainingM)} m</b></small>}
              <div className="task-actions">
                {active.state === 'WAITING_FOR_LOAD' && <button className="primary" disabled={busy}
                  onClick={() => void act(`/api/missions/${active.id}/confirm-load`)}>Yüklemeyi onayla</button>}
                {active.state === 'WAITING_FOR_UNLOAD' && <button className="primary" disabled={busy}
                  onClick={() => void act(`/api/missions/${active.id}/confirm-unload`)}>Boşaltmayı onayla</button>}
                <button className="outline danger" disabled={busy} onClick={() => void act(`/api/missions/${active.id}/cancel`)}>Görevi iptal et</button>
              </div>
            </div> : <p className="task-idle"><Icon name="tasks" />Aktif taşıma görevi yok.</p>}
            <form className="mission-form" onSubmit={event => {
              event.preventDefault();
              void act('/api/missions', { pickupStationId: source,
                dropoffStationId: target, priority: shift ? 0 : priority }, crypto.randomUUID());
            }}>
              <h3>{mobileArm ? 'Otomatik kavrama ve teslimat' : 'Yeni taşıma görevi'}</h3>
              <label>Yükleme istasyonu<select disabled={shift} value={source} onChange={event => setPickup(event.target.value)}>
                {state?.stations.filter(station => shift || station.kind === 'pickup').map(station => <option key={station.id} value={station.id}>{station.name}</option>)}
              </select></label>
              <label>Teslimat istasyonu<select value={target} onChange={event => setDropoff(event.target.value)}>
                {state?.stations.filter(station => shift ? station.id !== source : station.kind === 'dropoff').map(station => <option key={station.id} value={station.id}>{station.name}</option>)}
              </select></label>
              {shift ? <small>Tek küp · Kaynak son teslimata göre belirlenir. İptal, sonraki bağlı işleri de iptal eder.</small> : <label>Öncelik <output>{priority}</output><input type="range" min="0" max="100" value={priority}
                onChange={event => setPriority(Number(event.target.value))} /></label>}
              <button className="primary" type="submit" disabled={busy || !state}><Icon name="plus" />Görev oluştur</button>
            </form>
          </div>}
          {inspector === 'robot' && <div className="telemetry-card">
            <div className="section-title"><h3>Robot telemetrisi</h3><button className="icon-button" aria-label="Robotu sahnede izle"
              disabled={mobileArm || view !== '3d' || robot.x === null} onClick={() => setCamera('follow')}><Icon name="focus" /></button></div>
            <dl className="telemetry">
              <div><dt>Konum X / Y</dt><dd>{robot.x === null || robot.y === null ? '—' : `${fmt(robot.x)} / ${fmt(robot.y)} m`}</dd></div>
              <div><dt>Yön</dt><dd>{robot.yaw === null ? '—' : `${fmt(robot.yaw)} rad`}</dd></div>
              <div><dt>Doğrusal hız</dt><dd>{robot.linearSpeedMps === null ? '—' : `${fmt(robot.linearSpeedMps)} m/s`}</dd></div>
              <div><dt>Açısal hız</dt><dd>{robot.angularSpeedRadps === null ? '—' : `${fmt(robot.angularSpeedRadps)} rad/s`}</dd></div>
              <div><dt>Batarya / akım</dt><dd>Mevcut değil</dd></div>
              <div><dt>Son telemetri</dt><dd>{time(robot.telemetryAt)}</dd></div>
            </dl>
          </div>}
          {inspector === 'health' && <div className="diagnostics-card">
            <h3>ROS diagnostik</h3>
            {diagnostics && Object.keys(diagnostics).length
              ? <dl className="diagnostics">{Object.entries(diagnostics).map(([name, value]) =>
                <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
              : <p className="empty">ROS diagnostik verisi bekleniyor.</p>}
          </div>}
        </div>
        <div className="arm-row"><span><Icon name="shield" />{robot.armed ? 'Gönderim etkin' : 'Gönderim kapalı'}</span>
          <button disabled={busy || !online} className={robot.armed ? 'outline danger' : 'outline'}
            onClick={() => void act(robot.armed ? '/api/robot/disarm' : '/api/robot/arm')}>
            {robot.armed ? 'Devre dışı bırak' : 'Robotu etkinleştir'}
          </button>
        </div>
      </aside>
    </main>

    <section className="records" ref={recordsPanel} aria-label="Operasyon kayıtları">
      <div className="records-header">
        <div className="panel-tabs" role="tablist" aria-label="Kayıt türü">
          <button role="tab" aria-selected={records === 'queue'} onClick={() => openRecords('queue')}>Kuyruk <span>{queued.length}</span></button>
          <button role="tab" aria-selected={records === 'history'} onClick={() => openRecords('history')}>Geçmiş <span>{finished.length}</span></button>
          <button role="tab" aria-selected={records === 'events'} onClick={() => openRecords('events')}>Olaylar</button>
        </div>
        <button className="icon-button" aria-label={recordsOpen ? 'Kayıtları daralt' : 'Kayıtları aç'} aria-expanded={recordsOpen}
          onClick={() => setRecordsOpen(value => !value)}><Icon name="down" /></button>
      </div>
      {recordsOpen && <div className="records-body">
        {records === 'events' ? <table><thead><tr><th>Olay</th><th>Görev</th><th>Açıklama</th><th>Zaman</th></tr></thead>
          <tbody>{state?.events.map(event => <tr key={event.id}><td>{event.type}</td><td>{event.missionId ? shortId(event.missionId) : '—'}</td><td>{event.message}</td><td>{time(event.at)}</td></tr>)}</tbody></table>
          : <table><thead><tr><th>Görev</th><th>Yükleme → Teslimat</th><th>Durum</th><th>{records === 'queue' ? 'Öncelik' : 'Süre'}</th><th>Oluşturma</th>{records === 'queue' && <th>İşlem</th>}</tr></thead>
            <tbody>{(records === 'queue' ? queued : history).map(mission => <tr key={mission.id}>
              <td><code>#{shortId(mission.id)}</code></td><td>{stationName(mission.pickupStationId)} → {stationName(mission.dropoffStationId)}</td>
              <td><span className={`status ${mission.state.toLowerCase()}`}>{labels[mission.state]}</span>{mission.failureReason && <small className="failure">{mission.failureReason}</small>}</td>
              <td>{records === 'queue' ? mission.priority : duration(mission)}</td><td>{time(mission.createdAt)}</td>
              {records === 'queue' && <td><button className="outline danger" disabled={busy}
                onClick={() => void act(`/api/missions/${mission.id}/cancel`)}>İptal</button></td>}
            </tr>)}</tbody></table>}
        {records === 'queue' && !queued.length && <p className="empty">Kuyruk boş.</p>}
        {records === 'history' && !history.length && <p className="empty">Sonlandırılmış görev yok.</p>}
        {records === 'events' && !state?.events.length && <p className="empty">Olay kaydı yok.</p>}
      </div>}
    </section>
  </div>;
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>);
