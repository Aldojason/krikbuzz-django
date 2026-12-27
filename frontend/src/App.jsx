import { useEffect, useRef, useState } from 'react';
import { api, store } from './api.js';
import { useMatch } from './useMatch.js';
import { Icon, TopBar } from './ui.jsx';
import Home from './components/Home.jsx';
import MatchCentre from './components/MatchCentre.jsx';
import Predict from './components/Predict.jsx';
import Leaderboard from './components/Leaderboard.jsx';
import Chat from './components/Chat.jsx';
import Ask from './components/Ask.jsx';
import Auth from './components/Auth.jsx';
import Profile from './components/Profile.jsx';

const NAV = [['home', 'Home', 'home'], ['leaderboard', 'Leaderboard', 'trophy'], ['ask', 'Ask', 'ask'], ['chat', 'Chat', 'chat'], ['profile', 'Profile', 'user']];
const route = () => location.hash.replace(/^#\//, '').split('/');

export default function App() {
  const [[page, sub], setRoute] = useState(route);
  const [matchId, setMatchId] = useState(() => new URLSearchParams(location.search).get('match') || 'demo');
  const [session, setSession] = useState(() => store.get('kb-session'));
  const [voiceEnabled, setVoiceEnabled] = useState(() => store.get('kb-voice-alerts') === true);
  const [matches, setMatches] = useState([]);
  const [answers, setAnswers] = useState([]);
  const [notice, setNotice] = useState('');
  const { model, conn, chat, addChat, boardVersion, announce, error, viewers } = useMatch(matchId);
  const lastVoiceAnnouncement = useRef('');
  const screen = page || 'home';
  const voiceSupported = 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window;

  useEffect(() => {
    const change = () => { setRoute(route()); setNotice(''); window.scrollTo(0, 0); };
    addEventListener('hashchange', change);
    return () => removeEventListener('hashchange', change);
  }, []);
  useEffect(() => { if (screen === 'home') api('/matches').then((r) => setMatches(r.matches)).catch(() => {}); }, [screen]);
  useEffect(() => {
    if (!announce || announce === lastVoiceAnnouncement.current) return;
    lastVoiceAnnouncement.current = announce;
    if (!voiceEnabled || !/^(?:Four|Six|Wicket)/.test(announce) || !voiceSupported) return;
    speechSynthesis.cancel();
    speechSynthesis.speak(new SpeechSynthesisUtterance(announce));
  }, [announce, voiceEnabled, voiceSupported]);

  const login = (next) => { setSession(next); store.set('kb-session', next); setAnswers([]); };
  const needLogin = () => { location.hash = '#/login'; };
  /** An API call as the current user; an expired session asks to log in again. */
  const call = async (path, body) => {
    try {
      return await api(path, { body, token: session?.token });
    } catch (e) {
      if (e.status === 401 && session) { login(null); needLogin(); }
      throw e;
    }
  };
  const openMatch = (id) => { setMatchId(id); setAnswers([]); location.hash = '#/match/score'; };

  const toggleVoice = () => {
    if (!voiceSupported) {
      setNotice('Voice alerts are not supported by this browser.');
      return;
    }
    const enabled = !voiceEnabled;
    setVoiceEnabled(enabled);
    store.set('kb-voice-alerts', enabled);
    speechSynthesis.cancel();
    if (enabled) speechSynthesis.speak(new SpeechSynthesisUtterance('Voice alerts on'));
  };

  const alerts = async () => {
    if (!session) return needLogin();
    try {
      if (!('PushManager' in window)) throw new Error('This browser does not support notifications.');
      if ((await Notification.requestPermission()) !== 'granted') throw new Error('Notifications are blocked. Allow them in your browser settings.');
      const { publicKey } = await call('/push/key');
      const registration = await navigator.serviceWorker.ready;
      const subscription = await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: publicKey });
      await call(`/matches/${matchId}/push`, { subscription });
      setNotice('Wicket alerts are on for this match.');
    } catch (e) { setNotice(e.message); }
  };

  const shared = { matchId, model, session, call, needLogin, voiceEnabled, toggleVoice };
  const chatProps = { ...shared, messages: chat, addChat };

  let view;
  if (screen === 'match') view = <MatchCentre tab={sub || 'score'} shared={shared} error={error} chatProps={chatProps} version={boardVersion} />;
  else if (screen === 'predict') view = <Predict {...shared} version={boardVersion} />;
  else if (screen === 'leaderboard') view = <Leaderboard {...shared} version={boardVersion} />;
  else if (screen === 'ask') view = <Ask {...shared} answers={answers} setAnswers={setAnswers} />;
  else if (screen === 'chat') {
    view = (
      <>
        <TopBar title="Fan Chat">{viewers !== null && <span className="watching"><Icon name="user" size={16} /> {viewers} watching</span>}</TopBar>
        <Chat {...chatProps} />
      </>
    );
  } else if (screen === 'login' || (screen === 'profile' && !session)) {
    view = <Auth onLogin={(next) => { login(next); if (screen === 'login') history.back(); }} />;
  } else if (screen === 'profile') {
    view = <Profile {...shared} version={boardVersion} onLogout={() => { login(null); location.hash = '#/home'; }} onBell={alerts} notice={notice} />;
  } else view = <Home model={model} matches={matches} matchId={matchId} openMatch={openMatch} onBell={alerts} notice={notice} />;

  const active = screen === 'match' || screen === 'predict' ? 'home' : screen === 'login' ? 'profile' : screen;
  return (
    <div className="app">
      <button type="button" className="skip" onClick={() => document.getElementById('main').focus()}>Skip to content</button>
      <p id="conn" className="conn" role="status" data-state={conn.state}>{conn.text}</p>
      <main id="main" tabIndex={-1} data-screen={screen}>{view}</main>
      <p className="sr" aria-live="polite">{announce}</p>
      <nav className="bottom" aria-label="Main">
        {NAV.map(([id, label, icon]) => (
          <a key={id} href={`#/${id}`} aria-current={active === id ? 'page' : undefined}><Icon name={icon} /><span>{label}</span></a>
        ))}
      </nav>
    </div>
  );
}
