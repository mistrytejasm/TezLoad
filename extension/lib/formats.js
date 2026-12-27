// Turns the app's format list into groups and labels a person can read. No chrome.* calls here.

const CODECS = [
  [/^(avc|h264)/, "H.264"], [/^(hev|hvc|h265)/, "H.265"], [/^(vp9|vp09)/, "VP9"], [/^(vp8|vp08)/, "VP8"], [/^av01/, "AV1"],
  [/^(mp4a|aac)/, "AAC"], [/^opus/, "Opus"], [/^vorbis/, "Vorbis"], [/^mp3/, "MP3"], [/^flac/, "FLAC"],
  [/^(ec-3|eac3)/, "E-AC-3"], [/^(ac-3|ac3)/, "AC-3"],
];
export const CONVERT = ["mp3", "m4a", "flac", "wav"];

export function codecName(codec) {
  const text = String(codec ?? "").toLowerCase();
  if (!text || text === "none") return "";
  return CODECS.find(([pattern]) => pattern.test(text))?.[1] ?? text.split(".")[0].slice(0, 12);
}

export function sizeText(bytes) {
  if (!(bytes > 0)) return "";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let step = 0;
  while (bytes >= 1024 && step < units.length - 1) {
    bytes /= 1024;
    step++;
  }
  return `${step && bytes < 100 ? bytes.toFixed(1) : Math.round(bytes)} ${units[step]}`;
}

const quality = (f) => (f.width > 0 && f.width < f.height ? f.width : f.height) || 0;
const byQuality = (a, b) => quality(b) - quality(a) || (b.fps ?? 0) - (a.fps ?? 0) || (b.bitrate ?? 0) - (a.bitrate ?? 0);

function videoLabel(f) {
  const lines = quality(f);
  if (!lines) return f.hdr ? `Unknown quality ${f.hdr}` : "Unknown quality";
  return `${lines}p${f.fps > 31 ? Math.round(f.fps) : ""}${f.hdr ? ` ${f.hdr}` : ""}`;
}

function detail(f, sound) {
  const codecs = [codecName(f.videoCodec), codecName((sound ?? f).audioCodec)].filter(Boolean).join(" + ");
  const known = f.size > 0 && (!sound || sound.size > 0);
  const size = known ? sizeText(f.size + (sound?.size ?? 0)) : "";
  const guess = f.sizeIsGuess || sound?.sizeIsGuess;
  const language = f.group === "audio" ? f.language : null;
  const note = f.group === "audio" ? String(f.note ?? "").slice(0, 60) : "";
  return [String(f.ext ?? "").toUpperCase(), codecs, language, note, size && (guess ? `about ${size}` : size)].filter(Boolean).join(" · ");
}

/** The best sound to join with a silent video: original language, known size, same file family, then bitrate. */
function soundFor(video, sounds) {
  const marks = (a) => [/original/i, /default/i].map((mark) => Number(mark.test(a.note ?? "")));
  // Only one copy of the main sound may be marked, so its language counts and not the mark.
  const { language } = [...sounds].sort((a, b) => {
    const [x, y] = [marks(a), marks(b)];
    return y[0] - x[0] || y[1] - x[1] || (b.bitrate ?? 0) - (a.bitrate ?? 0);
  })[0] ?? {};
  const family = video.ext === "webm" ? ["webm", "weba", "opus", "ogg"] : ["m4a", "mp4", "aac"];
  const score = (a) => [
    marks(a)[0], a.language === language ? 1 : 0, a.size > 0 ? 1 : 0, marks(a)[1],
    /drc/i.test(a.note ?? "") ? 0 : 1, family.includes(a.ext) ? 1 : 0, a.bitrate ?? 0,
  ];
  return sounds.reduce((best, a) => {
    if (!best) return a;
    const [x, y] = [score(a), score(best)];
    const at = x.findIndex((v, i) => v !== y[i]);
    return at >= 0 && x[at] > y[at] ? a : best;
  }, null);
}

export function groupFormats(formats) {
  const all = (Array.isArray(formats) ? formats : []).filter((f) => f && typeof f.id === "string" && f.id);
  const of = (group) => all.filter((f) => f.group === group).sort(byQuality);
  const sounds = of("audio");
  const videos = of("video");
  const joined = videos.flatMap((f) => {
    const sound = soundFor(f, sounds);
    return sound ? [{ f, sound }] : [];
  });
  const both = [...of("both").map((f) => ({ f })), ...joined].sort((a, b) => byQuality(a.f, b.f));
  const groups = [
    { id: "both", title: "Video + audio", options: both.map(({ f, sound }) => ({
      ids: sound ? [f.id, sound.id] : [f.id], label: videoLabel(f), detail: detail(f, sound) })) },
    { id: "video", title: "Video only (no sound)", options: videos.map((f) => ({ ids: [f.id], label: videoLabel(f), detail: detail(f) })) },
    { id: "audio", title: "Audio only", options: sounds.map((f) => ({
      ids: [f.id], label: f.bitrate > 0 ? `${Math.round(f.bitrate)} kbps` : "Original audio", detail: detail(f) })) },
  ];
  return groups.filter((g) => g.options.length);
}

/** Checks a choice that came from a content script. Returns the fields for add_media, or null. */
export function checkChoice(choice) {
  const ids = choice?.ids;
  if (!Array.isArray(ids) || ids.length < 1 || ids.length > 2) return null;
  if (!ids.every((id) => typeof id === "string" && id && id.length <= 200)) return null;
  const fields = { formatIds: [...ids] };
  if (choice.audioOnly === true) fields.audioOnly = true;
  if (choice.convert) {
    if (!fields.audioOnly || !CONVERT.includes(choice.convert)) return null;
    fields.convertAudio = choice.convert;
  }
  return fields;
}
