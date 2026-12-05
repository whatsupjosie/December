//! Continuous Program video: `pubcast.renderer.stream.v1`.
//!
//! A client sends `{"protocol","token","request_id","action":"start","fps":N}`
//! and then receives one message per frame slot until it sends `"stop"` or
//! disconnects. Buffering is bounded by construction: the connection draws the
//! next frame only after the previous one is handed to its socket, and slots
//! missed meanwhile are skipped. `slot` numbers reveal every skip.
//!
//! Message types: `frame` (a GPU-read PNG with camera identity and timestamps)
//! and `gap` (no frame exists and why; sent once when the reason changes).

use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use serde::Deserialize;
use serde_json::json;
use tokio::time::{self, MissedTickBehavior};

use crate::camera_control::{CameraFleet, FrameCameraState};
use crate::native_frame::NativeFrameRenderer;
use crate::RenderTick;

pub const STREAM_PROTOCOL: &str = "pubcast.renderer.stream.v1";
pub const MAX_STREAM_FPS: u32 = 60;

#[derive(Debug, Deserialize)]
pub struct StreamRequest {
    protocol: String,
    #[serde(default)]
    token: String,
    request_id: String,
    action: String,
    #[serde(default)]
    fps: Option<u32>,
}

impl StreamRequest {
    pub fn looks_like(text: &str) -> bool {
        text.contains("\"protocol\"") && text.contains(STREAM_PROTOCOL)
    }
}

pub struct ProgramStream {
    id: String,
    interval: time::Interval,
    period: Duration,
    started: Instant,
    sent: u64,
    last_gap: Option<String>,
}

impl ProgramStream {
    fn new(id: String, fps: u32) -> Self {
        let period = Duration::from_secs_f64(1.0 / f64::from(fps));
        let mut interval = time::interval(period);
        interval.set_missed_tick_behavior(MissedTickBehavior::Skip);
        Self { id, interval, period, started: Instant::now(), sent: 0, last_gap: None }
    }

    /// The message for this slot, or `None` while an already reported gap continues.
    pub async fn frame_message(
        &mut self,
        slot: u64,
        program: Option<FrameCameraState>,
        world: &RenderTick,
        renderer: &NativeFrameRenderer,
    ) -> Option<String> {
        let elapsed_ms = self.started.elapsed().as_secs_f64() * 1000.0;
        let drawn = match program {
            None => Err("no Program camera registered".to_string()),
            Some(camera) => renderer
                .render(&camera, world)
                .await
                .map_err(|error| format!("native frame render failed: {error:#}")),
        };
        match drawn {
            Ok(frame) => {
                self.last_gap = None;
                self.sent += 1;
                Some(json!({
                    "protocol": STREAM_PROTOCOL, "type": "frame", "stream_id": self.id,
                    "seq": self.sent, "slot": slot, "elapsed_ms": elapsed_ms,
                    "captured_unix": unix_now(), "frame": frame,
                }).to_string())
            }
            Err(reason) => {
                if self.last_gap.as_deref() == Some(reason.as_str()) {
                    return None;
                }
                self.last_gap = Some(reason.clone());
                Some(json!({
                    "protocol": STREAM_PROTOCOL, "type": "gap", "stream_id": self.id,
                    "slot": slot, "elapsed_ms": elapsed_ms, "captured_unix": unix_now(),
                    "reason": reason,
                }).to_string())
            }
        }
    }
}

fn unix_now() -> f64 {
    SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs_f64()
}

/// Wait for the next frame slot, or forever while not streaming. Slot numbers
/// count from the stream start, so a skipped slot shows as a jump.
pub async fn next_slot(stream: &mut Option<ProgramStream>) -> u64 {
    match stream {
        Some(active) => {
            let due = active.interval.tick().await;
            let since = due.into_std().saturating_duration_since(active.started);
            (since.as_secs_f64() / active.period.as_secs_f64()).round() as u64
        }
        None => std::future::pending().await,
    }
}

/// Apply a start or stop request and return the single reply for it.
pub fn handle(text: &str, fleet: &CameraFleet, stream: &mut Option<ProgramStream>) -> String {
    let reply = |request_id: &str, error: Option<&str>, fps: Option<u32>| {
        json!({ "protocol": STREAM_PROTOCOL, "type": "ack", "request_id": request_id,
                "ok": error.is_none(), "error": error, "fps": fps }).to_string()
    };
    let request: StreamRequest = match serde_json::from_str(text) {
        Ok(request) => request,
        Err(error) => return reply("", Some(&error.to_string()), None),
    };
    let id = request.request_id.as_str();
    if request.protocol != STREAM_PROTOCOL {
        return reply(id, Some("unsupported protocol"), None);
    }
    if !fleet.authorized(&request.token) {
        return reply(id, Some("unauthorized"), None);
    }
    match request.action.as_str() {
        "start" => {
            let fps = request.fps.unwrap_or(30);
            if !(1..=MAX_STREAM_FPS).contains(&fps) {
                return reply(id, Some("fps must be within 1..60"), None);
            }
            if stream.is_some() {
                return reply(id, Some("a stream is already running on this connection"), None);
            }
            *stream = Some(ProgramStream::new(request.request_id.clone(), fps));
            reply(id, None, Some(fps))
        }
        "stop" => {
            *stream = None;
            reply(id, None, None)
        }
        _ => reply(id, Some("unsupported action"), None),
    }
}
