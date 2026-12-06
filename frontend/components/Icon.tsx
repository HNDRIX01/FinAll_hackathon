// Inclusion icon set: authored 24px line icons, one stroke weight (1.75) and round joins.
// Decorative by default (aria-hidden); pass `label` when an icon carries meaning on its own.

const PATHS = {
  home: ["M3 10.5 12 3l9 7.5", "M5 9.5V20h5v-6h4v6h5V9.5"],
  send: ["M7 17 17 7", "M9 7h8v8"],
  receive: ["M17 7 7 17", "M15 17H7V9"],
  save: ["M7.5 4h9", "M8.5 4v2.4C6.4 7.5 5 9.6 5 12v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6c0-2.4-1.4-4.5-3.5-5.6V4", "M10 12.5h4"],
  missions: ["M5.5 21V4", "M5.5 4.5h11.5l-2.2 4 2.2 4H5.5"],
  progress: ["M12 20.5v-8", "M12 12.5c0-4 2.8-6.5 7-6.5 0 4-2.8 6.5-7 6.5Z", "M12 15c0-3.2-2.4-5.5-6.5-5.5 0 3.2 2.4 5.5 6.5 5.5Z"],
  user: ["M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z", "M4.5 20.5c1.4-3.6 4.2-5.5 7.5-5.5s6.1 1.9 7.5 5.5"],
  check: ["M5 12.5 10 17.5 19 7"],
  alert: ["M12 4 2.8 19.5h18.4Z", "M12 10v4.2", "M12 17v.3"],
  info: ["M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z", "M12 11v5", "M12 7.8v.2"],
  x: ["M6.5 6.5l11 11", "M17.5 6.5l-11 11"],
  chevronRight: ["M9.5 5.5 16 12l-6.5 6.5"],
  chevronLeft: ["M14.5 5.5 8 12l6.5 6.5"],
  chevronDown: ["M5.5 9.5 12 16l6.5-6.5"],
  star: ["M12 3.8l2.5 5.1 5.6.8-4.05 3.95.95 5.6L12 16.6l-5 2.65.95-5.6L3.9 9.7l5.6-.8Z"],
  clock: ["M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z", "M12 7.5V12l3 2"],
  lock: ["M6 11h12v9.5H6Z", "M8.5 11V8.2a3.5 3.5 0 0 1 7 0V11"],
  search: ["M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13Z", "M15.5 15.5 20 20"],
  logout: ["M10 4.5H5v15h5", "M14.5 8l4 4-4 4", "M18.5 12H9"],
  book: ["M4 5.5c2.6-1 5.4-1 8 .6 2.6-1.6 5.4-1.6 8-.6v13.4c-2.6-1-5.4-1-8 .6-2.6-1.6-5.4-1.6-8-.6Z", "M12 6.1v13.5"],
  shield: ["M12 3 5 6v5.5c0 4.3 3 7.6 7 9.5 4-1.9 7-5.2 7-9.5V6Z", "M9 12l2 2 4-4"],
  file: ["M7 3h7l5 5v13H7Z", "M14 3v5h5", "M10 13h6", "M10 17h6"],
  plus: ["M12 5v14", "M5 12h14"],
  arrowRight: ["M5 12h14", "M13 6l6 6-6 6"],
  repeat: ["M4 12a8 8 0 0 1 13.7-5.6L20 8.5", "M20 4v4.5h-4.5", "M20 12a8 8 0 0 1-13.7 5.6L4 15.5", "M4 20v-4.5h4.5"],
  history: ["M3.5 12a8.5 8.5 0 1 0 2.6-6.1", "M3.5 4.5V9H8", "M12 7.5V12l3 2"],
  upload: ["M12 15V4.5", "M7.5 9 12 4.5 16.5 9", "M4.5 14.5v5h15v-5"],
  camera: ["M4 8h3.2l1.6-2.5h6.4L16.8 8H20v11H4Z", "M12 16.8a3.3 3.3 0 1 0 0-6.6 3.3 3.3 0 0 0 0 6.6Z"],
  truck: ["M3 6.5h11v9H3Z", "M14 9.5h4l3 3.2v2.8h-7", "M7 19a1.6 1.6 0 1 0 0-3.2A1.6 1.6 0 0 0 7 19Z", "M17 19a1.6 1.6 0 1 0 0-3.2 1.6 1.6 0 0 0 0 3.2Z"],
  receipt: ["M6 3h12v18l-3-2-3 2-3-2-3 2Z", "M9 8h6", "M9 12h6", "M9 16h3"],
  gift: ["M4 9.5h16v3.5H4Z", "M5.5 13v7.5h13V13", "M12 9.5v11", "M12 9.5C10.2 5.8 6.6 5.9 7 8.3c.3 1.4 5 1.2 5 1.2Z", "M12 9.5c1.8-3.7 5.4-3.6 5-1.2-.3 1.4-5 1.2-5 1.2Z"],
  pencil: ["M15.5 5.5l3 3L8.5 18.5h-3v-3Z", "M13.5 7.5l3 3"],
  eye: ["M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z", "M12 14.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z"],
  wallet: ["M4 7.5h14.5a1.5 1.5 0 0 1 1.5 1.5v9.5a1.5 1.5 0 0 1-1.5 1.5H4Z", "M4 7.5V6A1.5 1.5 0 0 1 5.5 4.5H16v3", "M15.5 13.75h1"],
  notebook: ["M6 3.5h12v17H6Z", "M9 3.5v17", "M12 8h3.5", "M12 11.5h3.5"],
  mic: ["M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3Z", "M5.5 11a6.5 6.5 0 0 0 13 0", "M12 17.5V21"],
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 20, label, className = "", strokeWidth = 1.75 }: {
  name: IconName; size?: number; label?: string; className?: string; strokeWidth?: number;
}) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={strokeWidth}
      strokeLinecap="round" strokeLinejoin="round" className={`shrink-0 ${className}`}
      role={label ? "img" : undefined} aria-label={label} aria-hidden={label ? undefined : true} focusable="false">
      {PATHS[name].map((d) => <path key={d} d={d} />)}
    </svg>
  );
}
