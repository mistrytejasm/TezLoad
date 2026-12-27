# Step 1: Requirements

## Objective

Know what you build before you write code.

## Concepts

- **Requirement:** something that the program must do.
- **Non-goal:** something that it will not do. This is just as important, because every feature costs time for ever.

## Steps

**1. Write down what a user wants.**

| No. | Wish | How do I check it? |
|---|---|---|
| 1 | Paste a link and get the file | Same bytes as the original |
| 2 | Pause and go on | Stop in the middle, continue, compare the bytes |
| 3 | Close the program and go on tomorrow | Start it again: the list is there |
| 4 | See the progress | A bar moves |
| 5 | Several files, not all at once | Add three; two run, one waits |
| 6 | Never damage a file | Change the file on the server: the program must refuse |

The third column is the secret. If you cannot say how to check a wish, it is not clear yet.

**2. Write down the non-goals.** No videos, no browser, no logins, no FTP, one language.

**3. Think about what will go wrong.**

```
  the link is nonsense          the server is slow or busy
  the line breaks               the server cannot send parts
  the PC crashes                the file has changed since yesterday
  the name is dangerous         a file with this name exists
```

**4. Order them.** First something that works from beginning to end, even if it is ugly. Then better. So you always have a running program.

**5. See how it all fits together.**

```
  wish -----------> check ------------> test (step 11)
  "pause works"     "same bytes?"       test_pause_and_resume
     |
     v
  what can go wrong? --> one more check --> one more test
```

## Expected result

One page with wishes, checks and non-goals.

## Common mistakes

- Starting with the window, because it is visible. The difficult part is the engine.
- "It should be fast." How fast? Compared with what?

## Check list

- [ ] Every wish has a check.
- [ ] There is a list of things that you will not build.

**In TezLoad:** the same was done with a table of numbered features (A1 to E10); see the [test report](../TEST_REPORT.md).

---
Previous: [Build a download manager from scratch](README.md) · [All documents](../README.md) · Next: [Step 2: Architecture design](02-architecture-design.md)
