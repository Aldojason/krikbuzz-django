// Pure cricket scoring. Imported by the server (truth) and the browser (live scorecard),
// so both compute the same numbers from the same balls.

export function newInnings({ innings, battingTeam, bowlingTeam, target = null, overs }) {
  return {
    innings, battingTeam, bowlingTeam, target, overs,
    runs: 0, wickets: 0, legalBalls: 0,
    extras: { wide: 0, noball: 0, bye: 0, legbye: 0 },
    batters: {}, order: [], bowlers: {},
    striker: null, nonStriker: null, bowler: null,
    partnership: { runs: 0, balls: 0 },
    overRuns: [], // overRuns[i] = runs in over i+1
    thisOver: [],
    complete: false,
  };
}

export const isLegal = (ball) => ball.extraType !== 'wide' && ball.extraType !== 'noball';
export const totalRuns = (ball) => ball.runsBat + ball.extraRuns;
export const oversText = (legal) => `${Math.floor(legal / 6)}.${legal % 6}`;
export const runRate = (runs, legal) => (legal ? Math.round((runs * 600) / legal) / 100 : 0);

function batter(state, name) {
  if (!state.batters[name]) {
    state.batters[name] = { runs: 0, balls: 0, fours: 0, sixes: 0, out: null };
    state.order.push(name);
  }
  return state.batters[name];
}

export function ballSymbol(ball) {
  if (ball.wicket) return 'W';
  if (ball.extraType === 'wide') return `${ball.extraRuns}wd`;
  if (ball.extraType === 'noball') return `${totalRuns(ball)}nb`;
  if (ball.extraType === 'bye') return `${ball.extraRuns}b`;
  if (ball.extraType === 'legbye') return `${ball.extraRuns}lb`;
  return String(ball.runsBat);
}

export function applyBall(state, ball) {
  const legal = isLegal(ball);
  const total = totalRuns(ball);
  if (ball.over !== state.overRuns.length) {
    while (state.overRuns.length < ball.over) state.overRuns.push(0);
    state.thisOver = [];
  }

  const bat = batter(state, ball.striker);
  batter(state, ball.nonStriker);
  bat.runs += ball.runsBat;
  if (ball.extraType !== 'wide') bat.balls += 1;
  if (ball.runsBat === 4) bat.fours += 1;
  if (ball.runsBat === 6) bat.sixes += 1;

  const bowl = (state.bowlers[ball.bowler] ||= { balls: 0, runs: 0, wickets: 0 });
  if (legal) bowl.balls += 1;
  // Byes and leg byes are not charged to the bowler.
  bowl.runs += ball.extraType === 'bye' || ball.extraType === 'legbye' ? ball.runsBat : total;

  state.runs += total;
  if (ball.extraType) state.extras[ball.extraType] += ball.extraRuns;
  if (legal) state.legalBalls += 1;
  state.overRuns[ball.over - 1] += total;
  state.thisOver.push(ballSymbol(ball));
  state.partnership.runs += total;
  if (ball.extraType !== 'wide') state.partnership.balls += 1;

  // Ends change on odd runs actually run.
  const ran = ball.extraType === 'wide' ? ball.extraRuns - 1
    : ball.extraType === 'bye' || ball.extraType === 'legbye' ? ball.extraRuns
    : ball.runsBat;
  let striker = ball.striker;
  let nonStriker = ball.nonStriker;
  if (ran % 2 === 1) [striker, nonStriker] = [nonStriker, striker];

  if (ball.wicket) {
    state.wickets += 1;
    state.batters[ball.wicket.batter].out = {
      type: ball.wicket.type,
      bowler: ball.wicket.type === 'run out' ? null : ball.bowler,
      fielder: ball.wicket.fielder || null,
    };
    if (ball.wicket.type !== 'run out') bowl.wickets += 1;
    state.partnership = { runs: 0, balls: 0 };
    if (ball.newBatter) batter(state, ball.newBatter);
    if (striker === ball.wicket.batter) striker = ball.newBatter || null;
    else if (nonStriker === ball.wicket.batter) nonStriker = ball.newBatter || null;
  }
  if (legal && state.legalBalls % 6 === 0) [striker, nonStriker] = [nonStriker, striker];

  state.striker = striker;
  state.nonStriker = nonStriker;
  state.bowler = ball.bowler;
  state.complete = state.wickets >= 10
    || state.legalBalls >= state.overs * 6
    || (state.target !== null && state.runs >= state.target);
  return state;
}

export const summaryLine = (s) => ({
  runs: s.runs, wickets: s.wickets, overs: oversText(s.legalBalls),
  runRate: runRate(s.runs, s.legalBalls), target: s.target,
});

export const BUCKETS = ['0-5', '6-10', '11+'];
export const bucketOf = (runs) => (runs <= 5 ? '0-5' : runs <= 10 ? '6-10' : '11+');
export function predictionPoints(bucket, runs) {
  const distance = Math.abs(BUCKETS.indexOf(bucket) - BUCKETS.indexOf(bucketOf(runs)));
  return distance === 0 ? 10 : distance === 1 ? 3 : 0;
}
