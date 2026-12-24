import { useEffect, useState } from 'react';
import { api, store } from './api.js';
import { useMatch } from './useMatch.js';
import AuthDialog from './components/AuthDialog.jsx';
import Scoreboard from './components/Scoreboard.jsx';
import Feed from './components/Feed.jsx';
import Predict from './components/Predict.jsx';
import Chat from './components/Chat.jsx';
import Ask from './components/Ask.jsx';
import Scorecard from './components/Scorecard.jsx';

const TABS = [['feed', 'Balls'], ['predict', 'Predict'], ['chat', 'Chat'], ['ask', 'Ask'], ['card', 'Card']];
const wide = matchMedia('(min-width: 900px)');

export default function App() {
  const matchId = new URLSearchParams(location.search).get('match') || 'demo';
  const [session, setSession] = useState(() => store.get('kb-session'));
  const [authOpen, setAuthOpen] = useState(false);
  const [isWide, setWide] = useState(wide.matches);
  const [picked, setTab] = useState(wide.matches ? 'chat' : 'feed');
  const [matches, setMatches] = useState([{ id: matchId }]);
  const { model, conn, chat, addChat, boardVersion, announce, error } = useMatch(matchId);
  // Wide screens always show the feed on the left, so the side panel needs another tab.
  const tab = isWide && picked === 'feed' ? 'chat' : picked;

  useEffect(() => { api('/matches').then((r) => setMatches(r.matches)).catch(() => {}); }, []);
  useEffect(() => {
    const change = () => setWide(wide.matches);
    wide.addEventListener('change', change);
    return () => wide.removeEventListener('change', change);
  }, []);

  const login = (next) => { setSession(next); store.set('kb-session', next); };
  const needLogin = () => setAuthOpen(true);
  /** An API call as the current user; an expired session asks to log in again. */
  const call = async (path, body) => {
    try {
      return await api(path, { body, token: session?.token });
    } catch (e) {
      if (e.status === 401 && session) { login(null); needLogin(); }
      throw e;
    }
  };

  const keys = (event) => {
    const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
    if (!step) return;
    const visible = TABS.map(([id]) => id).filter((id) => !(isWide && id === 'feed'));
    const next = visible[(visible.indexOf(tab) + step + visible.length) % visible.length];
    setTab(next);
    document.getElementById(`t-${next}`).focus();
  };
  const panel = (id) => ({ id: `p-${id}`, role: 'tabpanel', 'aria-labelledby': `t-${id}`, tabIndex: 0, hidden: tab !== id });
  const shared = { matchId, model, session, call, needLogin };

  return (
    <>
      <a className="skip" href="#main">Skip to match</a>
      <header className="top">
        <h1>Krikbuzz <span>Live</span></h1>
        <label className="sr" htmlFor="match">Match</label>
        <select id="match" value={matchId} onChange={(e) => { location.search = `?match=${e.target.value}`; }}>
          {matches.map((m) => <option key={m.id} value={m.id}>{m.id === 'demo' ? 'Live demo' : 'Practice'}</option>)}
        </select>
        <button id="account" type="button" onClick={() => (session ? login(null) : needLogin())}>
          {session ? `Log out ${session.user.name}` : 'Log in'}
        </button>
      </header>
      <p id="conn" className="conn" role="status" data-state={conn.state}>{conn.text}</p>

      <main id="main">
        <div className="col">
          <Scoreboard model={model} error={error} />
          <p className="sr" aria-live="polite">{announce}</p>
        </div>

        <div className="tabs" role="tablist" aria-label="Match centre">
          {TABS.map(([id, label]) => (
            <button key={id} id={`t-${id}`} role="tab" aria-controls={`p-${id}`} aria-selected={tab === id}
              tabIndex={tab === id ? 0 : -1} onClick={() => setTab(id)} onKeyDown={keys}>{label}</button>
          ))}
        </div>

        <section {...panel('feed')}><Feed model={model} /></section>
        <section {...panel('predict')}><Predict {...shared} active={tab === 'predict'} version={boardVersion} /></section>
        <section {...panel('chat')}><Chat {...shared} messages={chat} addChat={addChat} active={tab === 'chat'} /></section>
        <section {...panel('ask')}><Ask {...shared} /></section>
        <section {...panel('card')}><Scorecard {...shared} /></section>
      </main>

      <AuthDialog open={authOpen} onClose={() => setAuthOpen(false)} onLogin={login} />
    </>
  );
}
