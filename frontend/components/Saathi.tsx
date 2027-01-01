"use client";
import React, { useEffect, useRef } from "react";

const EYES = [{ x: 204, y: 212 }, { x: 276, y: 212 }];
const REACH = { x: 9, y: 5 }; // how far a pupil can move
const FULL_REACH_PX = 250; // the pointer distance at which it has moved that far

const PIVOT = { x: -60, y: 200 }; // the middle of the scales' beam
const ARM = 92; // from there to each pan
const TILT = 9; // degrees, at most

const INK = "#14211d";
const SKIN = "#c98658";
const SHADE = "#a9683f";
const DUPATTA = "#ff8a5c";

/** Lady Justice, but with her eyes open. Her eyes and scales follow the pointer, or the last tap. Decorative. */
export default function Saathi({ className = "" }: { className?: string }) {
  const drawing = useRef<SVGSVGElement>(null);
  const pupils = useRef<(SVGGElement | null)[]>([]);
  const beam = useRef<SVGPathElement>(null);
  const pans = useRef<(SVGGElement | null)[]>([]);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    // Moved directly, as rendering on every pointer move would be wasteful
    const look = (e: PointerEvent) => {
      const toScreen = drawing.current?.getScreenCTM();
      if (!toScreen) return;
      EYES.forEach((eye, i) => {
        const center = new DOMPoint(eye.x, eye.y).matrixTransform(toScreen);
        const dx = e.clientX - center.x;
        const dy = e.clientY - center.y;
        const far = Math.hypot(dx, dy) || 1;
        const share = Math.min(1, far / FULL_REACH_PX) / far;
        pupils.current[i]!.style.transform = `translate(${dx * share * REACH.x}px, ${dy * share * REACH.y}px)`;
      });

      // The pan nearer the pointer goes down
      const pivot = new DOMPoint(PIVOT.x, PIVOT.y).matrixTransform(toScreen);
      const tilt = -TILT * Math.max(-1, Math.min(1, (e.clientX - pivot.x) / FULL_REACH_PX));
      const drop = ARM * Math.sin((tilt * Math.PI) / 180);
      beam.current!.style.transform = `rotate(${-tilt}deg)`;
      pans.current[0]!.style.transform = `translateY(${drop}px)`;
      pans.current[1]!.style.transform = `translateY(${-drop}px)`;
    };
    window.addEventListener("pointermove", look, { passive: true });
    window.addEventListener("pointerdown", look, { passive: true });
    return () => {
      window.removeEventListener("pointermove", look);
      window.removeEventListener("pointerdown", look);
    };
  }, []);

  return (
    <svg ref={drawing} viewBox="-200 0 680 520" preserveAspectRatio="xMidYMax" aria-hidden className={className} strokeLinecap="round" strokeLinejoin="round">
      {/* The raised arm, holding the scales */}
      <path d="M-84 316h50c6 70 40 120 96 150v54H-70c-12-70-18-140-14-204z" fill="#fff" />
      <path d="M-84 316h50" stroke={DUPATTA} strokeWidth="9" />
      <path d="M-79 311c4-50 3-90-1-140h42c-3 50-2 90 1 140z" fill={SKIN} />
      <path d="M-78 284h40M-78 272h40" stroke={DUPATTA} strokeWidth="6" />
      <path d={`M${PIVOT.x} 112V${PIVOT.y}`} stroke={INK} strokeWidth="7" />
      <circle cx={PIVOT.x} cy="108" r="8" fill={INK} />
      <rect x="-88" y="134" width="56" height="50" rx="20" fill={SKIN} />
      <path d="M-84 150h30M-86 161h32M-83 172h28" stroke={SHADE} strokeWidth="4" />
      <path d="M-36 176c-2-16-10-26-22-28" fill="none" stroke={SHADE} strokeWidth="4" />

      {[-1, 1].map((side, i) => {
        const x = PIVOT.x + side * ARM;
        return (
          <g key={side} ref={(element) => { pans.current[i] = element; }} className="saathi-scales">
            <path d={`M${x} ${PIVOT.y}l-34 104M${x} ${PIVOT.y}l34 104`} stroke={INK} strokeWidth="3" />
            {side < 0 ? (
              <>
                {/* A place on the map in one pan, a law book in the other */}
                <path d={`M${x} 303c-10-11-19-19-19-31a19 19 0 0 1 38 0c0 12-9 20-19 31z`} fill={INK} />
                <circle cx={x} cy="272" r="7" fill="#fff" />
              </>
            ) : (
              <>
                <rect x={x - 19} y="260" width="38" height="43" rx="4" fill={INK} />
                <path d={`M${x - 13} 296h32`} stroke="#fff" strokeWidth="4" />
                <path d={`M${x - 8} 271h18M${x - 8} 279h12`} stroke="#ffc629" strokeWidth="3" />
              </>
            )}
            <path d={`M${x - 42} 303h84c-4 20-20 29-42 29s-38-9-42-29z`} fill={DUPATTA} />
          </g>
        );
      })}
      <path
        ref={beam}
        className="saathi-scales"
        style={{ transformOrigin: `${PIVOT.x}px ${PIVOT.y}px` }}
        d={`M${PIVOT.x - ARM} ${PIVOT.y}h${2 * ARM}`}
        stroke={INK}
        strokeWidth="8"
      />
      <circle cx={PIVOT.x} cy={PIVOT.y} r="9" fill="#ffc629" stroke={INK} strokeWidth="5" />

      {/* Hair behind the head */}
      <path d="M240 62C158 62 124 128 126 204c1 58-2 98 26 122 22 18 52 20 88 20h96c26-30 17-80 18-142C356 128 322 62 240 62z" fill={INK} />

      {/* Neck, kurta and dupatta */}
      <path d="M206 290h68v62c0 22-68 22-68 0z" fill={SHADE} />
      <path d="M40 520c2-92 34-134 96-150l68-20c10 34 62 34 72 0l68 20c62 16 94 58 96 150z" fill="#fff" />
      <path d="M204 349c4 42 20 72 36 88 16-16 32-46 36-88-12 26-60 26-72 0z" fill={SKIN} />
      <path d="M202 350c4 44 20 76 38 94 18-18 34-50 38-94" fill="none" stroke={INK} strokeWidth="5" />
      <path d="M240 446v74" stroke={INK} strokeWidth="4" />
      {[466, 488, 510].map((y) => <circle key={y} cx="240" cy={y} r="5" fill="#ffc629" stroke={INK} strokeWidth="3" />)}
      <path d="M40 520c2-92 34-134 96-150l50-15c-6 58-22 112-60 165z" fill={DUPATTA} />
      <path d="M150 372c-4 54-20 102-48 148M112 384c-8 48-22 92-40 136" fill="none" stroke="#fff" strokeOpacity=".35" strokeWidth="3" />
      <path d="M186 355c-6 58-22 112-60 165" fill="none" stroke="#ffc629" strokeWidth="6" />

      {/* Ears and earrings */}
      {[[158, 222], [322, 222]].map(([x, y]) => (
        <g key={x}>
          <ellipse cx={x} cy={y} rx="12" ry="19" fill={SHADE} />
          <circle cx={x} cy={y + 20} r="5" fill="#ffc629" />
          <path d={`M${x - 11} ${y + 40}a11 13 0 0 1 22 0z`} fill="#ffc629" />
          {[-8, 0, 8].map((offset) => <circle key={offset} cx={x + offset} cy={y + 44} r="2.500" fill="#fff" />)}
        </g>
      ))}

      {/* Face */}
      <path d="M160 196c0-66 34-104 80-104s80 38 80 104c0 62-36 122-80 122s-80-60-80-122z" fill={SKIN} />
      <ellipse cx="190" cy="248" rx="17" ry="10" fill="#b4573f" opacity=".3" />
      <ellipse cx="290" cy="248" rx="17" ry="10" fill="#b4573f" opacity=".3" />

      {EYES.map((eye, i) => {
        const almond = `M${eye.x - 25} ${eye.y + 2}q25-31 50 0q-25 21-50 0z`;
        const outer = i === 0 ? -1 : 1;
        return (
          <g key={eye.x}>
            <clipPath id={`saathi-eye-${i}`}><path d={almond} /></clipPath>
            <g className="saathi-eye">
              <path d={almond} fill="#fff" />
              <g clipPath={`url(#saathi-eye-${i})`}>
                <g ref={(element) => { pupils.current[i] = element; }} className="saathi-pupil">
                  <circle cx={eye.x} cy={eye.y - 1} r="11.500" fill="#5b3216" />
                  <circle cx={eye.x} cy={eye.y - 1} r="6.500" fill={INK} />
                  <circle cx={eye.x + 4} cy={eye.y - 5} r="3" fill="#fff" />
                </g>
              </g>
              <path d={`M${eye.x - 25} ${eye.y + 2}q25-31 50 0`} fill="none" stroke={INK} strokeWidth="5" />
              <path d={`M${eye.x + outer * 25} ${eye.y + 2}l${outer * 8}-7`} stroke={INK} strokeWidth="5" />
            </g>
            <path d={`M${eye.x - outer * 22} ${eye.y - 29}q${outer * 24}-14 ${outer * 50} 3`} fill="none" stroke={INK} strokeWidth="6.500" />
          </g>
        );
      })}

      <circle cx="240" cy="178" r="5" fill={INK} />
      <path d="M242 216c-2 16-10 26-8 32 3 6 10 6 15 3" fill="none" stroke={SHADE} strokeWidth="4.500" />
      <circle cx="254" cy="244" r="2.500" fill="#fff" />
      <path d="M214 272c10-6 18-7 26-3 8-4 16-3 26 3-8 14-16 19-26 19s-18-5-26-19z" fill="#8c3f30" />
      <path d="M219 274q21 7 42 0q-21 13-42 0z" fill="#fff" />

      {/* Hair in front, parted in the middle, and the braid */}
      <path d="M240 84c-14 44-56 58-76 104-4 12-6 24-7 34-22-60 6-152 83-152s105 92 83 152c-1-10-3-22-7-34-20-46-62-60-76-104z" fill={INK} />
      <path d="M240 72v22" stroke="#4a443a" strokeWidth="3" />
      <path d="M340 300c30 20 32 46 20 62 18 14 18 38 4 52 14 14 12 38-4 50 8 16 4 36-8 56h-40c-10-20-10-40 0-54-14-14-14-36 0-50-12-16-10-38 6-50-10-20-6-44 22-66z" fill={INK} />
      <path d="M318 366q22 14 42-4M312 416q26 14 52-2M312 466q26 14 48-2" fill="none" stroke="#4a443a" strokeWidth="4" />
    </svg>
  );
}
