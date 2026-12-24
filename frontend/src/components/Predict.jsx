import { useCallback, useEffect, useState } from 'react';
import { BUCKETS } from '../scoring.js';
import { predictionWindow } from '../useMatch.js';

export default function Predict({ matchId, model, session, call, needLogin, active, version }) {
  const [leaders, setLeaders] = useState(null);
  const [mine, setMine] = useState([]);
  const [message, setMessage] = useState({ text: '' });
  const w = predictionWindow(model);
  const pick = mine.find((p) => p.game === w.game && p.innings === w.innings && p.over === w.over);

  const load = useCallback(async () => {
    try {
      setLeaders((await call(`/matches/${matchId}/leaderboard`)).leaderboard);
      setMine(session ? (await call(`/matches/${matchId}/predictions/me`)).predictions : []);
    } catch (e) { setMessage({ text: e.message, bad: true }); }
  }, [matchId, session]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { if (active) load(); }, [active, version, load]);

  const choose = async (bucket) => {
    if (!session) return needLogin();
    try {
      await call(`/matches/${matchId}/predictions`, { innings: w.innings, over: w.over, bucket });
      setMessage({ text: `Locked in ${bucket} for over ${w.over}.` });
    } catch (e) { setMessage({ text: e.message, bad: true }); }
    load();
  };

  return (
    <>
      <h2 id="predict-title">{w.open ? `Predict over ${w.over}, innings ${w.innings}` : 'Last over in play'}</h2>
      <p className="muted">10 points for the right range, 3 for the one next to it. Locks on the first ball of the over.</p>
      <div className="buckets" role="group" aria-labelledby="predict-title">
        {BUCKETS.map((b) => (
          <button key={b} type="button" data-bucket={b} disabled={!w.open || Boolean(pick)} aria-pressed={pick?.bucket === b} onClick={() => choose(b)}>
            {b.replace('-', '–')} <small>runs</small>
          </button>
        ))}
      </div>
      <p className={`msg${message.bad ? ' bad' : ''}`} role="status">{message.text}</p>

      <h2>Leaderboard</h2>
      <ol className="rows">
        {leaders === null && <li className="muted">Loading…</li>}
        {leaders?.length === 0 && <li className="muted">No predictions yet. Make the first one.</li>}
        {leaders?.slice(0, 20).map((r) => (
          <li key={r.userId} className={r.userId === session?.user.id ? 'me' : ''}><span>{r.rank}. {r.name}</span><span>{r.points} pts</span></li>
        ))}
      </ol>

      <h2>Your picks</h2>
      <ul className="rows">
        {!mine.length && <li className="muted">{session ? 'You have not picked yet.' : 'Log in to play.'}</li>}
        {mine.slice(0, 8).map((p) => (
          <li key={`${p.game}-${p.innings}-${p.over}`}>
            <span>Innings {p.innings}, over {p.over}: {p.bucket}</span>
            <span>{p.points === null ? 'waiting' : p.actualRuns === null ? 'not bowled' : `${p.actualRuns} runs, +${p.points}`}</span>
          </li>
        ))}
      </ul>
    </>
  );
}
