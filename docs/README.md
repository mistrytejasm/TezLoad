# TezLoad documentation

How TezLoad works, why it is built like this, and how to build something similar. Written for beginners: every technical word is explained, and the [glossary](glossary.md) has them all.

**Status:** describes version 0.1.0, checked against the source on 2026-12-27. Every document says what is implemented, what is missing, and what was never tested.

## Where to start

| You want to | Read |
|---|---|
| Understand everything in one go | [Step-by-step guide](01-getting-started/step-by-step-guide.md) |
| Use TezLoad | [Installation](01-getting-started/installation.md), [First run](01-getting-started/first-run.md), [User guide](USER_GUIDE.md) |
| Solve a problem | [Troubleshooting](troubleshooting.md), [FAQ](faq.md) |
| Understand it quickly | [System overview](02-architecture/system-overview.md), then [Download engine](03-core-components/download-engine.md) |
| Change the code | [Development setup](01-getting-started/development-setup.md), [Directory structure](02-architecture/directory-structure.md), [Running tests](08-testing/running-tests.md) |
| Learn to build one | [Build from scratch](09-build-from-scratch/README.md) |
| Prepare for an interview on system design | [Section 05](#05-system-design) |

```
  01 start --> 02 architecture --> 03 components --> 04 features
                     |                                   |
                     v                                   v
               05 system design                    08 testing --> 10 release
                     |                                   |
                     v                                   v
               09 build your own                   11 improvements

  06 diagrams and 07 code reference: to look things up
```

## 01 Getting started

| Document | What it explains |
|---|---|
| [Step-by-step guide](01-getting-started/step-by-step-guide.md) | Everything on one page, in small steps with drawings. **Start here** |
| [Project overview](01-getting-started/project-overview.md) | What TezLoad is, for whom, and what works today |
| [Installation](01-getting-started/installation.md) | Install, connect the browser, update and uninstall |
| [First run](01-getting-started/first-run.md) | The first download, video and sound file |
| [Development setup](01-getting-started/development-setup.md) | Run TezLoad from the source |

## 02 Architecture

| Document | What it explains |
|---|---|
| [System overview](02-architecture/system-overview.md) | The whole system on one page: programs, threads, layers |
| [Technology stack](02-architecture/technology-stack.md) | Every technology, why it is used, and what could replace it |
| [Directory structure](02-architecture/directory-structure.md) | What each folder and file is responsible for |
| [Application lifecycle](02-architecture/application-lifecycle.md) | From the double-click to the exit |
| [Component architecture](02-architecture/component-architecture.md) | The 15 questions about each main part |
| [Architecture decisions](02-architecture/architecture-decisions.md) | What was chosen, and what each choice costs |

## 03 Core components

| Document | What it explains |
|---|---|
| [URL processing](03-core-components/url-processing.md) | How a link is checked, cleaned and turned into a name |
| [Network and HTTP](03-core-components/network-and-http.md) | Requests, redirects, cookies, logins, proxy, errors |
| [Download engine](03-core-components/download-engine.md) | Parts, connections, writing, finishing |
| [Pause and resume](03-core-components/pause-resume.md) | Stopping, continuing, and never mixing two versions |
| [Download manager](03-core-components/download-manager.md) | States, commands and tasks |
| [Queues and scheduler](03-core-components/queues-and-scheduler.md) | Order, limits and times |
| [File management](03-core-components/file-management.md) | Names, part files, disk errors |
| [Persistence](03-core-components/persistence.md) | The database and the other files |
| [Progress tracking](03-core-components/progress-tracking.md) | From a received byte to the progress bar |
| [Metadata extraction](03-core-components/metadata-extraction.md) | How the qualities of a video are found |
| [Video download](03-core-components/video-download.md) | How a video is loaded, joined and checked |
| [Browser integration](03-core-components/browser-integration.md) | Extension, native host and pipe |
| [User interface](03-core-components/user-interface.md) | Windows, dialogs and their connection to the engine |

## 04 Feature guides

| Document | What it explains |
|---|---|
| [Add a link](04-feature-guides/add-a-link.md) | The window "Add link", and duplicates |
| [Catch browser downloads](04-feature-guides/catch-browser-downloads.md) | Taking over a download from the browser |
| [Video button in the browser](04-feature-guides/video-button-in-the-browser.md) | The button on videos and the early look-up |
| [Download a video](04-feature-guides/download-a-video.md) | Qualities, playlists, subtitles |
| [Audio only](04-feature-guides/audio-only.md) | Only the sound, and converting it |
| [Progress window](04-feature-guides/progress-window.md) | One window for each download |
| [Speed limit and network speed](04-feature-guides/speed-limit-and-network-speed.md) | Limits, and the speed of the whole PC |
| [Queues and schedule](04-feature-guides/queues-and-schedule.md) | Later, at night, in order |
| [When everything is finished](04-feature-guides/when-finished.md) | Close, sleep or shut down after the last download |
| [Many links at once](04-feature-guides/many-links.md) | Patterns, pasted text and all links of a page |
| [Website grabber](04-feature-guides/website-grabber.md) | Collecting the files of a website |
| [Categories](04-feature-guides/categories.md) | Files sorted into folders |
| [Refresh an expired link](04-feature-guides/refresh-an-expired-link.md) | A new link for an old download |
| [Checksum](04-feature-guides/checksum.md) | Is the file complete and correct? |
| [Logins and proxy](04-feature-guides/logins-and-proxy.md) | Passwords and proxies |
| [FTP downloads](04-feature-guides/ftp-downloads.md) | FTP and FTPS |
| [Private windows](04-feature-guides/private-windows.md) | Downloads that leave no trace in the list |
| [Remove, export and import](04-feature-guides/remove-import-export.md) | Clearing, saving and moving the list |
| [Virus scan and safe opening](04-feature-guides/virus-scan-and-safe-opening.md) | Defender, the internet mark, and programs |
| [Video tool updates](04-feature-guides/video-tool-updates.md) | Update yt-dlp, Deno and ffmpeg, and go back |
| [Tray, copied links and start with the PC](04-feature-guides/tray-clipboard-and-startup.md) | Icon next to the clock, copied links, start with the PC |
| [Languages and themes](04-feature-guides/languages-and-themes.md) | English, Hindi, Gujarati, light and dark |
| [Command line](04-feature-guides/command-line.md) | TezLoad without a window |

## 05 System design

| Document | What it explains |
|---|---|
| [Architecture principles](05-system-design/architecture-principles.md) | Layers, SOLID, patterns, dependency injection |
| [Concurrency and parallelism](05-system-design/concurrency-and-parallelism.md) | Threads, async, races, deadlocks, backpressure |
| [Event-driven design](05-system-design/event-driven-design.md) | Events, commands, producers and consumers |
| [Queues, state machines and idempotency](05-system-design/queues-and-state-machines.md) | Queues, states, idempotency |
| [Networking and HTTP explained](05-system-design/networking-and-http.md) | HTTP explained from zero |
| [Reliability and recovery](05-system-design/reliability-and-recovery.md) | Retries, crashes, logging |
| [Security](05-system-design/security.md) | Attacks, protections, weak points |
| [Performance](05-system-design/performance.md) | Memory, CPU, disk, network |

## 06 Diagrams

| Document | What it explains |
|---|---|
| [System architecture diagrams](06-diagrams/system-architecture.md) | The parts and how they connect |
| [Sequence diagrams](06-diagrams/sequence-diagrams.md) | Who talks to whom, in order |
| [Workflow diagrams](06-diagrams/workflow-diagrams.md) | What happens, step by step |
| [State machine diagrams](06-diagrams/state-machines.md) | All states and changes |
| [Data flow diagrams](06-diagrams/data-flow.md) | Where data comes from and goes to |
| [Database ER diagram](06-diagrams/database-er-diagram.md) | Tables and relations |

## 07 Code reference

| Document | What it explains |
|---|---|
| [Modules](07-code-reference/modules.md) | Every module and its public parts |
| [Functions](07-code-reference/functions.md) | The important functions in detail |
| [Events and commands](07-code-reference/events.md) | All events and commands |
| [Configuration](07-code-reference/configuration.md) | All settings, variables and constants |

## 08 Testing

| Document | What it explains |
|---|---|
| [Testing strategy](08-testing/testing-strategy.md) | What is tested, and how |
| [Running tests](08-testing/running-tests.md) | Commands for each group |
| [Test cases by feature](08-testing/test-cases.md) | Feature by feature: which tests exist, which are missing |
| [Debugging](08-testing/debugging.md) | Finding a problem |

## 09 Build from scratch

| Document | What it explains |
|---|---|
| [Build a download manager from scratch](09-build-from-scratch/README.md) | The plan of the tutorial |
| [Step 1: Requirements](09-build-from-scratch/01-requirements.md) | What should it do? |
| [Step 2: Architecture design](09-build-from-scratch/02-architecture-design.md) | Parts, threads and data |
| [Step 3: Project setup](09-build-from-scratch/03-project-setup.md) | An empty project that runs |
| [Step 4: Application foundation](09-build-from-scratch/04-application-foundation.md) | Settings, log and models |
| [Step 5: URL processing](09-build-from-scratch/05-url-processing.md) | Links and names |
| [Step 6: Download engine](09-build-from-scratch/06-download-engine.md) | Loading a file in parts |
| [Step 7: Download manager](09-build-from-scratch/07-download-manager.md) | Queue, pause, resume, remove |
| [Step 8: Persistence](09-build-from-scratch/08-persistence.md) | A list that survives a restart |
| [Step 9: User interface](09-build-from-scratch/09-user-interface.md) | The window |
| [Step 10: Integration](09-build-from-scratch/10-integration.md) | Two threads, one app |
| [Step 11: Testing](09-build-from-scratch/11-testing.md) | A server that misbehaves on purpose |
| [Step 12: Packaging](09-build-from-scratch/12-packaging.md) | A program that others can start |

## 10 Deployment and release

| Document | What it explains |
|---|---|
| [Build and packaging](10-deployment-and-release/build-and-packaging.md) | From source to installer and .deb |
| [Release process](10-deployment-and-release/release-process.md) | How a version is published |

## 11 Improvements

| Document | What it explains |
|---|---|
| [Technical review](11-improvements/technical-review.md) | Weak points and what to do about them |
| [Known limitations](11-improvements/known-limitations.md) | What does not work, and what was never tried |
| [Future roadmap](11-improvements/future-roadmap.md) | Ideas, none of them built |

## Help

| Document | What it explains |
|---|---|
| [Glossary](glossary.md) | Technical words in simple English |
| [FAQ](faq.md) | Short answers |
| [Troubleshooting](troubleshooting.md) | A problem, and what to do |

## Older project documents

These were written while TezLoad was built. They hold rules, decisions and results.

| Document | What it is |
|---|---|
| [USER_GUIDE.md](USER_GUIDE.md) | Guide for users with all shortcuts |
| [DESIGN.md](DESIGN.md) | Short design description |
| [DECISIONS.md](DECISIONS.md) | Decisions with their dates |
| [CONTRACTS.md](CONTRACTS.md) | Rules between the parts of the code |
| [PROTOCOL.md](PROTOCOL.md) | Messages between extension and app |
| [TEST_REPORT.md](TEST_REPORT.md) | Test results |
| [MANUAL_TESTS.md](MANUAL_TESTS.md) | Tests that a person must do |
| [DOCUMENTATION_AUDIT.md](DOCUMENTATION_AUDIT.md) | Check of the older documents against the source |
| [PROGRESS.md](PROGRESS.md) | History of the work |
