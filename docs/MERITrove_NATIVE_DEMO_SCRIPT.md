# MERITrove — native-recorded pitch demo

Target: 80 seconds, within the requested 50–90 seconds. Plays after the Solution slide.

## Creative direction

Show the working product and the existing Jackiv Builds demo records, not a tutorial and not a slideshow. No typing, filling forms, login screens, invented interfaces, artificial camera zoom, or screenshot animation. Use deliberate cursor movement and a few real clicks. Keep each result visible long enough to understand it.

Voice: warm, clear and confident, approximately 140 words per minute, without rushing or a theatrical advertising delivery. The narration is about benefits; feature names remain in the actual UI or short labels, not a spoken feature list.

## Timed script and capture direction

| Time | Exact voice-over | Actual product footage |
|---|---|---|
| 00–07 | A skill on a résumé is a claim. The work behind it tells a fuller story. | Start with the populated Career Card overview. Let the viewer see the completed work and coding insights. Move the cursor toward a delivered project; no camera motion. |
| 07–17 | Know where you stand, spot what is missing, and follow a practical path toward the role you want. | Close the card, open Readiness, pause on the recommendation, then use Career → Open roadmap to show the existing visual plan. Capture these as separate real takes if necessary; remove only operator pauses in editing. |
| 17–28 | Build an API. Fix a bug. Deliver a working project. Turn preparation into something you can explain in an interview. | Open Tasks. Show the weekly choices, switch once to biweekly, and open an existing brief. No joining, submission form, typing or simulated completion. |
| 28–39 | Find peers working toward the same goal—from LeetCode practice to an ML portfolio. Share blockers and make progress together. | Start with the real LeetCode search result already loaded before recording. Show its group name and purpose; do not show the eligibility flow. Then cut to the existing Applied AI Build Lab discussion. No typed search demonstration and no claim of a direct Circle–roadmap link. |
| 39–46 | Practise explaining your decisions. Use specific feedback to make your next attempt stronger. | Show an existing interview report with the improvement recommendation. Do not start an interview or play a fabricated assessment. |
| 46–63 | Bring completed projects, milestones, and recorded coding activity into one inspectable record. Show the work, its source, and the effort behind it. What I do is what I show. | Open the Career Card. Pause on the overview, open one completed project, return, then open an aggregate coding or GitHub insight. Keep source and scope notes visible. No individual-question or repository-list tour. |
| 63–72 | For universities, the goal is stronger placement preparation, backed by visible student work—not certificates alone. | Stay with real student work and milestones. Small label: “University pilot vision”. Do not fabricate a university portal or claim validated placement outcomes. |
| 72–80 | For employers, inspect what a candidate built, then ask about their decisions. MERITrove. Learn. Build. Show. | Show the existing project evidence and its source. Small label: “Planned hiring workflow”. Finish on the actual portfolio with a restrained MERITrove wordmark overlay; no separate slide. |

The narration is 148 words when em-dash-separated words are counted separately: around 63 seconds of speech at 140 words per minute, leaving roughly 17 seconds for natural pauses and readable holds. These are editorial timing targets, not a claim that a final synchronized recording already exists. Fit the real voice take to 80 seconds without speeding up the speaker.

## Voice-over, clean copy

A skill on a résumé is a claim. The work behind it tells a fuller story.

Know where you stand, spot what is missing, and follow a practical path toward the role you want.

Build an API. Fix a bug. Deliver a working project. Turn preparation into something you can explain in an interview.

Find peers working toward the same goal—from LeetCode practice to an ML portfolio. Share blockers and make progress together.

Practise explaining your decisions. Use specific feedback to make your next attempt stronger.

Bring completed projects, milestones, and recorded coding activity into one inspectable record. Show the work, its source, and the effort behind it. What I do is what I show.

For universities, the goal is stronger placement preparation, backed by visible student work—not certificates alone.

For employers, inspect what a candidate built, then ask about their decisions. MERITrove. Learn. Build. Show.

## Recording-quality decision

Change the capture method before recording the full film. Do not repackage the previous sample as the final demo.

- Use native browser-window recording, with the browser displaying the real local prototype and demo account. OBS Window Capture is the proposed method, not a verified working connection in this session.
- Record at the window's actual pixel resolution. Keep canvas and output matched during capture. Do not upscale a low-resolution source and call it 4K.
- Aim for genuine, stable 30 fps; consider 60 fps only if a test confirms adequate performance. A 30 fps export alone does not establish capture smoothness.
- Start with OBS's high-quality recording preset. Use an appropriate quality-based encoder rather than forcing a bitrate solely to increase file size. Inspect the recorded text at 100% before approving it.
- The initial sample is 1920×1080, with H.264 CRF 16 and a separate cursor track from actual input. Its low bitrate alone is not proof of the cause: mostly-static interfaces compress efficiently.
- A higher-density lossless browser-frame test returned 2400×1350 pixels, not the requested 3840×2160. It was not a verified 4K recording. Do not describe it as one.
- Very small, pale UI text is also a readability limit. Full-screen recording must use clear existing views with larger summary text; no capture setting can make a dense overview readable from the back of a room by itself. Do not alter the app or add a zoom effect without approval.
- Verify that only the prototype window is captured. Exclude this chat, notifications, credentials, unrelated windows, microphone and webcam unless expressly requested.
- Make a new 10-second native-recorded quality test first. Check text edges, cursor motion, frame drops and audio. Obtain approval before assembling the 80-second film.

## Connection and capability findings

Catalog searches did not identify dedicated OBS, Screen Studio or Tella plugins. Search results are not an exhaustive statement about every plugin available elsewhere.

The newly authenticated Atlassian/Loom integration exposes operations for finding, reading, uploading and managing videos. No start-screen-recording operation was found. The available VEED tools generate talking-head videos; they are not a desktop capture tool. More AI-video generation plugins will not replace the missing native recording stage.

OBS was not found at the checked standard installation paths, and no running OBS process was found. This does not exclude an installation in another location. Native Windows capture is supported by the installed FFmpeg build, but the checks did not expose an accessible prototype browser window to that process. Recording control remains unverified; do not promise unattended desktop capture until a real test succeeds.

## Evidence guardrails

Use a short “Illustrative demo account” disclosure. Completed-work records are platform records, not an independent quality grade. Public GitHub and LeetCode signals do not certify skill or prove profile ownership. Roadmap hours are estimates, not verified time worked. University and hiring benefits are intended outcomes to validate, not established customer results.

## References

- [OBS Window Capture](https://obsproject.com/kb/window-capture-sources)
- [OBS Quick Start Guide](https://obsproject.com/kb/quick-start-guide)
- [OBS Recording Encoder Presets](https://obsproject.com/kb/recording-encoder-presets-guide)
- [OBS Advanced Recording Settings](https://obsproject.com/kb/advanced-recording-settings-guide)
