# Test cases by feature

Which tests exist for each feature, and which are recommended.

- **Existing:** the name of the test function. Run it with `-k NAME`.
- **Recommended:** does not exist yet. A person can try it, or somebody can write it.

## What each test asks

```
                     +-- happy path      does it work at all?
                     |
                     +-- invalid input   is nonsense refused?
  one feature -------+
                     +-- failure         does it say what is wrong?
                     |
                     +-- interruption    pause, crash, restart: is the
                                         file still correct?
```

## Download engine

| Case | Kind | Test |
|---|---|---|
| Happy path | Existing | `test_a1_200mb_with_8_connections` |
| Invalid input | Existing | `test_too_long_content_length_is_never_a_finished_file`, `test_redirect_to_a_bad_address` |
| Network failure | Existing | `test_a7_dropped_connections`, `test_a7_respects_retry_after`, `test_a7_errors_in_the_middle` |
| Interruption | Existing | `test_pausing_at_random_moments_is_always_safe` |
| Large file | Recommended | 200 MB in the normal run. A file above 4 GB is recommended, because old limits are there |
| Resume | Existing | `test_a3_pause_and_resume_10_times` |
| Restart of the app | Existing | `test_a4_kill_the_process_three_times`, `test_resume_after_the_app_starts_again` |

## Pause and resume

| Case | Kind | Test |
|---|---|---|
| Happy path | Existing | `test_a3_pause_and_resume_10_times` |
| Changed file | Existing | `test_a6_changed_file_is_never_joined`, `test_etag_lost_on_resume_asks_the_user` |
| Server without ranges | Existing | `test_a5_pause_without_ranges_starts_again` |
| Damaged saved data | Existing | `test_broken_saved_positions_start_again`, `test_damaged_part_file_starts_again` |
| Missing drive | Existing | `test_missing_drive_keeps_the_progress` |
| PC sleeps in the middle | Recommended | Put a real PC to sleep and wake it |

## Add a link

| Case | Kind | Test |
|---|---|---|
| Happy path | Existing | `test_add_a_link` |
| Invalid input | Existing | `test_add_refuses_wrong_input`, `test_bad_urls` |
| Slow server | Existing | `test_add_later_without_waiting_for_the_server` |
| Duplicate | Existing | `test_b6_duplicates`, `test_duplicates` |
| Login needed | Existing | `test_login_needed` |

## Queues and schedule

| Case | Kind | Test |
|---|---|---|
| Happy path | Existing | `test_b2_limit_and_order` |
| Invalid input | Existing | `test_b3_wrong_schedules` |
| Interruption | Existing | `test_b2_stop_and_continue_a_queue` |
| Over midnight | Existing | `test_b3_windows_over_midnight` |
| One broken schedule | Existing | `test_one_broken_schedule_does_not_stop_the_others` |
| Change to summer time | Recommended | A schedule at 02:30 on that night |

## Videos

| Case | Kind | Test |
|---|---|---|
| Happy path | Existing | `test_chosen_quality_is_downloaded_and_merged` |
| Invalid input | Existing | `test_a_link_that_looks_like_an_option_is_refused` |
| Network failure | Existing | `test_missing_piece_is_an_error_not_a_shorter_video` |
| Interruption | Existing | `test_pause_stops_everything_and_resume_continues`, `test_tools_end_when_the_app_crashes` |
| Resume with another version | Existing | `test_another_version_is_never_joined_to_the_old_one` |
| Protected | Existing | `test_protected_video_is_refused` |
| Above 1080p | Recommended | Load a 2160p video and check the height |

## Browser

| Case | Kind | Test |
|---|---|---|
| Happy path | Existing | `test_click_becomes_a_finished_file`, `test_video_button_to_finished_video` |
| Invalid input | Existing | `test_bad_messages`, `test_random_input_never_crashes` |
| App closed | Existing | `test_browser_keeps_the_file_when_the_app_is_closed` |
| App too slow | Existing | `test_a_late_answer_never_downloads_twice`, `test_host_when_the_app_hangs` |
| Crash and resume | Existing | `test_crash_in_the_middle_then_resume` |
| Private window | Existing | `test_c9_private_downloads_are_never_saved` |
| Real Chrome and Brave | Recommended | By hand: see MANUAL_TESTS.md |

## Website grabber

| Case | Kind | Test |
|---|---|---|
| Happy path | Existing | `test_depth` |
| Endless site | Existing | `test_page_limit`, `test_types_duplicates_and_loops`, `test_endless_redirects_end` |
| Robots | Existing | `test_robots_rules_and_name`, `test_robots_that_cannot_be_read_stops_everything` |
| Interruption | Existing | `test_stop` |
| Other site | Existing | `test_never_leaves_the_site` |

## Files

| Case | Kind | Test |
|---|---|---|
| Dangerous names | Existing | `test_any_name_is_safe_and_stable`, `test_names_from_the_server_stay_in_the_folder` |
| Existing file | Existing | `test_existing_files_are_never_replaced` |
| Name taken meanwhile | Existing | `test_name_taken_while_running` |
| Write error | Existing | `test_write_error_stops_and_can_be_continued` |
| A really full disk | Recommended | Load onto a small USB drive |

## List, export, import

| Case | Kind | Test |
|---|---|---|
| Happy path | Existing | `test_b8_export_and_import` |
| Dangerous list | Existing | `test_an_imported_list_cannot_choose_the_folder` |
| Very long list | Existing | `test_a_very_long_list_is_quick_and_safe_to_repeat` |
| Old database | Existing | `test_old_database_is_upgraded` |
| Damaged database | Recommended | Start with a broken file and check the message |

## Limits and proxy

| Case | Kind | Test |
|---|---|---|
| Speed | Existing | `test_a9_speed_limit`, `test_a9_global_limit_is_shared_and_can_change` |
| Proxy | Existing | `test_a10_proxy`, `test_a10_proxy_refuses_wrong_login` |
| Secrets | Existing | `test_logins_and_cookies_stay_with_their_site`, `test_nothing_secret_is_logged_or_shown` |

## FTP

| Case | Kind | Test |
|---|---|---|
| Happy path | Existing | `test_simple_and_login` |
| Network failure | Existing | `test_dropped_connection_continues` |
| Resume | Existing | `test_pause_and_resume`, `test_old_server_without_resume` |
| Certificate | Existing | `test_ftps_refuses_an_unknown_certificate` |

## Video tool updates

| Case | Kind | Test |
|---|---|---|
| Happy path | Existing | `test_update_and_roll_back` |
| Changed file | Existing | `test_changed_file_is_refused` |
| Interruption | Existing | `test_stopped_at_any_step` |
| New owner | Existing | `test_release_of_another_owner_is_refused` |

## Windows

| Case | Kind | Test |
|---|---|---|
| Keyboard and names | Existing | `test_every_control_has_a_name_and_keyboard_access` |
| Many downloads | Existing | `test_five_thousand_rows_are_fast`, `test_twenty_active_downloads_never_freeze_the_window` |
| Languages | Existing | `test_all_languages_have_the_same_keys_and_placeholders` |
| Engine and window together | Existing | `test_from_the_add_dialog_to_a_finished_file` |
| Real screen reader | Recommended | By hand |

## The extension

The tests in `tests/extension/*.mjs` run without a browser:

| File | What |
|---|---|
| `rules.test.mjs` | Links, sites, types, sizes |
| `worker.test.mjs` | The whole worker with a pretended browser: catching, giving back, crashes, videos |
| `links`, `formats`, `media`, `manifest` | Links of a page, list of qualities, noticed streams, a correct manifest |

## Write a good test

1. Give it a name that says what must be true: `test_existing_files_are_never_replaced`.
2. Prepare, do, compare. One subject for each test.
3. Look at it failing once. Otherwise you do not know that it can.
4. No fixed waiting times. Wait for an event.

---
Previous: [Running tests](running-tests.md) · [All documents](../README.md) · Next: [Debugging](debugging.md)
