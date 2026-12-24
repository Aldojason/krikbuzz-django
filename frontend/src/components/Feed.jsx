import { ballSymbol } from '../scoring.js';
import { ballClass } from './Scoreboard.jsx';

export default function Feed({ model }) {
  const summary = model?.summaries[0];
  const balls = model?.balls || [];
  return (
    <>
      <h2 className="sr">Ball by ball</h2>
      {summary && (
        <article className="summary">
          <h3>{summary.team}: innings {summary.innings} summary</h3>
          <p>{summary.text}</p>
          <ul>{summary.highlights.map((line) => <li key={line}>{line}</li>)}</ul>
        </article>
      )}
      <ol className="feed" reversed>
        {balls.map((ball) => (
          <li key={ball.seq}>
            <span className="at">{ball.label}</span>
            <span className={ballClass(ballSymbol(ball))}>{ballSymbol(ball)}</span>
            <span>{ball.commentary || `${ball.bowler} to ${ball.striker}`}</span>
          </li>
        ))}
      </ol>
      {!balls.length && <p className="placeholder">Waiting for the first ball.</p>}
    </>
  );
}
