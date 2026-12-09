const paths = {
  cube: 'm12 2 9 5v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10',
  layout: 'M3 4h18v16H3z M8 4v16 M8 15h13',
  robot: 'M5 8h14v10H5z M2 11v4 M22 11v4 M12 4v4 M9 12h.01 M15 12h.01 M9 16h6',
  tasks: 'M8 5h12v16H4V5h4 M8 3h8v4H8z M8 12h8 M8 16h8',
  pulse: 'M2 12h5l3-7 4 14 3-7h5',
  clock: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 6v6l4 2',
  exit: 'M10 3H4v18h6 M9 12h12 M17 8l4 4-4 4',
  chevron: 'm14 6-6 6 6 6',
  down: 'm6 9 6 6 6-6',
  expand: 'M8 3H3v5 M16 3h5v5 M21 16v5h-5 M8 21H3v-5',
  close: 'm6 6 12 12 M18 6 6 18',
  plus: 'M5 12h14 M12 5v14',
  minus: 'M5 12h14',
  reset: 'M3 11a9 9 0 1 1 2 7 M3 4v7h7',
  focus: 'M8 3H3v5 M16 3h5v5 M21 16v5h-5 M8 21H3v-5 M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z',
  arrow: 'M4 12h16 M14 6l6 6-6 6',
  layers: 'm12 3 9 5-9 5-9-5z M3 12l9 5 9-5 M3 16l9 5 9-5',
  list: 'M8 6h13 M8 12h13 M8 18h13 M3 6h.01 M3 12h.01 M3 18h.01',
  shield: 'm12 2 8 3v6c0 5-3 8-8 11-5-3-8-6-8-11V5z M9 12l2 2 4-4',
};

export function Icon({ name }: { name: keyof typeof paths }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>;
}
