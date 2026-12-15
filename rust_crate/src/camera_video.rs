//! Continuous camera video for recording: `pubcast.renderer.video.v1`.
//!
//! The studio's existing recorder (`modules/capture.py`) runs one FFmpeg per
//! camera and reads each camera as an input. This module is that input for the
//! Rust cameras: FFmpeg asks
//! `GET /video/<camera_id>?width=W&height=H&fps=F` on 127.0.0.1 and receives raw
//! RGBA pictures (`W * H * 4` bytes each, top row first), one per frame slot,
//! until it hangs up. Nothing is buffered beyond two pictures per camera.
//!
//! Timing. Every feed with the same frame rate shares one clock: slot `n` is
//! `epoch + n / fps`, and all cameras of a slot are drawn from the same moment
//! in one GPU submission, so frame `k` of one camera's file and frame `k` of
//! another's (counted from the same slot) show the same instant.
//!
//! A feed is a constant frame rate stream, so its length always matches the
//! wall clock:
//! * when drawing falls behind (a slow GPU), the slots it could not draw are
//!   filled with the previous picture (`duplicated` in the stats);
//! * when the reader falls behind (an encoder slower than real time), a slot
//!   it cannot take now (`dropped`, its picture not delivered) is still kept:
//!   the previous picture is written for it later, so every camera's file has
//!   one picture per slot and the cameras stay in step. The cost is delay, not
//!   memory (a repeat is a count, not a copy): `backlog` is how many slots the
//!   reader is behind now, `max_backlog` the most it ever was, and
//!   `unwritten_at_end` the slots still owed when the reader hung up, which is
//!   how much shorter than the clock the file came out.
//! * a camera that cannot be drawn (unregistered, no pose) is black (`black`).
//!
//! `written` counts pictures the reader was actually sent (the socket took
//! them), counted where they are written; `queued` counts what the clock
//! handed to the writer, repeats included. They differ by what was still
//! waiting when the feed ended.
//!
//! A reader may tag its feed with `&take=<id>` so the recorder can find the
//! account of its own take, not just of a camera.
//!
//! Starting together. A reader may also say `&start=<unix seconds>`: the shared
//! moment every camera of one take (or one resume) begins on, as a multicamera
//! recorder locks its inputs to one timecode. The feed's first picture is that
//! moment's slot. Slots before it are not sent. A reader that connects after it
//! (a slow encoder start) is sent one black picture for each slot it missed,
//! counted as `missing_at_start`, so its file still begins on the shared slot,
//! has as many pictures as the others and stays in step with them. Those
//! pictures are missing coverage, not footage, and the take's report says so.
//!
//! Ending together. `GET /video/end?take=<id>&at=<unix seconds>` (with the key)
//! ends every live feed of that take on the slot at `at`: nothing from that slot
//! on is sent, everything owed before it is, and the socket is then closed, so
//! each encoder finishes its file by itself. A pause or stop ends every camera
//! on the same frame, so files of one take have the same number of pictures.
//!
//! Access: only from this machine, and only with the video key, which is random
//! for every renderer run and given out on the authenticated control socket.
//! The key travels in a request header, so it is never part of an address that
//! FFmpeg writes into a recording's log.

use std::collections::{HashMap, HashSet};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use serde::{Deserialize, Serialize};
use serde_json::json;
use sha2::{Digest, Sha256};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::sync::{broadcast, mpsc};
use tokio::time::{self, MissedTickBehavior};
use tracing::{info, warn};

use crate::camera_control::CameraFleet;
use crate::native_frame::{VideoJob, VideoScene, VIDEO_MAX_HEIGHT, VIDEO_MAX_WIDTH, VIDEO_MIN_SIDE};
use crate::{AvatarRegistry, Painter, MOCAP_FRESH};

pub const VIDEO_PROTOCOL: &str = "pubcast.renderer.video.v1";
pub const MAX_VIDEO_FPS: u32 = 120;
pub const KEY_HEADER: &str = "x-pubcast-video-key";
const MAX_FEEDS: usize = 16;
/// Pictures waiting for one reader; more than this and slots are dropped for it.
const FEED_DEPTH: usize = 2;
const REQUEST_LIMIT: usize = 8 * 1024;
/// How far a shared start may lie in the past (an encoder that took that long to open) or ahead.
const MAX_LATE_START_SECONDS: f64 = 30.0;
const MAX_EARLY_START_SECONDS: f64 = 10.0;

#[derive(Debug, Default, Clone, Serialize)]
pub struct FeedStats {
    pub feed: u64,
    pub camera_id: String,
    pub width: u32,
    pub height: u32,
    pub fps: u32,
    /// The clock slot of the feed's first picture: line two files up by it.
    pub first_slot: Option<u64>,
    pub first_slot_unix: Option<f64>,
    /// The recorder's take this feed belongs to (`&take=`), if it said.
    pub take: Option<String>,
    /// The shared first slot the reader asked for (`&start=`), if it did.
    pub start_slot: Option<u64>,
    /// Slots between that shared start and this feed's first drawn picture: black, missing coverage.
    pub missing_at_start: u64,
    /// The shared slot the take ended this feed on (`/video/end`), if it was ended that way.
    pub end_slot: Option<u64>,
    pub started_unix: f64,
    pub ended_unix: Option<f64>,
    /// Pictures the reader was actually sent, repeats and black included.
    pub written: u64,
    /// Pictures handed to the writer, repeats included (`written` plus what was still waiting).
    pub queued: u64,
    /// Slots the reader is behind the clock now, and the most it ever was.
    pub backlog: u64,
    pub max_backlog: u64,
    /// Slots owed when the feed ended: how much shorter than the clock the file is.
    pub unwritten_at_end: Option<u64>,
    pub drawn: u64,
    pub duplicated: u64,
    pub dropped: u64,
    pub black: u64,
    pub last_gap: Option<String>,
    pub ended_because: Option<String>,
}

struct Delivery {
    picture: Arc<Vec<u8>>,
    /// Black pictures to write before anything else: shared-start slots this feed missed.
    lead: u64,
    /// The take ended this feed: write what is owed (`lead`, `fill`), not `picture`, then close.
    finish: bool,
    /// Copies of the previous picture to write first: slots the clock could not draw.
    fill: u64,
}

struct Feed {
    id: u64,
    camera_id: String,
    width: u32,
    height: u32,
    fps: u32,
    tx: mpsc::Sender<Delivery>,
    /// Pictures the writer got onto the socket. Counted by the writer, read by the clock.
    sent: AtomicU64,
    state: Mutex<FeedState>,
}

#[derive(Default)]
struct FeedState {
    last_slot: Option<u64>,
    pending_fill: u64,
    pending_lead: u64,
    finish_sent: bool,
    stats: FeedStats,
}

impl Feed {
    fn offer(&self, slot: u64, slot_unix: f64, picture: Arc<Vec<u8>>, gap: Option<&str>) {
        let mut state = self.state.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        if state.stats.start_slot.is_some_and(|start| slot < start) {
            return; // before the take's shared first slot: this reader waits for it
        }
        if state.stats.end_slot.is_some_and(|end| slot >= end) {
            // The take ended this feed on its shared slot: send what is still owed before it, then close.
            if !state.finish_sent {
                let (fill, lead) = (state.pending_fill, state.pending_lead);
                if self.tx.try_send(Delivery { picture: Arc::new(Vec::new()), fill, lead, finish: true }).is_ok() {
                    state.finish_sent = true;
                    state.pending_fill = 0;
                    state.pending_lead = 0;
                    state.stats.duplicated += fill;
                    state.stats.queued += lead + fill;
                }
            }
            return;
        }
        let skipped = state.last_slot.map(|last| slot.saturating_sub(last + 1)).unwrap_or(0);
        state.last_slot = Some(slot);
        if state.stats.first_slot.is_none() {
            // A reader that arrived late still begins on the shared slot, with black for what it missed.
            let first = state.stats.start_slot.unwrap_or(slot);
            let missed = slot - first;
            state.stats.first_slot = Some(first);
            state.stats.first_slot_unix = Some(slot_unix - missed as f64 / f64::from(self.fps));
            state.stats.missing_at_start = missed;
            state.pending_lead = missed;
        }
        state.pending_fill += skipped;
        let fill = state.pending_fill;
        let lead = state.pending_lead;
        let due = state.stats.first_slot.map(|first| slot.saturating_sub(first) + 1).unwrap_or(1);
        let behind = due.saturating_sub(self.sent.load(Ordering::Relaxed));
        state.stats.backlog = behind;
        state.stats.max_backlog = state.stats.max_backlog.max(behind);
        match self.tx.try_send(Delivery { picture, fill, lead, finish: false }) {
            Ok(()) => {
                state.pending_fill = 0;
                state.pending_lead = 0;
                state.stats.duplicated += fill;
                state.stats.queued += lead + fill + 1;
                match gap {
                    None => state.stats.drawn += 1,
                    Some(reason) => {
                        state.stats.black += 1;
                        if state.stats.last_gap.as_deref() != Some(reason) {
                            state.stats.last_gap = Some(reason.to_string());
                        }
                    }
                }
            }
            Err(mpsc::error::TrySendError::Full(_)) => {
                // The reader is behind. This slot's picture is not delivered, but the slot is kept:
                // the next picture that goes out is preceded by a repeat for it, so the file's
                // length still matches the clock and cameras stay in step with each other.
                state.stats.dropped += 1;
                state.pending_fill += 1;
            }
            Err(mpsc::error::TrySendError::Closed(_)) => {}
        }
    }

    fn stats(&self) -> FeedStats {
        let state = self.state.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let mut stats = state.stats.clone();
        stats.written = self.sent.load(Ordering::Relaxed);
        stats
    }

    /// The account when the reader is gone: every slot from the first to the last is owed a picture.
    fn final_stats(&self) -> FeedStats {
        let state = self.state.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let mut stats = state.stats.clone();
        stats.written = self.sent.load(Ordering::Relaxed);
        let due = match (stats.first_slot, state.last_slot) {
            (Some(first), Some(last)) => last.saturating_sub(first) + 1,
            _ => 0,
        };
        stats.unwritten_at_end = Some(due.saturating_sub(stats.written));
        stats.backlog = 0;
        stats
    }
}

struct Board {
    feeds: Vec<Arc<Feed>>,
    clocks: HashSet<u32>,
    /// Finished feeds, newest last, so a recorder can read a feed's account after it hangs up.
    finished: Vec<FeedStats>,
}

#[derive(Clone)]
pub struct VideoHub {
    inner: Arc<HubInner>,
}

struct HubInner {
    key: String,
    port: Mutex<Option<u16>>,
    epoch: Instant,
    epoch_unix: f64,
    next_id: AtomicU64,
    board: Mutex<Board>,
    painter: Painter,
    registry: AvatarRegistry,
    fleet: CameraFleet,
}

#[derive(Debug, Deserialize)]
struct VideoRequest {
    protocol: String,
    #[serde(default)]
    token: String,
    request_id: String,
    action: String,
}

impl VideoHub {
    pub fn new(painter: Painter, registry: AvatarRegistry, fleet: CameraFleet) -> Self {
        Self { inner: Arc::new(HubInner {
            key: random_key(),
            port: Mutex::new(None),
            epoch: Instant::now(),
            epoch_unix: unix_now(),
            next_id: AtomicU64::new(1),
            board: Mutex::new(Board { feeds: Vec::new(), clocks: HashSet::new(), finished: Vec::new() }),
            painter,
            registry,
            fleet,
        }) }
    }

    pub fn looks_like(text: &str) -> bool {
        text.contains("\"protocol\"") && text.contains(VIDEO_PROTOCOL)
    }

    fn board(&self) -> std::sync::MutexGuard<'_, Board> {
        self.inner.board.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
    }

    /// The control-socket request: `key` (where and how to read video) or `feeds` (what each feed did).
    pub fn handle(&self, text: &str) -> String {
        let reply = |request_id: &str, error: Option<&str>, extra: serde_json::Value| {
            let mut message = json!({ "protocol": VIDEO_PROTOCOL, "type": "ack", "request_id": request_id,
                                      "ok": error.is_none(), "error": error });
            if let (Some(target), Some(fields)) = (message.as_object_mut(), extra.as_object()) {
                for (name, value) in fields {
                    target.insert(name.clone(), value.clone());
                }
            }
            message.to_string()
        };
        let request: VideoRequest = match serde_json::from_str(text) {
            Ok(request) => request,
            Err(error) => return reply("", Some(&error.to_string()), json!({})),
        };
        let id = request.request_id.as_str();
        if request.protocol != VIDEO_PROTOCOL {
            return reply(id, Some("unsupported protocol"), json!({}));
        }
        if !self.inner.fleet.authorized(&request.token) {
            return reply(id, Some("unauthorized"), json!({}));
        }
        match request.action.as_str() {
            "key" => match *self.inner.port.lock().unwrap_or_else(|p| p.into_inner()) {
                None => reply(id, Some("the video port is not open"), json!({})),
                Some(port) => reply(id, None, json!({
                    "key": self.inner.key, "host": "127.0.0.1", "port": port, "header": KEY_HEADER,
                    "pixel_format": "rgba", "max_fps": MAX_VIDEO_FPS, "max_width": VIDEO_MAX_WIDTH,
                    "max_height": VIDEO_MAX_HEIGHT, "epoch_unix": self.inner.epoch_unix,
                })),
            },
            "feeds" => reply(id, None, json!({ "feeds": self.feeds_report() })),
            _ => reply(id, Some("unsupported action"), json!({})),
        }
    }

    fn feeds_report(&self) -> serde_json::Value {
        let board = self.board();
        let live: Vec<FeedStats> = board.feeds.iter().map(|feed| feed.stats()).collect();
        json!({ "live": live, "finished": board.finished })
    }

    /// Listen for video readers on 127.0.0.1 only. Never returns while the port is open.
    pub async fn serve(self, port: u16, mut shutdown: broadcast::Receiver<()>) {
        let listener = match TcpListener::bind(("127.0.0.1", port)).await {
            Ok(listener) => listener,
            Err(error) => {
                warn!("Camera video port 127.0.0.1:{port} could not open: {error}; Rust cameras cannot be recorded");
                return;
            }
        };
        *self.inner.port.lock().unwrap_or_else(|p| p.into_inner()) = Some(port);
        info!("Camera video for recording on 127.0.0.1:{port}");
        loop {
            tokio::select! {
                accepted = listener.accept() => match accepted {
                    Ok((stream, _)) => {
                        let hub = self.clone();
                        let stop = shutdown.resubscribe();
                        tokio::spawn(async move { hub.reader(stream, stop).await; });
                    }
                    Err(error) => warn!("Camera video accept failed: {error}"),
                },
                _ = shutdown.recv() => break,
            }
        }
    }

    async fn reader(&self, mut stream: TcpStream, shutdown: broadcast::Receiver<()>) {
        let _ = stream.set_nodelay(true);
        let request = match time::timeout(Duration::from_secs(5), read_request(&mut stream)).await {
            Ok(Ok(request)) => request,
            Ok(Err(error)) => return respond(&mut stream, 400, &error).await,
            Err(_) => return respond(&mut stream, 408, "the request did not arrive").await,
        };
        if request.method != "GET" {
            return respond(&mut stream, 405, "only GET is served").await;
        }
        let presented = request.headers.get(KEY_HEADER).map(String::as_str).unwrap_or("");
        if !same_secret(presented, &self.inner.key) {
            return respond(&mut stream, 403, "the video key is missing or wrong").await;
        }
        if request.path == "/video/end" {
            let take = request.query.get("take").and_then(|value| percent_decode(value)).filter(|take| valid_take(take));
            let at = request.query.get("at").and_then(|value| value.parse::<f64>().ok()).filter(|at| at.is_finite());
            let (Some(take), Some(at)) = (take, at) else {
                return respond(&mut stream, 400, "end needs take=<id> and at=<unix seconds>").await;
            };
            let ended = self.end_take(&take, at);
            let body = json!({ "take": take, "ended": ended }).to_string();
            let head = format!("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\
                                Cache-Control: no-store\r\nConnection: close\r\n\r\n", body.len());
            let _ = stream.write_all(head.as_bytes()).await;
            let _ = stream.write_all(body.as_bytes()).await;
            return;
        }
        if request.path == "/video/feeds" {
            let body = self.feeds_report().to_string();
            let head = format!("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\
                                Cache-Control: no-store\r\nConnection: close\r\n\r\n", body.len());
            let _ = stream.write_all(head.as_bytes()).await;
            let _ = stream.write_all(body.as_bytes()).await;
            return;
        }
        let Some(camera_id) = request.path.strip_prefix("/video/").and_then(percent_decode).filter(|id| !id.is_empty()) else {
            return respond(&mut stream, 404, "ask for /video/<camera id>").await;
        };
        let number = |name: &str| request.query.get(name).and_then(|value| value.parse::<u32>().ok());
        let (Some(width), Some(height), Some(fps)) = (number("width"), number("height"), number("fps")) else {
            return respond(&mut stream, 400, "width, height and fps are required whole numbers").await;
        };
        if width % 2 != 0 || height % 2 != 0 || !(VIDEO_MIN_SIDE..=VIDEO_MAX_WIDTH).contains(&width)
            || !(VIDEO_MIN_SIDE..=VIDEO_MAX_HEIGHT).contains(&height) {
            return respond(&mut stream, 400, "the picture must be an even size from 16x16 to 3840x2160").await;
        }
        if !(1..=MAX_VIDEO_FPS).contains(&fps) {
            return respond(&mut stream, 400, "fps must be from 1 to 120").await;
        }
        if self.inner.fleet.camera(&camera_id).await.is_none() {
            return respond(&mut stream, 404, "that camera is not registered with the renderer").await;
        }
        let take = match request.query.get("take").map(|value| percent_decode(value)) {
            None => None,
            Some(Some(take)) if valid_take(&take) => Some(take),
            Some(_) => return respond(&mut stream, 400, "take must be 1 to 128 letters, digits, '-', '_' or '.'").await,
        };
        let start_slot = match request.query.get("start") {
            None => None,
            Some(text) => {
                let now = unix_now();
                match text.parse::<f64>() {
                    Ok(at) if at.is_finite() && at >= now - MAX_LATE_START_SECONDS && at <= now + MAX_EARLY_START_SECONDS => {
                        let slots = (at - self.inner.epoch_unix) * f64::from(fps);
                        Some(if slots <= 0.0 { 0 } else { (slots - 1e-6).ceil() as u64 })
                    }
                    _ => return respond(&mut stream, 400, "start must be a unix time from 30 s ago to 10 s ahead").await,
                }
            }
        };
        let (tx, rx) = mpsc::channel(FEED_DEPTH);
        let feed = Arc::new(Feed {
            id: self.inner.next_id.fetch_add(1, Ordering::Relaxed),
            camera_id: camera_id.clone(), width, height, fps, tx, sent: AtomicU64::new(0),
            state: Mutex::new(FeedState { stats: FeedStats {
                camera_id, width, height, fps, take, start_slot, started_unix: unix_now(), ..Default::default() }, ..Default::default() }),
        });
        feed.state.lock().unwrap_or_else(|p| p.into_inner()).stats.feed = feed.id;
        let admitted = {
            let mut board = self.board();
            if board.feeds.len() >= MAX_FEEDS {
                false
            } else {
                board.feeds.push(Arc::clone(&feed));
                if board.clocks.insert(fps) {
                    let hub = self.clone();
                    tokio::spawn(async move { hub.clock(fps).await; });
                }
                true
            }
        };
        if !admitted {
            return respond(&mut stream, 503, "too many cameras are being read at once").await;
        }
        info!(feed = feed.id, camera = %feed.camera_id, width, height, fps, "camera video feed started");
        let head = format!("HTTP/1.1 200 OK\r\nContent-Type: video/x-raw\r\nX-PubCast-Video: rgba {width}x{height} {fps}fps\r\n\
                            Cache-Control: no-store\r\nConnection: close\r\n\r\n");
        let ended = if stream.write_all(head.as_bytes()).await.is_err() {
            "the reader hung up before the first picture".to_string()
        } else {
            write_pictures(&mut stream, rx, &feed.sent, shutdown).await
        };
        let mut board = self.board();
        board.feeds.retain(|other| other.id != feed.id);
        let mut stats = feed.final_stats();
        stats.ended_unix = Some(unix_now());
        stats.ended_because = Some(ended);
        info!(feed = stats.feed, written = stats.written, queued = stats.queued, duplicated = stats.duplicated,
              dropped = stats.dropped, black = stats.black, max_backlog = stats.max_backlog,
              unwritten_at_end = stats.unwritten_at_end.unwrap_or(0),
              "camera video feed ended: {}", stats.ended_because.as_deref().unwrap_or(""));
        board.finished.push(stats);
        let excess = board.finished.len().saturating_sub(64);
        board.finished.drain(..excess);
    }

    /// End every live feed of `take` on the slot at `at` (each at its own frame rate). Returns how many.
    fn end_take(&self, take: &str, at: f64) -> usize {
        let board = self.board();
        let mut ended = 0;
        for feed in board.feeds.iter() {
            let mut state = feed.state.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
            if state.stats.take.as_deref() != Some(take) || state.stats.end_slot.is_some() {
                continue;
            }
            let slots = (at - self.inner.epoch_unix) * f64::from(feed.fps);
            let mut end = if slots <= 0.0 { 0 } else { (slots - 1e-6).ceil() as u64 };
            // Never end before the feed's first slot: a feed always has its shared first picture.
            if let Some(first) = state.stats.first_slot.or(state.stats.start_slot) {
                end = end.max(first + 1);
            }
            state.stats.end_slot = Some(end);
            ended += 1;
        }
        ended
    }

    /// One clock per frame rate: draw every camera read at that rate, slot by slot.
    async fn clock(&self, fps: u32) {
        let period = Duration::from_secs_f64(1.0 / f64::from(fps));
        let epoch = self.inner.epoch;
        let since = epoch.elapsed().as_secs_f64() / period.as_secs_f64();
        let first = epoch + period.mul_f64(since.floor() + 1.0);
        let mut interval = time::interval_at(time::Instant::from_std(first), period);
        interval.set_missed_tick_behavior(MissedTickBehavior::Skip);
        loop {
            let due = interval.tick().await.into_std();
            let slot = (due.saturating_duration_since(epoch).as_secs_f64() / period.as_secs_f64()).round() as u64;
            let slot_at = epoch + period.mul_f64(slot as f64);
            let slot_unix = self.inner.epoch_unix + period.as_secs_f64() * slot as f64;
            let feeds: Vec<Arc<Feed>> = {
                let mut board = self.board();
                let feeds: Vec<Arc<Feed>> = board.feeds.iter()
                    .filter(|feed| feed.fps == fps && !feed.tx.is_closed()).cloned().collect();
                if feeds.is_empty() {
                    board.clocks.remove(&fps);
                    return;
                }
                feeds
            };
            // Each distinct camera and size is drawn once, whoever reads it.
            let mut wanted: Vec<(String, u32, u32)> = Vec::new();
            for feed in &feeds {
                let job = (feed.camera_id.clone(), feed.width, feed.height);
                if !wanted.contains(&job) {
                    wanted.push(job);
                }
            }
            let mut jobs = Vec::new();
            let mut missing: HashMap<String, String> = HashMap::new();
            for (camera_id, width, height) in &wanted {
                match self.inner.fleet.camera(camera_id).await {
                    Some(camera) => jobs.push(VideoJob { camera, width: *width, height: *height }),
                    None => { missing.insert(camera_id.clone(), "the camera is no longer registered".into()); }
                }
            }
            let scene = Arc::new(match self.inner.painter.stages.current().await {
                Some(stage) => {
                    let seconds = slot_at.saturating_duration_since(stage.since).as_secs_f32();
                    let mocap = self.inner.registry.live_poses(MOCAP_FRESH).await;
                    VideoScene::Stage { stage, seconds, mocap }
                }
                None => VideoScene::Blocks(self.inner.registry.observe(slot).await),
            });
            let drawn = if jobs.is_empty() {
                Ok(Vec::new())
            } else {
                self.inner.painter.renderer.render_video(jobs.clone(), scene).await
            };
            let mut pictures: HashMap<(String, u32, u32), Result<Arc<Vec<u8>>, String>> = HashMap::new();
            match drawn {
                Ok(results) => {
                    for (job, result) in jobs.iter().zip(results) {
                        pictures.insert((job.camera.camera_id.clone(), job.width, job.height),
                                        result.map(Arc::new).map_err(|error| format!("{error:#}")));
                    }
                }
                Err(error) => {
                    let reason = format!("{error:#}");
                    for job in &jobs {
                        pictures.insert((job.camera.camera_id.clone(), job.width, job.height), Err(reason.clone()));
                    }
                }
            }
            for feed in &feeds {
                let key = (feed.camera_id.clone(), feed.width, feed.height);
                match pictures.get(&key) {
                    Some(Ok(picture)) => feed.offer(slot, slot_unix, Arc::clone(picture), None),
                    other => {
                        let reason = match other {
                            Some(Err(reason)) => reason.clone(),
                            _ => missing.get(&feed.camera_id).cloned().unwrap_or_else(|| "not drawn".into()),
                        };
                        feed.offer(slot, slot_unix, black(feed.width, feed.height), Some(&reason));
                    }
                }
            }
        }
    }
}

/// Write each delivery (its repeats first) and count every picture the socket took.
async fn write_pictures(stream: &mut TcpStream, mut rx: mpsc::Receiver<Delivery>, sent: &AtomicU64,
                        mut shutdown: broadcast::Receiver<()>) -> String {
    let mut last: Option<Arc<Vec<u8>>> = None;
    loop {
        tokio::select! {
            delivery = rx.recv() => {
                let Some(delivery) = delivery else { return "the renderer stopped the feed".into() };
                if delivery.finish && delivery.lead == 0 && delivery.fill == 0 {
                    return "the take ended this feed on its shared frame".into();
                }
                if delivery.lead > 0 {
                    // The shared-start slots this feed missed: black, the same size as its pictures.
                    let mut dark = vec![0u8; delivery.picture.len()];
                    for alpha in dark.iter_mut().skip(3).step_by(4) { *alpha = 255; }
                    for _ in 0..delivery.lead {
                        if stream.write_all(&dark).await.is_err() {
                            return "the reader hung up".into();
                        }
                        sent.fetch_add(1, Ordering::Relaxed);
                    }
                }
                // Repeats stand for slots before this one. With nothing sent yet (the reader was slow from its
                // very first slot) this picture stands in for them, so the file still has one per slot.
                let repeat = Arc::clone(last.as_ref().unwrap_or(&delivery.picture));
                for _ in 0..delivery.fill {
                    if stream.write_all(&repeat).await.is_err() {
                        return "the reader hung up".into();
                    }
                    sent.fetch_add(1, Ordering::Relaxed);
                }
                if delivery.finish {
                    return "the take ended this feed on its shared frame".into();
                }
                if stream.write_all(&delivery.picture).await.is_err() {
                    return "the reader hung up".into();
                }
                sent.fetch_add(1, Ordering::Relaxed);
                last = Some(delivery.picture);
            }
            _ = shutdown.recv() => return "the renderer is shutting down".into(),
        }
    }
}

fn black(width: u32, height: u32) -> Arc<Vec<u8>> {
    let mut picture = vec![0u8; (width * height * 4) as usize];
    for alpha in picture.iter_mut().skip(3).step_by(4) {
        *alpha = 255;
    }
    Arc::new(picture)
}

struct HttpRequest {
    method: String,
    path: String,
    query: HashMap<String, String>,
    headers: HashMap<String, String>,
}

async fn read_request(stream: &mut TcpStream) -> Result<HttpRequest, String> {
    let mut bytes = Vec::with_capacity(1024);
    let mut chunk = [0u8; 1024];
    while !bytes.windows(4).any(|window| window == b"\r\n\r\n") {
        if bytes.len() > REQUEST_LIMIT {
            return Err("the request is too large".into());
        }
        let read = stream.read(&mut chunk).await.map_err(|error| error.to_string())?;
        if read == 0 {
            return Err("the request ended early".into());
        }
        bytes.extend_from_slice(&chunk[..read]);
    }
    let text = String::from_utf8_lossy(&bytes);
    let mut lines = text.split("\r\n");
    let mut first = lines.next().unwrap_or("").split(' ');
    let method = first.next().unwrap_or("").to_string();
    let target = first.next().unwrap_or("");
    let (path, query_text) = target.split_once('?').unwrap_or((target, ""));
    let query = query_text.split('&').filter_map(|pair| pair.split_once('='))
        .map(|(name, value)| (name.to_string(), value.to_string())).collect();
    let headers = lines.take_while(|line| !line.is_empty()).filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_string())).collect();
    Ok(HttpRequest { method, path: path.to_string(), query, headers })
}

async fn respond(stream: &mut TcpStream, status: u16, reason: &str) {
    let title = match status { 400 => "Bad Request", 403 => "Forbidden", 404 => "Not Found",
                               405 => "Method Not Allowed", 408 => "Request Timeout", _ => "Service Unavailable" };
    let head = format!("HTTP/1.1 {status} {title}\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {}\r\n\
                        Connection: close\r\n\r\n{reason}", reason.len());
    let _ = stream.write_all(head.as_bytes()).await;
}

fn percent_decode(text: &str) -> Option<String> {
    let bytes = text.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut index = 0;
    while index < bytes.len() {
        if bytes[index] == b'%' {
            let hex = std::str::from_utf8(bytes.get(index + 1..index + 3)?).ok()?;
            out.push(u8::from_str_radix(hex, 16).ok()?);
            index += 3;
        } else {
            out.push(bytes[index]);
            index += 1;
        }
    }
    String::from_utf8(out).ok()
}

/// Compare digests, so the time taken says nothing about how much of the key was right.
fn same_secret(presented: &str, expected: &str) -> bool {
    let (a, b) = (Sha256::digest(presented.as_bytes()), Sha256::digest(expected.as_bytes()));
    a.iter().zip(b.iter()).fold(0u8, |acc, (x, y)| acc | (x ^ y)) == 0 && !presented.is_empty()
}

/// 256 bits from the operating system's randomness (std seeds `RandomState` from it), hashed.
fn random_key() -> String {
    use std::collections::hash_map::RandomState;
    use std::hash::{BuildHasher, Hasher};
    let mut digest = Sha256::new();
    for round in 0..8u64 {
        let mut hasher = RandomState::new().build_hasher();
        hasher.write_u64(round);
        hasher.write_u128(SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_nanos());
        digest.update(hasher.finish().to_le_bytes());
    }
    digest.update(std::process::id().to_le_bytes());
    format!("{:x}", digest.finalize())
}

fn valid_take(take: &str) -> bool {
    (1..=128).contains(&take.len()) && take.chars().all(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '_' | '.'))
}

fn unix_now() -> f64 {
    SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs_f64()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn percent_decoding_and_secret_comparison() {
        assert_eq!(percent_decode("rust_cam_1").as_deref(), Some("rust_cam_1"));
        assert_eq!(percent_decode("cam%201").as_deref(), Some("cam 1"));
        assert_eq!(percent_decode("bad%2"), None);
        assert!(same_secret("abc", "abc"));
        assert!(!same_secret("abd", "abc"));
        assert!(!same_secret("", ""));
        assert_ne!(random_key(), random_key());
        assert_eq!(random_key().len(), 64);
    }

    #[test]
    fn black_is_opaque_rgba() {
        let picture = black(4, 2);
        assert_eq!(picture.len(), 32);
        assert!(picture.chunks_exact(4).all(|pixel| pixel == [0, 0, 0, 255]));
    }

    fn feed(depth: usize) -> (Feed, mpsc::Receiver<Delivery>) {
        let (tx, rx) = mpsc::channel(depth);
        (Feed { id: 1, camera_id: "c".into(), width: 2, height: 2, fps: 30, tx, sent: AtomicU64::new(0),
                state: Mutex::new(FeedState::default()) }, rx)
    }

    #[test]
    fn slots_the_clock_missed_are_filled_and_slots_the_reader_missed_are_repeated() {
        let (feed, mut rx) = feed(2);
        let picture = black(2, 2);
        feed.offer(10, 0.0, picture.clone(), None);
        feed.offer(13, 0.0, picture.clone(), None);          // the clock skipped 11 and 12
        assert_eq!(rx.try_recv().unwrap().fill, 0);
        assert_eq!(rx.try_recv().unwrap().fill, 2);
        feed.offer(14, 0.0, picture.clone(), None);
        feed.offer(15, 0.0, picture.clone(), None);
        feed.offer(16, 0.0, picture.clone(), Some("gone"));   // the reader holds two: not delivered
        let stats = feed.stats();
        assert_eq!((stats.queued, stats.duplicated, stats.dropped, stats.drawn, stats.black), (6, 2, 1, 4, 0));
        assert_eq!(stats.written, 0, "nothing has reached a socket yet, so nothing counts as written");
        assert_eq!(stats.first_slot, Some(10));
        let _ = rx.try_recv();
        feed.offer(18, 0.0, picture, Some("gone"));          // 17 skipped by the clock
        let _ = rx.try_recv();
        let delivered = rx.try_recv().unwrap();
        // 16 (undelivered) and 17 (skipped) are both repeats, so slots 10..=18 are all written.
        assert_eq!(delivered.fill, 2);
        let stats = feed.stats();
        assert_eq!((stats.queued, stats.duplicated, stats.black), (9, 4, 1));
        // Nothing was written, and slots 10..=18 were due: the reader is nine behind.
        assert_eq!((stats.backlog, stats.max_backlog), (9, 9));
        let ended = feed.final_stats();
        assert_eq!((ended.written, ended.unwritten_at_end), (0, Some(9)));
    }

    #[test]
    fn written_counts_what_the_socket_took_and_backlog_follows_the_reader() {
        let (feed, _rx) = feed(64);
        let picture = black(2, 2);
        feed.offer(0, 0.0, picture.clone(), None);
        feed.offer(1, 0.0, picture.clone(), None);
        feed.sent.store(2, Ordering::Relaxed);               // the writer got both out
        feed.offer(2, 0.0, picture.clone(), None);
        assert_eq!(feed.stats().backlog, 1, "slot 2 is due and not yet written");
        feed.offer(5, 0.0, picture, None);                   // two slots repeated before slot 5
        let stats = feed.stats();
        assert_eq!((stats.written, stats.queued, stats.backlog, stats.max_backlog), (2, 6, 4, 4));
        feed.sent.store(6, Ordering::Relaxed);
        let ended = feed.final_stats();
        assert_eq!((ended.written, ended.unwritten_at_end), (6, Some(0)));
    }

    #[test]
    fn take_tags_are_plain_names() {
        assert!(valid_take("claude-take_2026.12.06"));
        assert!(!valid_take(""));
        assert!(!valid_take("a/b"));
        assert!(!valid_take(&"x".repeat(129)));
    }

    #[test]
    fn a_shared_start_holds_early_readers_and_pads_late_ones_with_counted_black() {
        let picture = black(2, 2);
        // On time: slots before the shared start are not sent, the first picture is the start slot.
        let (early, mut rx) = feed(8);
        early.state.lock().unwrap().stats.start_slot = Some(10);
        early.offer(8, 0.0, picture.clone(), None);
        early.offer(9, 0.0, picture.clone(), None);
        early.offer(10, 1.0, picture.clone(), None);
        let first = rx.try_recv().unwrap();
        assert_eq!((first.lead, first.fill), (0, 0));
        assert!(rx.try_recv().is_err());
        let stats = early.stats();
        assert_eq!((stats.first_slot, stats.missing_at_start, stats.queued), (Some(10), 0, 1));
        // Late by three slots: it still begins on slot 10, with three black pictures counted as missing.
        let (late, mut rx) = feed(8);
        late.state.lock().unwrap().stats.start_slot = Some(10);
        late.offer(13, 2.0, picture.clone(), None);
        late.offer(14, 2.0, picture, None);
        assert_eq!(rx.try_recv().unwrap().lead, 3);
        assert_eq!(rx.try_recv().unwrap().lead, 0);
        let stats = late.stats();
        assert_eq!((stats.first_slot, stats.missing_at_start, stats.queued), (Some(10), 3, 5));
        assert!((stats.first_slot_unix.unwrap() - (2.0 - 3.0 / 30.0)).abs() < 1e-9);
        late.sent.store(5, Ordering::Relaxed);
        assert_eq!(late.final_stats().unwritten_at_end, Some(0), "slots 10..=14 are all accounted for");
    }

    #[test]
    fn a_take_ends_every_feed_on_one_slot_and_sends_what_is_owed_first() {
        let picture = black(2, 2);
        let (feed, mut rx) = feed(8);
        feed.state.lock().unwrap().stats.start_slot = Some(10);
        feed.offer(10, 0.0, picture.clone(), None);
        feed.offer(12, 0.0, picture.clone(), None);        // 11 skipped by the clock: one repeat owed
        feed.state.lock().unwrap().stats.end_slot = Some(14);
        feed.offer(13, 0.0, picture.clone(), None);
        feed.offer(14, 0.0, picture.clone(), None);        // the end slot: nothing more is drawn
        feed.offer(15, 0.0, picture, None);
        let sent: Vec<_> = std::iter::from_fn(|| rx.try_recv().ok()).collect();
        assert_eq!(sent.iter().map(|d| (d.fill, d.finish)).collect::<Vec<_>>(),
                   vec![(0, false), (1, false), (0, false), (0, true)]);
        let ended = feed.final_stats();
        // Slots 10..=13: four pictures, the same for every camera ended on slot 14.
        assert_eq!(ended.queued, 4);
        assert_eq!(ended.first_slot.zip(Some(13)).map(|(first, last)| last - first + 1), Some(4));
    }
}
