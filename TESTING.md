# GesturePC Testing

## Automation strategy

GP-T01 establishes pytest and the supported Windows development environment. Use synthetic or consented recorded landmark fixtures, a fake camera, a fake monotonic clock, a fake foreground/context source, and fake Win32 action sinks. Use temporary SQLite databases and offscreen Qt for UI checks. Keep ordinary tests deterministic and free of real desktop input. Test failure and recovery through the same entry points used by the UI.

| Coverage area | Required regressions |
| --- | --- |
| Capture and registration | Two-hand observations, bounded buffering, shutdown and tracking loss. Wrong handedness is rejected. Check three valid bursts, all three pairwise comparisons, `0.95` inclusive, a sub-threshold comparison, and duplicate checks. |
| Recognition and timing | Unknown and ambiguous poses, a configurable `1 second` hold, release-to-rearm, second-hand arbitration, and remaining-single timing after an unbound pair. Include ordinary hand activity and similar poses in evaluation fixtures. |
| Persistence and context | Reopen persisted entities, reject duplicate names and ordered action sequences, deduplicate pair order, verify site → app → base resolution and no-match behavior. Add extension absence cases after GP-T19. |
| Execution and isolation | No desktop calls at startup or during safe tests even with a valid mapping, manual Run while Live is off, single-run admission, busy trigger discard, first error terminating the sequence, and emergency stop preventing remaining steps. |
| Cursor | Toggle, coordinate bounds, single left click and release rearm, frozen pointer on loss, safe reacquisition, stop exits mode, and free-hand workflow routing. |

## Verification commands

Run the following from the repository root in PowerShell after GP-T01 creates the development environment and suite:

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -m pytest -q -k '<task-specific-expression>'
.\.venv\Scripts\python.exe -m pytest -q
git diff --check
git status --short --branch
```

Replace the placeholder with the task's relevant tests. Use the configured Python interpreter if the development environment uses a different path. Record the exit status and pass, fail, and skip counts. A missing or uncollected suite does not satisfy the regression requirement. During documentation preparation, verify the intended files, Markdown links, cross-references, and diff scope.

## Owner checks on Windows 11

For GP-T02, the owner can run the 30-second probe from the repository root:

```powershell
.\.venv\Scripts\python.exe -m gesturepc --inspect-camera .models/hand_landmarker.task
```

For GP-T12, run the following one at a time. Focus a normal test window before the snap checks and have a media player session available for play/pause. During one run, press `Ctrl+Alt+Shift+X` within the five-second delay and verify that the action is cancelled before dispatch.

```powershell
.\.venv\Scripts\python.exe -m gesturepc.adapters.windows.verify minimize_all
.\.venv\Scripts\python.exe -m gesturepc.adapters.windows.verify snap_left
.\.venv\Scripts\python.exe -m gesturepc.adapters.windows.verify snap_right
.\.venv\Scripts\python.exe -m gesturepc.adapters.windows.verify media_play_pause
```

As later milestones land, use the full checklist:

1. Exercise left and right single-hand poses, a combined heart, a simultaneous independent pair, angled and crossed hands, and brief occlusion. Include ordinary movement and deliberate near-misses. Record runs, false triggers, misses, and any delays.
2. Run each built-in action through Workflow Management with Live off. Verify media play/pause from Live, the app-specific/base selection, and the emergency stop during a multi-step run. Confirm the safe view only reports detections.
3. Check cursor jitter at rest, movement lag, edge reach, click rearm, loss and automatic recovery, and a workflow gesture made with the free hand. Compare raw and filtered motion.
4. Once the Chrome milestone lands, switch between two differently bound sites, Chrome with no applicable site rule, and another foreground app. Verify the expected binding in each case.

Capture observations and conditions alongside measured latency and background CPU/RAM use. The owner supplies hardware evidence.

### GP-T16 Live workflow check

1. Save a static pose in Gesture Studio. In Workflow Studio, save a media play/pause workflow and a second workflow with a window snap action.
2. In Integrations, bind the same pose twice. Choose **No context** for the media workflow. For the snap workflow, choose **Windows app** and browse to the test application's `.exe`.
3. Open Testing Studio and hold the bound pose. Confirm it appears as an accepted candidate, **Workflows disabled** stays visible, and no action runs.
4. Switch to Live Monitor, start the camera if needed, and select **Enable Live**. With a different app foreground and a media session playing, hold the pose for a second and check play/pause. Release it. Focus the app selected in step 2, hold it again, and verify that only the snap workflow runs. End the check with **Ctrl+Alt+Shift+X** and confirm Live turns off.

## Windows v1 checklist

Launch from the repository root:

```powershell
.\.venv\Scripts\python.exe -m gesturepc
```

1. **Registration and isolation.** Record or reuse a left-hand pose, a right-hand pose, and a two-hand pose. In Testing Studio, verify each one as well as an unsaved pose. Test two similar poses and briefly move your hands out of view. Verify candidate scores and reasons, tracking and matching latency, and a gap in the graph while no pose is scored. A matching pose with an integration must produce zero desktop input on this tab.
2. **Workflow and Chrome URL.** In Workflow Studio, click **Add action**, select **Open URL in Chrome**, enter `https://www.youtube.com/`, and click **Add to workflow**. Save the workflow and click **Run saved** with Live off. It should open the page in Chrome. Also bind it to a gesture and verify it from Live Monitor. Check that an address without `https://` or `http://` is rejected. The URL workflow needs Chrome installed. It works independently of the optional site extension.
3. **Live workflow context.** Run the GP-T16 check above. Try two simultaneous single-hand poses with a bound pair and then two without a bound pair. Hold a fired pose to check repeat suppression, then release before trying it again.
4. **Cursor control.** With Live off, open **Settings** in the sidebar footer. Select a registered pinch or OK sign under **Cursor toggle pose** and a different pose on the same hand under **Left-click pose**. Close Settings, enable Live, and hold the toggle for a second. Move your controlling hand to reach the screen edges. Make the click pose and verify that it clicks a harmless target as soon as recognition accepts it. Keep holding to check that it clicks once, then release and try again. Occlude the controlling hand while holding the click pose. The pointer should freeze, resume on reacquisition, and wait for release before clicking again. Make a workflow gesture with the free hand. Verify the stop shortcut exits cursor mode. Compare small movements, quick movements, and reacquisition with **Smooth cursor movement** on and off, changing the setting with Live off. Report jitter, lag, edge reach, and any jump on recovery.
5. **Chrome site context.** Follow the setup below. With Live off, give one gesture a base binding, a Chrome application binding, and two site bindings with visibly different actions. Enable Live in Live Monitor. In Chrome, try the pose on each configured hostname and then an unconfigured page such as `chrome://settings`. Verify site → app → base behavior, including base behavior in an unbound non-Chrome app. Try changing tabs while holding the pose and verify the new context requires a fresh hold. Disable the extension, wait two seconds, and verify the Chrome application or base fallback. Record end-to-end latency, missed or false triggers, and background CPU/RAM during your run.

### Set up Chrome site context

1. Open `chrome://extensions` in your regular Chrome profile, enable **Developer mode**, and choose **Load unpacked**. Select the `chrome-extension` folder in this checkout. The assembled JavaScript is included.
2. Copy the extension's 32-character ID. From the repository root, run the following with that ID. This registers the native host for your Windows user only.

   ```powershell
   .\.venv\Scripts\python.exe -m gesturepc.adapters.windows.native_host '<extension-id>'
   ```

3. Click **Reload** on the extension card. In GesturePC's **Integrations** tab, choose **Chrome site** and enter the exact hostname from the address bar. For example, `www.youtube.com` and `youtube.com` are different bindings. A page path, query, or browser-internal address does not form a site binding.

Run the extension regression with `node --test chrome-extension/background.test.cjs`. When editing the TypeScript source, rebuild from `chrome-extension` with `npm exec --yes --package=typescript@5.9.3 -- tsc -p tsconfig.json`.

### Launch App

1. In **Workflow Studio**, click **Add action**, choose **Launch App**, and click **Choose target**. Leave **Installed app** selected and search by name. Select the app, click **Use target**, and add the action. Save and run the workflow.
2. Create a second workflow with **EXE file**. Browse to the game's or launcher’s `.exe`, add the step, save, and run. If the game normally starts from a client, select the registered game entry when available or the launcher's executable.
3. Restart GesturePC and rerun the saved workflow to verify that its target persists. Bind one of these workflows to a gesture and verify the same action in Live mode. A moved or removed executable should produce **Workflow failed** and stop the remaining steps.

## Standalone Windows build

From a Windows x64 checkout with the [development environment and model](README.md#quick-start) in place, run these PowerShell commands.

```powershell
.\.venv\Scripts\python.exe -m pip install PyInstaller==6.22.3
.\packaging\windows\build.ps1
```

The build checks the model, creates `dist\GesturePC.exe`, runs its `--self-test` from the temporary directory, and prints the SHA-256 digest. The check loads the bundled tracker on a blank frame and opens the five workspace views and Settings offscreen with temporary data.

Before publishing, copy only the EXE to a Windows 11 x64 machine without Python. Double-click it, verify Live starts off, and check camera tracking, registration, and a saved workflow. Chrome URL actions require Chrome. The optional Chrome site extension and native host still use the separate setup above.

## Completion requirements

Run the focused tests and full available regression suite after the final remediation. Review the diff and match every acceptance criterion to evidence. Capture manual pass, fail, or pending status for applicable owner checks. A required failed, skipped, or unrun check keeps the affected task open. Record exact commands, outcomes, and follow-ups in [PROGRESS.md](PROGRESS.md), then follow the checkpoint procedure in [AGENTS.md](AGENTS.md).
