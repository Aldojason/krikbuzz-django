import { useState } from 'react';
import { oversText } from '../scoring.js';

const howOut = (o) => (!o ? 'not out' : o.type === 'bowled' ? `b ${o.bowler}` : o.type === 'caught' ? `c ${o.fielder} b ${o.bowler}`
  : o.type === 'lbw' ? `lbw b ${o.bowler}` : o.type === 'stumped' ? `st ${o.fielder} b ${o.bowler}` : `run out (${o.fielder})`);

function Table({ label, heads, rows }) {
  return (
    <div className="scroll">
      <table className="card">
        <thead><tr><th>{label}</th>{heads.map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>
          {rows.map(([name, note, ...cells]) => (
            <tr key={name}><td>{name}{note && <small>{note}</small>}</td>{cells.map((c, i) => <td key={i}>{c}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Scorecard({ matchId, model, session, call, needLogin }) {
  const [message, setMessage] = useState({ text: '' });

  const alerts = async () => {
    if (!session) return needLogin();
    try {
      if ((await Notification.requestPermission()) !== 'granted') throw new Error('Notifications are blocked. Allow them in your browser settings.');
      const { publicKey } = await call('/push/key');
      const registration = await navigator.serviceWorker.ready;
      const subscription = await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: publicKey });
      await call(`/matches/${matchId}/push`, { subscription });
      setMessage({ text: 'Wicket alerts are on for this match.' });
    } catch (e) { setMessage({ text: e.message, bad: true }); }
  };

  const innings = [...(model?.innings || [])].reverse();
  return (
    <>
      <h2 className="sr">Scorecard</h2>
      {'PushManager' in window && <button type="button" id="alerts" onClick={alerts}>Turn on wicket alerts</button>}
      <p className={`msg${message.bad ? ' bad' : ''}`} role="status">{message.text}</p>
      {!innings.length && <p className="placeholder">No balls bowled yet.</p>}
      {innings.map((s) => (
        <div key={s.innings}>
          <h3>{s.battingTeam} {s.runs}/{s.wickets} ({oversText(s.legalBalls)})</h3>
          <Table label="Batter" heads={['R', 'B', '4s', '6s']}
            rows={s.order.map((n) => { const b = s.batters[n]; return [n, howOut(b.out), b.runs, b.balls, b.fours, b.sixes]; })} />
          <p>Extras {Object.values(s.extras).reduce((a, b) => a + b, 0)} (wides {s.extras.wide}, no-balls {s.extras.noball}, byes {s.extras.bye}, leg byes {s.extras.legbye})</p>
          <Table label="Bowler" heads={['O', 'R', 'W']} rows={Object.entries(s.bowlers).map(([n, b]) => [n, null, oversText(b.balls), b.runs, b.wickets])} />
        </div>
      ))}
    </>
  );
}
