# Sequence diagrams

A sequence diagram shows who talks to whom. Time runs from top to bottom.

## 1. Start

```
 user     run()        EngineService   Engine       App          window
  |--start->|               |            |           |             |
  |         |--"show" to a running copy? no answer   |             |
  |         |---start()---->|            |           |             |
  |         |               |--lock, database, list->|             |
  |         |<---ready------|            |           |             |
  |         |---create------------------------------>|             |
  |         |               |            |<--snapshot|             |
  |         |               |            |--copies-->|             |
  |         |               |            |           |--show_up--->|
  |<------------------------------------------------- visible -----|
```

**Explanation.** The window appears only when the list is known, but at the latest after 4 seconds. Code: `tezload/ui/application.py`.

## 2. Shutdown

```
 user     window      App        PipeServer   EngineService    downloads
  |--exit-->|          |             |              |              |
  |         |--signal->|             |              |              |
  |         |          |---stop()--->|              |              |
  |         |          |---stop()------------------>|              |
  |         |          |             |              |--pause all-->|
  |         |          |             |              |<--saved------|
  |         |          |             |              |--close database, release lock
  |         |          |<-----------ended-----------|              |
```

**Explanation.** First nothing new may come in, then everything is saved, then the database is closed.

## 3. Create and run a download

```
 window     Engine     Manager      SQLite     HttpTransfer     server
  |--add----->|           |            |             |             |
  |           |--add----->|--INSERT--->|             |             |
  |<--DownloadAdded-------|            |             |             |
  |           |           |--task------------------->|             |
  |           |           |            |             |--bytes=0-0->|
  |           |           |            |             |<--206, size-|
  |<--StatusChanged(downloading)---------------------|             |
  |           |           |            |             |==8 parts===>|
  |           |           |            |             |<===bytes====|
  |<--ProgressChanged (4 a second)-------------------|             |
  |           |           |            |<-positions--| (each second)
  |           |           |            |             |--flush, rename
  |<--StatusChanged(completed)-----------------------|             |
```

**Explanation.** The request `bytes=0-0` finds out size, name and support for parts. See [Download engine](../03-core-components/download-engine.md).

## 4. Pause

```
 window      Manager        task         connections      disk, SQLite
  |--pause----->|             |               |                |
  |             |--lock       |               |                |
  |             |--cancel---->|               |                |
  |             |             |--close------->|                |
  |             |             |--------flush, then positions-->|
  |<-----StatusChanged(paused)|               |                |
  |             |<---ended----|               |                |
  |             |--unlock     |               |                |
```

**Explanation.** `cancel` is a request. The manager waits until the task has really ended.

## 5. Resume

```
 window      Manager        task                 server
  |--resume---->|--new------->|                     |
  |             |             |--part file fits?    |
  |             |             |--bytes=0-0--------->|
  |             |             |<--size, ETag--------|
  |             |             |--same as before?    |
  |             |             |==bytes=POS-END=====>|
  |             |             |  If-Range: ETag     |
  |             |             |<==206===============|
```

**Explanation.** Two protections: the comparison before, and `If-Range` with each part. See [Pause and resume](../03-core-components/pause-resume.md).

## 6. Browser to file

```
 page     extension      host        PipeServer    Engine       user
  |--click-->|             |              |           |            |
  |          |--pause browser download    |           |            |
  |          |--add------->|--checked---->|--checked->|            |
  |          |             |              |           |--store, hold
  |          |<--accepted--|<-------------|<----------|            |
  |          |--cancel browser download   |           |            |
  |          |             |              |           |--question->|
  |          |             |              |           |<--"now"----|
  |          |             |              |           |--start     |
```

**Explanation.** The app answers before the user does. Without "accepted", the browser goes on.

## 7. Video

```
 window     Engine      yt-dlp      ffmpeg     ffprobe      disk
  |--probe---->|--JSON?--->|           |          |           |
  |<--formats--|<----------|           |          |           |
  |--add------>|--ids----->|           |          |           |
  |<--progress-|<--lines---|--picture, sound-------------- -->|
  |            |           |--join---->|--one file----------->|
  |            |---------check the streams------->|           |
  |            |---------------final name-------------------->|
  |<--completed|           |           |          |           |
```

**Explanation.** TezLoad reads the lines of yt-dlp and checks the result itself.

## 8. Queue

```
 Scheduler     QueueRunner        Manager
  |--start(2)----->|                 |
  |                |--start 1, 2, 3->|
  |                |<--job_ended(2)--|
  |                |--start 4------->|
  |                |<--job_ended ... |
  |                |--nothing left: queue finished --> countdown?
```

**Explanation.** Every end of a download calls `fill`, which keeps all places busy.

---
Previous: [System architecture diagrams](system-architecture.md) · [All documents](../README.md) · Next: [Workflow diagrams](workflow-diagrams.md)
