/* Optional local Foresight service overrides.
   Defaults:
   - PubPartner full-host status: same-origin Reach /api/pubpartner/status
   - Character bridge: same-origin /api/foresight/bridge; optional 8787 utilities remain behind Reach
   - 2i Writer's Room UI: same-origin Reach /writers-room
   Override only when deliberately hosting one of those services elsewhere.
   Optional counterRenderer: 'auto' (default), 'webgl' (explicit full materials,
   even on a software driver), or 'canvas2d' (the existing simpler graphics).
   Auto keeps WebGL on hardware and uses Canvas 2D for known CPU graphics drivers. */
window.FORESIGHT_CONFIG = window.FORESIGHT_CONFIG || {};
