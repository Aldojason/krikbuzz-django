import { oversText, runRate } from '../scoring.js';

export const ballClass = (s) => (s === 'W' ? 'ball wkt' : s === '4' ? 'ball four' : s === '6' ? 'ball six' : 'ball');

export default function Scoreboard({ model, error }) {
  const s = model?.innings.at(-1);
  if (!s) {
    return (
      <section id="board" className="board" aria-label="Scoreboard" aria-busy={!model && !error}>
        <p className="placeholder">{error || (model ? 'The match is about to start.' : 'Loading the scoreboard…')}</p>
      </section>
    );
  }
  const first = model.innings.length > 1 ? model.innings[0] : null;
  const legalInOver = s.legalBalls % 6 || (s.thisOver.length ? 6 : 0);
  const chase = model.result || (s.target ? `Need ${Math.max(0, s.target - s.runs)} from ${s.overs * 6 - s.legalBalls} balls` : `${s.overs}-over match`);
  const bowl = s.bowlers[s.bowler];
  const creases = [s.striker, s.nonStriker].filter(Boolean);

  return (
    <section id="board" className="board" aria-label="Scoreboard">
      <p className="team"><span>{s.battingTeam}</span>{first && <span>{first.battingTeam} {first.runs}/{first.wickets}</span>}</p>
      <p className="score">
        <b id="runs">{s.runs}/{s.wickets}</b>
        <span>{oversText(s.legalBalls)} overs</span>
        <span>RR {runRate(s.runs, s.legalBalls).toFixed(2)}</span>
      </p>
      <p className="chase">{chase}</p>
      <ol className="over" aria-label={`This over: ${s.thisOver.join(', ') || 'not started'}`}>
        {s.thisOver.map((x, i) => <li key={`${s.overRuns.length}-${i}`} className={`${ballClass(x)}${i === s.thisOver.length - 1 ? ' fresh' : ''}`}>{x}</li>)}
        {Array.from({ length: Math.max(0, 6 - legalInOver) }, (_, i) => <li key={`empty-${i}`} className="ball empty" aria-hidden="true" />)}
      </ol>
      <table className="crease">
        <thead><tr><th>Batting</th><td>R</td><td>B</td><td>4s</td><td>6s</td></tr></thead>
        <tbody>
          {creases.map((name, i) => {
            const b = s.batters[name] || { runs: 0, balls: 0, fours: 0, sixes: 0 };
            return (
              <tr key={name}>
                <th scope="row">{name}{i === 0 && !s.complete ? ' *' : ''}</th>
                <td>{b.runs}</td><td>{b.balls}</td><td>{b.fours}</td><td>{b.sixes}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p>{bowl ? `Bowling: ${s.bowler} ${bowl.wickets}/${bowl.runs} (${oversText(bowl.balls)})` : ''}</p>
    </section>
  );
}
