# Architecture principles

This page explains general ideas of software design and shows where TezLoad uses them. Each idea has the same parts: what, why, here, cost.

## Monolith or services?

- **What:** a **monolith** is one program that does everything. The opposite are many small services that talk over a network.
- **Why:** one program is easier to install, test and debug.
- **In TezLoad:** the app is a monolith with clear inner borders. Only parts that must live elsewhere are separate programs: extension, host, yt-dlp, ffmpeg.

```
   monolith                          services
  +-------------+               +----+   +----+   +----+
  | UI | engine |               | UI |-->| API|-->| DB |
  | storage     |               +----+   +----+   +----+
  +-------------+               each can fail and be updated alone
```

- **Cost:** one bad error can end everything. **Use it** for desktop apps and new projects. **Do not** when many teams must release separately.

## Layers

- **What:** code is arranged in floors. Each floor uses only the floors below.
- **Why:** you can replace a floor without touching those below.
- **In TezLoad:** `ui` -> `core` -> `engine`, `media`, `grabber`, `storage` -> plain data. The engine never imports the UI.

```
  ui         -- may use -->  core  -- may use -->  engine, storage
  engine     -- must not use -->  ui
```

- **Example:** the [command line](../04-feature-guides/command-line.md) uses the engine without a window.
- **Cost:** a new field may need changes in several layers. **Not needed** for a script of 100 lines.

## Separation of concerns

- **What:** each part cares about one subject.
- **In TezLoad:** `segments.py` knows only which connection loads which bytes. It knows nothing of HTTP, files or windows, so a test can play thousands of cases in seconds.

```
  which bytes?      how to ask?       where to write?     when to start?
  segments.py       net.py            files.py            queues.py
```

- **Cost:** more files, and you must know where to look.

## SOLID

Five rules for classes. They are advice, not laws.

| Rule | Meaning | In TezLoad | Where it is not followed |
|---|---|---|---|
| **S**ingle responsibility | One reason to change | `TokenBucket`, `PartFile` | `Engine` and `MainWindow` do many things |
| **O**pen/closed | Extend without changing old code | A new kind of transfer is a new class with `run()` | The manager still needs one more line in `_transfer_type` |
| **L**iskov substitution | A replacement behaves like the original | `FakeService` in the UI tests | - |
| **I**nterface segregation | Small interfaces | `Store` in `engine/transfer.py` asks for two methods only | `Api` in `core/api.py` is one large list |
| **D**ependency inversion | Depend on a description, not on a concrete part | `Transfer` knows the protocol `Store`, not SQLite | - |

A class with many responsibilities is not wrong at once. It becomes a problem when changes begin to disturb each other.

## Dependency injection

- **What:** a class gets its helpers from outside instead of creating them.
- **Why:** a test can give a harmless replacement.
- **In TezLoad:** `Engine` gets `emit`, `scheduler`, `find_login` and `run_power`.

```
  real app:  Engine(run_power = power.run)          --> the PC sleeps
  test:      Engine(run_power = list.append)        --> only remembers "sleep"
```

- **Cost:** more parameters. TezLoad uses no framework for it; plain parameters are enough.

## Clean architecture

- **What:** the rules of the program stand in the middle and know nothing of database, network or UI. All arrows point inwards.
- **In TezLoad:** partly used. `models.py` and `segments.py` are such a middle. But the manager imports the HTTP and FTP transfers directly.
- **Why not completely?** It would need more interfaces and translations of data. For one database and one UI, that is work without a benefit.
- **When it pays off:** long-lived systems with several databases or interfaces.

## Design patterns

A **pattern** is a well-known solution with a name.

| Pattern | Idea | In TezLoad |
|---|---|---|
| Facade | One simple door to a complicated inside | `Engine` |
| Bridge/Proxy | A stand-in that passes calls on | `EngineService`, `ui/bridge.py` |
| Observer | Tell everybody who listens | Qt signals, `emit` |
| Repository | All database access in one place | `DownloadStore`, `CategoryStore`, `QueueStore` |
| Template method | The base class gives the steps, the child fills them | `Transfer` with `HttpTransfer` and `FtpTransfer` |
| State machine | Fixed states with allowed changes | `_NEXT` in `models.py` |
| Model/View | Data and its display are separate | `DownloadModel` and the table |
| Strategy | Choose a method at runtime | `_transfer_type` chooses HTTP, FTP or media |

**Danger:** using a pattern because it has a name. First the problem, then the pattern.

## Error boundaries

- **What:** a place where errors are caught so that the rest goes on.
- **In TezLoad:** one failed download never ends the others, because `DownloadManager._run` catches everything. One broken browser message never ends the app (`BrowserRequests.handle`).

```
  +---------------- app ----------------+
  | +-- download 1 --+ +-- download 2 -+|
  | |  error ---> X  | |  goes on      ||
  | +----------------+ +---------------+|
  +-------------------------------------+
```

- **Cost:** a boundary can hide mistakes. So the type and place of unknown errors are logged.
- **Bad example:** `except Exception: pass` everywhere.

## Used here and possible later

| Used in TezLoad | Possible improvement, not built |
|---|---|
| Layers, facade, repositories | Split `Engine` and `MainWindow` |
| Injection by parameters | An interface for all transfers |
| Error boundaries | A log file, so that errors can be found later |

---
Previous: [Command line](../04-feature-guides/command-line.md) · [All documents](../README.md) · Next: [Concurrency and parallelism](concurrency-and-parallelism.md)
