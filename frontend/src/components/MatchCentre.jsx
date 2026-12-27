import { useState } from 'react';
import { ballSymbol, oversText, runRate } from '../scoring.js';
import { Flag, Icon, SHORT, Stadium, TopBar } from '../ui.jsx';
import Feed from './Feed.jsx';
import Predict from './Predict.jsx';
import Chat from './Chat.jsx';
import Scorecard from './Scorecard.jsx';

export const ballClass = (s) => (s === 'W' ? 'ball wkt' : s === '4' || s === '6' ? 'ball big' : 'ball');
const TABS = [['score', 'Score'], ['feed', 'Feed'], ['predict', 'Predict'], ['chat', 'Chat']];

function Side({ team, innings, batting, target }) {
  return (
    <div className="side">
      <Flag team={team} />
      <b>{SHORT[team] || team}</b>
      <span className="big-score" id={batting ? 'runs' : undefined}>{innings ? `${innings.runs}/${innings.wickets}` : 'Yet to bat'}</span>
      <small>{innings ? `${oversText(innings.legalBalls)} overs` : target ? `Target: ${target}` : ''}</small>
    </div>
  );
}

function Hero({ model, error }) {
  const s = model?.innings.at(-1);
  if (!s) return <section className="match-hero"><Stadium /><p className="hero-wait" role="status">{error || 'Loading the scoreboard…'}</p></section>;
  const inningsOf = (team) => model.innings.find((i) => i.battingTeam === team);
  const rate = runRate(s.runs, s.legalBalls);
  const projected = s.legalBalls ? Math.round(s.runs + (rate * (s.overs * 6 - s.legalBalls)) / 6) : null;
  const note = model.result || (s.target ? `Need ${Math.max(0, s.target - s.runs)} from ${s.overs * 6 - s.legalBalls} balls` : null);
  return (
    <section className="match-hero" aria-label="Scoreboard">
      <Stadium />
      <p className="kicker">{s.overs === 20 ? 'T20' : `${s.overs} overs`} simulation · innings {s.innings}</p>
      <div className="versus">
        {['India', 'Australia'].map((team, i) => (
          <div key={team} style={{ order: i * 2 }}>
            <Side team={team} innings={inningsOf(team)} batting={team === s.battingTeam} target={s.innings === 1 && team === s.bowlingTeam ? null : s.target} />
          </div>
        ))}
        <strong style={{ order: 1 }}>VS</strong>
      </div>
      <p className="rates">CRR: <b>{rate.toFixed(2)}</b>{!s.complete && !s.target && projected !== null && <> <i>|</i> Projected: <b>{projected}</b></>}</p>
      {note && <p className="note">{note}</p>}
    </section>
  );
}

function Score({ model, shared }) {
  const s = model?.innings.at(-1);
  const recent = (model?.balls || []).slice(0, 4);
  return (
    <>
      <section className="panel">
        <header><h2>Live commentary</h2><span className="dot">Live</span></header>
        <ul className="lines">
          {recent.map((b) => <li key={b.seq}><b>{b.label}</b><span>{b.commentary || `${b.bowler} to ${b.striker}`}</span></li>)}
          {!recent.length && <li>Waiting for the first ball.</li>}
        </ul>
      </section>
      {s && (
        <section className="panel">
          <h2>At the crease</h2>
          <table className="card">
            <thead><tr><th>Batter</th><th>R</th><th>B</th><th>4s</th><th>6s</th></tr></thead>
            <tbody>
              {[s.striker, s.nonStriker].filter(Boolean).map((name, i) => {
                const b = s.batters[name] || { runs: 0, balls: 0, fours: 0, sixes: 0 };
                return <tr key={name}><td>{name}{i === 0 && !s.complete ? ' *' : ''}</td><td>{b.runs}</td><td>{b.balls}</td><td>{b.fours}</td><td>{b.sixes}</td></tr>;
              })}
            </tbody>
          </table>
          {s.bowlers[s.bowler] && <p className="muted">Bowling: {s.bowler} {s.bowlers[s.bowler].wickets}/{s.bowlers[s.bowler].runs} ({oversText(s.bowlers[s.bowler].balls)})</p>}
        </section>
      )}
      <details className="panel"><summary>Full scorecard</summary><Scorecard {...shared} /></details>
    </>
  );
}

export default function MatchCentre({ tab, shared, error, chatProps, version }) {
  const { model, matchId } = shared;
  const s = model?.innings.at(-1);
  const over = s?.thisOver || [];
  // Wides and no-balls are shown but don't use up one of the six balls.
  const bowled = s ? s.legalBalls % 6 || (over.length ? 6 : 0) : 0;
  const [shareStatus, setShareStatus] = useState('');
  const [pipOpen, setPipOpen] = useState(tab !== 'chat');
  const [pipMinimized, setPipMinimized] = useState(false);
  const full = () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.())?.catch?.(() => { });
  const share = async () => {
    const url = new URL(location.href);
    url.hash = `#/match/${tab}`;
    url.searchParams.set('match', matchId);
    const data = { title: 'Krikbuzz Live', text: s ? `${s.battingTeam} ${s.runs}/${s.wickets} in the live match` : 'Follow this match live', url: url.href };
    try {
      if (navigator.share) await navigator.share(data);
      else {
        await navigator.clipboard.writeText(url.href);
        setShareStatus('Match link copied');
      }
    } catch (e) {
      if (e.name !== 'AbortError') setShareStatus('Could not share the match');
    }
  };
  return (
    <>
      <TopBar title={matchId === 'demo' ? 'Krikbuzz Live' : 'Practice match'}>
        {matchId === 'demo' && <span className="live">LIVE</span>}
        <button
          type="button"
          className={`icon voice-toggle${shared.voiceEnabled ? ' active' : ''}`}
          aria-label={shared.voiceEnabled ? 'Turn voice alerts off' : 'Turn voice alerts on'}
          aria-pressed={shared.voiceEnabled}
          title={shared.voiceEnabled ? 'Voice alerts on' : 'Voice alerts off'}
          onClick={shared.toggleVoice}
        ><Icon name="mic" /></button>
        {tab !== 'chat' && <button type="button" className="icon pip-toggle" aria-label={pipOpen ? 'Close floating chat' : 'Open floating chat'} aria-pressed={pipOpen} onClick={() => { setPipOpen((open) => !open); setPipMinimized(false); }}><Icon name="chat" /></button>}
        <button type="button" className="icon" aria-label="Share match" onClick={share}><Icon name="share" /></button>
        {document.fullscreenEnabled && <button type="button" className="icon" aria-label="Full screen" onClick={full}><Icon name="full" /></button>}
      </TopBar>
      {shareStatus && <p className="share-status" role="status">{shareStatus}</p>}
      <Hero model={model} error={error} />
      <section className="panel">
        <h2>Current over{s?.overRuns.length ? ` ${s.overRuns.length}` : ''}</h2>
        <ol className="over" aria-label={`This over: ${over.join(', ') || 'not started'}`}>
          {over.map((x, i) => <li key={`${s.overRuns.length}-${i}`} className={`${ballClass(x)} fresh`}>{x}</li>)}
          {Array.from({ length: 6 - bowled }, (_, i) => <li key={`e${i}`} className="ball empty" aria-hidden="true" />)}
        </ol>
        <p className="muted center">Runs this over: {s?.overRuns.at(-1) ?? 0}</p>
        <p className="muted center">Last 6 deliveries</p>
      </section>
      <nav className="tabs" aria-label="Match sections">
        {TABS.map(([id, label]) => <a key={id} href={`#/match/${id}`} aria-current={tab === id ? 'page' : undefined}>{label}</a>)}
      </nav>
      {tab === 'score' && <Score model={model} shared={shared} />}
      {tab === 'feed' && <section className="panel"><Feed model={model} /></section>}
      {tab === 'predict' && <Predict {...shared} version={version} embedded />}
      {tab === 'chat' && <section className="panel"><Chat {...chatProps} /></section>}
      {tab !== 'chat' && pipOpen && (
        <aside className={`match-pip${pipMinimized ? ' minimized' : ''}`} aria-label="Live match chat">
          <header className="pip-header">
            <div><span className="live-dot" /><b>Fan chat</b></div>
            <div>
              <button type="button" className="icon" aria-label={pipMinimized ? 'Expand chat' : 'Minimize chat'} onClick={() => setPipMinimized((value) => !value)}>{pipMinimized ? '+' : '−'}</button>
              <button type="button" className="icon" aria-label="Close chat" onClick={() => setPipOpen(false)}>×</button>
            </div>
          </header>
          {!pipMinimized && (
            <div className="pip-body">
              <Chat {...chatProps} />
            </div>
          )}
        </aside>
      )}
    </>
  );
}
