import brandLogo from './assets/Krikbuzz Live Sports Logo.png';

// Shared pieces: icons, flags and artwork. All drawn here, so there are no third-party images to license.
const PATHS = {
  home: 'M3 11 12 3l9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z',
  trophy: 'M7 4h10v4a5 5 0 0 1-10 0zM7 6H4a3 3 0 0 0 3 4M17 6h3a3 3 0 0 1-3 4M12 13v4M8 20h8M9 17h6',
  ask: 'M12 3a9 8 0 1 1-4 15l-5 2 2-4a8 8 0 0 1 7-13zM9.500 9a2.500 2.500 0 1 1 3 2.500v1M12.500 15h.01',
  chat: 'M12 4a9 7.500 0 1 1-4 14.200L3 20l1.500-4A7.500 7.500 0 0 1 12 4z',
  user: 'M12 4a4 4 0 1 1 0 8 4 4 0 0 1 0-8zM4 21a8 7 0 0 1 16 0',
  bell: 'M6 17v-6a6 6 0 0 1 12 0v6l2 1H4zM10 21h4',
  back: 'M15 5l-7 7 7 7',
  next: 'M9 5l7 7-7 7',
  full: 'M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5',
  send: 'M4 4l17 8-17 8 3-8zM7 12h8',
  mic: 'M12 3a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3zM5 11a7 7 0 0 0 14 0M12 18v3',
  share: 'M12 3v12M8 7l4-4 4 4M5 12v8h14v-8',
  clock: 'M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18zM12 7v5l3 2',
  check: 'M5 12l5 5 9-10',
  out: 'M10 4H5v16h5M14 8l4 4-4 4M18 12H9',
  list: 'M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01',
};

export function Icon({ name, size = 22 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}

export const SHORT = { India: 'IND', Australia: 'AUS' };

export function Flag({ team, size = 46 }) {
  return (
    <svg className="flag" width={size} height={size} viewBox="0 0 48 48" role="img" aria-label={`${team} flag`}>
      {team === 'India' ? (
        <>
          <path fill="#ff9933" d="M0 0h48v16H0z" /><path fill="#fff" d="M0 16h48v16H0z" /><path fill="#138808" d="M0 32h48v16H0z" />
          <circle cx="24" cy="24" r="6" fill="none" stroke="#000080" strokeWidth="1.4" />
          <path stroke="#000080" strokeWidth=".7" d="M18 24h12M24 18v12M19.800 19.800l8.400 8.400M28.200 19.800l-8.400 8.400" />
        </>
      ) : team === 'Australia' ? (
        <>
          <path fill="#012169" d="M0 0h48v48H0z" />
          <path stroke="#fff" strokeWidth="4" d="M0 0l22 20M22 0L0 20" /><path stroke="#c8102e" strokeWidth="1.600" d="M0 0l22 20M22 0L0 20" />
          <path stroke="#fff" strokeWidth="7" d="M11 0v20M0 10h22" /><path stroke="#c8102e" strokeWidth="4" d="M11 0v20M0 10h22" />
          <g fill="#fff"><circle cx="11" cy="35" r="4" /><circle cx="35" cy="9" r="2.200" /><circle cx="29" cy="21" r="2.200" /><circle cx="41" cy="19" r="2.200" /><circle cx="35" cy="39" r="2.600" /></g>
        </>
      ) : <path fill="#2b4a63" d="M0 0h48v48H0z" />}
    </svg>
  );
}

/** Floodlit ground, with a batter in silhouette when asked for. */
export function Stadium({ batter = false }) {
  const lamps = (x) => [0, 1, 2].flatMap((row) => [0, 1, 2, 3, 4].map((col) => <circle key={`${x}-${row}-${col}`} cx={x + col * 9} cy={22 + row * 8} r="2.400" />));
  return (
    <svg className="stadium" viewBox="0 0 400 240" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#061634" /><stop offset="1" stopColor="#0e3a6e" /></linearGradient>
        <radialGradient id="glow"><stop offset="0" stopColor="#bfe0ff" stopOpacity=".75" /><stop offset="1" stopColor="#bfe0ff" stopOpacity="0" /></radialGradient>
        <linearGradient id="turf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#15604a" /><stop offset="1" stopColor="#08211c" /></linearGradient>
      </defs>
      <path fill="url(#sky)" d="M0 0h400v240H0z" />
      <circle cx="42" cy="30" r="62" fill="url(#glow)" /><circle cx="350" cy="30" r="62" fill="url(#glow)" />
      <g fill="#eef7ff">{lamps(24)}{lamps(332)}</g>
      <path fill="#0a2040" d="M0 118Q200 76 400 118v42H0z" />
      <path stroke="#3d6ea8" strokeWidth="3" strokeDasharray="2 6" fill="none" d="M0 128Q200 90 400 128M0 141Q200 108 400 141" />
      <ellipse cx="200" cy="225" rx="300" ry="78" fill="url(#turf)" />
      <path fill="#b9a26a" opacity=".55" d="M184 164h32l18 76h-68z" />
      {batter && (
        <g transform="translate(262 30)">
          <path fill="#d9b98a" d="M87 2l13 5-30 92-13-4z" /><path stroke="#20150c" strokeWidth="6" strokeLinecap="round" d="M63 97l-9 26" />
          <path fill="#1668d8" d="M22 82q22-18 44 0l12 46-14 8-6-22-2 46H18l-4-52-14 20-9-9z" />
          <path fill="#0d4aa3" d="M18 160h38l8 60H46l-9-40-7 40H10z" />
          <circle cx="40" cy="55" r="20" fill="#b9825a" /><path fill="#0b3d91" d="M19 54a21 22 0 0 1 42 0l9 3-9 4H19z" />
          <path stroke="#cfd8e3" strokeWidth="2.200" fill="none" d="M26 62h34M28 70h30M44 60v14M55 60v12" />
          <circle cx="55" cy="122" r="9" fill="#e8eef5" />
        </g>
      )}
    </svg>
  );
}

export function Robot() {
  return (
    <svg className="robot" width="110" height="100" viewBox="0 0 110 100" aria-hidden="true">
      <path stroke="#7ec8ff" strokeWidth="3" d="M55 16V6" /><circle cx="55" cy="6" r="5" fill="#19e68c" />
      <rect x="22" y="16" width="66" height="46" rx="22" fill="#eaf4ff" /><rect x="31" y="27" width="48" height="24" rx="12" fill="#0a1830" />
      <circle cx="44" cy="39" r="5" fill="#3fd0ff" /><circle cx="66" cy="39" r="5" fill="#3fd0ff" />
      <rect x="12" y="32" width="10" height="16" rx="5" fill="#4aa8ff" /><rect x="88" y="32" width="10" height="16" rx="5" fill="#4aa8ff" />
      <path fill="#cfe4fb" d="M34 66h42l7 28H27z" /><circle cx="55" cy="79" r="7" fill="#19e68c" />
    </svg>
  );
}

const TINTS = ['#d98a1f', '#2f7de1', '#8b5cf6', '#e0486b', '#0ea58a', '#c2642b'];
export function Avatar({ name, size = 36 }) {
  const tint = TINTS[[...name].reduce((t, c) => t + c.charCodeAt(0), 0) % TINTS.length];
  return (
    <svg className="avatar" width={size} height={size} viewBox="0 0 40 40" aria-hidden="true">
      <circle cx="20" cy="20" r="20" fill={tint} />
      <text x="20" y="26" textAnchor="middle" fill="#fff" fontSize="17" fontWeight="700">{name.trim().charAt(0).toUpperCase()}</text>
    </svg>
  );
}

export function TopBar({ title, back = true, children }) {
  return (
    <header className="topbar">
      {back && <button type="button" className="icon" aria-label="Back" onClick={() => (history.length > 1 ? history.back() : (location.hash = '#/home'))}><Icon name="back" /></button>}
      <h1 className="brand-title"><img className="brand-logo" src={brandLogo} alt={typeof title === 'string' ? title : 'Krikbuzz Live'} /></h1>
      <div className="actions">{children}</div>
    </header>
  );
}
