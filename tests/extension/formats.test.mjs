import test from "node:test";
import assert from "node:assert/strict";
import { groupFormats, sizeText, codecName, checkChoice } from "../../extension/lib/formats.js";

const f = (id, group, more = {}) => ({
  id, group, ext: "mp4", height: null, width: null, fps: null, videoCodec: null, audioCodec: null,
  hdr: null, bitrate: null, size: null, sizeIsGuess: false, language: null, note: null, ...more,
});
const formats = [
  f("18", "both", { height: 360, width: 640, fps: 30, videoCodec: "avc1.42001E", audioCodec: "mp4a.40.2", size: 10_485_760 }),
  f("137", "video", { height: 1080, width: 1920, fps: 60, videoCodec: "avc1.640028", size: 104_857_600 }),
  f("401", "video", { height: 2160, width: 3840, fps: 24, videoCodec: "av01.0.12M", hdr: "HDR10", size: 1_073_741_824, sizeIsGuess: true }),
  f("248", "video", { ext: "webm", height: 1080, width: 1920, fps: 30, videoCodec: "vp9" }),
  f("140", "audio", { ext: "m4a", audioCodec: "mp4a.40.2", bitrate: 129, size: 1_048_576 }),
  f("251", "audio", { ext: "webm", audioCodec: "opus", bitrate: 160, size: 2_097_152 }),
];

test("formats are grouped, sorted and named", () => {
  const groups = groupFormats(formats);
  assert.deepEqual(groups.map((g) => g.id), ["both", "video", "audio"]);
  const [both, video, audio] = groups;
  assert.deepEqual(both.options.map((o) => o.label), ["2160p HDR10", "1080p60", "1080p", "360p"]);
  assert.deepEqual(both.options.map((o) => o.ids), [["401", "140"], ["137", "140"], ["248", "251"], ["18"]]);
  assert.match(both.options[0].detail, /AV1.*about 1\.0 GB/);
  assert.match(both.options[1].detail, /MP4.*H\.264 \+ AAC.*101 MB/);
  assert.deepEqual(video.options.map((o) => o.ids), [["401"], ["137"], ["248"]]);
  assert.deepEqual(audio.options.map((o) => o.label), ["160 kbps", "129 kbps"]);
});

test("empty groups are left out and unknown values are not invented", () => {
  const groups = groupFormats([f("0", "video")]);
  assert.deepEqual(groups.map((g) => g.id), ["video"]);
  assert.equal(groups[0].options[0].label, "Unknown quality");
  assert.deepEqual(groupFormats([]), []);
  assert.deepEqual(groupFormats(null), []);
});

test("tall videos use the short side as quality", () => {
  assert.equal(groupFormats([f("1", "both", { height: 1920, width: 1080 })])[0].options[0].label, "1080p");
});

test("the original language is preferred for the sound", () => {
  const list = [f("v", "video", { height: 720 }),
    f("dub", "audio", { ext: "m4a", bitrate: 200, language: "de", note: "dubbed" }),
    f("orig", "audio", { ext: "m4a", bitrate: 100, language: "en", note: "original (default)" })];
  assert.deepEqual(groupFormats(list)[0].options[0].ids, ["v", "orig"]);
});

test("sizes and codecs in plain words", () => {
  assert.equal(sizeText(512), "512 B");
  assert.equal(sizeText(1_536), "1.5 KB");
  assert.equal(sizeText(null), "");
  assert.equal(codecName("hev1.1.6"), "H.265");
  assert.equal(codecName("none"), "");
});

test("choices from a page are checked", () => {
  assert.deepEqual(checkChoice({ ids: ["1", "2"], extra: 1 }), { formatIds: ["1", "2"] });
  assert.deepEqual(checkChoice({ ids: ["1"], audioOnly: true, convert: "mp3" }), { formatIds: ["1"], audioOnly: true, convertAudio: "mp3" });
  for (const bad of [null, {}, { ids: [] }, { ids: ["1", "2", "3"] }, { ids: [1] }, { ids: ["1"], audioOnly: true, convert: "exe" }]) {
    assert.equal(checkChoice(bad), null);
  }
});

test("the sound that is added has a known size, so the total can be shown", () => {
  const video = f("299", "video", { height: 1080, size: 1000 });
  const sounds = [
    f("233", "audio", { language: "en", note: "Default, high" }),
    f("140", "audio", { ext: "m4a", language: "en", bitrate: 129, size: 200, note: "medium" }),
    f("140-hi", "audio", { ext: "m4a", language: "hi", bitrate: 300, size: 500, note: "medium" }),
  ];
  const [both] = groupFormats([video, ...sounds]);
  assert.deepEqual(both.options[0].ids, ["299", "140"]);
  assert.match(both.options[0].detail, /1\.2 KB/);
});
