import { useCallback, useEffect, useState } from 'react';
import { BUCKETS } from '../scoring.js';
import { predictionWindow } from '../useMatch.js';
import { Avatar, Icon, TopBar } from '../ui.jsx';

export default function Predict({ matchId, model, session, call, needLogin, version, embedded = false }) {
  const [leaders, setLeaders] = useState(null);
  const [mine, setMine] = useState([]);
  const [message, setMessage] = useState({ text: '' });
  const w = predictionWindow(model);
  const pick = mine.find((p) => p.game === w.game && p.innings === w.innings && p.over === w.over);
  const s = model?.innings.at(-1);
  const team = !s ? 'the batting side' : w.innings === s.innings ? s.battingTeam : s.bowlingTeam;
  // Predictions lock when the next over's first ball is bowled, so count balls rather than guess a clock time.
  const ballsLeft = s && !s.complete && w.innings === s.innings ? 6 - (s.legalBalls % 6) : null;

  const load = useCallback(async () => {
    try {
      setLeaders((await call(`/matches/${matchId}/leaderboard`)).leaderboard);
      setMine(session ? (await call(`/matches/${matchId}/predictions/me`)).predictions : []);
    } catch (e) { setMessage({ text: e.message, bad: true }); }
  }, [matchId, session]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { load(); }, [version, load]);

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
      {!embedded && <TopBar title="Predictions"><a className="icon gold" href="#/leaderboard" aria-label="Leaderboard"><Icon name="trophy" /></a></TopBar>}
      <section className="panel">
        <div className="lead">
          <span className="gold"><Icon name="trophy" size={44} /></span>
          <div>
            <h2 id="predict-title">{w.open ? 'Predict the next over!' : 'Last over in play'}</h2>
            <p>{w.open ? `Over ${w.over}: how many runs will ${team} score?` : 'Predictions reopen for the next innings.'}</p>
          </div>
        </div>
        <div className="buckets" role="group" aria-labelledby="predict-title">
          {BUCKETS.map((b) => (
            <button key={b} type="button" data-bucket={b} disabled={!w.open || Boolean(pick)} aria-pressed={pick?.bucket === b} onClick={() => choose(b)}>
              {b.replace('-', '–')}<small>Runs</small>
            </button>
          ))}
        </div>
        <p className={`msg${message.bad ? ' bad' : ''}`} role="status">{message.text}</p>
      </section>

      <section className="panel center">
        <p className="closes"><span className="gold"><Icon name="clock" size={18} /></span> Prediction closes</p>
        <p className="countdown">{ballsLeft ? `after ${ballsLeft} more ${ballsLeft === 1 ? 'ball' : 'balls'}` : 'at the first ball'}</p>
      </section>

      <section className="panel">
        <h2>Your prediction</h2>
        {pick
          ? <p className="chosen"><Icon name="check" /> {pick.bucket.replace('-', '–')} Runs</p>
          : <p className="muted">{session ? 'Pick a range above.' : 'Log in to play.'}</p>}
        <p className="reward"><b>+10 points</b> if correct, +3 for the next range</p>
      </section>

      <section className="panel">
        <header><h2>Prediction leaderboard</h2><a href="#/leaderboard">See all →</a></header>
        <ol className="ranks">
          {leaders === null && <li className="muted">Loading…</li>}
          {leaders?.length === 0 && <li className="muted">No predictions yet. Make the first one.</li>}
          {leaders?.slice(0, 3).map((r) => (
            <li key={r.userId}><span className={`medal m${r.rank}`}>{r.rank}</span><Avatar name={r.name} size={28} /><span>{r.name}</span><b>{r.points} pts</b></li>
          ))}
        </ol>
      </section>

      {mine.length > 0 && (
        <section className="panel" id="my-picks">
          <h2>Your picks</h2>
          <ul className="ranks">
            {mine.slice(0, 6).map((p) => (
              <li key={`${p.game}-${p.innings}-${p.over}`}>
                <span>Innings {p.innings}, over {p.over}: {p.bucket}</span>
                <b>{p.points === null ? 'waiting' : p.actualRuns === null ? 'not bowled' : `${p.actualRuns} runs, +${p.points}`}</b>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
