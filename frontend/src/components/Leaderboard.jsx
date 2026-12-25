import { useEffect, useState } from 'react';
import { Avatar, Icon, TopBar } from '../ui.jsx';

export default function Leaderboard({ matchId, session, call, version }) {
  const [scope, setScope] = useState('all');
  const [rows, setRows] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let stale = false;
    setError('');
    call(`/matches/${matchId}/leaderboard${scope === 'game' ? '?scope=game' : ''}`)
      .then((r) => { if (!stale) setRows(r.leaderboard); })
      .catch((e) => { if (!stale) setError(e.message); });
    return () => { stale = true; };
  }, [matchId, scope, version]); // eslint-disable-line react-hooks/exhaustive-deps

  const top = rows?.slice(0, 3) || [];
  const rest = rows?.slice(3, 30) || [];
  return (
    <>
      <TopBar title="Leaderboard"><span className="gold"><Icon name="trophy" /></span></TopBar>
      <div className="pills" role="group" aria-label="Which games to count">
        <button type="button" aria-pressed={scope === 'all'} onClick={() => { setRows(null); setScope('all'); }}>Overall</button>
        <button type="button" aria-pressed={scope === 'game'} onClick={() => { setRows(null); setScope('game'); }}>This match</button>
      </div>
      {error && <p className="msg bad pad" role="alert">{error}</p>}
      {rows === null && !error && <p className="muted pad">Loading…</p>}
      {rows?.length === 0 && <p className="muted pad">No predictions yet. <a href="#/predict">Make the first one.</a></p>}
      {top.length > 0 && (
        <ol className="podium">
          {top.map((r) => (
            <li key={r.userId} className={`p${r.rank}`}>
              <span className="crown" aria-hidden="true">♛</span>
              <Avatar name={r.name} size={r.rank === 1 ? 58 : 48} />
              <b>{r.name}</b><span>{r.points} pts</span>
              <span className="sr">rank {r.rank}</span>
            </li>
          ))}
        </ol>
      )}
      <ol className="ranks board-rows" start={4}>
        {rest.map((r) => (
          <li key={r.userId} className={r.userId === session?.user.id ? 'me' : ''}>
            <span className="pos">{r.rank}</span><Avatar name={r.name} size={30} />
            <span>{r.userId === session?.user.id ? 'You' : r.name}</span><b>{r.points} pts</b>
          </li>
        ))}
      </ol>
    </>
  );
}
