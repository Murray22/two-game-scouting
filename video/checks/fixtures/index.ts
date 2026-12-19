// Fixture compositions for the sensors' own tests: each planted defect must make its sensor fail.
// Adapted from the football entry's checks/fixtures/index.ts (the author's own code, MIT); numbers changed to this entry's.
import React, {useEffect} from 'react';
import {AbsoluteFill, Composition, registerRoot, useCurrentFrame} from 'remotion';

const label = (style: React.CSSProperties, text: string) =>
  React.createElement('div', {style: {position: 'absolute', fontFamily: 'sans-serif', fontSize: 60, whiteSpace: 'nowrap', color: '#fff', ...style}}, text);

const Clean: React.FC = () =>
  React.createElement(AbsoluteFill, {style: {background: '#000'}}, label({left: 100, top: 100}, 'Blend 15.3'), label({left: 100, top: 300}, 'm 39.1 drives'));
const Overlap: React.FC = () =>
  React.createElement(AbsoluteFill, {style: {background: '#000'}}, label({left: 100, top: 100}, 'Raw two-game 21.3'), label({left: 160, top: 120}, 'League 22.5'));
const Outside: React.FC = () => React.createElement(AbsoluteFill, {style: {background: '#000'}}, label({left: 1700, top: 100}, 'Label past the right edge'));
const Boom: React.FC = () => {
  useEffect(() => {
    setTimeout(() => {
      throw new Error('planted runtime error');
    }, 0);
  }, []);
  return React.createElement(AbsoluteFill, {style: {background: '#000'}}, label({left: 100, top: 100}, 'Blend 15.3'));
};
const FakeNumber: React.FC = () => React.createElement(AbsoluteFill, {style: {background: '#000'}}, label({left: 100, top: 100}, 'The blend misses by 4.37 points'));
const Covered: React.FC = () => {
  const f = useCurrentFrame();
  return React.createElement(
    AbsoluteFill,
    {style: {background: '#000'}},
    label({left: 100, top: 100}, `Hidden text ${f}`),
    React.createElement('div', {style: {position: 'absolute', left: 60, top: 60, width: 900, height: 200, background: '#222'}}),
    label({left: 100, top: 400}, 'Visible text'),
  );
};
const ClippedCard: React.FC = () =>
  React.createElement(
    AbsoluteFill,
    {style: {background: '#000'}},
    React.createElement('div', {style: {position: 'absolute', left: 100, top: 100, width: 400, height: 100, clipPath: 'inset(0 85% 0 0)'}}, label({left: 0, top: 0}, '39.1 drives')),
  );
const ClippedOverflow: React.FC = () =>
  React.createElement(
    AbsoluteFill,
    {style: {background: '#000'}},
    React.createElement('div', {style: {position: 'absolute', left: 100, top: 100, width: 150, height: 100, overflow: 'hidden'}}, label({left: 0, top: 0}, 'Raw two-game 21.3')),
  );
const BriefClip: React.FC = () => {
  const f = useCurrentFrame();
  return React.createElement(
    AbsoluteFill,
    {style: {background: '#000'}},
    React.createElement('div', {style: {position: 'absolute', left: 100, top: 100, width: 400, height: 100, clipPath: f === 7 ? 'inset(0 85% 0 0)' : 'none'}}, label({left: 0, top: 0}, '39.1 drives')),
  );
};
const WholeCard: React.FC = () => {
  const f = useCurrentFrame();
  return React.createElement(
    AbsoluteFill,
    {style: {background: '#000'}},
    React.createElement('div', {style: {position: 'absolute', left: 100, top: 100, width: 400, height: 100, opacity: 1 - f / 40, clipPath: 'inset(0 0% 0 0)', overflow: 'hidden'}}, label({left: 0, top: 0}, '39.1 drives')),
  );
};

const comp = (id: string, component: React.FC, durationInFrames = 30) => React.createElement(Composition, {id, component, durationInFrames, fps: 30, width: 1920, height: 1080});
const Root: React.FC = () =>
  React.createElement(
    React.Fragment,
    null,
    comp('Clean', Clean),
    comp('Overlap', Overlap),
    comp('Outside', Outside),
    comp('Boom', Boom),
    comp('FakeNumber', FakeNumber),
    comp('Covered', Covered),
    comp('ClippedCard', ClippedCard),
    comp('ClippedOverflow', ClippedOverflow),
    comp('BriefClip', BriefClip),
    comp('WholeCard', WholeCard),
    comp('TooLong', Clean, 181 * 30),
  );

registerRoot(Root);
