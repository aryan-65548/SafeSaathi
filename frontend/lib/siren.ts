/** A wailing siren. Create it when the user taps: phones refuse sound that no tap started. */
export function createSiren() {
  const context = new AudioContext();
  let playing: OscillatorNode[] = [];

  const stop = () => {
    playing.forEach((oscillator) => oscillator.stop());
    playing = [];
  };

  return {
    start() {
      stop();
      context.resume();
      const tone = new OscillatorNode(context, { type: "square", frequency: 900 });
      // A second, very slow oscillator moves the tone up and down between 600 and 1200 Hz
      const wail = new OscillatorNode(context, { type: "triangle", frequency: 0.7 });
      wail.connect(new GainNode(context, { gain: 300 })).connect(tone.frequency);
      tone.connect(new GainNode(context, { gain: 0.6 })).connect(context.destination);
      playing = [tone, wail];
      playing.forEach((oscillator) => oscillator.start());
    },
    stop,
    close() {
      stop();
      context.close();
    }
  };
}
