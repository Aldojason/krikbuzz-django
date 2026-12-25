// Live state for one match: snapshot over HTTP, then balls over a WebSocket that resumes from the last seq.
import { useCallback, useEffect, useRef, useState } from 'react';
import { api, store } from './api.js';
import { newInnings, applyBall } from './scoring.js';

function apply(model, ball) {
  if (ball.seq <= model.lastSeq) return null;
  const fresh = ball.game !== model.game;
  const innings = fresh ? [] : [...model.innings];
  let index = innings.findIndex((i) => i.innings === ball.innings);
  if (index < 0) {
    index = innings.push(newInnings({ innings: ball.innings, battingTeam: ball.battingTeam, bowlingTeam: ball.bowlingTeam, target: ball.target, overs: ball.oversLimit })) - 1;
  } else {
    innings[index] = structuredClone(innings[index]); // React needs a new object to see the change
  }
  applyBall(innings[index], ball);
  return { ...model, game: ball.game, innings, balls: [ball, ...(fresh ? [] : model.balls)].slice(0, 60), lastSeq: ball.seq, result: ball.result };
}

const withChat = (list, incoming) => {
  const seen = new Set(list.map((m) => m.id));
  return [...list, ...incoming.filter((m) => !seen.has(m.id))].sort((a, b) => a.id - b.id).slice(-100);
};

export function useMatch(matchId) {
  const [model, setModel] = useState(null);
  const [conn, setConn] = useState({ state: 'connecting', text: 'Connecting…' });
  const [chat, setChat] = useState([]);
  const [boardVersion, setBoardVersion] = useState(0);
  const [announce, setAnnounce] = useState('');
  const [error, setError] = useState('');
  const [viewers, setViewers] = useState(null);
  const live = useRef(null); // the newest model, readable from socket callbacks
  const addChat = useCallback((messages) => setChat((list) => withChat(list, messages)), []);

  useEffect(() => {
    let ws = null;
    let stopped = false;
    let retry = 0;
    let timer = null;
    let saveTimer = null;
    const key = `kb-match-${matchId}`;
    live.current = null;
    setModel(null);
    setChat([]);
    setViewers(null);
    const commit = (next) => {
      live.current = next;
      setModel(next);
      saveTimer ||= setTimeout(() => { saveTimer = null; store.set(key, live.current); }, 1000);
    };

    function onMessage(msg) {
      const current = live.current;
      if (msg.type === 'viewers') {
        setViewers(msg.count);
      } else if (msg.type === 'ball') {
        const next = apply(current, msg);
        if (!next) return;
        commit(next);
        const score = `${msg.score.runs} for ${msg.score.wickets}`;
        if (msg.wicket) setAnnounce(`Wicket. ${msg.wicket.batter} out. ${score}.`);
        else if (msg.runsBat === 4 || msg.runsBat === 6) setAnnounce(`${msg.runsBat === 4 ? 'Four' : 'Six'} by ${msg.striker}. ${score}.`);
        else if (msg.overComplete) setAnnounce(`End of over ${msg.over}. ${score}.`);
      } else if (msg.type === 'commentary') {
        commit({ ...current, balls: current.balls.map((b) => (b.seq === msg.ballSeq ? { ...b, commentary: msg.text } : b)) });
      } else if (msg.type === 'synced') {
        retry = 0;
        setConn({ state: 'live', text: 'Live' });
      } else if (msg.type === 'chat') {
        addChat([msg]);
      } else if (msg.type === 'leaderboard') {
        setTimeout(() => setBoardVersion((v) => v + 1), Math.random() * 1500); // spread the refetch across fans
      } else if (msg.type === 'summary') {
        commit({ ...current, summaries: [msg, ...current.summaries].slice(0, 2) });
      }
    }

    function connect() {
      clearTimeout(timer);
      ws?.close();
      const socket = (ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws?matchId=${encodeURIComponent(matchId)}&since=${live.current.lastSeq}`));
      let heard = Date.now();
      // Mobile networks can leave a socket half-open. Balls arrive every few seconds, so silence means reconnect.
      const watchdog = setInterval(() => { if (matchId === 'demo' && Date.now() - heard > 12_000) socket.close(); }, 3000);
      socket.onopen = () => setConn({ state: 'syncing', text: 'Catching up…' });
      socket.onmessage = (event) => { if (socket === ws && !stopped) { heard = Date.now(); onMessage(JSON.parse(event.data)); } };
      socket.onclose = () => {
        clearInterval(watchdog);
        if (socket !== ws || stopped) return;
        setConn({ state: 'offline', text: 'Offline. Showing the last score received. Reconnecting…' });
        const wait = Math.min(10_000, 500 * 2 ** retry++) * (0.5 + Math.random() / 2); // jitter avoids a stampede
        timer = setTimeout(connect, wait);
      };
    }

    async function start() {
      clearTimeout(timer);
      try {
        const snap = await api(`/matches/${matchId}`);
        if (stopped) return;
        setError('');
        commit({ game: snap.game, innings: snap.innings, balls: snap.balls, lastSeq: snap.lastSeq, result: snap.result, summaries: snap.summaries });
        connect();
        api(`/matches/${matchId}/chat`).then(({ messages }) => addChat(messages)).catch(() => {});
      } catch (e) {
        if (stopped) return;
        const saved = store.get(key);
        if (saved) {
          live.current = saved;
          setModel(saved); // replaced by a fresh snapshot once the network returns
          setConn({ state: 'offline', text: 'Offline. Showing the saved scorecard.' });
        } else {
          setError("Couldn't load the match.");
          setConn({ state: 'offline', text: e.message });
        }
        timer = setTimeout(start, 4000);
      }
    }

    const back = () => { retry = 0; if (ws) connect(); else start(); };
    const gone = () => ws?.close();
    const visible = () => { if (!document.hidden && ws?.readyState > 1) back(); };
    addEventListener('online', back);
    addEventListener('offline', gone);
    document.addEventListener('visibilitychange', visible);
    start();
    return () => {
      stopped = true;
      clearTimeout(timer);
      clearTimeout(saveTimer);
      ws?.close();
      removeEventListener('online', back);
      removeEventListener('offline', gone);
      document.removeEventListener('visibilitychange', visible);
    };
  }, [matchId, addChat]);

  return { model, conn, chat, addChat, boardVersion, announce, error, viewers };
}

export function predictionWindow(model) {
  const s = model?.innings.at(-1);
  if (!s) return { game: model?.game ?? 1, innings: 1, over: 1, open: true };
  if (s.complete) return s.innings === 1 ? { game: model.game, innings: 2, over: 1, open: true } : { game: model.game + 1, innings: 1, over: 1, open: true };
  const over = s.overRuns.length + 1;
  return { game: model.game, innings: s.innings, over, open: over <= s.overs };
}
