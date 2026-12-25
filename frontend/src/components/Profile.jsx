import { useEffect, useState } from 'react';
import { Icon, TopBar } from '../ui.jsx';

export default function Profile({ matchId, session, call, onLogout, onBell, notice, version }) {
  const [stats, setStats] = useState(null);
  useEffect(() => { call(`/matches/${matchId}/me`).then(setStats).catch(() => {}); }, [matchId, version]); // eslint-disable-line react-hooks/exhaustive-deps
  const { user } = session;
  return (
    <>
      <TopBar title="My Profile" />
      <div className="who">
        <span className="initial" aria-hidden="true">{user.name.charAt(0).toUpperCase()}</span>
        <h2>{user.name}</h2>
        <p className="muted">{user.email}</p>
      </div>
      <dl className="stats panel">
        <div><dt>Points</dt><dd>{stats ? stats.points : '–'}</dd></div>
        <div><dt>Rank</dt><dd>{stats?.rank ? `#${stats.rank}` : '–'}</dd></div>
        <div><dt>Predictions</dt><dd>{stats ? stats.predictions : '–'}</dd></div>
      </dl>
      <nav className="menu" aria-label="Profile">
        <a href="#/predict"><Icon name="list" /> My predictions <Icon name="next" size={18} /></a>
        <a href="#/leaderboard"><Icon name="trophy" /> Leaderboard <Icon name="next" size={18} /></a>
        <a href="#/chat"><Icon name="chat" /> Fan chat <Icon name="next" size={18} /></a>
        <button type="button" onClick={onBell}><Icon name="bell" /> Wicket alerts <Icon name="next" size={18} /></button>
        <button type="button" className="danger" onClick={onLogout}><Icon name="out" /> Log out <Icon name="next" size={18} /></button>
      </nav>
      <p className="msg pad" role="status">{notice}</p>
    </>
  );
}
