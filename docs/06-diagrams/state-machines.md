# State machine diagrams

## 1. Download

```
              +----------------------- requeue ------------------------+
              v                                                        |
  (new) --> QUEUED --start--> PROBING --size known--> DOWNLOADING -----+
              ^  |                |                       |      |
              |  | pause          | pause/error           |      | video: ready to join
              |  v                v                       |      v
              | PAUSED <----------+------- pause ---------+   MERGING
              |  |                                        |      |
              +--+ resume                                 |      |
              |                                           v      v
              +------ resume ------ FAILED <--- error ----+------+
              |                                           |      |
              +-- download again -- COMPLETED <-- ready --+------+
```

| From | To |
|---|---|
| queued | probing, paused, failed |
| probing | downloading, queued, paused, failed |
| downloading | merging, completed, queued, paused, failed |
| merging | completed, queued, paused, failed |
| paused | queued, failed |
| failed | queued |
| completed | queued |

**Explanation.** The table is `_NEXT` in `tezload/core/models.py`. The diagram leaves out rare changes; the table is complete. After a crash, probing, downloading and merging become paused at the next start.

## 2. Queue

```
              start (user or schedule)
  STOPPED ------------------------------> RUNNING --+
     ^                                       |      | a download ends: fill
     |                                       |      |
     +------- stop (user or schedule) -------+ <----+
     |                                       |
     +------- nothing left to do ------------+--> action when finished?
```

**Explanation.** "Running" is only in memory (`QueueRunner.running`). After a restart of the app all queues are stopped, except when a schedule window is open.

## 3. Download that the browser sent

```
  ASKED ----> HELD ---- "Download now" ----> QUEUED --> ... started
               |  \---- "Add to queue" ----> QUEUED --> waits
               |
               `------- "Do not download" -> removed
```

**Explanation.** `held` is not a status in the database. It is a set of numbers in `DownloadManager`. The status is "queued", but no queue may start it. If the app ends before the answer, the download is an ordinary waiting one after the restart.

## 4. Look-up of a video in the extension

```
  IDLE --video appears or click--> WORKING --+--> READY   (kept 25 minutes)
                                     ^   |   |
                                     |   |   `--> FAILED --"Try again"--> WORKING
                                     +---+ asks every second
```

**Explanation.** Code: `extension/lib/video.js`.

## 5. Update of a tool

```
  OLD ACTIVE --> loading --> checked --> tried --> switch --> NEW ACTIVE
      ^             |           |          |                      |
      +-------------+-----------+----------+  any problem         |
      +------------------------------------------ "Go back" ------+
```

**Explanation.** Only the step "switch" changes something, and it is one small file.

---
Previous: [Workflow diagrams](workflow-diagrams.md) · [All documents](../README.md) · Next: [Data flow diagrams](data-flow.md)
