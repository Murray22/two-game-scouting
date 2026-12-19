// Parts 3 and 4: the study, drawn in code from the committed outputs (public/data/study.json, `npm run data`), then the
// rule, the limits, and what is open. No number here is typed in: each comes from study.json, and the numbers sensor holds
// every rendered number to candidates/scouting/FACT_SHEET.md.
import React from 'react';
import {C, COND, MONO, NUM, SANS, easeOutCubic, lerp, ramp} from '../theme';
import {at} from '../timeline';
import {caps, fixed, study} from '../data';
import {Big, Body, Card, COL, Kicker, Pill, STAGE} from './Chrome';
import {FULL, Screen} from './Screen';

type T = 'T1' | 'T2' | 'T3' | 'T4' | 'T5';
const ROWS: {id: T; label: string}[] = [
  {id: 'T1', label: 'Three-point share'},
  {id: 'T2', label: 'Drives to the left'},
  {id: 'T3', label: 'Drive ends in a kick-out'},
  {id: 'T4', label: 'Drive ends at the rim'},
  {id: 'T5', label: 'Drive comes off a pick'},
];
const EST = [
  {k: 'raw', name: 'Raw tracked number', color: C.raw},
  {k: 'league', name: 'League average', color: C.league},
  {k: 'blend', name: 'Blend', color: C.blend},
] as const;

// ------------------------------------------------------------------ the design (h1 to h4)
export const DesignScene: React.FC<{t: number}> = ({t}) => {
  const out = at('h4') - 0.35;
  return (
    <>
      <Card t={t} tin={at('h1') + 0.1} tout={out} x={STAGE.x} y={STAGE.y} w={820}>
        <Kicker>Written down before any result was seen</Kicker>
        <div style={{height: 10}} />
        <Big size={54}>A pre-registered test</Big>
        <div style={{height: 10}} />
        <Body size={30} color={C.n70}>
          Frozen in the repository before the first run.
        </Body>
      </Card>
      <Card t={t} tin={at('h2') + 0.1} tout={out} x={STAGE.x} y={STAGE.y + 250} w={820}>
        <Kicker>All {study.D.games} games, every player, six tendencies</Kicker>
        <div style={{height: 10}} />
        {['Three-point share of attempts', 'Drives to the left', 'Drive ends in a kick-out', 'Drive ends in a shot at the rim', 'Drive comes off a pick', 'Pick-and-roll handler rate'].map((s) => (
          <Body key={s} size={29}>
            {s}
          </Body>
        ))}
        <div style={{height: 10}} />
        <Body size={27} color={C.n70}>
          Most players are in one tracked game: {study.games.one} of {study.games.rostered}.
        </Body>
      </Card>
      <Card t={t} tin={at('h2') + 3.2} tout={out} x={STAGE.x + 880} y={STAGE.y} w={920} tone="mark">
        <Kicker>Scored against</Kicker>
        <div style={{height: 8}} />
        <Body size={32}>His rate in his untracked season games: the season total minus his tracked games.</Body>
      </Card>
      {EST.map((e, i) => (
        <Card key={e.k} t={t} tin={at('h3') + 1.2 + i * 1.3} tout={out} x={STAGE.x + 880} y={STAGE.y + 250 + i * 170} w={920}>
          <div style={{display: 'flex', gap: 20, alignItems: 'flex-start'}}>
            <div style={{width: 18, height: 70, background: e.color, borderRadius: 3, flex: 'none', marginTop: 4}} />
            <div>
              <div style={{fontFamily: COND, fontWeight: 700, fontSize: 40, color: C.navy, lineHeight: 1.3, marginBottom: 2}}>{e.name}</div>
              <Body size={28} color={C.n70}>
                {e.k === 'raw'
                  ? 'His own rate in his tracked games: one or two.'
                  : e.k === 'league'
                    ? "From the season totals of players in none of the tracked games."
                    : 'His rate pulled toward the league average; how hard is fitted on untracked players.'}
              </Body>
            </div>
          </div>
        </Card>
      ))}
    </>
  );
};

// ------------------------------------------------------------------ the result (h4 to h6)
/** The study's D is the blend's error minus the better baseline's (negative = the blend wins); shown as the blend's gain, -D. */
const gain = (d: string): string => fixed(String(-Number(d)), 4);
export const ResultScene: React.FC<{t: number}> = ({t}) => {
  const out = at('h6') - 0.35;
  const D = study.D;
  return (
    <>
      <Card t={t} tin={at('h4') + 0.1} tout={out} x={STAGE.x + 160} y={STAGE.y + 40} w={1480}>
        <Kicker>
          Registered result, {D.pairs} player-tendency pairs, {D.players} players
        </Kicker>
        <div style={{height: 14}} />
        <Big size={60}>The blend beat the better of the raw number and the league average.</Big>
        <div style={{height: 22}} />
        <Body size={32}>Blend's gain over the better baseline</Body>
        <div style={{height: 6}} />
        <div style={{display: 'flex', gap: 28, alignItems: 'baseline', flexWrap: 'wrap'}}>
          <div style={{...NUM, fontSize: 44, color: C.blend}}>{gain(D.value)} in squared error</div>
          <Body size={32} color={C.n70}>
            95% CI {gain(D.hi)} to {gain(D.lo)}
          </Body>
          <Pill color={C.green}>{D.verdict.toLowerCase()}</Pill>
        </div>
        <div style={{height: 10}} />
        <Body size={26} color={C.n70}>
          Mean over the six tendencies; above zero means the blend misses less. Smallest detectable gain {fixed(D.mde, 4)}.
        </Body>
      </Card>
      <Card t={t} tin={at('h5') + 0.1} tout={out} x={STAGE.x + 160} y={STAGE.y + 470} w={1480} tone="mark">
        <Big size={40}>A separate AI agent, given only the written plan, rebuilt it and matched every number.</Big>
      </Card>
    </>
  );
};

// ------------------------------------------------------------------ the chart (h6 to h10)
const CH = {x: STAGE.x, y: STAGE.y, w: 1220, labelW: 330, barMax: 40, rowH: 122, top: 120};
const MB = {x: STAGE.x + 1290, w: 510, max: 45};

export const ChartScene: React.FC<{t: number}> = ({t}) => {
  const tin = at('h6') - 0.1;
  const out = at('h10') - 0.35;
  if (t < tin || t >= out + 0.3) return null;
  const op = Math.min(easeOutCubic(ramp(t, tin, tin + 0.35)), 1 - ramp(t, out, out + 0.3));
  const focusT1 = t >= at('h6') + 0.8 && t < at('h8');
  const focusDrives = t >= at('h8') + 0.4;
  const focused = (id: T) => (focusT1 ? id === 'T1' : focusDrives ? ['T2', 'T3', 'T4'].includes(id) : true);
  // pick drives' m (3.6) is left for the rule scene; its row holds the callouts here
  const showM = (id: T) => (id === 'T1' ? t >= at('h7') : ['T2', 'T3', 'T4'].includes(id) ? t >= at('h9') : false);
  const bw = (v: string) => ((CH.w - CH.labelW - 120) * Number(v)) / CH.barMax;
  const grow = (k: number) => easeOutCubic(ramp(t, tin + 0.3 + k * 0.08, tin + 1.1 + k * 0.08));
  return (
    <div style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080, opacity: op}}>
      <div style={{position: 'absolute', left: CH.x, top: CH.y, width: CH.w}}>
        <div style={{fontFamily: COND, fontWeight: 700, fontSize: 38, color: C.navy}}>How far each estimate misses his other season games</div>
        <div style={{display: 'flex', gap: 30, marginTop: 12}}>
          {EST.map((e) => (
            <div key={e.k} style={{display: 'flex', gap: 10, alignItems: 'center'}}>
              <div style={{width: 34, height: 14, background: e.color, borderRadius: 2}} />
              <div style={{fontFamily: SANS, fontSize: 28, color: C.navy}}>{e.name}</div>
            </div>
          ))}
        </div>
      </div>
      {ROWS.map((r, i) => {
        const m = study.metrics[r.id];
        const y = CH.y + CH.top + i * CH.rowH;
        const dim = focused(r.id) ? 1 : 0.42;
        return (
          <div key={r.id} style={{position: 'absolute', left: CH.x, top: y, width: CH.w, height: CH.rowH, opacity: dim}}>
            <div style={{position: 'absolute', left: 0, top: 30, width: CH.labelW - 20, fontFamily: SANS, fontWeight: 700, fontSize: 30, color: C.navy, lineHeight: 1.15}}>{r.label}</div>
            {EST.map((e, k) => {
              const v = m[e.k];
              const g = grow(i * 3 + k);
              return (
                <div key={e.k} style={{position: 'absolute', left: CH.labelW, top: 8 + k * 36}}>
                  <div style={{position: 'absolute', left: 0, top: 4, width: bw(v) * g, height: 24, background: e.color, borderRadius: 2}} />
                  {g > 0.98 && (
                    <div style={{position: 'absolute', left: bw(v) + 10, top: -2, ...NUM, fontSize: 28, color: C.navy, whiteSpace: 'nowrap'}}>{fixed(v, 1)}</div>
                  )}
                </div>
              );
            })}
          </div>
        );
      })}
      <div style={{position: 'absolute', left: CH.x + CH.labelW, top: CH.y + CH.top + 5 * CH.rowH + 2, fontFamily: SANS, fontSize: 26, color: C.n70, whiteSpace: 'nowrap'}}>
        Typical miss, percentage points. Registered run; 95% intervals in README Figure 2.
      </div>

      {/* m: actions before his own number counts as much as the league average */}
      <div style={{position: 'absolute', left: MB.x, top: CH.y, width: MB.w, fontFamily: COND, fontWeight: 700, fontSize: 34, color: C.navy, lineHeight: 1.15}}>
        Tracked actions before his own number gets half the weight
      </div>
      {ROWS.map((r, i) => {
        const m = study.metrics[r.id];
        const y = CH.y + CH.top + i * CH.rowH + 40;
        const on = showM(r.id);
        const p = on ? easeOutCubic(ramp(t, r.id === 'T1' ? at('h7') : at('h9'), (r.id === 'T1' ? at('h7') : at('h9')) + 0.8)) : 0;
        const w = ((MB.w - 200) * Number(m.m)) / MB.max;
        return (
          <div key={r.id} style={{position: 'absolute', left: MB.x, top: y, width: MB.w, height: 40, opacity: focused(r.id) ? 1 : 0.42}}>
            {p > 0 && <div style={{position: 'absolute', left: 0, top: 4, width: w * p, height: 30, background: C.blend, borderRadius: 2}} />}
            {on && p > 0.98 && (
              <div style={{position: 'absolute', left: w + 12, top: 0, ...NUM, fontSize: 30, color: C.navy, whiteSpace: 'nowrap'}}>
                {fixed(m.m, 1)} {m.unit}
              </div>
            )}
            {on && p > 0.98 && (
              <div style={{position: 'absolute', left: 0, top: 40, fontFamily: SANS, fontSize: 26, color: C.n70, whiteSpace: 'nowrap'}}>
                95% interval {study.ci[r.id].lo} to {study.ci[r.id].hi}, post hoc
              </div>
            )}
          </div>
        );
      })}
      {focusT1 && <Callout t={t} tin={at('h6') + 0.8} text={`Blend: ${fixed(study.metrics.T1.pctOfBest, 1)}% of the better baseline's error`} y={CH.y + CH.top + 4 * CH.rowH + 8} />}
      {focusDrives && (
        <Callout
          t={t}
          tin={at('h8') + 0.4}
          text={`Blend: ${fixed(study.metrics.T4.pctOfBest, 1)} to ${fixed(study.metrics.T2.pctOfBest, 1)}% of the league average's error`}
          y={CH.y + CH.top + 4 * CH.rowH + 8}
        />
      )}
    </div>
  );
};

const Callout: React.FC<{t: number; tin: number; text: string; y: number}> = ({t, tin, text, y}) => {
  const p = easeOutCubic(ramp(t, tin, tin + 0.35));
  return (
    <div
      style={{
        position: 'absolute',
        left: MB.x - 40 * (1 - p),
        top: y,
        width: MB.w,
        boxSizing: 'border-box',
        opacity: p,
        background: C.card,
        border: `1px solid ${C.line}`,
        borderLeft: `8px solid ${C.mark}`,
        borderRadius: 6,
        padding: '8px 16px',
        fontFamily: SANS,
        fontWeight: 700,
        fontSize: 28,
        color: C.navy,
        lineHeight: 1.25,
      }}
    >
      {text}
    </div>
  );
};

// ------------------------------------------------------------------ Wong's card number (h10 to h11)
export const BlendScene: React.FC<{t: number}> = ({t}) => {
  const tin = at('h10');
  const out = at('h11') - 0.35;
  const W = study.wong;
  const x0 = STAGE.x + 160;
  const span = 1480;
  const lo = 40;
  const hi = 70;
  const X = (pct: number) => x0 + ((pct - lo) / (hi - lo)) * span;
  const yLine = STAGE.y + 430;
  const pArrow = easeOutCubic(ramp(t, tin + 2.4, tin + 3.6));
  const mk = (pct: number, color: string, label: string, sub: string, k: number, above: boolean) => {
    const p = easeOutCubic(ramp(t, tin + 0.3 + k * 0.7, tin + 0.65 + k * 0.7));
    if (p <= 0) return null;
    return (
      <div key={label} style={{position: 'absolute', left: X(pct) - 150, top: above ? yLine - 210 : yLine + 40, width: 300, opacity: p, textAlign: 'center'}}>
        <div style={{...NUM, fontSize: 54, color}}>{pct}%</div>
        <div style={{fontFamily: SANS, fontWeight: 700, fontSize: 28, color: C.navy}}>{label}</div>
        <div style={{fontFamily: SANS, fontSize: 26, color: C.n70}}>{sub}</div>
      </div>
    );
  };
  if (t < tin - 0.1 || t >= out + 0.3) return null;
  const op = Math.min(easeOutCubic(ramp(t, tin - 0.1, tin + 0.25)), 1 - ramp(t, out, out + 0.3));
  const xr = X(W.rawPct);
  const xb = X(W.blendPct);
  return (
    <div style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080, opacity: op}}>
      <div style={{position: 'absolute', left: x0, top: STAGE.y + 10, width: span, fontFamily: COND, fontWeight: 700, fontSize: 44, color: C.navy}}>
        Isaiah Wong, drives to the left
      </div>
      <div style={{position: 'absolute', left: x0, top: STAGE.y + 70, width: span, fontFamily: SANS, fontSize: 30, color: C.n70}}>
        For this tendency the study's m is {fixed(String(W.m), 1)} drives (post hoc interval {study.ci.T2.lo} to {study.ci.T2.hi}). He has {W.tracked[1]}, under it, so the card leans to the league.
      </div>
      <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0}}>
        <line x1={x0} x2={x0 + span} y1={yLine} y2={yLine} stroke={C.n50} strokeWidth={3} />
        {[W.leaguePct, W.rawPct, W.blendPct].map((v, k) => (
          <circle key={k} cx={X(v)} cy={yLine} r={14} fill={[C.league, C.raw, C.blend][k]} opacity={ramp(t, tin + 0.3 + k * 0.7, tin + 0.6 + k * 0.7)} />
        ))}
        {pArrow > 0 && (
          <path
            d={`M ${xr} ${yLine - 30} Q ${(xr + xb) / 2} ${yLine - 90} ${lerp(xr, xb, pArrow)} ${yLine - 30}`}
            fill="none"
            stroke={C.blend}
            strokeWidth={4}
            markerEnd="url(#head)"
          />
        )}
        <defs>
          <marker id="head" markerWidth="10" markerHeight="10" refX="6" refY="5" orient="auto">
            <path d="M0,0 L10,5 L0,10 z" fill={C.blend} />
          </marker>
        </defs>
      </svg>
      {mk(W.leaguePct, C.league, 'League average', 'players in no tracked game', 0, false)}
      {mk(W.rawPct, C.raw, 'His two games', `${W.tracked[0]} of ${W.tracked[1]} drives`, 1, false)}
      {mk(W.blendPct, C.blend, 'On his card', 'blended', 2.6, true)}
    </div>
  );
};

// ------------------------------------------------------------------ the spec flaw (h11 to o1)
export const FlawScene: React.FC<{t: number}> = ({t}) => {
  const out = at('o1') - 0.35;
  const tin = at('h11');
  const bars = [
    {label: 'My tracked count, every pick', v: study.flaw.trackedAll, color: C.navy},
    {label: 'Tracked, direct picks only', v: study.flaw.trackedDirect, color: C.deepBlue},
    {label: 'Season file', v: study.flaw.season, color: C.n50},
  ];
  const grow = (k: number) => easeOutCubic(ramp(t, tin + 1.0 + k * 0.6, tin + 1.8 + k * 0.6));
  const m6 = study.metrics.T6;
  const m6d = study.metrics.T6d;
  return (
    <>
      <Card t={t} tin={tin + 0.1} tout={out} x={STAGE.x} y={STAGE.y} w={900}>
        <Kicker>One miss was mine</Kicker>
        <div style={{height: 8}} />
        <Big size={44}>Pick-and-roll handler picks per possession</Big>
        <div style={{height: 20}} />
        {bars.map((b, k) => (
          <div key={b.label} style={{marginBottom: 22}}>
            <Body size={28}>{b.label}</Body>
            <div style={{position: 'relative', height: 44, marginTop: 6}}>
              <div style={{position: 'absolute', left: 0, top: 6, height: 30, width: 3000 * Number(b.v) * grow(k), background: b.color, borderRadius: 2}} />
              {grow(k) > 0.98 && <div style={{position: 'absolute', left: 3000 * Number(b.v) + 14, top: 0, ...NUM, fontSize: 34, color: C.navy}}>{fixed(b.v, 3)}</div>}
            </div>
          </div>
        ))}
        <Body size={26} color={C.n70}>
          Pooled over the {study.flaw.players} players with tracked possessions; found after the run. SkillCorner's data notes: season picks count direct picks only.
        </Body>
      </Card>
      <Card t={t} tin={at('h12') + 0.3} tout={out} x={STAGE.x + 960} y={STAGE.y} w={840}>
        <Kicker color={C.rust}>Registered, flaw kept</Kicker>
        <div style={{height: 8}} />
        <Body size={32}>
          The blend had <b>{fixed(m6.pctOfBest, 1)}%</b> of the league average's error on this tendency. The headline keeps it.
        </Body>
      </Card>
      <Card t={t} tin={at('h12') + 3.4} tout={out} x={STAGE.x + 960} y={STAGE.y + 270} w={840} tone="mark">
        <div style={{display: 'flex', gap: 16, alignItems: 'center'}}>
          <Kicker>Checked afterwards, direct picks</Kicker>
          <Pill color={C.rust}>post hoc</Pill>
        </div>
        <div style={{height: 8}} />
        <Body size={32}>
          The blend had <b>{fixed(m6d.pctOfBest, 1)}%</b> of the raw number's error. This is the version on the page, labelled.
        </Body>
      </Card>
    </>
  );
};

// ------------------------------------------------------------------ the rule (o1 to o2)
export const RuleScene: React.FC<{t: number}> = ({t}) => {
  const tin = at('o1');
  const out = at('o2') - 0.35;
  const M = study.metrics;
  const rows = [
    {head: 'Show the counts.', sub: 'No rate without its x of n, and a blended number carries a mark.'},
    {head: 'Blend drive tendencies hard.', sub: `${fixed(M.T4.m, 1)} to ${fixed(M.T2.m, 1)} tracked drives before his own number gets half the weight (post hoc intervals ${study.ci.T4.lo} to ${study.ci.T2.hi}).`},
    {head: 'Trust shooting mix and pick drives sooner.', sub: `After about ${fixed(M.T1.m, 1)} shots and ${fixed(M.T5.m, 1)} drives.`},
  ];
  return (
    <>
      <Card t={t} tin={tin} tout={out} x={STAGE.x + 160} y={STAGE.y} w={1480}>
        <Kicker>The rule for a two-game card</Kicker>
      </Card>
      {rows.map((r, k) => (
        <Card key={r.head} t={t} tin={tin + 0.9 + k * 2.0} tout={out} x={STAGE.x + 160} y={STAGE.y + 120 + k * 190} w={1480} tone="mark">
          <Big size={46}>{r.head}</Big>
          <div style={{height: 6}} />
          <Body size={30} color={C.n70}>
            {r.sub}
          </Body>
        </Card>
      ))}
    </>
  );
};

// ------------------------------------------------------------------ the limits (o2 to o4)
export const LimitsScene: React.FC<{t: number}> = ({t}) => {
  const tin = at('o2');
  const out = at('o4') - 0.35;
  if (t < tin - 0.1 || t >= out + 0.3) return null;
  const op = Math.min(easeOutCubic(ramp(t, tin - 0.1, tin + 0.3)), 1 - ramp(t, out, out + 0.3));
  const items = [
    "Labels are SkillCorner model outputs and the season files are the same vendor's, so agreement is not independent evidence.",
    'The league average and m come from untracked players, who may differ in role.',
    'The gain sits in players with few tracked actions.',
    'The ball is predicted, never detected.',
  ];
  return (
    <>
      <div style={{opacity: op}}>
        <Screen x={STAGE.x} y={STAGE.y} w={1240} h={STAGE.h} cam={FULL} layers={[{src: caps.captures.page_def.file, opacity: 1}]} />
      </div>
      <Card t={t} tin={tin + 0.1} tout={out} x={COL.x} y={STAGE.y} w={COL.w}>
        <Kicker>What I'm not claiming</Kicker>
        <div style={{height: 8}} />
        {items.map((s) => (
          <div key={s} style={{marginBottom: 12}}>
            <Body size={26}>{s}</Body>
          </div>
        ))}
      </Card>
      <Card t={t} tin={at('o3')} tout={out} x={COL.x} y={STAGE.y + 560} w={COL.w} tone="mark">
        <Kicker>The defence tab</Kicker>
        <div style={{height: 6}} />
        <Body size={28}>Two games only: no season data, no study behind it.</Body>
      </Card>
    </>
  );
};

// ------------------------------------------------------------------ what's open (o4 to the end)
const COMMANDS = [
  "pip install -e '.[test]'",
  'bash reproduce.sh',
  'two-game-blend season.csv tracked.csv   # another league',
];
export const OpenScene: React.FC<{t: number}> = ({t}) => {
  const tin = at('o4');
  return (
    <>
      <Card t={t} tin={tin} tout={at('o7') - 0.35} x={STAGE.x} y={STAGE.y} w={1000}>
        <Kicker>Everything is open (MIT)</Kicker>
        <div style={{height: 14}} />
        <div style={{background: C.codeBg, border: `1px solid ${C.line}`, borderRadius: 6, padding: '20px 24px'}}>
          {COMMANDS.map((c, k) => (
            <div
              key={c}
              style={{fontFamily: MONO, fontWeight: 400, fontSize: 28, lineHeight: 1.55, color: '#FFFFFF', opacity: ramp(t, tin + 0.4 + k * 0.25, tin + 0.6 + k * 0.25), whiteSpace: 'nowrap'}}
            >
              {c}
            </div>
          ))}
        </div>
      </Card>
      <Card t={t} tin={at('o5')} tout={at('o7') - 0.35} x={STAGE.x + 1060} y={STAGE.y} w={740}>
        <Kicker>Another league</Kicker>
        <div style={{height: 8}} />
        <Body size={30}>The blend's strength and the league average come from season totals alone, so other data refits them.</Body>
      </Card>
      <Card t={t} tin={at('o5') + 0.8} tout={at('o7') - 0.35} x={STAGE.x + 1060} y={STAGE.y + 270} w={740}>
        <Kicker>Reused, credited</Kicker>
        <div style={{height: 8}} />
        <Body size={30}>The court drawing, page style and replay come from my own GameVibe explorer.</Body>
      </Card>
    </>
  );
};
