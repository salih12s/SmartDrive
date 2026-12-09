import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { HubConnectionBuilder, HubConnectionState } from '@microsoft/signalr';
import { MapView } from './MapView';
import { activeStates, duration, labels } from './types';
import type { Grid, Mission, Snapshot } from './types';
import './style.css';

const apiBase = import.meta.env.VITE_API_URL ?? '';
const fmt = (value: number | null, digits = 2) => value === null ? 'Mevcut değil' : value.toFixed(digits);
const time = (value: string | null) => value ? new Date(value).toLocaleString('tr-TR') : '—';
const shortId = (id: string) => id.slice(0, 8).toUpperCase();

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
      if (snapshot.mapAvailable) {
        const map = await request('/api/map') as Grid;
        setGrid(map);
      }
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

  const act = async (path: string, body?: unknown, idempotency?: string) => {
    setBusy(true); setError('');
    try { await request(path, 'POST', body ?? {}, idempotency); await refresh(); }
    catch (err) { setError(err instanceof Error ? err.message : 'İşlem başarısız.'); }
    finally { setBusy(false); }
  };

  const active = state?.missions.find(m => activeStates.has(m.state));
  const queued = state?.missions.filter(m => m.state === 'QUEUED') || [];
  const finished = state?.missions.filter(m => m.state === 'COMPLETED') || [];
  const online = state?.robot.status !== 'OFFLINE' && state?.robot.lastSeenAt &&
    Date.now() - new Date(state.robot.lastSeenAt).getTime() < 6500;
  const diagnostics = useMemo(() => {
    try { return state?.robot.diagnosticsJson ? JSON.parse(state.robot.diagnosticsJson) as Record<string, string> : null; }
    catch { return null; }
  }, [state?.robot.diagnosticsJson]);
  const stationName = (id: string) => state?.stations.find(s => s.id === id)?.name || id;

  if (!key) return <div className="auth-screen"><div className="auth-card">
    <div className="brand-mark">S<span>·</span>D</div>
    <p className="eyebrow">SAYDAM TEKNOLOJİ · SMARTDRIVE</p>
    <h1>Mission Control</h1>
    <p className="muted">RevF1 görev yönetimi ve canlı operatör paneli</p>
    <form onSubmit={event => { event.preventDefault(); sessionStorage.setItem('smartdrive-operator-key', draftKey); setKey(draftKey); }}>
      <label>Operatör API anahtarı<input type="password" value={draftKey} onChange={e => setDraftKey(e.target.value)} required minLength={24} autoComplete="off" /></label>
      <button type="submit" className="primary">Panele bağlan <span>→</span></button>
    </form>
    <small>Anahtar yalnız bu tarayıcı oturumunda tutulur. Fiziksel donanım yönetimi bu panelde etkin değildir.</small>
  </div></div>;

  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark">S<span>·</span>D</div><div><strong>SMARTDRIVE</strong><small>MISSION CONTROL</small></div></div>
      <nav><a className="selected" href="#overview">▦ <span>Genel bakış</span></a><a href="#missions">▤ <span>Görevler</span></a><a href="#telemetry">◉ <span>Telemetri</span></a><a href="#history">◷ <span>Geçmiş</span></a></nav>
      <div className="sidebar-bottom"><span className="micro-label">SİSTEM MODU</span><div className="mode"><span className="mode-icon">⬡</span><div><strong>{state?.backend?.toUpperCase() || '—'}</strong><small>Simülasyon backend</small></div></div><p>V1 · Tek RevF1 robotu</p></div>
    </aside>
    <main>
      <header className="topbar"><div><p className="eyebrow">OPERASYON MERKEZİ / REVF1</p><h1>Genel Bakış</h1></div><div className="header-actions"><span className={'connection ' + (online ? 'online' : 'offline')}><i />{online ? 'Robot bağlı' : 'Robot çevrimdışı'}</span><span className={'connection ' + (signal ? 'online' : 'offline')}><i />{signal ? 'Canlı bağlantı' : 'Yeniden bağlanıyor'}</span><button className="text-button" onClick={() => { sessionStorage.removeItem('smartdrive-operator-key'); setKey(''); setState(null); }}>Çıkış</button></div></header>
      {error && <div className="alert" role="alert">{error}</div>}
      <section id="overview" className="metrics">
        <div className="metric"><span>ROBOT DURUMU</span><strong>{labels[state?.robot.status || 'OFFLINE'] || state?.robot.status || 'Bekleniyor'}</strong><small>{state?.robot.armed ? 'Görev kabulüne açık' : 'Operatör etkinleştirmesi gerekiyor'}</small></div>
        <div className="metric"><span>AKTİF GÖREV</span><strong>{active ? shortId(active.id) : '—'}</strong><small>{active ? labels[active.state] : 'Şu anda görev yok'}</small></div>
        <div className="metric"><span>KUYRUKTA</span><strong>{queued.length.toString().padStart(2, '0')}</strong><small>Öncelik sırasına göre atanır</small></div>
        <div className="metric"><span>TAMAMLANAN</span><strong>{finished.length.toString().padStart(2, '0')}</strong><small>Kaydedilen görev geçmişi</small></div>
      </section>
      <div className="content-grid">
        <section className="card map-card"><div className="card-head"><div><span className="eyebrow">NAVİGASYON</span><h2>Fabrika haritası</h2></div><span className="pill">ROS /map · CANLI</span></div><MapView grid={grid} robot={state?.robot || { id:'', status:'OFFLINE', backend:'', armed:false, lastSeenAt:null, x:null, y:null, yaw:null, linearSpeedMps:null, angularSpeedRadps:null, routeJson:null, diagnosticsJson:null, telemetryAt:null }} stations={state?.stations || []} /><div className="map-foot"><span>Koordinat çerçevesi: <b>map</b></span><span>Son telemetri: <b>{time(state?.robot.telemetryAt || null)}</b></span></div></section>
        <section className="card task-card" id="missions"><div className="card-head"><div><span className="eyebrow">GÖREV AKIŞI</span><h2>Taşıma görevi</h2></div><span className="pill">TEK ROBOT</span></div>
          <form onSubmit={event => { event.preventDefault(); void act('/api/missions', { pickupStationId: pickup, dropoffStationId: dropoff, priority }, crypto.randomUUID()); }}>
            <label>Yükleme istasyonu<select value={pickup} onChange={e => setPickup(e.target.value)}>{state?.stations.filter(s => s.kind === 'pickup').map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
            <label>Teslimat istasyonu<select value={dropoff} onChange={e => setDropoff(e.target.value)}>{state?.stations.filter(s => s.kind === 'dropoff').map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
            <label>Öncelik <span className="field-value">{priority}</span><input type="range" min="0" max="100" value={priority} onChange={e => setPriority(Number(e.target.value))} /></label>
            <button className="primary" type="submit" disabled={busy || !state}>Görev oluştur <span>↗</span></button>
          </form>
          <div className="arm-row"><div><strong>Görev gönderimi</strong><small>Bağlantı sonrası elle etkinleştirilir.</small></div><button disabled={busy || !online} className={state?.robot.armed ? 'outline danger' : 'outline'} onClick={() => void act(state?.robot.armed ? '/api/robot/disarm' : '/api/robot/arm')}>{state?.robot.armed ? 'Devre dışı bırak' : 'Robotu etkinleştir'}</button></div>
          {active && <div className="active-task"><span className="eyebrow">AKTİF · {shortId(active.id)}</span><h3>{labels[active.state]}</h3><p>{stationName(active.pickupStationId)} <span>→</span> {stationName(active.dropoffStationId)}</p><div className="progress"><i style={{ width: active.state === 'WAITING_FOR_UNLOAD' ? '95%' : active.state === 'NAVIGATING_TO_DROPOFF' ? '65%' : active.state === 'WAITING_FOR_LOAD' ? '45%' : '20%' }} /></div><small>Nav2 kalan mesafe: {fmt(active.lastDistanceRemainingM)} m</small><div className="task-actions">{active.state === 'WAITING_FOR_LOAD' && <button className="primary" disabled={busy} onClick={() => void act(`/api/missions/${active.id}/confirm-load`)}>Yüklemeyi onayla</button>}{active.state === 'WAITING_FOR_UNLOAD' && <button className="primary" disabled={busy} onClick={() => void act(`/api/missions/${active.id}/confirm-unload`)}>Boşaltmayı onayla</button>}<button className="outline danger" disabled={busy} onClick={() => void act(`/api/missions/${active.id}/cancel`)}>Görevi iptal et</button></div></div>}
        </section>
        <section className="card queue-card"><div className="card-head"><div><span className="eyebrow">ÖNCELİK SIRASI</span><h2>Görev kuyruğu</h2></div><span className="count">{queued.length}</span></div>{queued.length ? <div className="queue-list">{queued.map((m: Mission) => <div className="queue-item" key={m.id}><div><strong>#{shortId(m.id)}</strong><small>{stationName(m.pickupStationId)} → {stationName(m.dropoffStationId)}</small></div><span className="priority">P{m.priority}</span><button className="icon-button" title="Kuyruktan çıkar" onClick={() => void act(`/api/missions/${m.id}/cancel`)}>×</button></div>)}</div> : <p className="empty">Kuyruk boş. Yeni görevler burada görünecek.</p>}</section>
        <section className="card telemetry-card" id="telemetry"><div className="card-head"><div><span className="eyebrow">ROS 2 / CANLI</span><h2>Robot telemetrisi</h2></div><span className="live-dot" /></div><div className="telemetry-grid"><div><span>Konum X / Y</span><strong>{fmt(state?.robot.x ?? null)} / {fmt(state?.robot.y ?? null)} m</strong></div><div><span>Yön</span><strong>{fmt(state?.robot.yaw ?? null)} rad</strong></div><div><span>Doğrusal hız</span><strong>{fmt(state?.robot.linearSpeedMps ?? null)} m/s</strong></div><div><span>Açısal hız</span><strong>{fmt(state?.robot.angularSpeedRadps ?? null)} rad/s</strong></div><div><span>Batarya / akım</span><strong>Mevcut değil</strong></div><div><span>Fiziksel donanım</span><strong>Doğrulanmadı</strong></div></div></section>
        <section className="card diagnostics-card"><div className="card-head"><div><span className="eyebrow">SAĞLIK VE OLAYLAR</span><h2>Diagnostik</h2></div></div>{diagnostics && Object.keys(diagnostics).length ? <div className="diagnostics">{Object.entries(diagnostics).slice(0, 12).map(([name, value]) => <div key={name}><span>{name}</span><strong>{value}</strong></div>)}</div> : <p className="empty">ROS diagnostik verisi mevcut değil.</p>}<h3>Son olaylar</h3><div className="event-list">{state?.events.slice(0, 5).map(event => <div key={event.id}><span>{event.type.replaceAll('_', ' ')}</span><small>{time(event.at)}</small></div>)}</div></section>
        <section className="card history-card" id="history"><div className="card-head"><div><span className="eyebrow">KAYITLAR</span><h2>Görev geçmişi</h2></div></div><div className="table-scroll"><table><thead><tr><th>Görev</th><th>Rota</th><th>Durum</th><th>Süre</th><th>Oluşturma</th></tr></thead><tbody>{state?.missions.filter(m => !activeStates.has(m.state) && m.state !== 'QUEUED').slice(0, 20).map(m => <tr key={m.id}><td>#{shortId(m.id)}</td><td>{stationName(m.pickupStationId)} → {stationName(m.dropoffStationId)}</td><td><span className={'status ' + m.state.toLowerCase()}>{labels[m.state]}</span>{m.failureReason && <small className="failure">{m.failureReason}</small>}</td><td>{duration(m)}</td><td>{time(m.createdAt)}</td></tr>)}</tbody></table></div>{!state?.missions.some(m => !activeStates.has(m.state) && m.state !== 'QUEUED') && <p className="empty">Henüz tamamlanan veya sonlandırılan görev yok.</p>}</section>
      </div>
      <footer>SMARTDRIVE MISSION CONTROL · V1 <span>Simülasyon kontrolü · Sertifikalı acil durdurma sistemi değildir</span></footer>
    </main>
  </div>;
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>);
