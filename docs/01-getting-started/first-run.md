# First run

## A file

1. Press **Add link** (Ctrl+N) and paste a link. After a moment you see the size, and whether the download can be
   paused.
2. Press **Download now**. A window shows the progress, the speed and the parts.
3. Press **Pause**, then **Resume**: it continues where it stopped.
4. At the end, press **Open file** or **Show in folder**.

![The window of one download](../images/progress.png)

From the browser it is even shorter: click a download on a web page, and TezLoad asks for the name and folder. Hold
**Alt** while you click if the browser should keep this one.

## A video

1. Press **Get video** (Ctrl+Shift+V), paste the address of the page and press **Find video**. This can take a
   minute.
2. Choose a line. "Video only" is fine: TezLoad adds the sound.
3. Press **Download now**. You see "Downloading", "Joining the parts" and "Finished".

![Choosing the quality of a video](../images/video.png)

## Only the sound

Do the same, but choose a line under **Audio only**, and the type at **Sound file**. "Keep the original" is always
the best sound; converting to FLAC makes the file larger, not better.

## Where are my files?

In `Downloads\TezLoad` (Windows) or `TezLoad` in your download folder (Ubuntu), sorted into `Documents`, `Music`,
`Video`, `Programs` and `Compressed`. You can change this: see [Categories](../04-feature-guides/categories.md).

## What just happened?

```
  you: paste a link            you: "Download now"
        |                             |
        v                             v
  TezLoad asks the server      the file is split into parts, each with its own connection
  for ONE byte. The answer            |
  has the size, the name and          v
  "can this be resumed?"       NAME.tezpart grows, the position is saved every second
                                      |
                                      v
                               all bytes there? --> renamed to NAME
```

The long version is in [Download engine](../03-core-components/download-engine.md). All settings are in
[Configuration](../07-code-reference/configuration.md).

---
Previous: [Installation](installation.md) · [All documents](../README.md) · Next: [Development setup](development-setup.md)
