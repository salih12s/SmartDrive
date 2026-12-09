import { useEffect, useRef } from 'react';
import type { Grid, Robot, Station } from './types';

export function MapView({ grid, robot, stations, showRoute }: { grid: Grid | null; robot: Robot; stations: Station[]; showRoute: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const node = canvas.current;
    if (!node || !grid) return;
    const ctx = node.getContext('2d');
    if (!ctx) return;
    node.width = grid.width;
    node.height = grid.height;
    const pixels = ctx.createImageData(grid.width, grid.height);
    for (let y = 0; y < grid.height; y++) for (let x = 0; x < grid.width; x++) {
      const value = grid.data[y * grid.width + x];
      const shade = value < 0 ? [38, 52, 64] : value >= 65 ? [104, 122, 135] : [223, 233, 232];
      const index = ((grid.height - 1 - y) * grid.width + x) * 4;
      pixels.data[index] = shade[0]; pixels.data[index + 1] = shade[1];
      pixels.data[index + 2] = shade[2]; pixels.data[index + 3] = 255;
    }
    ctx.putImageData(pixels, 0, 0);
    const point = (x: number, y: number): [number, number] => [
      (x - grid.originX) / grid.resolution,
      grid.height - 1 - (y - grid.originY) / grid.resolution
    ];
    try {
      const route = robot.routeJson ? JSON.parse(robot.routeJson) as number[][] : [];
      if (showRoute && route.length > 1) {
        ctx.strokeStyle = '#00c9b3'; ctx.lineWidth = 2.5; ctx.beginPath();
        route.forEach(([x, y], i) => { const [px, py] = point(x, y); if (i) ctx.lineTo(px, py); else ctx.moveTo(px, py); });
        ctx.stroke();
      }
    } catch { /* A malformed route does not hide the map. */ }
    stations.forEach(station => {
      const [x, y] = point(station.x, station.y);
      ctx.fillStyle = station.kind === 'pickup' ? '#f1ae5a' : '#75aafa';
      ctx.beginPath(); ctx.arc(x, y, 3.5, 0, 2 * Math.PI); ctx.fill();
    });
    if (robot.x !== null && robot.y !== null && robot.yaw !== null) {
      const [x, y] = point(robot.x, robot.y);
      ctx.save(); ctx.translate(x, y); ctx.rotate(-robot.yaw);
      ctx.fillStyle = '#ff725e'; ctx.beginPath();
      ctx.moveTo(7, 0); ctx.lineTo(-5, -4.5); ctx.lineTo(-5, 4.5); ctx.closePath();
      ctx.fill(); ctx.restore();
    }
  }, [grid, robot, stations, showRoute]);
  return <div className="map-wrap">
    {grid ? <canvas ref={canvas} className="map-canvas" aria-label="Canlı ROS doluluk haritası" />
      : <div className="map-empty">ROS /map verisi bekleniyor. Harita üretilemiyorsa veri mevcut değil.</div>}
    <div className="map-legend"><span><i className="robot-dot" />Robot</span><span><i className="route-dot" />Aktif rota</span><span><i className="pickup-dot" />Yükleme</span><span><i className="dropoff-dot" />Teslimat</span></div>
  </div>;
}
