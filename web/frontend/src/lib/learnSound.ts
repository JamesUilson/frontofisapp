/** Qisqa ovoz effektlari (WebAudio — fayl yuklanmaydi). O'chirilsa localStorage'da eslab qoladi. */
const KEY = "fo_learn_sound";
let ctx: AudioContext | null = null;

export function soundOn(): boolean {
  try {
    return localStorage.getItem(KEY) !== "0";
  } catch {
    return true;
  }
}

export function setSound(on: boolean) {
  try {
    localStorage.setItem(KEY, on ? "1" : "0");
  } catch {
    /* e'tiborsiz */
  }
}

function tone(freq: number, start: number, duration: number, type: OscillatorType = "sine", gain = 0.08) {
  if (!ctx) return;
  const osc = ctx.createOscillator();
  const amp = ctx.createGain();
  osc.type = type;
  osc.frequency.value = freq;
  amp.gain.setValueAtTime(0, ctx.currentTime + start);
  amp.gain.linearRampToValueAtTime(gain, ctx.currentTime + start + 0.01);
  amp.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + start + duration);
  osc.connect(amp).connect(ctx.destination);
  osc.start(ctx.currentTime + start);
  osc.stop(ctx.currentTime + start + duration + 0.02);
}

export function play(kind: "correct" | "wrong" | "combo" | "finish" | "tap") {
  if (!soundOn()) return;
  try {
    ctx = ctx ?? new (window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)();
    if (ctx.state === "suspended") void ctx.resume();
    if (kind === "correct") {
      tone(660, 0, 0.12, "triangle");
      tone(990, 0.09, 0.18, "triangle");
    } else if (kind === "combo") {
      tone(660, 0, 0.1, "triangle");
      tone(880, 0.08, 0.1, "triangle");
      tone(1320, 0.16, 0.22, "triangle");
    } else if (kind === "wrong") {
      tone(220, 0, 0.18, "sawtooth", 0.05);
      tone(165, 0.12, 0.22, "sawtooth", 0.05);
    } else if (kind === "finish") {
      [523, 659, 784, 1047].forEach((f, i) => tone(f, i * 0.11, 0.25, "triangle"));
    } else {
      tone(440, 0, 0.05, "sine", 0.04);
    }
  } catch {
    /* ovoz qo'llab-quvvatlanmaydi */
  }
}
