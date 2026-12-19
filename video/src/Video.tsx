// The 3-minute cut. Scenes are switched by narration line (timeline.ts), so the cut re-times with the recording.
// Captions are the narration itself. Silent unless a recording exists (Voiced3).
import React, {useEffect, useState} from 'react';
import {AbsoluteFill, Audio, continueRender, delayRender, staticFile, useCurrentFrame} from 'remotion';
import {C, FPS} from './theme';
import {FONT_LOADS} from './fonts';
import {at} from './timeline.ts';
import {RECORDED} from './recorded.ts';
import {Caption, SectionStrip} from './scenes/Chrome';
import {ClosingScene, PageScene, QuestionScene} from './scenes/PageScenes';
import {BlendScene, ChartScene, DesignScene, FlawScene, LimitsScene, OpenScene, ResultScene, RuleScene} from './scenes/StudyScenes';

export const useFonts = () => {
  const [handle] = useState(() => delayRender('fonts'));
  useEffect(() => {
    Promise.all(FONT_LOADS.map((f) => document.fonts.load(f))).then(() => continueRender(handle));
  }, [handle]);
};

/** Which scene is on at t. Each scene draws its own entrances and exits inside its window. */
const Scenes: React.FC<{t: number}> = ({t}) => {
  if (t < at('y4')) return <PageScene t={t} />;
  if (t < at('h1')) return <QuestionScene t={t} />;
  if (t < at('h4')) return <DesignScene t={t} />;
  if (t < at('h6') - 0.1) return <ResultScene t={t} />;
  if (t < at('h10') - 0.05) return <ChartScene t={t} />;
  if (t < at('h11')) return <BlendScene t={t} />;
  if (t < at('o1')) return <FlawScene t={t} />;
  if (t < at('o2') - 0.1) return <RuleScene t={t} />;
  if (t < at('o4') - 0.05) return <LimitsScene t={t} />;
  if (t >= at('o7') - 0.1) return <ClosingScene t={t} />;
  return <OpenScene t={t} />;
};

export const Video: React.FC<{voiced?: boolean}> = ({voiced = false}) => {
  useFonts();
  const t = useCurrentFrame() / FPS;
  return (
    <AbsoluteFill style={{background: C.bg}}>
      <SectionStrip t={t} />
      <Scenes t={t} />
      <Caption t={t} />
      {voiced && RECORDED.audio && <Audio src={staticFile(RECORDED.audio)} />}
    </AbsoluteFill>
  );
};
