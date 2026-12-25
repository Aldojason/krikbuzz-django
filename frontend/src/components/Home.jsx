import { Flag, Icon, SHORT, Stadium, TopBar } from '../ui.jsx';
import { oversText } from '../scoring.js';

export default function Home({ model, matches, matchId, openMatch, onBell, notice }) {
  const s = model?.innings.at(-1);
  const scoreOf = (team) => {
    const innings = model?.innings.find((i) => i.battingTeam === team);
    return innings ? `${innings.runs}/${innings.wickets}` : 'Yet to bat';
  };
  return (
    <>
      <TopBar back={false} title={<>KRIKBUZZ <span className="accent">LIVE</span></>}>
        <button type="button" className="icon" aria-label="Turn on wicket alerts" onClick={onBell}><Icon name="bell" /></button>
      </TopBar>
      {notice && <p className="msg pad" role="status">{notice}</p>}
      <section className="hero">
        <Stadium batter />
        <div className="hero-text">
          <h2>India vs Australia</h2>
          <p>{s && s.overs !== 20 ? `${s.overs}-over match` : 'T20'}, simulated</p>
          <p><span className="live">LIVE</span></p>
          <button type="button" className="primary" onClick={() => openMatch('demo')}>View match →</button>
        </div>
      </section>

      <h2 className="section">Live matches</h2>
      <article className="panel versus-card">
        <span className="live small">LIVE</span>
        <div className="versus">
          {['India', 'Australia'].map((team, i) => (
            <div key={team} className="side" style={{ order: i * 2 }}>
              <Flag team={team} size={38} />
              <b>{SHORT[team]}</b>
              <span>{matchId === 'demo' && s ? scoreOf(team) : '–'}</span>
            </div>
          ))}
          <strong style={{ order: 1 }}>VS</strong>
        </div>
        <button type="button" className="link" onClick={() => openMatch('demo')}>View Centre →</button>
      </article>

      <h2 className="section">Practice match</h2>
      {matches.filter((m) => m.id !== 'demo').map((m) => (
        <button type="button" key={m.id} className="panel row-card" onClick={() => openMatch(m.id)}>
          <Flag team="India" size={34} />
          <span><b>IND vs AUS</b><small>Moves only when an admin bowls</small>
            {m.score && <small>{m.battingTeam} {m.score.runs}/{m.score.wickets} ({m.score.overs ?? oversText(0)})</small>}</span>
          <Flag team="Australia" size={34} />
        </button>
      ))}
    </>
  );
}
