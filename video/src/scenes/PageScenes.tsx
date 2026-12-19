// Parts 1 and 2 (what I did, why this problem): the real page, captured, with the camera on what the narration names.
// Every beat is tied to a narration line (at('w4') ...), so a recording re-times it without edits here.
import React from 'react';
import {C, NUM} from '../theme';
import {at} from '../timeline';
import {boxOf, caps, study} from '../data';
import {Big, Body, Card, COL, Kicker, STAGE} from './Chrome';
import {Cam, FULL, Frame, Layer, Pointer, Ring, Screen, camAt, camOn} from './Screen';
import {ramp} from '../theme';

const SCREEN = {x: STAGE.x, y: STAGE.y, w: 1240, h: STAGE.h};
const cap = (k: keyof typeof caps.captures) => caps.captures[k].file;

/** Crossfade: weight of the layer that takes over at tin (0.45 s). */
const fadeIn = (t: number, tin: number, d = 0.45) => ramp(t, tin, tin + d);

/** Which captures are on screen at t, and how strongly. A list of [time, capture] cuts, each one a crossfade. */
function layersAt(t: number, cuts: [number, string][]): Layer[] {
  const out: Layer[] = [];
  let prev: string | null = null;
  let cur = cuts[0][1];
  let tin = -1;
  for (const [tc, src] of cuts) {
    if (t >= tc) {
      prev = cur === src ? prev : cur;
      cur = src;
      tin = tc;
    }
  }
  const w = tin < 0 ? 1 : fadeIn(t, tin);
  if (prev && w < 1) out.push({src: prev, opacity: 1});
  out.push({src: cur, opacity: prev ? w : 1});
  return out;
}

export const PART1_END = () => at('y4');

export const PageScene: React.FC<{t: number}> = ({t}) => {
  const court = boxOf('page_off', 'court');
  const marker = boxOf('page_off', 'marker');
  const ra = boxOf('wong_zones', 'ra');
  const corner = boxOf('wong_zones', 'corner');
  const link = boxOf('wong_card', 'linkT2');
  const seasonT2 = boxOf('wong_card', 'seasonT2');
  const trackedT2 = boxOf('wong_card', 'trackedT2');
  const rowT2 = boxOf('wong_card', 'rowT2');
  const verdictT2 = boxOf('wong_card', 'verdictT2');
  const svg = boxOf('replay_open', 'svg');

  const tPlay = at('w7') + 0.9;
  const replayFrame = Math.min(caps.replay.frames - 1, Math.max(0, Math.floor((t - tPlay) * caps.replay.fps)));

  const COURT: Cam = camOn(court, 1.3);
  const cams: [number, Cam][] = [
    [0, FULL],
    [at('w3'), COURT],
    [at('w4'), camOn(marker, 2.6, -120, 60)],
    [at('w5') - 0.1, FULL],
    [at('w5') + 0.6, COURT],
    [at('w6'), camOn(rowT2, 1.9, -60, 40)],
    [at('w6') + 2.3, {cx: 760, cy: 450, z: 1.05}],
    // the replay stage fills the screen's height; the empty far half of the court runs off the right edge
    [at('w7') + 0.05, {cx: svg.x + SCREEN.w / 2 / (SCREEN.h / svg.h), cy: svg.y + svg.h / 2, z: SCREEN.h / svg.h / Math.min(SCREEN.w / 1440, SCREEN.h / 900)}],
    [at('y2'), camOn(rowT2, 2.1, -40, 0)],
  ];
  const cam = camAt(t, cams, 0.9);

  const cuts: [number, string][] = [
    [0, cap('page_off')],
    [at('w5') - 0.4, cap('wong_card')],
    [at('w5') + 0.5, cap('wong_zones')],
    [at('w6') - 0.2, cap('wong_card')],
    [at('w6') + 2.0, cap('wong_t2_plays')],
    [at('w7'), cap('replay_open')],
    [at('y2') - 0.1, cap('wong_card')],
  ];
  const layers = layersAt(t, cuts);
  // the replay's frames sit exactly over the captured replay stage, so the cut from the still to the playback is seamless
  if (t >= tPlay - 0.2 && t < at('y2') + 0.45) {
    const w = t < at('y2') - 0.1 ? 1 : 1 - fadeIn(t, at('y2') - 0.1);
    layers.push({src: `${caps.replay.dir}/f${String(replayFrame).padStart(3, '0')}.png`, opacity: w, at: svg});
  }

  const tz = at('w5');
  const tc = at('w6');
  return (
    <>
      <Screen {...SCREEN} cam={cam} layers={layers}>
        <Ring b={marker} t={t} tin={at('w4') + 0.9} tout={at('w5') - 0.1} pad={10} />
        <Frame b={ra} t={t} tin={tz + 1.4} tout={at('w6') - 0.2} pad={6} />
        <Frame b={corner} t={t} tin={tz + 3.2} tout={at('w6') - 0.2} pad={6} />
        <Frame b={link} t={t} tin={tc + 0.9} tout={tc + 2.0} pad={3} />
        <Pointer b={link} t={t} t0={tc + 0.6} t1={tc + 1.6} from={[link.x - 120, link.y + 160]} tout={tc + 2.0} />
        <Frame b={trackedT2} t={t} tin={at('y2') + 0.6} tout={at('y3') + 2.6} pad={2} />
        <Frame b={seasonT2} t={t} tin={at('y2') + 3.6} tout={at('y3') + 2.6} pad={2} />
        <Frame b={verdictT2} t={t} tin={at('y3') + 2.8} tout={at('y4')} pad={3} />
      </Screen>

      {/* the right-hand column */}
      <Card t={t} tin={0.6} tout={at('w4') - 0.3} x={COL.x} y={STAGE.y} w={COL.w}>
        <Kicker>Scouting report, two tracked games</Kicker>
        <div style={{height: 10}} />
        <Big size={50}>Dreamland Gran Canaria</Big>
        <div style={{height: 14}} />
        <Body size={30}>Two games of SkillCorner tracking, plus every player's season totals.</Body>
      </Card>
      <Card t={t} tin={at('w3') + 0.4} tout={at('w4') - 0.3} x={COL.x} y={STAGE.y + 330} w={COL.w}>
        <Kicker>Each dot</Kicker>
        <div style={{height: 8}} />
        <Body size={30}>A player at his most common spot in set half-court play.</Body>
      </Card>
      <Card t={t} tin={at('w4') + 0.6} tout={at('w5') + 0.2} x={COL.x} y={STAGE.y} w={COL.w}>
        <Kicker>Most tracked drives</Kicker>
        <div style={{height: 8}} />
        <Big>Isaiah Wong</Big>
        <div style={{height: 8}} />
        <Body size={30}>His spot: the right corner.</Body>
      </Card>
      <Card t={t} tin={tz + 1.4} tout={at('w6') - 0.3} x={COL.x} y={STAGE.y} w={COL.w} tone="mark">
        <Kicker>His season attempts</Kicker>
        <div style={{height: 10}} />
        <Row label="Restricted area" value="71" />
        {t >= tz + 3.2 && <Row label="Corner threes" value="15" />}
      </Card>
      <Card t={t} tin={tc + 2.2} tout={at('w7') - 0.2} x={COL.x} y={STAGE.y} w={COL.w} tone="mark">
        <Kicker>Drives to the left, opened</Kicker>
        <div style={{height: 10}} />
        <Body size={30}>The 11 that fit, on the court and in a list. One more click shows the 7 to the right.</Body>
      </Card>
      <Card t={t} tin={at('w7') + 1.1} tout={at('y2') - 0.3} x={COL.x} y={STAGE.y} w={COL.w}>
        <Kicker>One of the 11, from the tracking</Kicker>
        <div style={{height: 10}} />
        <Body size={30}>A drive to the left, off a pick, ending in a pull-up. Wong is ringed.</Body>
        <div style={{height: 14}} />
        <Body size={26} color={C.n70}>The ball position is predicted, not detected.</Body>
      </Card>
      <Card t={t} tin={at('y2') + 0.6} tout={at('y4') - 0.3} x={COL.x} y={STAGE.y} w={COL.w} tone="mark">
        <Kicker>Two tracked games</Kicker>
        <div style={{height: 6}} />
        <Big>
          {study.wong.tracked[0]} of {study.wong.tracked[1]} drives left
        </Big>
      </Card>
      <Card t={t} tin={at('y2') + 3.6} tout={at('y4') - 0.3} x={COL.x} y={STAGE.y + 200} w={COL.w}>
        <Kicker>His season</Kicker>
        <div style={{height: 6}} />
        <Big>{study.wong.seasonPct}% left</Big>
        <div style={{height: 6}} />
        <Body size={28} color={C.n70}>
          {study.wong.season[0]} of {study.wong.season[1]} drives
        </Body>
      </Card>
      <Card t={t} tin={at('y3') + 0.2} tout={at('y3') + 2.4} x={COL.x} y={STAGE.y + 430} w={COL.w}>
        <Big size={44} color={C.rust}>
          Why show the two games at all?
        </Big>
      </Card>
      {/* the page's answer: both numbers stay, and the row's verdict says which one the blend leans on (the chip's words
          before its colon, read from the capture; the share is recomputed from the study's m) */}
      <Card t={t} tin={at('y3') + 2.8} tout={at('y4') - 0.3} x={COL.x} y={STAGE.y + 430} w={COL.w} tone="mark">
        <Kicker>Under his two-game number</Kicker>
        <div style={{height: 8}} />
        <Big size={42}>{caps.captures.wong_card.texts['verdict-T2'].split(':')[0]}</Big>
        <div style={{height: 8}} />
        <Body size={28} color={C.n70}>
          His {study.wong.tracked[1]} drives carry {Math.round((100 * study.wong.tracked[1]) / (study.wong.tracked[1] + study.wong.m))}% of the weight.
        </Body>
      </Card>
    </>
  );
};

const Row: React.FC<{label: string; value: string}> = ({label, value}) => (
  <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginTop: 6}}>
    <Body size={32}>{label}</Body>
    <div style={{...NUM, fontSize: 48, color: C.navy}}>{value}</div>
  </div>
);

/** Part 2's question, full width, until the study begins. */
export const QuestionScene: React.FC<{t: number}> = ({t}) => (
  <>
    <Card t={t} tin={at('y4') + 0.1} tout={at('h1') - 0.35} x={STAGE.x + 160} y={STAGE.y + 170} w={1480}>
      <Kicker>The question</Kicker>
      <div style={{height: 18}} />
      <Big size={68}>How far should a small-sample number be pulled toward the league average?</Big>
      <div style={{height: 24}} />
      <Body size={32} color={C.n70}>
        And how much of a player's season do one or two tracked games recover?
      </Body>
    </Card>
  </>
);

/** The closing beat: back on the scouting page (the offence tab, then Wong's card with its counts), with the closing line's
 * idea and the links note. Fades in as the Open scene's cards leave (they leave at CLOSE_AT - 0.1). */
export const ClosingScene: React.FC<{t: number}> = ({t}) => {
  const t0 = at('o7');
  const fin = ramp(t, t0 - 0.1, t0 + 0.4);
  const cuts: [number, string][] = [
    [0, cap('page_off')],
    [t0 + 2.5, cap('wong_card')],
  ];
  const layers = layersAt(t, cuts);
  return (
    <>
      <div style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080, opacity: fin}}>
        <Screen {...SCREEN} cam={FULL} layers={layers} />
      </div>
      <Card t={t} tin={t0 + 0.3} tout={null} x={COL.x} y={STAGE.y} w={COL.w}>
        <Kicker>Scouting report</Kicker>
        <div style={{height: 10}} />
        <Big size={50}>What a player does, and how much evidence backs it.</Big>
      </Card>
      <Card t={t} tin={t0 + 2.2} tout={null} x={COL.x} y={STAGE.y + 380} w={COL.w} tone="mark">
        <Big size={46}>Code and report: links below</Big>
      </Card>
    </>
  );
};
