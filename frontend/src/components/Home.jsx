import { Flag, Icon, SHORT, TopBar } from '../ui.jsx';
import { oversText } from '../scoring.js';
import stadiumImage from '../assets/stadium.jpg';
import blendImage from '../assets/blend.jpg';

export default function Home({ model, matches, matchId, openMatch, onBell, notice }) {
  const s = model?.innings.at(-1);
  const scoreOf = (team) => {
    const innings = model?.innings.find((i) => i.battingTeam === team);
    return innings ? `${innings.runs}/${innings.wickets}` : 'Yet to bat';
  };
  const practiceMatches = matches.filter((m) => m.id !== 'demo');
  return (
    <div className="home-page">
      <TopBar back={false} title={<>KRIKBUZZ <span className="accent">LIVE</span></>}>
        <button type="button" className="icon" aria-label="Turn on wicket alerts" onClick={onBell}><Icon name="bell" /></button>
      </TopBar>
      {notice && <p className="msg pad" role="status">{notice}</p>}
      <section
        className="home-hero"
        style={{ backgroundImage: `url(${stadiumImage})` }}
        aria-label="Cricket stadium"
      >
        <img className="hero-blend" src={blendImage} alt="" aria-hidden="true" />
        <div className="hero-content">
          <div className="hero-kicker"><span className="hero-format">{s && s.overs !== 20 ? `${s.overs}-over match` : 'T20'}, simulated</span></div>
          <div className="hero-title">
            <span>LIVE CRICKET</span>
            <h2>India <span>vs</span> Australia</h2>
            <p>Ball-by-ball action from the stadium.</p>
            <button type="button" className="primary hero-button" onClick={() => openMatch('demo')}>View match →</button>
          </div>
          <div className="hero-bottom"><span><i className="live-dot" />LIVE NOW</span><span>IND vs AUS</span></div>
        </div>
      </section>

      <section className="home-section live-section">
        <div className="home-section-heading"><div><span className="section-eyebrow">WATCH NOW</span><h2>Live matches</h2></div></div>
        <article className="panel home-match-card">
          <div className="match-card-heading"><span>INTERNATIONAL</span><span className="match-live-status"><i className="live-dot" />LIVE</span></div>
          <div className="home-versus">
            {['India', 'Australia'].map((team, i) => (
              <div key={team} className="home-team" style={{ order: i * 2 }}>
                <Flag team={team} size={38} />
                <b>{SHORT[team]}</b>
                <span className="team-short">{team}</span>
                <strong>{matchId === 'demo' && s ? scoreOf(team) : '–'}</strong>
                {team === s?.battingTeam && <span className="batting-label">BATTING</span>}
              </div>
            ))}
            <div className="versus-center" style={{ order: 1 }}><span>VS</span><i className="versus-line" /><small>T20</small></div>
          </div>
          <div className="match-score-info">
            <span><small>INNINGS</small><b>{s?.innings || 1}</b></span>
            <span><small>OVERS</small><b>{s ? `${s.overs || 20}.0` : '–'}</b></span>
            <span><small>STATUS</small><b>LIVE</b></span>
          </div>
          <button type="button" className="primary match-action" onClick={() => openMatch('demo')}>View Centre →</button>
        </article>
      </section>

      <section className="home-section practice-section">
        <div className="home-section-heading"><div><span className="section-eyebrow">OTHER GAMES</span><h2>Practice match</h2></div></div>
        <div className="practice-list">
          {practiceMatches.map((m) => (
            <button type="button" key={m.id} className="panel practice-card" onClick={() => openMatch(m.id)}>
              <div className="practice-team"><Flag team="India" size={34} /><b>IND</b></div>
              <span className="practice-details"><strong>IND vs AUS</strong><small>Moves only when an admin bowls</small>
                {m.score && <small>{m.battingTeam} {m.score.runs}/{m.score.wickets} ({m.score.overs ?? oversText(0)})</small>}</span>
              <div className="practice-team"><Flag team="Australia" size={34} /><b>AUS</b></div>
            </button>
          ))}
          {!practiceMatches.length && <p className="panel empty-matches"><strong>No practice matches</strong><span>The admin-controlled match will appear here.</span></p>}
        </div>
      </section>
      <footer className="home-footer"><span>KRIKBUZZ LIVE</span><p>Every ball, every moment.</p></footer>
    </div>
  );
}
