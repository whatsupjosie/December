# Session record: building the Cricket network into PubCast, steps 1 to 6, 2026-12-13 (Claude)

Written by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, for a cold reader. Task: "Build the Cricket network into PubCast". Branch: `main-assembly` of github.com/whatsupjosie/December, pushed by fast-forward. Nothing was deleted.

**Labels.** RAN means the writer ran it and read the output. READ means opened and read. Anything else is said plainly.

## The user's messages, in order, in her words

- 14:31 UTC (relayed): "I want you to start working on the Cricket network. Read the new blueprint, architecture, and follow up."
- 14:34 UTC (relayed; speech to text, where "cookies" means Crickets): "Individual. That multiple cookies can be issued to all guests and users in session, and the conversation between them and the person you're helping are private. And they are able to read the manual and help their users with basic questions and look the answers up in the manual, and for answers that they do not have or more advanced questions that they need assistance with, that they can raise an item in the queue with Jeremy Cricket, who will then check to see if Jeremy Cricket is having some problem, and then raise it up to Jeremy Cricket, raise it up to Jeremy himself, who will then deal with the problem. The network has to be secure, it has to be reliable, and they have to be able to carry on a basic conversation and assist their users when necessary. Any of them that they are struggling. And as part of the Cricket network, there are also the Cricket cadets, which are more advanced bots, which are capable of autonomously running various bits of programmatic functions, such as operating a camera, following directions, helping to switch according to how they are directed and according to styles that they are instructed to follow. Basically, the shift is to follow orders. Complexities of orders."
- 14:40 UTC: the full brief: build order (one Cricket per person; Jeremy Cricket's queue; the security log; the investigation and connection-to-account linking; mixer mute logging; Cricket Cadets; automatic security and linked copies), and how every piece is done ("A route that exists but that nothing calls doesn't count. A write-up doesn't count either."; "Run the full test folder before you change anything, and list the failures by name."; "Test it before you put it in! And after. It has to work both times!").
- 15:06 UTC (relayed; speech to text, where "Africa" is unclear and "honor" means user): "Africa said the same sort of thing in regards to the individual honor that they're assigned. They all have the same permissions specific to the honor that they are assigned. Don't worry about the position table right now. The manual isn't done. Just make sure that they can look things up in the manual. You can't mute the host. Boot will take as long as it takes. It'll last until the host lets them go or decides it. Okay? Well, nobody else can read the memories unless they have access to them, and that includes the crickets. If they want access to a specific memory, they can request it from Jeremy. And Jeremy can raise it to the person. And if the person authorizes it, then they can see it."
- 15:06 UTC (relayed): "User".

## What was built (each has its own handoff for a cold reader)

| Step | What | Handoff |
|---|---|---|
| 1 | A Cricket for each person in each session, private; manual lookup from the live manual (ManualMap); Show me and Take me there; the connection address on every security-log line | `handoffs/CRICKET_NETWORK_STEP1_2026-12-13.md` |
| 2 | Jeremy Cricket's queue: intake, crash first, a small item that waited 20 seconds goes ahead, routing to host, security, owner or Jeremy | `handoffs/CRICKET_NETWORK_STEP2_2026-12-13.md` |
| 3 | The security log's address (hidden from those who may not read the log), "same connection" in related events; boots last until let back in; the host can't be muted; each Cricket has its user's permissions; asking to see one memory through Jeremy and the person's yes | `handoffs/CRICKET_NETWORK_STEP3_2026-12-13.md` |
| 4 | The investigation at three reports from different people: security's checklist (system error, hack, virus), the trace from commands to an address to an account, the decision | `handoffs/CRICKET_NETWORK_STEP4_2026-12-13.md` |
| 5 | Production mixer mutes and solos in the security log, so the trace can find them | `handoffs/CRICKET_NETWORK_STEP5_2026-12-13.md` |
| 6 | Cricket Cadets: a bot on the switcher that follows the director's orders, with a style, cues and repeats; lets go when someone switches by hand; reports to Jeremy Cricket | `handoffs/CRICKET_NETWORK_STEP6_2026-12-13.md` |

Each step has a signed, dated `USER_MANUAL.md` entry.

## Tests

- **RAN, before any change:** the full test folder on `main-assembly` at 8042eba (Linux, Python 3.13, no browser). 146 tests failed or errored, by name in the list below. Almost all need a browser (Chromium can't be installed in this workspace), a renderer or a network.
- **RAN, after step 1:** the full folder again. No test failed that had passed before.
- **RAN, after steps 1 to 6:** 48 failed, 4013 passed, 481 skipped, 99 errors (36 minutes). Two failures were new by name, and both came from rules this work follows, not from a fault: `tests/test_scope_reliability_audit.py::test_guest_session_ban_expires_for_new_run_but_permanent_ban_does_not` expected a boot to end when the program starts again, which the user changed ("It'll last until the host lets them go or decides it."); it now expects the boot to hold until the owner lifts it, then the guest to get back in, and the permanent ban part is unchanged. `tests/test_blackbox_chat_replay.py::test_real_host_starts_replay_and_rearms_it_without_duplicate_records` counted every chat record and found one more: Jeremy's line on the host line about E-Pete's start-up health check (step 2). It now checks that no chat record appears twice, that the world message is there exactly once, and that nothing else but the host line was written. Both pass now (14 passed when run again). One test that failed before passes now: `tests/test_frontend_contract_compat.py::test_no_broken_static_api_refs_after_startup`. With those two fixed, no test fails that passed before.
- **RAN, for each step:** its new tests on the code before the change (they failed) and after (they passed). Each handoff says which.
- No test was loosened or skipped. Three existing tests were changed. Two because the user changed the rule they checked: `tests/test_governance_admission_persistence.py` and `tests/test_scope_reliability_audit.py` expected a boot to end at restart; she said "It'll last until the host lets them go or decides it." They now expect the boot to survive a restart and then be lifted. One because Jeremy now speaks on the host line at start-up: `tests/test_blackbox_chat_replay.py` (see above).
- `tests/horizon_ref_epete_voxel_bridge_pass_1.py` fails before and after alike.
- Not run: anything in a browser; Windows; a phone.

### Failing before any change (by name)

- `tests/test_2i_adversarial_rich_saves.py::test_rich_edit_reaches_storage_after_autosave`
- `tests/test_2i_adversarial_rich_saves.py::test_rich_unsaved_edit_is_stored_when_tab_is_hidden`
- `tests/test_2i_adversarial_rich_saves.py::test_rich_unsaved_edit_raises_leave_warning_and_stay_keeps_it`
- `tests/test_2i_adversarial_saves.py::test_clean_save_then_reload_leaves_no_journal_and_no_recovery`
- `tests/test_2i_adversarial_saves.py::test_closing_stale_window_never_overwrites_a_newer_save`
- `tests/test_2i_adversarial_saves.py::test_edit_then_reload_inside_debounce_window_is_recovered_and_stored`
- `tests/test_2i_adversarial_saves.py::test_forty_keystrokes_do_not_cause_forty_storage_writes`
- `tests/test_2i_adversarial_saves.py::test_journal_written_on_hide_is_removed_after_the_next_save`
- `tests/test_2i_adversarial_saves.py::test_reach_manuscript_edit_then_reload_with_host_unreachable_is_kept`
- `tests/test_2i_adversarial_saves.py::test_reach_manuscript_with_host_down_and_browser_storage_full_is_never_silently_lost`
- `tests/test_2i_adversarial_saves.py::test_recovery_write_failure_on_reopen_keeps_journal_and_record_and_says_so`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[flac]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[m4a]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[mov]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[mp3]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[mp4]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[ogg]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[opus]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[wav]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[webm]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[docx]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[epub]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[odp]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[ods]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[odt]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[pdf]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[pptx]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[rtf]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[xlsx]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[bmp]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[gif]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[jpg]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[png]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[svg]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[webp]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[csv]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[fountain]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[html]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[json]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[md]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[txt]`
- `tests/test_2i_format_matrix.py::test_unsupported_files_say_why_and_return_the_original_untouched[bin]`
- `tests/test_2i_format_matrix.py::test_unsupported_files_say_why_and_return_the_original_untouched[doc]`
- `tests/test_2i_save_freshness_browser.py::test_workspace_disk_save_reports_stale_revision_and_can_be_retried`
- `tests/test_foresight_counter_workspaces.py::test_admission_does_not_shrink_a_remote_indicator`
- `tests/test_foresight_counter_workspaces.py::test_compressed_growth_can_reach_a_different_aspect_than_the_content_minimum`
- `tests/test_foresight_counter_workspaces.py::test_external_navigation_cannot_issue_host_conversation_commands`
- `tests/test_foresight_counter_workspaces.py::test_five_compact_working_trays_at_laptop_sizes[viewport0]`
- `tests/test_foresight_counter_workspaces.py::test_five_compact_working_trays_at_laptop_sizes[viewport1]`
- `tests/test_foresight_counter_workspaces.py::test_five_different_working_sizes_survive_focus_and_restore`
- `tests/test_foresight_counter_workspaces.py::test_focus_autosaves_without_an_explicit_save_call`
- `tests/test_foresight_counter_workspaces.py::test_immediate_reload_flushes_pending_layout_and_content_state`
- `tests/test_foresight_counter_workspaces.py::test_interrupting_admission_keeps_the_requested_lifecycle[close-closed]`
- `tests/test_foresight_counter_workspaces.py::test_interrupting_admission_keeps_the_requested_lifecycle[park-parked]`
- `tests/test_foresight_counter_workspaces.py::test_lock_cancels_an_in_progress_expansion`
- `tests/test_foresight_counter_workspaces.py::test_locked_tray_unchanged_during_admission`
- `tests/test_foresight_counter_workspaces.py::test_mouse_focus_does_not_rapidly_inflate_a_compressed_tray`
- `tests/test_foresight_counter_workspaces.py::test_new_open_request_waits_for_the_current_admission`
- `tests/test_foresight_counter_workspaces.py::test_opening_requests_room_before_parking`
- `tests/test_foresight_counter_workspaces.py::test_pending_open_cannot_be_locked_into_a_permanently_tiny_frame`
- `tests/test_foresight_counter_workspaces.py::test_rapid_open_requests_finish_without_overlaps_or_lost_contents`
- `tests/test_foresight_counter_workspaces.py::test_rejected_resize_rolls_back_geometry_and_pressure_history`
- `tests/test_foresight_counter_workspaces.py::test_run_only_picker_action_remains_available`
- `tests/test_foresight_counter_workspaces.py::test_save_during_admission_restores_a_readable_parked_tray`
- `tests/test_foresight_counter_workspaces.py::test_slow_rendering_cannot_block_later_open_requests_indefinitely`
- `tests/test_foresight_file_workspace.py::test_2i_open_edit_export_preserves_title_and_unknown_metadata`
- `tests/test_foresight_file_workspace.py::test_cancelled_crop_does_not_create_an_edited_copy`
- `tests/test_foresight_file_workspace.py::test_docx_opens_in_native_2i_as_explicit_text_copy`
- `tests/test_foresight_file_workspace.py::test_image_rotate_crop_download_and_restore`
- `tests/test_foresight_file_workspace.py::test_local_audio_decodes_plays_and_reopens_offline`
- `tests/test_foresight_file_workspace.py::test_native_2i_edit_save_export_and_reopen[desktop-tray]`
- `tests/test_foresight_file_workspace.py::test_native_2i_edit_save_export_and_reopen[narrow-tray]`
- `tests/test_foresight_file_workspace.py::test_native_edit_burst_commits_one_current_revision`
- `tests/test_foresight_file_workspace.py::test_native_text_undo_and_clipboard_paste`
- `tests/test_foresight_file_workspace.py::test_new_document_explains_save_conflict_and_keeps_current_file`
- `tests/test_foresight_file_workspace.py::test_normal_2i_manuscript_saves_to_reach_and_each_save_is_a_new_revision`
- `tests/test_foresight_file_workspace.py::test_portable_save_as_and_reopen_uses_real_disk_without_vendor_picker`
- `tests/test_foresight_file_workspace.py::test_python_syntax_check_in_native_editor_without_external_services`
- `tests/test_foresight_file_workspace.py::test_rotated_jpeg_cannot_overwrite_its_jpeg_destination_with_png`
- `tests/test_foresight_file_workspace.py::test_save_as_download_is_edited_file_and_2i_export_keeps_state`
- `tests/test_foresight_file_workspace.py::test_saved_working_copy_rejects_stale_writer`
- `tests/test_foresight_file_workspace.py::test_tray_metadata_and_browser_shortcut_import_roundtrip`
- `tests/test_foresight_file_workspace.py::test_unknown_binary_preserves_original_without_false_text`
- `tests/test_foresight_formatted_copy_browser.py::test_counter_opens_formatted_copy_and_preserves_both_source_and_text`
- `tests/test_reconstruction_e2e.py::test_a_bigger_size_is_the_same_picture_drawn_with_more_detail[guest_1440-guest-size1]`
- `tests/test_reconstruction_e2e.py::test_a_bigger_size_is_the_same_picture_drawn_with_more_detail[guest_2160-guest-size2]`
- `tests/test_reconstruction_e2e.py::test_a_bigger_size_is_the_same_picture_drawn_with_more_detail[program_1080-program-size0]`
- `tests/test_reconstruction_e2e.py::test_a_mid_dissolve_frame_is_a_blend_of_the_two_cameras`
- `tests/test_reconstruction_e2e.py::test_alternate_angles_never_cut`
- `tests/test_reconstruction_e2e.py::test_every_reconstruction_is_valid_decodable_media_of_the_take_length`
- `tests/test_reconstruction_e2e.py::test_meters_read_the_real_sound_being_recorded`
- `tests/test_reconstruction_e2e.py::test_nothing_sent_while_paused_is_in_the_show_data`
- `tests/test_reconstruction_e2e.py::test_parallax_the_desk_moves_further_than_the_back_wall`
- `tests/test_reconstruction_e2e.py::test_program_follows_the_cuts_and_dissolve_with_the_pause_taken_out`
- `tests/test_reconstruction_e2e.py::test_rendering_twice_gives_the_same_frames`
- `tests/test_reconstruction_e2e.py::test_sound_stays_in_sync_across_the_pause`
- `tests/test_reconstruction_e2e.py::test_the_guest_is_where_the_performer_data_put_him`
- `tests/test_reconstruction_e2e.py::test_the_reconstruction_carries_the_intended_program_mix`
- `tests/test_reconstruction_e2e.py::test_the_reconstructions_are_kept_with_the_take`
- `tests/conversation_ownership/test_twoi_chat_exports.py::test_2i_archive_download_save_and_share_preparation`
- `tests/test_2i_rich_surface_stress_browser.py::test_a_novel_sized_manuscript_opens_and_every_paragraph_is_there`
- `tests/test_2i_rich_surface_stress_browser.py::test_awkward_characters_survive_being_typed_and_formatted`
- `tests/test_2i_rich_surface_stress_browser.py::test_ctrl_a_then_bold_formats_the_whole_manuscript`
- `tests/test_2i_rich_surface_stress_browser.py::test_formatting_holds_through_a_document_switch_and_back`
- `tests/test_2i_rich_surface_stress_browser.py::test_nothing_is_dropped_typing_faster_than_anyone_types`
- `tests/test_2i_rich_surface_stress_browser.py::test_repeated_undo_and_redo_leaves_the_text_where_it_started`
- `tests/test_2i_rich_surface_stress_browser.py::test_select_everything_and_bold_it_then_clear_it`
- `tests/test_2i_rich_surface_stress_browser.py::test_select_everything_and_delete_it`
- `tests/test_2i_rich_surface_stress_browser.py::test_the_surface_works_on_a_phone_sized_screen`
- `tests/test_2i_rich_surface_stress_browser.py::test_typing_in_a_long_manuscript_costs_no_more_than_in_a_short_one`
- `tests/test_2i_typewriter_sound_browser.py::test_a_script_typing_into_the_page_stays_silent`
- `tests/test_2i_typewriter_sound_browser.py::test_each_switch_is_independent`
- `tests/test_2i_typewriter_sound_browser.py::test_keys_click_and_the_line_end_rings`
- `tests/test_2i_typewriter_sound_browser.py::test_leaving_the_typewriter_puts_the_zoom_away`
- `tests/test_2i_typewriter_sound_browser.py::test_one_set_of_sound_switches_follows_the_machine`
- `tests/test_2i_typewriter_sound_browser.py::test_page_zoom_does_not_cost_the_sidebars`
- `tests/test_2i_typewriter_sound_browser.py::test_page_zoom_gives_the_page_the_column_and_keeps_the_machine_below`
- `tests/test_2i_typewriter_sound_browser.py::test_pasting_does_not_rattle_the_keys`
- `tests/test_2i_typewriter_sound_browser.py::test_the_choice_is_remembered`
- `tests/test_2i_typewriter_sound_browser.py::test_the_formatting_surface_sounds_the_same_as_the_plain_page`
- `tests/test_2i_typewriter_sound_browser.py::test_the_machine_is_silent_in_the_other_looks`
- `tests/test_2i_typewriter_sound_browser.py::test_the_machine_is_silent_until_she_turns_the_sound_on`
- `tests/test_2i_typewriter_sound_browser.py::test_you_can_still_hear_the_typewriting_in_the_zoom`
- `tests/test_avatar_rerig.py::test_the_shipped_file_is_what_the_tool_builds_today`
- `tests/test_camera_fixes_2026_11_21.py::test_pose_switch_and_register_all_carry_focus`
- `tests/test_camera_fixes_2026_11_21.py::test_renderer_snapshot_is_authenticated_stage_two_without_claiming_pixels`
- `tests/test_control_room_incomplete_take_browser.py::test_control_room_names_partial_take_before_and_after_reload`
- `tests/test_data_checkpoint_host_recovery.py::test_restore_real_host_sign_in_open_work_and_play_recording`
- `tests/test_frontend_contract_compat.py::test_no_broken_static_api_refs_after_startup`
- `tests/test_packaged_renderer_bridge.py::test_bridge_selected_port_frame_capacity_and_camera_focus`
- `tests/test_performer_host_lifecycle.py::test_reentered_host_reconnects_existing_performer_using_packaged_pose_renderer`
- `tests/test_pubpartner_connections.py::test_cancelled_callback_keeps_retry_control`
- `tests/test_pubpartner_connections.py::test_choose_detected_local_model_without_typing`
- `tests/test_pubpartner_connections.py::test_connection_screen_and_saved_key`
- `tests/test_pubpartner_connections.py::test_late_chatgpt_signin_does_not_redirect_after_switching_provider`
- `tests/test_pubpartner_menus_browser.py::test_calibration_answer_and_explicit_approval`
- `tests/test_pubpartner_menus_browser.py::test_calibration_keeps_what_was_typed_while_the_moments_load`
- `tests/test_pubpartner_menus_browser.py::test_in_app_preflight_reports_the_running_listener`
- `tests/test_pubpartner_menus_browser.py::test_workspace_import_restores_appearance_and_rejects_partial_layout`
- `tests/test_pubworld_doors.py::test_other_players_learn_only_the_public_part_of_a_walker`
- `tests/test_restart_persistence_e2e.py::test_memory_survives_process_restart`
- `tests/test_restart_persistence_e2e.py::test_restart_tolerates_truncated_turn_log_and_corrupt_bridge_state`
- `tests/test_restart_persistence_e2e.py::test_verbatim_original_is_byte_exact_on_disk`
- `tests/test_rust_native_director_browser.py::test_director_decodes_native_program_frame_and_cut_changes_pixels`
- `tests/test_rust_native_renderer_launcher.py::test_launcher_starts_packaged_renderer_and_reads_program_pixels`
- `tests/world_chat_integration/test_2i_chat_host_browser.py::test_2i_chat_recovers_delivery_and_restarts_live_updates`

### Failing after steps 1 to 6 (by name)

- `tests/test_2i_adversarial_rich_saves.py::test_rich_edit_reaches_storage_after_autosave`
- `tests/test_2i_adversarial_rich_saves.py::test_rich_unsaved_edit_is_stored_when_tab_is_hidden`
- `tests/test_2i_adversarial_rich_saves.py::test_rich_unsaved_edit_raises_leave_warning_and_stay_keeps_it`
- `tests/test_2i_adversarial_saves.py::test_clean_save_then_reload_leaves_no_journal_and_no_recovery`
- `tests/test_2i_adversarial_saves.py::test_closing_stale_window_never_overwrites_a_newer_save`
- `tests/test_2i_adversarial_saves.py::test_edit_then_reload_inside_debounce_window_is_recovered_and_stored`
- `tests/test_2i_adversarial_saves.py::test_forty_keystrokes_do_not_cause_forty_storage_writes`
- `tests/test_2i_adversarial_saves.py::test_journal_written_on_hide_is_removed_after_the_next_save`
- `tests/test_2i_adversarial_saves.py::test_reach_manuscript_edit_then_reload_with_host_unreachable_is_kept`
- `tests/test_2i_adversarial_saves.py::test_reach_manuscript_with_host_down_and_browser_storage_full_is_never_silently_lost`
- `tests/test_2i_adversarial_saves.py::test_recovery_write_failure_on_reopen_keeps_journal_and_record_and_says_so`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[flac]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[m4a]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[mov]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[mp3]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[mp4]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[ogg]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[opus]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[wav]`
- `tests/test_2i_format_matrix.py::test_audio_and_video_decode_and_play_length[webm]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[docx]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[epub]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[odp]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[ods]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[odt]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[pdf]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[pptx]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[rtf]`
- `tests/test_2i_format_matrix.py::test_documents_convert_to_an_editable_copy_and_export_docx[xlsx]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[bmp]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[gif]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[jpg]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[png]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[svg]`
- `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[webp]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[csv]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[fountain]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[html]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[json]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[md]`
- `tests/test_2i_format_matrix.py::test_text_formats_open_exactly_edit_save_reopen_and_export[txt]`
- `tests/test_2i_format_matrix.py::test_unsupported_files_say_why_and_return_the_original_untouched[bin]`
- `tests/test_2i_format_matrix.py::test_unsupported_files_say_why_and_return_the_original_untouched[doc]`
- `tests/test_2i_save_freshness_browser.py::test_workspace_disk_save_reports_stale_revision_and_can_be_retried`
- `tests/test_foresight_counter_workspaces.py::test_admission_does_not_shrink_a_remote_indicator`
- `tests/test_foresight_counter_workspaces.py::test_compressed_growth_can_reach_a_different_aspect_than_the_content_minimum`
- `tests/test_foresight_counter_workspaces.py::test_external_navigation_cannot_issue_host_conversation_commands`
- `tests/test_foresight_counter_workspaces.py::test_five_compact_working_trays_at_laptop_sizes[viewport0]`
- `tests/test_foresight_counter_workspaces.py::test_five_compact_working_trays_at_laptop_sizes[viewport1]`
- `tests/test_foresight_counter_workspaces.py::test_five_different_working_sizes_survive_focus_and_restore`
- `tests/test_foresight_counter_workspaces.py::test_focus_autosaves_without_an_explicit_save_call`
- `tests/test_foresight_counter_workspaces.py::test_immediate_reload_flushes_pending_layout_and_content_state`
- `tests/test_foresight_counter_workspaces.py::test_interrupting_admission_keeps_the_requested_lifecycle[close-closed]`
- `tests/test_foresight_counter_workspaces.py::test_interrupting_admission_keeps_the_requested_lifecycle[park-parked]`
- `tests/test_foresight_counter_workspaces.py::test_lock_cancels_an_in_progress_expansion`
- `tests/test_foresight_counter_workspaces.py::test_locked_tray_unchanged_during_admission`
- `tests/test_foresight_counter_workspaces.py::test_mouse_focus_does_not_rapidly_inflate_a_compressed_tray`
- `tests/test_foresight_counter_workspaces.py::test_new_open_request_waits_for_the_current_admission`
- `tests/test_foresight_counter_workspaces.py::test_opening_requests_room_before_parking`
- `tests/test_foresight_counter_workspaces.py::test_pending_open_cannot_be_locked_into_a_permanently_tiny_frame`
- `tests/test_foresight_counter_workspaces.py::test_rapid_open_requests_finish_without_overlaps_or_lost_contents`
- `tests/test_foresight_counter_workspaces.py::test_rejected_resize_rolls_back_geometry_and_pressure_history`
- `tests/test_foresight_counter_workspaces.py::test_run_only_picker_action_remains_available`
- `tests/test_foresight_counter_workspaces.py::test_save_during_admission_restores_a_readable_parked_tray`
- `tests/test_foresight_counter_workspaces.py::test_slow_rendering_cannot_block_later_open_requests_indefinitely`
- `tests/test_foresight_file_workspace.py::test_2i_open_edit_export_preserves_title_and_unknown_metadata`
- `tests/test_foresight_file_workspace.py::test_cancelled_crop_does_not_create_an_edited_copy`
- `tests/test_foresight_file_workspace.py::test_docx_opens_in_native_2i_as_explicit_text_copy`
- `tests/test_foresight_file_workspace.py::test_image_rotate_crop_download_and_restore`
- `tests/test_foresight_file_workspace.py::test_local_audio_decodes_plays_and_reopens_offline`
- `tests/test_foresight_file_workspace.py::test_native_2i_edit_save_export_and_reopen[desktop-tray]`
- `tests/test_foresight_file_workspace.py::test_native_2i_edit_save_export_and_reopen[narrow-tray]`
- `tests/test_foresight_file_workspace.py::test_native_edit_burst_commits_one_current_revision`
- `tests/test_foresight_file_workspace.py::test_native_text_undo_and_clipboard_paste`
- `tests/test_foresight_file_workspace.py::test_new_document_explains_save_conflict_and_keeps_current_file`
- `tests/test_foresight_file_workspace.py::test_normal_2i_manuscript_saves_to_reach_and_each_save_is_a_new_revision`
- `tests/test_foresight_file_workspace.py::test_portable_save_as_and_reopen_uses_real_disk_without_vendor_picker`
- `tests/test_foresight_file_workspace.py::test_python_syntax_check_in_native_editor_without_external_services`
- `tests/test_foresight_file_workspace.py::test_rotated_jpeg_cannot_overwrite_its_jpeg_destination_with_png`
- `tests/test_foresight_file_workspace.py::test_save_as_download_is_edited_file_and_2i_export_keeps_state`
- `tests/test_foresight_file_workspace.py::test_saved_working_copy_rejects_stale_writer`
- `tests/test_foresight_file_workspace.py::test_tray_metadata_and_browser_shortcut_import_roundtrip`
- `tests/test_foresight_file_workspace.py::test_unknown_binary_preserves_original_without_false_text`
- `tests/test_foresight_formatted_copy_browser.py::test_counter_opens_formatted_copy_and_preserves_both_source_and_text`
- `tests/test_reconstruction_e2e.py::test_a_bigger_size_is_the_same_picture_drawn_with_more_detail[guest_1440-guest-size1]`
- `tests/test_reconstruction_e2e.py::test_a_bigger_size_is_the_same_picture_drawn_with_more_detail[guest_2160-guest-size2]`
- `tests/test_reconstruction_e2e.py::test_a_bigger_size_is_the_same_picture_drawn_with_more_detail[program_1080-program-size0]`
- `tests/test_reconstruction_e2e.py::test_a_mid_dissolve_frame_is_a_blend_of_the_two_cameras`
- `tests/test_reconstruction_e2e.py::test_alternate_angles_never_cut`
- `tests/test_reconstruction_e2e.py::test_every_reconstruction_is_valid_decodable_media_of_the_take_length`
- `tests/test_reconstruction_e2e.py::test_meters_read_the_real_sound_being_recorded`
- `tests/test_reconstruction_e2e.py::test_nothing_sent_while_paused_is_in_the_show_data`
- `tests/test_reconstruction_e2e.py::test_parallax_the_desk_moves_further_than_the_back_wall`
- `tests/test_reconstruction_e2e.py::test_program_follows_the_cuts_and_dissolve_with_the_pause_taken_out`
- `tests/test_reconstruction_e2e.py::test_rendering_twice_gives_the_same_frames`
- `tests/test_reconstruction_e2e.py::test_sound_stays_in_sync_across_the_pause`
- `tests/test_reconstruction_e2e.py::test_the_guest_is_where_the_performer_data_put_him`
- `tests/test_reconstruction_e2e.py::test_the_reconstruction_carries_the_intended_program_mix`
- `tests/test_reconstruction_e2e.py::test_the_reconstructions_are_kept_with_the_take`
- `tests/conversation_ownership/test_twoi_chat_exports.py::test_2i_archive_download_save_and_share_preparation`
- `tests/test_2i_rich_surface_stress_browser.py::test_a_novel_sized_manuscript_opens_and_every_paragraph_is_there`
- `tests/test_2i_rich_surface_stress_browser.py::test_awkward_characters_survive_being_typed_and_formatted`
- `tests/test_2i_rich_surface_stress_browser.py::test_ctrl_a_then_bold_formats_the_whole_manuscript`
- `tests/test_2i_rich_surface_stress_browser.py::test_formatting_holds_through_a_document_switch_and_back`
- `tests/test_2i_rich_surface_stress_browser.py::test_nothing_is_dropped_typing_faster_than_anyone_types`
- `tests/test_2i_rich_surface_stress_browser.py::test_repeated_undo_and_redo_leaves_the_text_where_it_started`
- `tests/test_2i_rich_surface_stress_browser.py::test_select_everything_and_bold_it_then_clear_it`
- `tests/test_2i_rich_surface_stress_browser.py::test_select_everything_and_delete_it`
- `tests/test_2i_rich_surface_stress_browser.py::test_the_surface_works_on_a_phone_sized_screen`
- `tests/test_2i_rich_surface_stress_browser.py::test_typing_in_a_long_manuscript_costs_no_more_than_in_a_short_one`
- `tests/test_2i_typewriter_sound_browser.py::test_a_script_typing_into_the_page_stays_silent`
- `tests/test_2i_typewriter_sound_browser.py::test_each_switch_is_independent`
- `tests/test_2i_typewriter_sound_browser.py::test_keys_click_and_the_line_end_rings`
- `tests/test_2i_typewriter_sound_browser.py::test_leaving_the_typewriter_puts_the_zoom_away`
- `tests/test_2i_typewriter_sound_browser.py::test_one_set_of_sound_switches_follows_the_machine`
- `tests/test_2i_typewriter_sound_browser.py::test_page_zoom_does_not_cost_the_sidebars`
- `tests/test_2i_typewriter_sound_browser.py::test_page_zoom_gives_the_page_the_column_and_keeps_the_machine_below`
- `tests/test_2i_typewriter_sound_browser.py::test_pasting_does_not_rattle_the_keys`
- `tests/test_2i_typewriter_sound_browser.py::test_the_choice_is_remembered`
- `tests/test_2i_typewriter_sound_browser.py::test_the_formatting_surface_sounds_the_same_as_the_plain_page`
- `tests/test_2i_typewriter_sound_browser.py::test_the_machine_is_silent_in_the_other_looks`
- `tests/test_2i_typewriter_sound_browser.py::test_the_machine_is_silent_until_she_turns_the_sound_on`
- `tests/test_2i_typewriter_sound_browser.py::test_you_can_still_hear_the_typewriting_in_the_zoom`
- `tests/test_avatar_rerig.py::test_the_shipped_file_is_what_the_tool_builds_today`
- `tests/test_camera_fixes_2026_11_21.py::test_pose_switch_and_register_all_carry_focus`
- `tests/test_camera_fixes_2026_11_21.py::test_renderer_snapshot_is_authenticated_stage_two_without_claiming_pixels`
- `tests/test_control_room_incomplete_take_browser.py::test_control_room_names_partial_take_before_and_after_reload`
- `tests/test_data_checkpoint_host_recovery.py::test_restore_real_host_sign_in_open_work_and_play_recording`
- `tests/test_packaged_renderer_bridge.py::test_bridge_selected_port_frame_capacity_and_camera_focus`
- `tests/test_performer_host_lifecycle.py::test_reentered_host_reconnects_existing_performer_using_packaged_pose_renderer`
- `tests/test_pubpartner_connections.py::test_cancelled_callback_keeps_retry_control`
- `tests/test_pubpartner_connections.py::test_choose_detected_local_model_without_typing`
- `tests/test_pubpartner_connections.py::test_connection_screen_and_saved_key`
- `tests/test_pubpartner_connections.py::test_late_chatgpt_signin_does_not_redirect_after_switching_provider`
- `tests/test_pubpartner_menus_browser.py::test_calibration_answer_and_explicit_approval`
- `tests/test_pubpartner_menus_browser.py::test_calibration_keeps_what_was_typed_while_the_moments_load`
- `tests/test_pubpartner_menus_browser.py::test_in_app_preflight_reports_the_running_listener`
- `tests/test_pubpartner_menus_browser.py::test_workspace_import_restores_appearance_and_rejects_partial_layout`
- `tests/test_pubworld_doors.py::test_other_players_learn_only_the_public_part_of_a_walker`
- `tests/test_restart_persistence_e2e.py::test_memory_survives_process_restart`
- `tests/test_restart_persistence_e2e.py::test_restart_tolerates_truncated_turn_log_and_corrupt_bridge_state`
- `tests/test_restart_persistence_e2e.py::test_verbatim_original_is_byte_exact_on_disk`
- `tests/test_rust_native_director_browser.py::test_director_decodes_native_program_frame_and_cut_changes_pixels`
- `tests/test_rust_native_renderer_launcher.py::test_launcher_starts_packaged_renderer_and_reads_program_pixels`
- `tests/world_chat_integration/test_2i_chat_host_browser.py::test_2i_chat_recovers_delivery_and_restarts_live_updates`

## Open with the user

- The talking-to release time: no answer yet; it stays at midnight.
- Step 7, automatic security: how much it may do on its own. Asked in the report.

## Choices Claude made, for her to change

- "The host" who can't be muted is whoever holds the host position, and the owner.
- Jeremy's part of a memory request is done by the owner for now.
- An investigation opens at three different people; her "3 other reports" could mean four.
- The trace always says "came from account", never who did it.
- The rest are in each step's handoff.

## Step 7 (added after steps 1 to 6 were pushed as 90a6602)

- **7a, automatic security** (`modules/auto_security.py`): it notices a burst of disciplinary commands from one account, and someone guessing at sign-in, writes it in the security log once, says it on the host line, and hands it to Jeremy when nobody is on security duty. It acts on no one; how much it may do on its own is still the user's decision. Refused sign-ins are now in the security log, without the password.
- **7b, linked copies** (`modules/linked_copies.py`, `modules/linked_copies_routes.py`): owners link copies with a one-time code; every call between copies is signed; one press boots someone on every linked copy where the presser holds a position that can boot. Proved with two real servers side by side.
- Handoff: `handoffs/CRICKET_NETWORK_STEP7_2026-12-13.md`. Manual entries: "Automatic security: what the system notices on its own" and "Linked copies: one security person, one press to boot on every copy".
- **RAN, after step 7:** the full test folder: 46 failed, 4024 passed, 481 skipped, 99 errors (38 minutes). The same 145 tests fail or error by name as after steps 1 to 6, all of which failed before any change too. No test was loosened or skipped.

## Step 7c (added after 7a and 7b were pushed as 5247043)

- The user decided how far automatic security goes: "let it act alone on trouble with the system, not on trouble with people, and never let it do anything that can't be undone." On the first two warnings: "Whichever you think is best... I'll trust your judgment."
- **Built:** holds it makes by itself, each undone with one press and kept through restarts: held sign-ins from a connection, held control commands from a connection, a locked control, a quarantined upload, slowed chat (`modules/security_holds.py`, `modules/security_holds_routes.py`, `modules/auto_security.py`, `modules/auth_routes.py`, `modules/control_plane_guard.py`, `modules/hub.py`, `main.py`). For people trouble it drafts the next warning after an investigation is decided on purpose; the host sends it with one press; with nobody on duty it sends only where the owner chose that for the room (default notice only). The Positions page has an Automatic security section.
- Builder's call on warnings, the thresholds and the other choices: `handoffs/CRICKET_NETWORK_STEP7C_2026-12-13.md`. Manual entry: "Automatic security: what it does by itself, and what it drafts for the host".
- ~~**Open with the user:** the time limit for a holding step (freeze or waiting room) when nobody is on duty.~~ Answered, see step 7d.
- **RAN, after step 7c:** the full test folder: 46 failed, 4033 passed, 482 skipped, 99 errors (39 minutes). The same 145 tests fail or error by name as after steps 1 to 6 and 7a/7b, all of which failed before any change too. No test was loosened or skipped. The new tests pass; on the code before 7c they failed. Alex vessel blob checked: 96fa66a728d07d5ff43b0d3d7fc17a466765cec1.

## Step 7d (after 1c02649)

- The user: "There's never going to be nobody there because the hosts always there otherwise nobody turns the program on"
- So the per-room "nobody on duty" setting is gone and automatic security never sends a warning by itself; a person always presses Send. No hold step is built. Details: the step 7d part of `handoffs/CRICKET_NETWORK_STEP7C_2026-12-13.md`.
- **RAN, after step 7d:** the full test folder: 46 failed, 4034 passed, 481 skipped, 99 errors (39 minutes). The same 145 tests fail or error by name as before any change in this task. No test was loosened or skipped. Alex vessel blob: 96fa66a728d07d5ff43b0d3d7fc17a466765cec1.

## Review pass (after c110c33, on top of aba85ae)

- The user, 2026-12-13: "I want you to go over all of your work and find everywhere you may have cut corners. I want you to find every mistake and every opportunity to do better, improve code. And give us a better program to be proud of."
- Every change of the day was read again. Twelve fixes were made, each tested before (failing, or measured) and after (passing). The list, with the reason for each and the exact paths, is in `handoffs/CRICKET_NETWORK_REVIEW_2026-12-13.md`. The main ones: asking to see a memory no longer tells the asker whether it exists; a trace no longer blames "system error" when the log is busy; automatic security no longer repeats itself during a flood; a connection the owner once used is trusted for 14 days, not for ever; a long Cadet order can no longer freeze the program; the mixer manual entry sent people to the wrong page.
- `/api/cricket/manual` and `/api/cricket/systems` were removed: nothing called them.
- **RAN, after the review:** the full test folder: 48 failed, 4047 passed, 481 skipped, 99 errors (45 minutes). 147 names fail or error. 145 are the same names that failed before any change in this task. The 2 others are `tests/test_security_page_browser.py::test_automatic_security_is_worked_from_the_positions_page[desktop]` and `[phone]`, a browser test that came with another session's commit aba85ae; it fails the same way on a clean copy of aba85ae without these fixes, because Chromium isn't installed in this workspace (untested here). No test was loosened or skipped. Alex vessel blob: 96fa66a728d07d5ff43b0d3d7fc17a466765cec1.

## Talking-to release (after 0c35f73)

- The user, asked whether let go lasts until midnight or 24 hours: "24 hours".
- Changed `main.py`, `static/cricket_line.js`, `tests/test_positions_live.py`, `USER_MANUAL.md`. Details:
  `handoffs/CRICKET_NETWORK_TALKING_TO_24H_2026-12-13.md`.
- **RAN:** the live test failed before the change and passes after; positions and Cricket line tests, unit and live:
  77 passed, 7 skipped (browser tests, no Chromium).
