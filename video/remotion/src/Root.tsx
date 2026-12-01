import React from "react";
import { Audio, Composition, Sequence, staticFile, AbsoluteFill } from "remotion";
import timeline from "./timeline.json";
import { SCENES } from "./scenes";
import { C, useFade } from "./ui";

type Props = { withAudio: boolean };
const total = timeline.scenes.reduce((s, x) => s + x.frames, 0);

const Faded: React.FC<{ d: number; children: React.ReactNode }> = ({ d, children }) => {
  const o = useFade(d, 10, 10);
  return <AbsoluteFill style={{ opacity: o }}>{children}</AbsoluteFill>;
};

export const Demo: React.FC<Props> = ({ withAudio }) => {
  let from = 0;
  return (
    <AbsoluteFill style={{ background: C.paper }}>
      {timeline.scenes.map((sc) => {
        const S = SCENES[sc.scene];
        const el = (
          <Sequence key={sc.scene} from={from} durationInFrames={sc.frames} name={`${sc.scene} ${sc.title}`}>
            <Faded d={sc.frames}><S d={sc.frames} /></Faded>
            {withAudio && (
              <Sequence from={Math.round(sc.voice_offset * timeline.fps)}>
                <Audio src={staticFile(`audio/scene${String(sc.scene).padStart(2, "0")}.wav`)} />
              </Sequence>
            )}
          </Sequence>
        );
        from += sc.frames;
        return el;
      })}
    </AbsoluteFill>
  );
};

export const Root: React.FC = () => (
  <>
    <Composition id="MizanDemo" component={Demo} durationInFrames={total} fps={timeline.fps} width={1920} height={1080}
      defaultProps={{ withAudio: false } as Props} />
    {timeline.scenes.map((sc) => (
      <Composition key={sc.scene} id={`Scene${sc.scene}`} component={() => { const S = SCENES[sc.scene]; return <S d={sc.frames} />; }}
        durationInFrames={sc.frames} fps={timeline.fps} width={1920} height={1080} />
    ))}
  </>
);
