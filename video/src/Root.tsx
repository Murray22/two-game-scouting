import React from 'react';
import {Composition} from 'remotion';
import {Video} from './Video';
import {DURATION_S} from './timeline.ts';
import {RECORDED} from './recorded.ts';
import {FPS, HEIGHT, WIDTH} from './theme';

const frames = Math.round(DURATION_S * FPS);
const Voiced: React.FC = () => <Video voiced />;

export const Root: React.FC = () => (
  <>
    <Composition id="Main3" component={Video} durationInFrames={frames} fps={FPS} width={WIDTH} height={HEIGHT} />
    {RECORDED.audio && <Composition id="Voiced3" component={Voiced} durationInFrames={frames} fps={FPS} width={WIDTH} height={HEIGHT} />}
  </>
);
