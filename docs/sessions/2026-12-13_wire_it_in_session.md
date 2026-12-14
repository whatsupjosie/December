# Wire it in (2026-12-13, Claude Sonnet 5.5)

The owner: "I want everything in the repo, especially in main assembly, that was intended to be merged, but is not merged, integrated, built in, wired, installed." Then: "Just start with what's there. Is it done? Or at least done enough to integrate it? Does it have a proper place in there? Will it do the job that we need it to do? Is it the best we have to do that job? And then put it in."

Done: the eased Studio redraw while saving (f218062a); Alex's rewrite pass for outside AI replies (34e54d3d).
Looked at, not wired: modules/clip_analysis.py is finished but needs a button, and where it goes is a layout choice. The dialogue runtimes that look unused are loaded by name from modules/bots.py and are already wired.
Not checked: real models, a browser, Windows. Eight PubPartner browser tests fail in this workspace both before and after.
Next: the other unhooked pieces, in handoffs/INTEGRATION_RUN_2026-12-09.md (Owner decisions) on parts-assembly, using her four questions above.
